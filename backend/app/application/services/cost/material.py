"""
AXIOM Urban V3.0 - Material Cost Calculator

Calculates material costs for road construction based on PWD/DSR-style rates.

Runtime note:
- In Docker, the default rates file is expected at `/app/data/pwd_rates.json`.
- For local/dev overrides, set `PWD_RATES_PATH` to a custom JSON file path.
"""

import json
import logging
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Optional

from app.application.services.cost.inflation import InflationAdjuster

logger = logging.getLogger(__name__)

# Avoid repeating the same "rates file missing" message for every request/job.
_rates_missing_logged = False


@dataclass
class MaterialItem:
    """Single material item in a cost estimate."""
    code: str
    description: str
    quantity: float
    unit: str
    unit_rate: float
    total_cost: float
    category: str
    specification: str = ""


@dataclass 
class MaterialEstimate:
    """Complete material cost estimate."""
    items: list[MaterialItem] = field(default_factory=list)
    subtotal: float = 0.0
    state_code: str = "MH"
    state_name: str = "Maharashtra"
    state_multiplier: float = 1.0
    adjusted_total: float = 0.0
    dsr_source: str = ""
    dsr_year: int = 2024
    inflation_adjusted: bool = False
    target_year: int = 2026
    
    def add_item(self, item: MaterialItem) -> None:
        """Add an item to the estimate."""
        self.items.append(item)
        self.subtotal += item.total_cost
        self.adjusted_total = self.subtotal * self.state_multiplier


