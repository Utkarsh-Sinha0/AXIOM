"""
AXIOM Urban V3.0 - Multi-Scenario Runner

Sprint 5 Task S5-T4: Parallel SUMO simulation runner for GA population.
"""

import asyncio
import concurrent.futures
import os
import tempfile
from dataclasses import dataclass
from typing import Callable, Optional

from app.sumo.optimization.parameters import OptimizationParameters
from app.sumo.optimization.fitness import MetricsInput
from app.sumo.simulation_runner import SimulationRunner, SimulationConfig, SimulationResult
from app.sumo.metrics_extractor import MetricsExtractor


@dataclass
class ScenarioConfig:
    """Configuration for a simulation scenario."""
    
    scenario_id: str
    parameters: OptimizationParameters
    net_file: str
    base_route_file: str
    simulation_config: Optional[SimulationConfig] = None


@dataclass
class ScenarioResult:
    """Result from a single scenario run."""
    
    scenario_id: str
    parameters: OptimizationParameters
    metrics: MetricsInput
    simulation_result: Optional[SimulationResult] = None
    success: bool = True
    error_message: Optional[str] = None


@dataclass
class BatchResult:
    """Result from batch scenario execution."""
    
    results: list[ScenarioResult]
    successful_count: int
    failed_count: int
    total_time_sec: float


