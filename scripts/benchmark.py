#!/usr/bin/env python
"""
AXIOM Urban V3.0 - Performance Benchmark Script

Sprint 10 Task S10-T2: Profile and optimize slow paths to meet performance targets.

Performance Targets:
- Single junction analysis: < 10s
- Multi-point analysis (3 points): < 30s
- PDF report generation: < 5s
- SUMO simulation (basic): < 60s

Usage:
    python scripts/benchmark.py
    python scripts/benchmark.py --endpoint analysis
    python scripts/benchmark.py --all --output results.json
"""

import argparse
import asyncio
import json
import statistics
import sys
import time
from dataclasses import dataclass, asdict
from datetime import datetime
from typing import Optional

import httpx


# ============================================================================
# Configuration
# ============================================================================

BASE_URL = "http://localhost:8000"
TIMEOUT_SECONDS = 120

PERFORMANCE_TARGETS = {
    "health_check": 1.0,
    "single_analysis": 10.0,
    "multi_point_analysis": 30.0,
    "pdf_generation": 5.0,
    "sumo_simulation": 60.0,
    "demo_physics": 2.0,
    "demo_optimization": 2.0,
}

SAMPLE_LOCATION = {
    "lat": 12.9716,
    "lon": 77.5946,
    "radius_m": 2000
}


# ============================================================================
# Data Classes
# ============================================================================

@dataclass
class BenchmarkResult:
    """Result of a single benchmark run."""
    endpoint: str
    success: bool
    response_time_sec: float
    target_sec: float
    passed: bool
    status_code: int
    error: Optional[str] = None


@dataclass
class BenchmarkSummary:
    """Summary of all benchmark results."""
    timestamp: str
    total_tests: int
    passed: int
    failed: int
    results: list[BenchmarkResult]
    
    @property
    def pass_rate(self) -> float:
        return self.passed / self.total_tests if self.total_tests > 0 else 0


# ============================================================================
# Benchmark Functions
# ============================================================================

async def benchmark_health_check(client: httpx.AsyncClient) -> BenchmarkResult:
    """Benchmark health check endpoint."""
    target = PERFORMANCE_TARGETS["health_check"]
    start = time.perf_counter()
    
    try:
        response = await client.get("/health")
        elapsed = time.perf_counter() - start
        
        return BenchmarkResult(
            endpoint="/health",
            success=response.status_code == 200,
            response_time_sec=round(elapsed, 3),
            target_sec=target,
            passed=elapsed < target,
            status_code=response.status_code
        )
    except Exception as e:
        return BenchmarkResult(
            endpoint="/health",
            success=False,
            response_time_sec=time.perf_counter() - start,
            target_sec=target,
            passed=False,
            status_code=0,
            error=str(e)
        )


async def benchmark_demo_physics(client: httpx.AsyncClient) -> BenchmarkResult:
    """Benchmark physics demo endpoint."""
    target = PERFORMANCE_TARGETS["demo_physics"]
    start = time.perf_counter()
    
    try:
        response = await client.get("/api/v1/demo/physics")
        elapsed = time.perf_counter() - start
        
        return BenchmarkResult(
            endpoint="/api/v1/demo/physics",
            success=response.status_code == 200,
            response_time_sec=round(elapsed, 3),
            target_sec=target,
            passed=elapsed < target,
            status_code=response.status_code
        )
    except Exception as e:
        return BenchmarkResult(
            endpoint="/api/v1/demo/physics",
            success=False,
            response_time_sec=time.perf_counter() - start,
            target_sec=target,
            passed=False,
            status_code=0,
            error=str(e)
        )


async def benchmark_demo_optimization(client: httpx.AsyncClient) -> BenchmarkResult:
    """Benchmark optimization demo endpoint."""
    target = PERFORMANCE_TARGETS["demo_optimization"]
    start = time.perf_counter()
    
    try:
        response = await client.get("/api/v1/demo/optimization")
        elapsed = time.perf_counter() - start
        
        return BenchmarkResult(
            endpoint="/api/v1/demo/optimization",
            success=response.status_code == 200,
            response_time_sec=round(elapsed, 3),
            target_sec=target,
            passed=elapsed < target,
            status_code=response.status_code
        )
    except Exception as e:
        return BenchmarkResult(
            endpoint="/api/v1/demo/optimization",
            success=False,
            response_time_sec=time.perf_counter() - start,
            target_sec=target,
            passed=False,
            status_code=0,
            error=str(e)
        )


