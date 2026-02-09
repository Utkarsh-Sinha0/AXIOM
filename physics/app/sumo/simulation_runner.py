"""
AXIOM Urban V3.0 - SUMO Simulation Runner

Sprint 4 Task S4-T4: Run SUMO simulation via TraCI.
"""

import os
import subprocess
import tempfile
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Any, Optional


class SimulationMode(str, Enum):
    """SUMO simulation mode."""
    
    HEADLESS = "headless"  # sumo
    GUI = "gui"            # sumo-gui


@dataclass
class SimulationConfig:
    """Configuration for SUMO simulation."""
    
    step_length: float = 1.0        # Simulation step in seconds
    begin_time: float = 0.0         # Start time
    end_time: float = 3600.0        # End time (1 hour default)
    
    # Output options
    tripinfo_output: bool = True
    queue_output: bool = True
    emission_output: bool = False
    
    # TraCI options
    use_traci: bool = False         # Use TraCI for control
    traci_port: int = 8813
    
    # Performance
    threads: int = 1
    mesoscopic: bool = False        # Use mesoscopic simulation

    # Heterogeneous traffic / sub-lane model
    additional_files: list[str] = field(default_factory=list)
    lateral_resolution: Optional[float] = 0.8
    overtake_right: bool = True
    time_to_teleport: Optional[int] = 300
    ignore_junction_blocker: Optional[int] = 1


@dataclass
class SimulationResult:
    """Result of simulation run."""
    
    success: bool
    simulation_time_sec: float
    steps_completed: int
    vehicles_departed: int
    vehicles_arrived: int
    
    # Output files
    tripinfo_file: Optional[str] = None
    queue_file: Optional[str] = None
    
    # Aggregate metrics
    avg_speed_mps: float = 0.0
    avg_delay_sec: float = 0.0
    total_travel_time_sec: float = 0.0
    log_tail: Optional[str] = None
    
    error_message: Optional[str] = None


@dataclass
class VehicleState:
    """State of a vehicle during simulation."""
    
    vehicle_id: str
    edge_id: str
    position: float
    speed: float
    lane_index: int
    waiting_time: float


