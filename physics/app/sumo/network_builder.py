"""
AXIOM Urban V3.0 - SUMO Network Builder

Sprint 4 Task S4-T2: Convert OSM XML to SUMO network files.
"""

import os
import subprocess
import tempfile
import urllib.parse
import urllib.request
from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from typing import Optional
import xml.etree.ElementTree as ET


class EdgeType(str, Enum):
    """SUMO edge types."""
    
    HIGHWAY = "highway.primary"
    ARTERIAL = "highway.secondary"
    COLLECTOR = "highway.tertiary"
    RESIDENTIAL = "highway.residential"
    MOTORWAY = "highway.motorway"


@dataclass
class NetworkConfig:
    """Configuration for network conversion."""
    
    # Network bounds (optional, auto-detect if None)
    min_lat: Optional[float] = None
    max_lat: Optional[float] = None
    min_lon: Optional[float] = None
    max_lon: Optional[float] = None
    
    # Edge filtering
    keep_edges_by_type: list[str] = None
    remove_edges_by_type: list[str] = None
    
    # Junction options
    join_junctions: bool = True
    junction_radius: float = 20.0

    # Driving side: must be set by caller based on jurisdiction (India=LHT, global default=RHT).
    # Default to RHT to avoid silently applying LHT to the entire world.
    left_hand_traffic: bool = False
    default_lane_width_m: Optional[float] = 3.5
    default_speed_mps: Optional[float] = 50 / 3.6
    junction_corner_detail: Optional[int] = 5
    junction_link_detail: Optional[int] = 2
    
    # Traffic light options
    tls_join: bool = True
    tls_guess: bool = True
    
    # Output options
    no_internal_links: bool = False
    geometry_remove: bool = False


@dataclass
class NetworkResult:
    """Result of network conversion."""
    
    success: bool
    net_file_path: Optional[str]
    node_count: int
    edge_count: int
    junction_count: int
    error_message: Optional[str]