class MultiScenarioRunner:
    """
    Runs multiple SUMO simulations in parallel.
    
    Used by GA to evaluate population fitness.
    """
    
    def __init__(
        self,
        max_workers: int = 4,
        timeout_sec: int = 300,
    ):
        """
        Initialize runner.
        
        Args:
            max_workers: Maximum parallel workers
            timeout_sec: Timeout per scenario
        """
        self.max_workers = max_workers
        self.timeout_sec = timeout_sec
        self.sim_runner = SimulationRunner()
        self.metrics_extractor = MetricsExtractor()
    
    def run_batch(
        self,
        scenarios: list[ScenarioConfig],
    ) -> BatchResult:
        """
        Run batch of scenarios in parallel.
        
        Args:
            scenarios: List of scenario configurations
            
        Returns:
            BatchResult with all results
        """
        import time
        start_time = time.time()
        
        results = []
        
        with concurrent.futures.ThreadPoolExecutor(max_workers=self.max_workers) as executor:
            future_to_scenario = {
                executor.submit(self._run_single, scenario): scenario
                for scenario in scenarios
            }
            
            for future in concurrent.futures.as_completed(future_to_scenario):
                scenario = future_to_scenario[future]
                try:
                    result = future.result(timeout=self.timeout_sec)
                    results.append(result)
                except concurrent.futures.TimeoutError:
                    results.append(ScenarioResult(
                        scenario_id=scenario.scenario_id,
                        parameters=scenario.parameters,
                        metrics=MetricsInput(),
                        success=False,
                        error_message="Timeout",
                    ))
                except Exception as e:
                    results.append(ScenarioResult(
                        scenario_id=scenario.scenario_id,
                        parameters=scenario.parameters,
                        metrics=MetricsInput(),
                        success=False,
                        error_message=str(e),
                    ))
        
        elapsed = time.time() - start_time
        successful = sum(1 for r in results if r.success)
        
        return BatchResult(
            results=results,
            successful_count=successful,
            failed_count=len(results) - successful,
            total_time_sec=elapsed,
        )
    
    async def run_batch_async(
        self,
        scenarios: list[ScenarioConfig],
    ) -> BatchResult:
        """
        Run batch of scenarios asynchronously.
        
        Args:
            scenarios: List of scenario configurations
            
        Returns:
            BatchResult with all results
        """
        import time
        start_time = time.time()
        
        # Create tasks
        tasks = [
            asyncio.create_task(self._run_single_async(scenario))
            for scenario in scenarios
        ]
        
        # Wait with timeout
        results = []
        done, pending = await asyncio.wait(
            tasks,
            timeout=self.timeout_sec,
            return_when=asyncio.ALL_COMPLETED,
        )
        
        for task in done:
            try:
                results.append(task.result())
            except Exception as e:
                results.append(ScenarioResult(
                    scenario_id="unknown",
                    parameters=OptimizationParameters.default(),
                    metrics=MetricsInput(),
                    success=False,
                    error_message=str(e),
                ))
        
        # Handle timeouts
        for task in pending:
            task.cancel()
            results.append(ScenarioResult(
                scenario_id="timeout",
                parameters=OptimizationParameters.default(),
                metrics=MetricsInput(),
                success=False,
                error_message="Timeout",
            ))
        
        elapsed = time.time() - start_time
        successful = sum(1 for r in results if r.success)
        
        return BatchResult(
            results=results,
            successful_count=successful,
            failed_count=len(results) - successful,
            total_time_sec=elapsed,
        )
    
    def _run_single(self, scenario: ScenarioConfig) -> ScenarioResult:
        """Run a single scenario."""
        try:
            # Create temp directory for outputs
            with tempfile.TemporaryDirectory(prefix=f"sumo_{scenario.scenario_id}_") as tmpdir:
                # Apply parameters to create modified files
                # (In real implementation, this would modify TLS and lane configs)
                
                sim_config = scenario.simulation_config or SimulationConfig(
                    end_time=3600,
                    tripinfo_output=True,
                    queue_output=True,
                )
                
                # Run simulation
                sim_result = self.sim_runner.run_simulation(
                    net_file=scenario.net_file,
                    route_file=scenario.base_route_file,
                    config=sim_config,
                    output_dir=tmpdir,
                )
                
                if not sim_result.success:
                    return ScenarioResult(
                        scenario_id=scenario.scenario_id,
                        parameters=scenario.parameters,
                        metrics=MetricsInput(),
                        simulation_result=sim_result,
                        success=False,
                        error_message=sim_result.error_message,
                    )
                
                # Extract metrics
                metrics = self._extract_metrics(sim_result, tmpdir)
                
                return ScenarioResult(
                    scenario_id=scenario.scenario_id,
                    parameters=scenario.parameters,
                    metrics=metrics,
                    simulation_result=sim_result,
                    success=True,
                )
                
        except Exception as e:
            return ScenarioResult(
                scenario_id=scenario.scenario_id,
                parameters=scenario.parameters,
                metrics=MetricsInput(),
                success=False,
                error_message=str(e),
            )
    
    async def _run_single_async(self, scenario: ScenarioConfig) -> ScenarioResult:
        """Async wrapper for single scenario."""
        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(None, self._run_single, scenario)
    
    def _extract_metrics(
        self,
        sim_result: SimulationResult,
        output_dir: str,
    ) -> MetricsInput:
        """Extract metrics from simulation output."""
        tripinfo_file = os.path.join(output_dir, "tripinfo.xml")
        queue_file = os.path.join(output_dir, "queue.xml")
        
        # Parse tripinfo
        trips, aggregates = self.metrics_extractor.extract_from_tripinfo(tripinfo_file)
        
        # Parse queue data
        queues = self.metrics_extractor.extract_from_queue(queue_file)
        
        # Calculate aggregate metrics
        total_trips = aggregates.get("total_trips", 0)
        avg_delay = aggregates.get("total_waiting", 0) / max(1, total_trips)
        
        # Estimate v/c ratio from simulation
        throughput = sim_result.vehicles_arrived
        capacity_estimate = 1800 * 2  # 2 lanes at 1800 vph
        v_c = throughput / capacity_estimate if capacity_estimate > 0 else 0
        
        return MetricsInput(
            conflict_count=0,  # Would need detailed analysis
            throughput_vph=throughput,
            v_c_ratio=v_c,
            avg_delay_sec=avg_delay,
            max_delay_sec=max(t.waiting_time_sec for t in trips) if trips else 0,
            total_delay_veh_hours=aggregates.get("total_waiting", 0) / 3600,
        )
    
    def evaluate_population(
        self,
        population: list[OptimizationParameters],
        net_file: str,
        route_file: str,
    ) -> list[MetricsInput]:
        """
        Evaluate entire GA population.
        
        Args:
            population: List of parameter sets
            net_file: Path to network file
            route_file: Path to route file
            
        Returns:
            List of MetricsInput for each individual
        """
        scenarios = [
            ScenarioConfig(
                scenario_id=f"ind_{i}",
                parameters=params,
                net_file=net_file,
                base_route_file=route_file,
            )
            for i, params in enumerate(population)
        ]
        
        batch_result = self.run_batch(scenarios)
        
        # Match results to population order
        result_map = {r.scenario_id: r.metrics for r in batch_result.results}
        
        return [
            result_map.get(f"ind_{i}", MetricsInput())
            for i in range(len(population))
        ]