class MaterialCalculator:
    """
    Calculates material costs for road construction.
    
    Uses PWD DSR rates and applies state-specific multipliers.
    """
    
    def __init__(
        self,
        rates_file: Optional[str] = None,
        inflation_adjuster: Optional[InflationAdjuster] = None,
    ):
        """
        Initialize the material calculator.
        
        Args:
            rates_file: Path to PWD rates JSON file
            inflation_adjuster: Optional inflation adjuster for cost updates
        """
        self.rates_file = rates_file or self._default_rates_file()
        self.inflation = inflation_adjuster or InflationAdjuster()
        self.rates_data = self._load_rates()
        self._rate_index: dict[str, dict[str, Any]] = {}
        self._missing_code_logged: set[str] = set()
        self._build_index()

    def _default_rates_file(self) -> str:
        """Get default rates file path."""
        # Allow explicit override (useful in local deployments and tests).
        env_path = (os.getenv("PWD_RATES_PATH") or "").strip()
        if env_path:
            return env_path

        # Default: repo/app root -> /app/data/pwd_rates.json in Docker images.
        base_dir = Path(__file__).resolve().parents[4]
        return str(base_dir / "data" / "pwd_rates.json")
    
    def _load_rates(self) -> dict[str, Any]:
        """Load PWD rates from JSON file."""
        candidates: list[str] = []
        if self.rates_file:
            candidates.append(self.rates_file)

        # Docker runtime canonical path.
        candidates.append("/app/data/pwd_rates.json")

        # Repo-relative fallback (useful when running without Docker from backend/).
        try:
            base_dir = Path(__file__).resolve().parents[4]
            candidates.append(str(base_dir / "data" / "pwd_rates.json"))
        except Exception:
            pass

        seen: set[str] = set()
        for path in candidates:
            if not path:
                continue
            norm = str(path)
            if norm in seen:
                continue
            seen.add(norm)
            try:
                with open(norm, "r", encoding="utf-8") as f:
                    data = json.load(f)
                logger.info(
                    "Loaded %s rate items from %s",
                    len(data.get("items", []) if isinstance(data, dict) else []),
                    norm,
                )
                self.rates_file = norm
                return data if isinstance(data, dict) else {"items": [], "states": {}}
            except FileNotFoundError:
                continue
            except json.JSONDecodeError as exc:
                logger.error("Invalid JSON in rates file %s: %s", norm, exc)
                return {"items": [], "states": {}}

        global _rates_missing_logged
        if not _rates_missing_logged:
            logger.error("Rates file not found (checked %s).", ", ".join(sorted(seen)) if seen else "no paths")
            _rates_missing_logged = True
        return {"items": [], "states": {}}

    def _build_index(self) -> None:
        """Build an O(1) lookup index for rate items by code."""
        items = self.rates_data.get("items") if isinstance(self.rates_data, dict) else None
        if not isinstance(items, list):
            self._rate_index = {}
            return
        index: dict[str, dict[str, Any]] = {}
        for item in items:
            if not isinstance(item, dict):
                continue
            code = str(item.get("code") or "").strip()
            if not code:
                continue
            index[code] = item
        self._rate_index = index
    
    def get_rate(self, code: str) -> Optional[dict[str, Any]]:
        """
        Get rate item by code.
        
        Args:
            code: Item code (e.g., 'PV-001')
            
        Returns:
            Rate item dict or None
        """
        return self._rate_index.get(str(code or "").strip())
    
    def get_rates_by_category(self, category: str) -> list[dict[str, Any]]:
        """
        Get all rate items in a category.
        
        Args:
            category: Category name (e.g., 'pavement', 'signaling')
            
        Returns:
            List of rate items
        """
        return [
            item for item in self.rates_data.get("items", [])
            if item.get("category") == category
        ]
    
    def get_state_info(self, state_code: str) -> dict[str, Any]:
        """
        Get state information and multiplier.
        
        Args:
            state_code: Two-letter state code (e.g., 'MH', 'KA')
            
        Returns:
            State info dict with name, multiplier, DSR source
        """
        states = self.rates_data.get("states", {})
        return states.get(state_code, {
            "name": "Unknown",
            "dsr_year": 2024,
            "source": "Default rates",
            "multiplier": 1.0,
        })
    
    def calculate_item_cost(
        self,
        code: str,
        quantity: float,
        state_code: str = "MH",
        adjust_inflation: bool = True,
        target_year: Optional[int] = None,
    ) -> Optional[MaterialItem]:
        """
        Calculate cost for a single item.
        
        Args:
            code: Item code
            quantity: Quantity in specified unit
            state_code: State for pricing
            adjust_inflation: Whether to adjust for inflation
            target_year: Target year for inflation adjustment
            
        Returns:
            MaterialItem or None if code not found
        """
        rate_info = self.get_rate(code)
        if not rate_info:
            norm_code = str(code or "").strip()
            if norm_code and norm_code not in self._missing_code_logged:
                self._missing_code_logged.add(norm_code)
                logger.warning("Rate not found for code: %s", norm_code)
            return None
            
        state_info = self.get_state_info(state_code)
        base_rate = rate_info["base_rate_inr"]
        
        # Apply state multiplier
        state_rate = base_rate * state_info.get("multiplier", 1.0)
        
        # Apply inflation adjustment if requested
        if adjust_inflation:
            base_year = state_info.get("dsr_year", 2024)
            state_rate = self.inflation.adjust_material_cost(
                state_rate,
                base_year,
                target_year,
            )
        
        total_cost = state_rate * quantity
        
        return MaterialItem(
            code=code,
            description=rate_info["description"],
            quantity=quantity,
            unit=rate_info["unit"],
            unit_rate=round(state_rate, 2),
            total_cost=round(total_cost, 2),
            category=rate_info["category"],
            specification=rate_info.get("specification", ""),
        )
    
    def estimate_pavement(
        self,
        area_sqm: float,
        pavement_type: str = "flexible",
        state_code: str = "MH",
        adjust_inflation: bool = True,
    ) -> MaterialEstimate:
        """
        Estimate material costs for pavement construction.
        
        Args:
            area_sqm: Pavement area in square meters
            pavement_type: 'flexible' (bituminous) or 'rigid' (concrete)
            state_code: State for pricing
            adjust_inflation: Whether to adjust for inflation
            
        Returns:
            MaterialEstimate with itemized costs
        """
        state_info = self.get_state_info(state_code)
        estimate = MaterialEstimate(
            state_code=state_code,
            state_name=state_info.get("name", "Unknown"),
            state_multiplier=state_info.get("multiplier", 1.0),
            dsr_source=state_info.get("source", ""),
            dsr_year=state_info.get("dsr_year", 2024),
            inflation_adjusted=adjust_inflation,
        )
        
        if pavement_type == "flexible":
            # Standard flexible pavement layers
            items = [
                ("EW-004", area_sqm, "Sub-grade preparation"),
                ("PV-001", area_sqm, "GSB layer"),
                ("PV-002", area_sqm, "WMM layer"),
                ("PV-005", area_sqm, "Prime coat"),
                ("PV-003", area_sqm, "DBM layer"),
                ("PV-006", area_sqm, "Tack coat"),
                ("PV-004", area_sqm, "BC layer"),
            ]
        else:  # rigid
            # Standard rigid pavement layers
            items = [
                ("EW-004", area_sqm, "Sub-grade preparation"),
                ("PV-001", area_sqm, "GSB layer"),
                ("PV-008", area_sqm, "DLC layer"),
                ("PV-007", area_sqm, "PQC layer"),
            ]
        
        for code, qty, desc in items:
            item = self.calculate_item_cost(code, qty, state_code, adjust_inflation)
            if item:
                estimate.add_item(item)
                
        return estimate
    
    def estimate_signalization(
        self,
        num_approaches: int = 4,
        controller_phases: int = 4,
        state_code: str = "MH",
        include_countdown: bool = True,
        include_loops: bool = False,
        adjust_inflation: bool = True,
    ) -> MaterialEstimate:
        """
        Estimate material costs for traffic signalization.
        
        Args:
            num_approaches: Number of junction approaches
            controller_phases: Signal controller phases (4 or 8)
            state_code: State for pricing
            include_countdown: Include countdown timers
            include_loops: Include loop detectors
            adjust_inflation: Whether to adjust for inflation
            
        Returns:
            MaterialEstimate with itemized costs
        """
        state_info = self.get_state_info(state_code)
        estimate = MaterialEstimate(
            state_code=state_code,
            state_name=state_info.get("name", "Unknown"),
            state_multiplier=state_info.get("multiplier", 1.0),
            dsr_source=state_info.get("source", ""),
            dsr_year=state_info.get("dsr_year", 2024),
            inflation_adjusted=adjust_inflation,
        )
        
        # Signal heads (2 per approach - vehicle + pedestrian)
        vehicle_heads = num_approaches * 2
        ped_heads = num_approaches
        
        items = [
            ("SG-001", vehicle_heads, "Vehicle signal heads"),
            ("SG-002", ped_heads, "Pedestrian signal heads"),
            ("SG-005", num_approaches, "Signal poles 6m"),
            ("SG-006", num_approaches, "Pedestrian poles 4m"),
        ]
        
        # Controller
        if controller_phases >= 8:
            items.append(("SG-003", 1, "8-phase controller"))
        else:
            items.append(("SG-004", 1, "4-phase controller"))
        
        # Cabling (estimate 50m per approach)
        cable_length = num_approaches * 50
        items.append(("SG-007", cable_length, "Signal cable"))
        
        # Optional items
        if include_countdown:
            items.append(("SG-009", num_approaches * 2, "Countdown timers"))
            
        if include_loops:
            items.append(("SG-008", num_approaches * 2, "Loop detectors"))
        
        for code, qty, desc in items:
            item = self.calculate_item_cost(code, qty, state_code, adjust_inflation)
            if item:
                estimate.add_item(item)
                
        return estimate
    
    def estimate_markings(
        self,
        lane_km: float,
        lane_width_m: float = 3.5,
        num_zebras: int = 4,
        num_arrows: int = 8,
        state_code: str = "MH",
        use_thermoplastic: bool = True,
        adjust_inflation: bool = True,
    ) -> MaterialEstimate:
        """
        Estimate material costs for road markings.
        
        Args:
            lane_km: Total lane length in kilometers
            lane_width_m: Lane width in meters
            num_zebras: Number of zebra crossings
            num_arrows: Number of arrow markings
            state_code: State for pricing
            use_thermoplastic: Use thermoplastic (True) or paint (False)
            adjust_inflation: Whether to adjust for inflation
            
        Returns:
            MaterialEstimate with itemized costs
        """
        state_info = self.get_state_info(state_code)
        estimate = MaterialEstimate(
            state_code=state_code,
            state_name=state_info.get("name", "Unknown"),
            state_multiplier=state_info.get("multiplier", 1.0),
            dsr_source=state_info.get("source", ""),
            dsr_year=state_info.get("dsr_year", 2024),
            inflation_adjusted=adjust_inflation,
        )
        
        # Calculate marking areas
        lane_m = lane_km * 1000
        
        # Edge lines (150mm width on both sides)
        edge_line_sqm = lane_m * 0.15 * 2
        
        # Center line (150mm width, dashed = 50% coverage)
        center_line_sqm = lane_m * 0.15 * 0.5
        
        # Zebra crossings (assume 3m wide, lane width long)
        zebra_sqm = num_zebras * 3.0 * lane_width_m
        
        items = []
        
        if use_thermoplastic:
            items.append(("MK-001", edge_line_sqm, "Edge line marking"))
            items.append(("MK-001", center_line_sqm, "Center line marking"))
            items.append(("MK-006", zebra_sqm, "Zebra crossing marking"))
        else:
            items.append(("MK-003", edge_line_sqm + center_line_sqm, "Line marking (paint)"))
            items.append(("MK-003", zebra_sqm, "Zebra crossing (paint)"))
        
        items.append(("MK-007", num_arrows, "Arrow markings"))
        
        # Road studs (every 10m for lane_km)
        num_studs = int(lane_m / 10)
        items.append(("MK-005", num_studs, "Road studs"))
        
        for code, qty, desc in items:
            item = self.calculate_item_cost(code, qty, state_code, adjust_inflation)
            if item:
                estimate.add_item(item)
                
        return estimate
    
    def estimate_junction_structures(
        self,
        num_islands: int = 1,
        median_length_m: float = 50.0,
        kerb_length_m: float = 100.0,
        num_bollards: int = 8,
        state_code: str = "MH",
        adjust_inflation: bool = True,
    ) -> MaterialEstimate:
        """
        Estimate material costs for junction structures.
        
        Args:
            num_islands: Number of traffic islands
            median_length_m: Length of median barrier
            kerb_length_m: Length of kerb stone
            num_bollards: Number of bollards
            state_code: State for pricing
            adjust_inflation: Whether to adjust for inflation
            
        Returns:
            MaterialEstimate with itemized costs
        """
        state_info = self.get_state_info(state_code)
        estimate = MaterialEstimate(
            state_code=state_code,
            state_name=state_info.get("name", "Unknown"),
            state_multiplier=state_info.get("multiplier", 1.0),
            dsr_source=state_info.get("source", ""),
            dsr_year=state_info.get("dsr_year", 2024),
            inflation_adjusted=adjust_inflation,
        )
        
        items = [
            ("ST-003", num_islands, "Traffic islands"),
            ("ST-002", median_length_m, "Median barrier"),
            ("ST-001", kerb_length_m, "Kerb stone"),
            ("ST-006", num_bollards, "Bollards"),
        ]
        
        for code, qty, desc in items:
            item = self.calculate_item_cost(code, qty, state_code, adjust_inflation)
            if item:
                estimate.add_item(item)
                
        return estimate
    
    def get_all_categories(self) -> list[str]:
        """Get list of all available rate categories."""
        return list(self.rates_data.get("categories", {}).keys())
    
    def get_all_states(self) -> list[dict[str, Any]]:
        """Get list of all states with their info."""
        states = self.rates_data.get("states", {})
        return [
            {"code": code, **info}
            for code, info in states.items()
        ]
    
    def get_methodology_text(self, state_code: str = "MH") -> str:
        """Get methodology explanation for reports."""
        state_info = self.get_state_info(state_code)
        return (
            f"**Material Cost Calculation Methodology**\n\n"
            f"Material costs are calculated using the {state_info.get('source', 'PWD DSR')} "
            f"(base year: {state_info.get('dsr_year', 2024)}).\n\n"
            f"**State Multiplier**: {state_info.get('multiplier', 1.0):.2f} "
            f"(reflects regional cost variations)\n\n"
            f"**Categories included**:\n"
            f"- Earthwork: Excavation, filling, compaction\n"
            f"- Pavement: Sub-base, base, wearing courses\n"
            f"- Signaling: Signal heads, controllers, cabling\n"
            f"- Markings: Thermoplastic markings, road studs\n"
            f"- Structures: Islands, medians, kerbs, bollards\n"
        )
