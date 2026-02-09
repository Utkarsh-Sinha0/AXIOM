"""
AXIOM Urban V3.0 - SUMO Demand Generator

Sprint 4 Task S4-T3: Generate SUMO route files from traffic data.
"""

import os
import random
from dataclasses import dataclass
from datetime import datetime, timedelta
from enum import Enum
from pathlib import Path
from typing import Optional
import xml.etree.ElementTree as ET


class VehicleClass(str, Enum):
    """SUMO vehicle classes."""
    
    PASSENGER = "passenger"
    TRUCK = "truck"
    BUS = "bus"
    MOTORCYCLE = "motorcycle"
    BICYCLE = "bicycle"
    PEDESTRIAN = "pedestrian"


@dataclass
class VehicleType:
    """Vehicle type definition."""
    
    id: str
    vclass: VehicleClass
    accel: float = 2.6        # m/s^2
    decel: float = 4.5        # m/s^2
    length: float = 5.0       # meters
    max_speed: float = 50.0   # m/s
    color: str = "1,1,0"      # RGB


@dataclass
class ODPair:
    """Origin-Destination demand pair."""
    
    origin_edge: str
    destination_edge: str
    vehicle_count: int
    vehicle_type: str = "car"
    start_time: float = 0.0   # seconds
    end_time: float = 3600.0  # seconds


@dataclass
class DemandConfig:
    """Configuration for demand generation."""
    
    simulation_period_sec: int = 3600  # 1 hour
    random_seed: int = 42
    
    # Vehicle type distribution (percentages)
    type_distribution: dict[VehicleClass, float] = None
    
    # Time distribution
    peak_factor: float = 1.0  # Multiplier for peak hours
    


@dataclass
class DemandResult:
    """Result of demand generation."""
    
    success: bool
    route_file_path: Optional[str]
    trip_count: int
    vehicle_types_defined: int
    error_message: Optional[str]


# Default vehicle types
DEFAULT_VEHICLE_TYPES = [
    VehicleType("car", VehicleClass.PASSENGER, length=5.0, max_speed=50),
    VehicleType("truck", VehicleClass.TRUCK, length=12.0, max_speed=30, accel=1.5),
    VehicleType("bus", VehicleClass.BUS, length=12.0, max_speed=25, accel=1.2),
    VehicleType("motorcycle", VehicleClass.MOTORCYCLE, length=2.5, max_speed=50, accel=4.0),
]


