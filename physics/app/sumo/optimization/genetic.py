"""
AXIOM Urban V3.0 - Genetic Algorithm Engine

Sprint 5 Task S5-T3: GA with selection, crossover, mutation operators.
"""

import random
from dataclasses import dataclass
from typing import Callable, Optional

from app.sumo.optimization.parameters import OptimizationParameters, ParameterBounds
from app.sumo.optimization.fitness import FitnessFunction, FitnessResult, MetricsInput


@dataclass
class Individual:
    """Individual in GA population."""
    
    parameters: OptimizationParameters
    fitness: Optional[FitnessResult] = None
    generation: int = 0
    
    @property
    def fitness_value(self) -> float:
        """Get total fitness value."""
        return self.fitness.total_fitness if self.fitness else 0.0


@dataclass
class GAConfig:
    """Configuration for genetic algorithm."""
    
    population_size: int = 30
    generations: int = 20
    
    # Selection
    tournament_size: int = 3
    elitism_count: int = 2  # Top N preserved each generation
    
    # Crossover
    crossover_rate: float = 0.8
    
    # Mutation
    mutation_rate: float = 0.15
    mutation_strength: float = 0.2  # For continuous parameters
    
    # Convergence
    convergence_threshold: float = 0.001  # Stop if improvement < this
    stagnation_limit: int = 5  # Stop after N generations without improvement


@dataclass
class GAResult:
    """Result of genetic algorithm optimization."""
    
    best_individual: Individual
    population: list[Individual]
    generations_run: int
    convergence_history: list[float]
    
    # Statistics
    avg_fitness_history: list[float]
    diversity_history: list[float]
    
    converged: bool = False
    stagnated: bool = False