class NetworkBuilder:
    """
    Converts OSM data to SUMO network format.
    
    Uses netconvert tool to generate .net.xml files
    from OpenStreetMap XML data.
    """
    
    DEFAULT_EDGE_TYPES = [
        "highway.motorway",
        "highway.trunk",
        "highway.primary",
        "highway.secondary",
        "highway.tertiary",
        "highway.residential",
    ]

    OVERPASS_URL = "https://overpass-api.de/api/interpreter"
    
    def __init__(self, sumo_home: Optional[str] = None):
        """
        Initialize network builder.
        
        Args:
            sumo_home: Path to SUMO installation (uses env if None)
        """
        self.sumo_home = sumo_home or os.environ.get("SUMO_HOME", "/usr/share/sumo")
        self.netconvert_path = self._find_netconvert()
    
    def _find_netconvert(self) -> str:
        """Find netconvert executable."""
        # Check SUMO_HOME/bin
        sumo_bin = os.path.join(self.sumo_home, "bin", "netconvert")
        if os.path.exists(sumo_bin):
            return sumo_bin
        
        # Check system PATH
        try:
            result = subprocess.run(
                ["which", "netconvert"],
                capture_output=True,
                text=True,
            )
            if result.returncode == 0:
                return result.stdout.strip()
        except Exception:
            pass
        
        # Windows-style check
        try:
            result = subprocess.run(
                ["where", "netconvert"],
                capture_output=True,
                text=True,
            )
            if result.returncode == 0:
                return result.stdout.strip().split("\n")[0]
        except Exception:
            pass
        
        # Default to netconvert (assumes in PATH)
        return "netconvert"
    
    def convert_osm(
        self,
        osm_file: str,
        output_file: str,
        config: Optional[NetworkConfig] = None,
    ) -> NetworkResult:
        """
        Convert OSM file to SUMO network.
        
        Args:
            osm_file: Path to OSM XML file
            output_file: Path for output .net.xml
            config: Optional conversion configuration
            
        Returns:
            NetworkResult with conversion details
        """
        config = config or NetworkConfig()
        
        # Build netconvert command
        cmd = self._build_command(osm_file, output_file, config)
        
        try:
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=300,  # 5 minute timeout
            )
            
            if result.returncode != 0:
                return NetworkResult(
                    success=False,
                    net_file_path=None,
                    node_count=0,
                    edge_count=0,
                    junction_count=0,
                    error_message=result.stderr or "netconvert failed",
                )
            
            # Parse output network to get statistics
            stats = self._parse_network_stats(output_file)
            
            return NetworkResult(
                success=True,
                net_file_path=output_file,
                node_count=stats.get("nodes", 0),
                edge_count=stats.get("edges", 0),
                junction_count=stats.get("junctions", 0),
                error_message=None,
            )
            
        except subprocess.TimeoutExpired:
            return NetworkResult(
                success=False,
                net_file_path=None,
                node_count=0,
                edge_count=0,
                junction_count=0,
                error_message="netconvert timed out",
            )
        except Exception as e:
            return NetworkResult(
                success=False,
                net_file_path=None,
                node_count=0,
                edge_count=0,
                junction_count=0,
                error_message=str(e),
            )
    
    def _build_command(
        self,
        osm_file: str,
        output_file: str,
        config: NetworkConfig,
    ) -> list[str]:
        """Build netconvert command with options."""
        cmd = [
            self.netconvert_path,
            "--osm-files", osm_file,
            "--output-file", output_file,
        ]
        
        # Edge type filtering
        edge_types = config.keep_edges_by_type or self.DEFAULT_EDGE_TYPES
        cmd.extend(["--keep-edges.by-type", ",".join(edge_types)])
        
        if config.remove_edges_by_type:
            cmd.extend(["--remove-edges.by-type", ",".join(config.remove_edges_by_type)])
        
        # Junction options
        if config.join_junctions:
            cmd.append("--junctions.join")
            cmd.extend(["--junctions.join-dist", str(config.junction_radius)])
        
        # Traffic light options
        if config.tls_join:
            cmd.append("--tls.join")
        if config.tls_guess:
            cmd.append("--tls.guess-signals")
        
        # Output options
        if config.no_internal_links:
            cmd.append("--no-internal-links")
        if config.geometry_remove:
            cmd.append("--geometry.remove")

        # Indian LHT defaults
        if config.left_hand_traffic:
            cmd.append("--lefthand")
        if config.default_lane_width_m:
            cmd.extend(["--default.lanewidth", str(config.default_lane_width_m)])
        if config.default_speed_mps:
            cmd.extend(["--default.speed", str(config.default_speed_mps)])
        if config.junction_corner_detail is not None:
            cmd.extend(["--junctions.corner-detail", str(config.junction_corner_detail)])
        # '--junctions.link-detail' is not available in the SUMO version shipped in the container.
        
        return cmd
    
    def _parse_network_stats(self, net_file: str) -> dict:
        """Parse network file to get statistics."""
        stats = {"nodes": 0, "edges": 0, "junctions": 0}
        
        try:
            tree = ET.parse(net_file)
            root = tree.getroot()
            
            stats["edges"] = len(root.findall(".//edge"))
            stats["junctions"] = len(root.findall(".//junction"))
            
            # Nodes are implicit in junctions
            stats["nodes"] = stats["junctions"]
            
        except Exception:
            pass
        
        return stats

    def write_osm_xml(self, osm_json: dict, output_file: str) -> bool:
        """
        Write Overpass JSON to an OSM XML file.

        Args:
            osm_json: Overpass JSON with elements
            output_file: Target OSM XML path

        Returns:
            True if written successfully
        """
        elements = osm_json.get("elements") if isinstance(osm_json, dict) else None
        if not elements:
            return False

        root = ET.Element("osm", version="0.6", generator="AXIOM-Urban")

        for element in elements:
            el_type = element.get("type")
            if el_type == "node":
                node = ET.SubElement(
                    root,
                    "node",
                    id=str(element.get("id")),
                    lat=str(element.get("lat")),
                    lon=str(element.get("lon")),
                )
                for key, value in (element.get("tags") or {}).items():
                    ET.SubElement(node, "tag", k=str(key), v=str(value))
            elif el_type == "way":
                way = ET.SubElement(root, "way", id=str(element.get("id")))
                for ref in element.get("nodes") or []:
                    ET.SubElement(way, "nd", ref=str(ref))
                for key, value in (element.get("tags") or {}).items():
                    ET.SubElement(way, "tag", k=str(key), v=str(value))

        tree = ET.ElementTree(root)
        tree.write(output_file, encoding="utf-8", xml_declaration=True)
        return True
    
    def convert_from_bounds(
        self,
        min_lat: float,
        min_lon: float,
        max_lat: float,
        max_lon: float,
        output_file: str,
        config: Optional[NetworkConfig] = None,
    ) -> NetworkResult:
        """
        Download OSM data for bounds and convert to SUMO network.
        
        Note: Requires osmGet.py from SUMO tools or external download.
        """
        # Download OSM data (using SUMO's osmGet if available)
        osm_get = os.path.join(self.sumo_home, "tools", "osmGet.py")

        with tempfile.TemporaryDirectory(prefix="sumo_osm_") as tmpdir:
            osm_prefix = "osm_extract"
            osm_temp = os.path.join(tmpdir, f"{osm_prefix}.osm.xml")

            try:
                osm_written = False
                if os.path.exists(osm_get):
                    try:
                        subprocess.run(
                            [
                                "python", osm_get,
                                "-b", f"{min_lon},{min_lat},{max_lon},{max_lat}",
                                "-d", tmpdir,
                                "-p", osm_prefix,
                            ],
                            check=True,
                            capture_output=True,
                            text=True,
                            timeout=60,
                        )
                        osm_written = os.path.exists(osm_temp)
                    except subprocess.CalledProcessError:
                        osm_written = False

                if not osm_written:
                    xml_data = self._fetch_overpass_xml(min_lat, min_lon, max_lat, max_lon)
                    if not xml_data:
                        return NetworkResult(
                            success=False,
                            net_file_path=None,
                            node_count=0,
                            edge_count=0,
                            junction_count=0,
                            error_message="OSM download did not produce expected output file",
                        )
                    with open(osm_temp, "w", encoding="utf-8") as handle:
                        handle.write(xml_data)

                # Convert downloaded file
                return self.convert_osm(osm_temp, output_file, config=config)
            except Exception as exc:
                return NetworkResult(
                    success=False,
                    net_file_path=None,
                    node_count=0,
                    edge_count=0,
                    junction_count=0,
                    error_message=str(exc),
                )

    def _fetch_overpass_xml(
        self,
        min_lat: float,
        min_lon: float,
        max_lat: float,
        max_lon: float,
    ) -> str | None:
        """Fetch OSM XML from Overpass as a fallback."""
        query = f"""
[out:xml][timeout:25];
(
  way["highway"]({min_lat},{min_lon},{max_lat},{max_lon});
);
(._;>;);
out body;
""".strip()

        data = urllib.parse.urlencode({"data": query}).encode("utf-8")
        request = urllib.request.Request(
            self.OVERPASS_URL,
            data=data,
            headers={"User-Agent": "AXIOM-Urban/3.0"},
        )
        try:
            with urllib.request.urlopen(request, timeout=60) as response:
                return response.read().decode("utf-8")
        except Exception:
            return None
    
    def generate_type_map(self, output_file: str) -> bool:
        """
        Generate SUMO type map file.
        
        Creates a typemap.xml with speed and lane defaults.
        """
        type_map = ET.Element("types")
        
        type_configs = [
            ("highway.motorway", 120, 3),
            ("highway.trunk", 100, 2),
            ("highway.primary", 80, 2),
            ("highway.secondary", 60, 2),
            ("highway.tertiary", 50, 1),
            ("highway.residential", 30, 1),
        ]
        
        for type_id, speed, lanes in type_configs:
            type_elem = ET.SubElement(type_map, "type")
            type_elem.set("id", type_id)
            type_elem.set("priority", "1")
            type_elem.set("speed", str(speed / 3.6))  # Convert to m/s
            type_elem.set("numLanes", str(lanes))
        
        tree = ET.ElementTree(type_map)
        tree.write(output_file, encoding="utf-8", xml_declaration=True)
        
        return True