async def benchmark_single_analysis(client: httpx.AsyncClient) -> BenchmarkResult:
    """Benchmark single point analysis (submission only)."""
    target = PERFORMANCE_TARGETS["single_analysis"]
    start = time.perf_counter()
    
    try:
        response = await client.post("/api/v1/analysis", json=SAMPLE_LOCATION)
        elapsed = time.perf_counter() - start
        
        return BenchmarkResult(
            endpoint="/api/v1/analysis",
            success=response.status_code in [200, 202],
            response_time_sec=round(elapsed, 3),
            target_sec=target,
            passed=elapsed < target,
            status_code=response.status_code
        )
    except Exception as e:
        return BenchmarkResult(
            endpoint="/api/v1/analysis",
            success=False,
            response_time_sec=time.perf_counter() - start,
            target_sec=target,
            passed=False,
            status_code=0,
            error=str(e)
        )


# ============================================================================
# Main Benchmark Runner
# ============================================================================

async def run_all_benchmarks() -> BenchmarkSummary:
    """Run all benchmarks and return summary."""
    results = []
    
    async with httpx.AsyncClient(base_url=BASE_URL, timeout=TIMEOUT_SECONDS) as client:
        print("🚀 Running AXIOM Urban Performance Benchmarks\n")
        print(f"Base URL: {BASE_URL}")
        print(f"Timeout: {TIMEOUT_SECONDS}s\n")
        print("-" * 60)
        
        # Run benchmarks
        benchmarks = [
            ("Health Check", benchmark_health_check),
            ("Demo Physics", benchmark_demo_physics),
            ("Demo Optimization", benchmark_demo_optimization),
            ("Single Analysis", benchmark_single_analysis),
        ]
        
        for name, func in benchmarks:
            print(f"🔄 Running: {name}...", end=" ", flush=True)
            result = await func(client)
            results.append(result)
            
            if result.passed:
                print(f"✅ {result.response_time_sec}s (target: {result.target_sec}s)")
            else:
                print(f"❌ {result.response_time_sec}s (target: {result.target_sec}s)")
                if result.error:
                    print(f"   Error: {result.error}")
        
        print("-" * 60)
    
    # Create summary
    passed = sum(1 for r in results if r.passed)
    summary = BenchmarkSummary(
        timestamp=datetime.now().isoformat(),
        total_tests=len(results),
        passed=passed,
        failed=len(results) - passed,
        results=results
    )
    
    print(f"\n📊 Results: {passed}/{len(results)} passed ({summary.pass_rate:.0%})")
    
    return summary


def print_results_table(summary: BenchmarkSummary):
    """Print results as a formatted table."""
    print("\n" + "=" * 80)
    print(f"{'Endpoint':<40} {'Time (s)':<12} {'Target (s)':<12} {'Status':<10}")
    print("=" * 80)
    
    for result in summary.results:
        status = "✅ PASS" if result.passed else "❌ FAIL"
        print(f"{result.endpoint:<40} {result.response_time_sec:<12} {result.target_sec:<12} {status:<10}")
    
    print("=" * 80)


def save_results(summary: BenchmarkSummary, output_path: str):
    """Save results to JSON file."""
    data = {
        "timestamp": summary.timestamp,
        "total_tests": summary.total_tests,
        "passed": summary.passed,
        "failed": summary.failed,
        "pass_rate": summary.pass_rate,
        "results": [asdict(r) for r in summary.results]
    }
    
    with open(output_path, "w") as f:
        json.dump(data, f, indent=2)
    
    print(f"\n💾 Results saved to: {output_path}")


# ============================================================================
# Entry Point
# ============================================================================

def main():
    parser = argparse.ArgumentParser(description="AXIOM Urban Performance Benchmarks")
    parser.add_argument("--output", "-o", help="Output JSON file path")
    parser.add_argument("--base-url", default=BASE_URL, help="Base URL for API")
    args = parser.parse_args()
    
    global BASE_URL
    BASE_URL = args.base_url
    
    try:
        summary = asyncio.run(run_all_benchmarks())
        print_results_table(summary)
        
        if args.output:
            save_results(summary, args.output)
        
        # Exit with error if any tests failed
        sys.exit(0 if summary.failed == 0 else 1)
        
    except httpx.ConnectError:
        print(f"\n❌ Error: Could not connect to {BASE_URL}")
        print("   Make sure the server is running: docker-compose up -d")
        sys.exit(1)


if __name__ == "__main__":
    main()
