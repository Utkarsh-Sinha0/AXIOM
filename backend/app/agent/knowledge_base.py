import logging
from typing import List, Dict, Optional, Any

logger = logging.getLogger(__name__)

class DesignStandard:
    def __init__(self, code: str, title: str, rules: Dict[str, Any]):
        self.code = code
        self.title = title
        self.rules = rules

class KnowledgeBase:
    """
    Knowledge Base for Civil Engineering Design Standards (IRC/AASHTO).
    Adapted for Indian Left-Hand Traffic (LHT) conditions.
    """
    
    def __init__(self):
        self._standards: Dict[str, DesignStandard] = {}
        self._load_irc_standards()
        self._load_cost_database()

    def _load_irc_standards(self):
        """
        Load Indian Road Congress (IRC) standards into memory.
        """
        # IRC:35 - Code of Practice for Road Markings
        self._standards["IRC:35"] = DesignStandard(
            code="IRC:35-2015",
            title="Code of Practice for Road Markings",
            rules={
                "lane_width_min": 3.0,
                "lane_width_desirable": 3.5,
                "stop_line_width": 0.2, # meters
                "pedestrian_crossing_stripe_width": 0.5,
            }
        )
        
        # IRC:65 - Guidelines for Planning and Design of Roundabouts
        self._standards["IRC:65"] = DesignStandard(
            code="IRC:65-2017",
            title="Guidelines for Planning and Design of Roundabouts",
            rules={
                "min_inscribed_circle_diameter": 28.0, # meters
                "entry_radius_min": 8.0,
                "entry_radius_desirable": 100.0, # Tangential
                "apron_width_min": 1.5,
                "capacity_formula": "Q = 2800 * (1 + 0.6 * (w_e/w_c))" # Simplified
            }
        )
        
        # IRC:SP:41 - Guidelines for Design of At-Grade Intersections
        self._standards["IRC:SP:41"] = DesignStandard(
            code="IRC:SP:41",
            title="Guidelines for Design of At-Grade Intersections",
            rules={
                "left_turn_radius_min": 15.0, # For trucks
                "channelizing_island_area_min": 5.0, # sq meters
                "taper_length_ratio": 15.0, # 1:15 taper
                "sight_distance_urban": 45.0 # meters at 30kmph
            }
        )
        
        # Custom adaptation rules for "Best Practices"
        self._standards["ADAPTATION"] = DesignStandard(
            code="ADAPTATION_RULES",
            title="Axiom Urban Adaptation Rules for Indian Context",
            rules={
                "bus_lane_priority": True,
                "autorickshaw_mixed_flow_factor": 0.8, # Adjust capacity
                "encroachment_buffer": 1.5, # Assume 1.5m edge is unusable
                "pedestrian_refuge_min_width": 1.2,
                "free_left_turn_conflict_check": True
            }
        )

    def _load_cost_database(self):
        """
        Load basic Schedule of Rates (SOR) for cost estimation.
        """
        self.cost_db = {
            "pavement_asphalt_sqm": 1200.0, # INR per sqm
            "pavement_concrete_sqm": 2500.0,
            "kerb_stone_meter": 450.0,
            "thermoplastic_paint_sqm": 600.0,
            "traffic_signal_pole_unit": 25000.0,
            "median_railing_meter": 1800.0,
            
            # Tactical Urbanism (Trial) Rates
            "bollard_spring_post_unit": 800.0,
            "road_stud_armadillo_unit": 450.0,
            "paint_thermoplastic_removable_sqm": 250.0,
            "paint_removal_labour_sqm": 50.0, # Hydro-blasting
            "bollard_removal_labour_unit": 100.0,

            # World Class Permanent Upgrades
            "robotic_divider_zipper_km": 5000000.0, # 50 Lakhs/km
            "smart_signal_adaptive_unit": 150000.0
        }

    def get_standard(self, code_id: str) -> Optional[DesignStandard]:
        """Retrieve a specific standard by ID."""
        return self._standards.get(code_id)

    def query_rules(self, query: str) -> List[Dict[str, Any]]:
        """
        Semantic search for rules relevant to a query.
        (Currently implements keyword matching).
        """
        results = []
        query_lower = query.lower()
        
        for std_id, std in self._standards.items():
            for rule_key, rule_val in std.rules.items():
                if any(term in rule_key.replace("_", " ") for term in query_lower.split()):
                    results.append({
                        "source": std.code,
                        "rule": rule_key,
                        "value": rule_val
                    })
        
        return results

    def get_cost_estimate(self, item: str) -> float:
        """Get unit cost for an item."""
        return self.cost_db.get(item, 0.0)

# Global Instance
knowledge_base = KnowledgeBase()