class GeneticOptimizer:
    """
    Genetic algorithm optimizer for junction signal timing.
    
    Uses tournament selection, uniform crossover, and Gaussian mutation.
    """
    
    def __init__(
        self,
        config: Optional[GAConfig] = None,
        bounds: Optional[ParameterBounds] = None,
        fitness_fn: Optional[FitnessFunction] = None,
    ):
        """
        Initialize optimizer.
        
        Args:
            config: GA configuration
            bounds: Parameter bounds
            fitness_fn: Fitness function
        """
        self.config = config or GAConfig()
        self.bounds = bounds or ParameterBounds()
        self.fitness_fn = fitness_fn or FitnessFunction()
        
        random.seed(42)  # Reproducibility
    
    def optimize(
        self,
        evaluate_fn: Optional[Callable[[OptimizationParameters], MetricsInput]] = None,
    ) -> GAResult:
        """
        Run genetic algorithm optimization.
        
        Args:
            evaluate_fn: Function to evaluate parameters (runs SUMO)
            
        Returns:
            GAResult with best solution and history
        """
        # Initialize population
        population = self._initialize_population()
        
        # Evaluate initial population
        self._evaluate_population(population, evaluate_fn)
        
        # Track history
        convergence_history = []
        avg_fitness_history = []
        diversity_history = []
        
        best_fitness = max(ind.fitness_value for ind in population)
        stagnation_count = 0
        
        for gen in range(self.config.generations):
            # Record current best
            convergence_history.append(best_fitness)
            avg_fitness_history.append(
                sum(ind.fitness_value for ind in population) / len(population)
            )
            diversity_history.append(self._calculate_diversity(population))
            
            # Create next generation
            next_generation = []
            
            # Elitism: keep top individuals
            sorted_pop = sorted(population, key=lambda x: x.fitness_value, reverse=True)
            for i in range(self.config.elitism_count):
                elite = Individual(
                    parameters=sorted_pop[i].parameters,
                    fitness=sorted_pop[i].fitness,
                    generation=gen + 1,
                )
                next_generation.append(elite)
            
            # Fill rest with offspring
            while len(next_generation) < self.config.population_size:
                # Selection
                parent1 = self._tournament_select(population)
                parent2 = self._tournament_select(population)
                
                # Crossover
                if random.random() < self.config.crossover_rate:
                    child_params = self._crossover(
                        parent1.parameters,
                        parent2.parameters,
                    )
                else:
                    child_params = parent1.parameters
                
                # Mutation
                if random.random() < self.config.mutation_rate:
                    child_params = self._mutate(child_params)
                
                child = Individual(
                    parameters=child_params,
                    generation=gen + 1,
                )
                next_generation.append(child)
            
            # Evaluate new generation
            population = next_generation
            self._evaluate_population(population, evaluate_fn)
            
            # Check convergence
            new_best = max(ind.fitness_value for ind in population)
            improvement = new_best - best_fitness
            
            if improvement < self.config.convergence_threshold:
                stagnation_count += 1
            else:
                stagnation_count = 0
                best_fitness = new_best
            
            # Early stopping
            if stagnation_count >= self.config.stagnation_limit:
                return GAResult(
                    best_individual=max(population, key=lambda x: x.fitness_value),
                    population=population,
                    generations_run=gen + 1,
                    convergence_history=convergence_history,
                    avg_fitness_history=avg_fitness_history,
                    diversity_history=diversity_history,
                    converged=False,
                    stagnated=True,
                )
        
        # Final result
        best = max(population, key=lambda x: x.fitness_value)
        
        return GAResult(
            best_individual=best,
            population=population,
            generations_run=self.config.generations,
            convergence_history=convergence_history,
            avg_fitness_history=avg_fitness_history,
            diversity_history=diversity_history,
            converged=True,
            stagnated=False,
        )
    
    def _initialize_population(self) -> list[Individual]:
        """Create initial random population."""
        population = []
        
        # First individual is default (known good)
        population.append(Individual(
            parameters=OptimizationParameters.default(),
            generation=0,
        ))
        
        # Rest are random
        for _ in range(self.config.population_size - 1):
            population.append(Individual(
                parameters=OptimizationParameters.random(self.bounds),
                generation=0,
            ))
        
        return population
    
    def _evaluate_population(
        self,
        population: list[Individual],
        evaluate_fn: Optional[Callable],
    ) -> None:
        """Evaluate fitness for all individuals."""
        for ind in population:
            if ind.fitness is None:
                if evaluate_fn:
                    metrics = evaluate_fn(ind.parameters)
                else:
                    metrics = self._mock_evaluate(ind.parameters)
                
                ind.fitness = self.fitness_fn.evaluate(metrics)
    
    def _mock_evaluate(self, params: OptimizationParameters) -> MetricsInput:
        """
        Mock evaluation for testing without SUMO.
        
        Generates plausible metrics based on parameters.
        """
        # Better cycle times reduce delay
        cycle_factor = 1 - abs(params.cycle_time_sec - 90) / 90
        
        # Balanced splits are better
        split_balance = 1 - abs(params.phases[0].green_split - 0.5)
        
        # More lanes = more capacity but more conflicts
        total_lanes = sum(a.num_lanes for a in params.approaches)
        
        return MetricsInput(
            conflict_count=int(5 + total_lanes * 2 + random.randint(0, 10)),
            near_miss_count=random.randint(0, 5),
            ped_vehicle_conflicts=random.randint(0, 3),
            throughput_vph=1500 + total_lanes * 200 + random.randint(-200, 200),
            v_c_ratio=0.6 + random.uniform(-0.2, 0.3),
            queue_spillback_count=random.randint(0, 2),
            avg_delay_sec=30 + (1 - cycle_factor) * 40 + random.uniform(-10, 20),
            max_delay_sec=60 + random.uniform(0, 60),
            total_delay_veh_hours=50 + random.uniform(-20, 40),
            ped_avg_delay_sec=15 + random.uniform(-5, 15),
            ped_los_grade=random.choice(["B", "C", "C", "D"]),
        )
    
    def _tournament_select(self, population: list[Individual]) -> Individual:
        """Tournament selection."""
        tournament = random.sample(population, self.config.tournament_size)
        return max(tournament, key=lambda x: x.fitness_value)
    
    def _crossover(
        self,
        parent1: OptimizationParameters,
        parent2: OptimizationParameters,
    ) -> OptimizationParameters:
        """Uniform crossover between two parents."""
        # Encode both parents
        vec1 = parent1.encode()
        vec2 = parent2.encode()
        
        # Uniform crossover
        child_vec = []
        for v1, v2 in zip(vec1, vec2):
            if random.random() < 0.5:
                child_vec.append(v1)
            else:
                child_vec.append(v2)
        
        # Decode child
        return OptimizationParameters.decode(child_vec, self.bounds)
    
    def _mutate(self, params: OptimizationParameters) -> OptimizationParameters:
        """Gaussian mutation."""
        vec = params.encode()
        
        for i in range(len(vec)):
            if random.random() < 0.3:  # Per-gene mutation chance
                # Gaussian perturbation
                delta = random.gauss(0, self.config.mutation_strength)
                vec[i] = max(0, min(1, vec[i] + delta))
        
        return OptimizationParameters.decode(vec, self.bounds)
    
    def _calculate_diversity(self, population: list[Individual]) -> float:
        """Calculate population diversity (0-1)."""
        if len(population) < 2:
            return 0.0
        
        # Average pairwise distance in encoded space
        vectors = [ind.parameters.encode() for ind in population]
        
        total_dist = 0
        count = 0
        
        for i in range(len(vectors)):
            for j in range(i + 1, len(vectors)):
                dist = sum((a - b) ** 2 for a, b in zip(vectors[i], vectors[j])) ** 0.5
                total_dist += dist
                count += 1
        
        max_dist = len(vectors[0]) ** 0.5  # Maximum possible distance
        avg_dist = total_dist / count if count > 0 else 0
        
        return min(1.0, avg_dist / max_dist)