class DemandGenerator:
    """
    Generates SUMO route files (.rou.xml) from traffic demand data.
    
    Creates vehicle trips and routes based on O-D matrices
    or traffic volume specifications.
    """
    
    def __init__(self, random_seed: int = 42, sumo_home: Optional[str] = None):
        """
        Initialize demand generator.
        
        Args:
            random_seed: Seed for reproducible random generation
        """
        self.random_seed = random_seed
        self.sumo_home = sumo_home or os.environ.get("SUMO_HOME", "/usr/share/sumo")
        random.seed(random_seed)
    
    def generate_routes(
        self,
        od_pairs: list[ODPair],
        output_file: str,
        vehicle_types: Optional[list[VehicleType]] = None,
        config: Optional[DemandConfig] = None,
    ) -> DemandResult:
        """
        Generate route file from O-D pairs.
        
        Args:
            od_pairs: List of origin-destination pairs with demand
            output_file: Path for output .rou.xml file
            vehicle_types: Optional custom vehicle types
            config: Demand generation configuration
            
        Returns:
            DemandResult with generation details
        """
        config = config or DemandConfig()
        vehicle_types = vehicle_types or DEFAULT_VEHICLE_TYPES
        
        try:
            root = ET.Element("routes")
            root.set("xmlns:xsi", "http://www.w3.org/2001/XMLSchema-instance")
            
            # Add vehicle types
            self._add_vehicle_types(root, vehicle_types)
            
            # Generate trips from O-D pairs
            trip_count = self._add_trips(root, od_pairs, config)
            
            # Write file
            tree = ET.ElementTree(root)
            self._indent_xml(root)
            tree.write(output_file, encoding="utf-8", xml_declaration=True)
            
            return DemandResult(
                success=True,
                route_file_path=output_file,
                trip_count=trip_count,
                vehicle_types_defined=len(vehicle_types),
                error_message=None,
            )
            
        except Exception as e:
            return DemandResult(
                success=False,
                route_file_path=None,
                trip_count=0,
                vehicle_types_defined=0,
                error_message=str(e),
            )
    
    def _add_vehicle_types(
        self,
        root: ET.Element,
        vehicle_types: list[VehicleType],
    ) -> None:
        """Add vehicle type definitions to route file."""
        for vtype in vehicle_types:
            vtype_elem = ET.SubElement(root, "vType")
            vtype_elem.set("id", vtype.id)
            vtype_elem.set("vClass", vtype.vclass.value)
            vtype_elem.set("accel", str(vtype.accel))
            vtype_elem.set("decel", str(vtype.decel))
            vtype_elem.set("length", str(vtype.length))
            vtype_elem.set("maxSpeed", str(vtype.max_speed))
            vtype_elem.set("color", vtype.color)
    
    def _add_trips(
        self,
        root: ET.Element,
        od_pairs: list[ODPair],
        config: DemandConfig,
    ) -> int:
        """Generate individual vehicle trips."""
        trip_id = 0
        
        for od in od_pairs:
            # Calculate departure times (uniform distribution)
            time_span = od.end_time - od.start_time
            
            for i in range(od.vehicle_count):
                # Random departure time within window
                depart_time = od.start_time + random.random() * time_span
                depart_time *= config.peak_factor
                
                trip_elem = ET.SubElement(root, "trip")
                trip_elem.set("id", f"trip_{trip_id}")
                trip_elem.set("depart", f"{depart_time:.2f}")
                trip_elem.set("from", od.origin_edge)
                trip_elem.set("to", od.destination_edge)
                trip_elem.set("type", od.vehicle_type)
                
                trip_id += 1
        
        return trip_id
    
    def generate_random_demand(
        self,
        net_file: str,
        output_file: str,
        total_vehicles: int = 1000,
        duration_sec: int = 3600,
    ) -> DemandResult:
        """
        Generate random demand using SUMO's randomTrips.py.
        
        Args:
            net_file: Path to SUMO network file
            output_file: Path for output route file
            total_vehicles: Number of vehicles to generate
            duration_sec: Simulation duration in seconds
            
        Returns:
            DemandResult with generation details
        """
        random_trips = os.path.join(self.sumo_home, "tools", "randomTrips.py")
        trip_file = output_file.replace(".rou.xml", ".trips.xml")
        
        try:
            import subprocess
            
            # Generate trips using SUMO tool
            result = subprocess.run(
                [
                    "python", random_trips,
                    "-n", net_file,
                    "--trip-output", trip_file,
                    "-e", str(duration_sec),
                    "-p", str(max(1, duration_sec / max(total_vehicles, 1))),  # Period between vehicles
                    "--seed", str(self.random_seed),
                    "--validate",
                    "--vehicle-class", VehicleClass.PASSENGER.value,
                ],
                capture_output=True,
                text=True,
                timeout=120,
            )

            if result.returncode != 0 or not os.path.exists(trip_file):
                # Fall back to simple trip generation
                fallback = self._generate_fallback_demand(
                    net_file, trip_file, total_vehicles, duration_sec
                )
                if not fallback.success:
                    return fallback

            routed, error = self._route_trips_with_duarouter(net_file, trip_file, output_file)
            if not routed:
                # If routing fails, keep trips as a fallback route file
                self._ensure_default_vtype(trip_file)
                if trip_file != output_file:
                    try:
                        with open(trip_file, "rb") as src, open(output_file, "wb") as dst:
                            dst.write(src.read())
                    except Exception:
                        return DemandResult(
                            success=False,
                            route_file_path=None,
                            trip_count=0,
                            vehicle_types_defined=0,
                            error_message=error or "Failed to generate usable routes",
                        )

            self._ensure_default_vtype(output_file)

            return DemandResult(
                success=True,
                route_file_path=output_file,
                trip_count=total_vehicles,
                vehicle_types_defined=1,
                error_message=None,
            )
            
        except Exception as e:
            return DemandResult(
                success=False,
                route_file_path=None,
                trip_count=0,
                vehicle_types_defined=0,
                error_message=str(e),
            )
    
    def _generate_fallback_demand(
        self,
        net_file: str,
        output_file: str,
        total_vehicles: int,
        duration_sec: int,
    ) -> DemandResult:
        """Generate simple demand when randomTrips not available."""
        # Parse network to get edge list
        edges = self._get_edges_from_network(net_file)
        
        if len(edges) < 2:
            return DemandResult(
                success=False,
                route_file_path=None,
                trip_count=0,
                vehicle_types_defined=0,
                error_message="Network has insufficient edges",
            )
        
        # Create random O-D pairs
        od_pairs = []
        vehicles_per_pair = max(1, total_vehicles // 10)
        
        for _ in range(min(10, total_vehicles)):
            origin = random.choice(edges)
            dest = random.choice([e for e in edges if e != origin])
            
            od_pairs.append(ODPair(
                origin_edge=origin,
                destination_edge=dest,
                vehicle_count=vehicles_per_pair,
                end_time=float(duration_sec),
            ))
        
        return self.generate_routes(od_pairs, output_file)
    
    def _get_edges_from_network(self, net_file: str) -> list[str]:
        """Extract edge IDs from network file."""
        edges = []
        
        try:
            tree = ET.parse(net_file)
            root = tree.getroot()
            
            for edge in root.findall(".//edge"):
                edge_id = edge.get("id", "")
                # Skip internal edges
                if not edge_id.startswith(":"):
                    edges.append(edge_id)
                    
        except Exception:
            pass
        
        return edges
    
    def _indent_xml(self, elem: ET.Element, level: int = 0) -> None:
        """Add indentation to XML for readability."""
        indent = "\n" + "  " * level
        if len(elem):
            if not elem.text or not elem.text.strip():
                elem.text = indent + "  "
            if not elem.tail or not elem.tail.strip():
                elem.tail = indent
            for child in elem:
                self._indent_xml(child, level + 1)
            if not child.tail or not child.tail.strip():
                child.tail = indent
        else:
            if level and (not elem.tail or not elem.tail.strip()):
                elem.tail = indent

    def _find_duarouter(self) -> str:
        """Locate duarouter binary."""
        duarouter_bin = os.path.join(self.sumo_home, "bin", "duarouter")
        if os.path.exists(duarouter_bin):
            return duarouter_bin
        return "duarouter"

    def _route_trips_with_duarouter(
        self,
        net_file: str,
        trip_file: str,
        route_file: str,
    ) -> tuple[bool, Optional[str]]:
        """Convert trips to routed vehicles using duarouter."""
        try:
            import subprocess

            duarouter = self._find_duarouter()
            result = subprocess.run(
                [
                    duarouter,
                    "-n", net_file,
                    "-t", trip_file,
                    "-o", route_file,
                    "--ignore-errors",
                    "--repair",
                ],
                capture_output=True,
                text=True,
                timeout=120,
            )
            if result.returncode != 0:
                return False, result.stderr or "duarouter failed"
            if not os.path.exists(route_file):
                return False, "duarouter did not output a route file"
            return True, None
        except Exception as exc:
            return False, str(exc)

    def _ensure_default_vtype(self, route_file: str) -> None:
        """Ensure a default vType exists for generated trips."""
        try:
            tree = ET.parse(route_file)
            root = tree.getroot()

            vtypes = root.findall("vType")
            if not vtypes:
                vtype_elem = ET.Element("vType")
                vtype_elem.set("id", "default")
                vtype_elem.set("vClass", VehicleClass.PASSENGER.value)
                vtype_elem.set("accel", "2.6")
                vtype_elem.set("decel", "4.5")
                vtype_elem.set("length", "5.0")
                vtype_elem.set("maxSpeed", "50")
                vtype_elem.set("color", "1,1,0")
                root.insert(0, vtype_elem)

            for trip in root.findall("trip"):
                if not trip.get("type"):
                    trip.set("type", "default")

            self._indent_xml(root)
            tree.write(route_file, encoding="utf-8", xml_declaration=True)
        except Exception:
            # If we cannot adjust the file, SUMO will report a helpful error.
            return

    def apply_vehicle_mix(
        self,
        route_file: str,
        vehicle_mix: dict[str, float],
    ) -> dict[str, int]:
        """
        Assign vehicle types to trips/vehicles based on a weighted mix.

        Args:
            route_file: Route file path to update.
            vehicle_mix: Mapping of vType id -> weight.

        Returns:
            Counts per vType assigned.
        """
        try:
            tree = ET.parse(route_file)
            root = tree.getroot()
        except Exception:
            return {}

        trips = root.findall(".//trip")
        vehicles = root.findall(".//vehicle")
        elements = trips + vehicles

        if not elements:
            return {}

        mix_items = [(key, float(weight)) for key, weight in vehicle_mix.items() if weight > 0]
        if not mix_items:
            return {}

        total_weight = sum(weight for _, weight in mix_items)
        if total_weight <= 0:
            return {}

        cumulative = []
        running = 0.0
        for key, weight in mix_items:
            running += weight
            cumulative.append((running, key))

        rng = random.Random(self.random_seed)
        counts: dict[str, int] = {key: 0 for key, _ in mix_items}

        for elem in elements:
            pick = rng.random() * total_weight
            chosen = cumulative[-1][1]
            for threshold, key in cumulative:
                if pick <= threshold:
                    chosen = key
                    break
            elem.set("type", chosen)
            counts[chosen] = counts.get(chosen, 0) + 1

        self._indent_xml(root)
        try:
            tree.write(route_file, encoding="utf-8", xml_declaration=True)
        except Exception:
            return counts

        return counts
    
    def create_od_matrix(
        self,
        zones: list[str],
        volumes: list[list[int]],
        output_file: str,
    ) -> DemandResult:
        """
        Create demand from O-D matrix.
        
        Args:
            zones: List of zone/edge IDs
            volumes: 2D matrix of volumes (zones x zones)
            output_file: Output route file path
            
        Returns:
            DemandResult
        """
        od_pairs = []
        
        for i, origin in enumerate(zones):
            for j, dest in enumerate(zones):
                if i != j and volumes[i][j] > 0:
                    od_pairs.append(ODPair(
                        origin_edge=origin,
                        destination_edge=dest,
                        vehicle_count=volumes[i][j],
                    ))
        
        return self.generate_routes(od_pairs, output_file)