class SimulationRunner:
    """
    Runs SUMO simulations and collects results.
    
    Supports both command-line and TraCI modes.
    """
    
    def __init__(self, sumo_home: Optional[str] = None):
        """
        Initialize simulation runner.
        
        Args:
            sumo_home: Path to SUMO installation
        """
        self.sumo_home = sumo_home or os.environ.get("SUMO_HOME", "/usr/share/sumo")
        self.sumo_binary = self._find_sumo()
        self._traci_connection = None
    
    def _find_sumo(self) -> str:
        """Find SUMO executable."""
        # Check SUMO_HOME/bin
        sumo_bin = os.path.join(self.sumo_home, "bin", "sumo")
        if os.path.exists(sumo_bin):
            return sumo_bin
        
        # Try system PATH
        return "sumo"
    
    def run_simulation(
        self,
        net_file: str,
        route_file: str,
        config: Optional[SimulationConfig] = None,
        output_dir: Optional[str] = None,
    ) -> SimulationResult:
        """
        Run SUMO simulation.
        
        Args:
            net_file: Path to network file
            route_file: Path to route file
            config: Simulation configuration
            output_dir: Directory for output files
            
        Returns:
            SimulationResult with metrics
        """
        config = config or SimulationConfig()
        output_dir = output_dir or tempfile.mkdtemp(prefix="sumo_")
        
        # Build command
        cmd = self._build_command(net_file, route_file, config, output_dir)
        
        try:
            # Run simulation
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=config.end_time * 2,  # Allow 2x real time
            )

            log_tail = self._build_log_tail(result.stdout, result.stderr)
            
            if result.returncode != 0:
                return SimulationResult(
                    success=False,
                    simulation_time_sec=0,
                    steps_completed=0,
                    vehicles_departed=0,
                    vehicles_arrived=0,
                    error_message=result.stderr or "SUMO failed",
                    log_tail=log_tail,
                )
            
            # Parse output files
            tripinfo_file = os.path.join(output_dir, "tripinfo.xml") if config.tripinfo_output else None
            queue_file = os.path.join(output_dir, "queue.xml") if config.queue_output else None
            
            # Extract metrics from tripinfo
            metrics = self._parse_tripinfo(tripinfo_file) if tripinfo_file else {}
            
            return SimulationResult(
                success=True,
                simulation_time_sec=config.end_time - config.begin_time,
                steps_completed=int((config.end_time - config.begin_time) / config.step_length),
                vehicles_departed=metrics.get("departed", 0),
                vehicles_arrived=metrics.get("arrived", 0),
                tripinfo_file=tripinfo_file,
                queue_file=queue_file,
                avg_speed_mps=metrics.get("avg_speed", 0.0),
                avg_delay_sec=metrics.get("avg_delay", 0.0),
                total_travel_time_sec=metrics.get("total_travel_time", 0.0),
                log_tail=log_tail,
                error_message=None,
            )
            
        except subprocess.TimeoutExpired as exc:
            log_tail = ""
            try:
                # subprocess.TimeoutExpired may contain partial output when capture_output=True
                stdout = exc.stdout if isinstance(exc.stdout, str) else ""
                stderr = exc.stderr if isinstance(exc.stderr, str) else ""
                log_tail = self._build_log_tail(stdout, stderr)
            except Exception:
                log_tail = ""
            return SimulationResult(
                success=False,
                simulation_time_sec=0,
                steps_completed=0,
                vehicles_departed=0,
                vehicles_arrived=0,
                error_message="Simulation timed out",
                log_tail=log_tail,
            )
        except Exception as e:
            return SimulationResult(
                success=False,
                simulation_time_sec=0,
                steps_completed=0,
                vehicles_departed=0,
                vehicles_arrived=0,
                error_message=str(e),
            )

    @staticmethod
    def _build_log_tail(stdout: str, stderr: str, max_lines: int = 120, max_chars: int = 4000) -> str:
        """Build a compact tail for SUMO stdout/stderr."""
        combined = ""
        if stdout:
            combined += stdout.strip()
        if stderr:
            combined += ("\n" if combined else "") + stderr.strip()
        if not combined:
            return ""
        lines = combined.splitlines()[-max_lines:]
        tail = "\n".join(lines)
        if len(tail) > max_chars:
            tail = tail[-max_chars:]
        return tail
    
    def _build_command(
        self,
        net_file: str,
        route_file: str,
        config: SimulationConfig,
        output_dir: str,
    ) -> list[str]:
        """Build SUMO command line."""
        cmd = [
            self.sumo_binary,
            "--net-file", net_file,
            "--route-files", route_file,
            "--begin", str(config.begin_time),
            "--end", str(config.end_time),
            "--step-length", str(config.step_length),
            "--no-warnings", "true",
            "--ignore-route-errors", "true",
        ]

        if config.additional_files:
            cmd.extend(["--additional-files", ",".join(config.additional_files)])

        if config.lateral_resolution is not None:
            cmd.extend(["--lateral-resolution", str(config.lateral_resolution)])

        if config.overtake_right:
            cmd.extend(["--lanechange.overtake-right", "true"])

        if config.time_to_teleport is not None:
            cmd.extend(["--time-to-teleport", str(config.time_to_teleport)])

        if config.ignore_junction_blocker is not None:
            cmd.extend(["--ignore-junction-blocker", str(config.ignore_junction_blocker)])
        
        # Output files
        if config.tripinfo_output:
            cmd.extend(["--tripinfo-output", os.path.join(output_dir, "tripinfo.xml")])
        
        if config.queue_output:
            cmd.extend(["--queue-output", os.path.join(output_dir, "queue.xml")])
        
        if config.emission_output:
            cmd.extend(["--emission-output", os.path.join(output_dir, "emission.xml")])
        
        # Performance options
        if config.threads > 1:
            cmd.extend(["--threads", str(config.threads)])
        
        if config.mesoscopic:
            cmd.append("--mesosim")
        
        return cmd
    
    def _parse_tripinfo(self, tripinfo_file: str) -> dict:
        """Parse tripinfo.xml for aggregate metrics."""
        metrics = {
            "departed": 0,
            "arrived": 0,
            "avg_speed": 0.0,
            "avg_delay": 0.0,
            "total_travel_time": 0.0,
        }
        
        if not os.path.exists(tripinfo_file):
            return metrics
        
        try:
            import xml.etree.ElementTree as ET
            tree = ET.parse(tripinfo_file)
            root = tree.getroot()
            
            trips = root.findall(".//tripinfo")
            metrics["arrived"] = len(trips)
            metrics["departed"] = len(trips)  # All departed that arrived
            
            total_duration = 0.0
            total_delay = 0.0
            total_speed = 0.0
            
            for trip in trips:
                duration = float(trip.get("duration", 0))
                wait_time = float(trip.get("waitingTime", 0))
                route_length = float(trip.get("routeLength", 0))
                
                total_duration += duration
                total_delay += wait_time
                
                if duration > 0:
                    total_speed += route_length / duration
            
            if len(trips) > 0:
                metrics["avg_delay"] = total_delay / len(trips)
                metrics["avg_speed"] = total_speed / len(trips)
            
            metrics["total_travel_time"] = total_duration
            
        except Exception:
            pass
        
        return metrics
    
    def run_with_traci(
        self,
        net_file: str,
        route_file: str,
        config: Optional[SimulationConfig] = None,
        callback: Optional[callable] = None,
    ) -> SimulationResult:
        """
        Run simulation with TraCI control.
        
        Args:
            net_file: Network file
            route_file: Route file
            config: Configuration
            callback: Function called each step with (step, vehicles) 
            
        Returns:
            SimulationResult
        """
        config = config or SimulationConfig()
        
        try:
            import traci
        except ImportError:
            return SimulationResult(
                success=False,
                simulation_time_sec=0,
                steps_completed=0,
                vehicles_departed=0,
                vehicles_arrived=0,
                error_message="TraCI not available (install sumolib)",
            )
        
        try:
            # Start SUMO with TraCI
            sumo_cmd = [
                self.sumo_binary,
                "--net-file", net_file,
                "--route-files", route_file,
                "--step-length", str(config.step_length),
                "--start",
            ]
            
            traci.start(sumo_cmd, port=config.traci_port)
            
            step = 0
            departed = 0
            arrived = 0
            
            while traci.simulation.getMinExpectedNumber() > 0:
                traci.simulationStep()
                
                # Get current vehicles
                vehicle_ids = traci.vehicle.getIDList()
                departed += traci.simulation.getDepartedNumber()
                arrived += traci.simulation.getArrivedNumber()
                
                # Call user callback if provided
                if callback:
                    vehicles = [
                        VehicleState(
                            vehicle_id=vid,
                            edge_id=traci.vehicle.getRoadID(vid),
                            position=traci.vehicle.getLanePosition(vid),
                            speed=traci.vehicle.getSpeed(vid),
                            lane_index=traci.vehicle.getLaneIndex(vid),
                            waiting_time=traci.vehicle.getWaitingTime(vid),
                        )
                        for vid in vehicle_ids
                    ]
                    callback(step, vehicles)
                
                step += 1
                
                if step * config.step_length >= config.end_time:
                    break
            
            traci.close()
            
            return SimulationResult(
                success=True,
                simulation_time_sec=step * config.step_length,
                steps_completed=step,
                vehicles_departed=departed,
                vehicles_arrived=arrived,
            )
            
        except Exception as e:
            try:
                traci.close()
            except Exception:
                pass
            
            return SimulationResult(
                success=False,
                simulation_time_sec=0,
                steps_completed=0,
                vehicles_departed=0,
                vehicles_arrived=0,
                error_message=str(e),
            )
    
    def create_sumocfg(
        self,
        net_file: str,
        route_file: str,
        output_file: str,
        config: Optional[SimulationConfig] = None,
    ) -> str:
        """
        Create SUMO configuration file.
        
        Args:
            net_file: Network file path
            route_file: Route file path
            output_file: Output .sumocfg path
            config: Simulation configuration
            
        Returns:
            Path to created config file
        """
        import xml.etree.ElementTree as ET
        
        config = config or SimulationConfig()
        
        root = ET.Element("configuration")
        
        # Input section
        input_elem = ET.SubElement(root, "input")
        net = ET.SubElement(input_elem, "net-file")
        net.set("value", net_file)
        route = ET.SubElement(input_elem, "route-files")
        route.set("value", route_file)
        if config.additional_files:
            additional = ET.SubElement(input_elem, "additional-files")
            additional.set("value", ",".join(config.additional_files))

        processing_elem = ET.SubElement(root, "processing")
        if config.lateral_resolution is not None:
            lat = ET.SubElement(processing_elem, "lateral-resolution")
            lat.set("value", str(config.lateral_resolution))
        if config.overtake_right:
            overtake = ET.SubElement(processing_elem, "lanechange.overtake-right")
            overtake.set("value", "true")
        if config.time_to_teleport is not None:
            teleport = ET.SubElement(processing_elem, "time-to-teleport")
            teleport.set("value", str(config.time_to_teleport))
        if config.ignore_junction_blocker is not None:
            ignore = ET.SubElement(processing_elem, "ignore-junction-blocker")
            ignore.set("value", str(config.ignore_junction_blocker))
        
        # Time section
        time_elem = ET.SubElement(root, "time")
        begin = ET.SubElement(time_elem, "begin")
        begin.set("value", str(config.begin_time))
        end = ET.SubElement(time_elem, "end")
        end.set("value", str(config.end_time))
        step = ET.SubElement(time_elem, "step-length")
        step.set("value", str(config.step_length))
        
        tree = ET.ElementTree(root)
        tree.write(output_file, encoding="utf-8", xml_declaration=True)
        
        return output_file
