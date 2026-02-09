"""
Sprint 5-T7: WebSocket Load Testing

Tests WebSocket performance under load.
"""

import asyncio
import json
import time
import websockets
from uuid import uuid4
from concurrent.futures import ThreadPoolExecutor
import statistics


class WebSocketLoadTester:
    """Load testing for WebSocket endpoints."""
    
    def __init__(self, base_url: str = "ws://localhost:8000"):
        self.base_url = base_url
        self.results = []
    
    async def single_connection_test(self, job_id: str, duration: int = 10) -> dict:
        """Test a single WebSocket connection."""
        uri = f"{self.base_url}/api/v1/ws/{job_id}"
        start_time = time.time()
        messages_received = 0
        connection_time = None
        error = None
        
        try:
            # Record connection time
            connect_start = time.time()
            async with websockets.connect(uri) as websocket:
                connection_time = time.time() - connect_start
                
                # Listen for messages for specified duration
                end_time = start_time + duration
                while time.time() < end_time:
                    try:
                        message = await asyncio.wait_for(
                            websocket.recv(), 
                            timeout=1.0
                        )
                        messages_received += 1
                        
                        # Parse message to ensure it's valid JSON
                        try:
                            json.loads(message)
                        except json.JSONDecodeError:
                            error = "Invalid JSON received"
                            break
                            
                    except asyncio.TimeoutError:
                        # No message received, continue
                        continue
                    except StopAsyncIteration:
                        # AsyncMock exhausted in tests; treat as graceful end
                        break
                    except Exception as e:
                        error = str(e)
                        break
        
        except Exception as e:
            error = str(e)
        
        total_time = max(time.time() - start_time, 0.001)
        
        return {
            "job_id": job_id,
            "success": error is None,
            "error": error,
            "connection_time": connection_time,
            "total_time": total_time,
            "messages_received": messages_received,
            "messages_per_second": messages_received / total_time
        }
    
    async def concurrent_connections_test(
        self, 
        num_connections: int, 
        duration: int = 30
    ) -> dict:
        """Test multiple concurrent WebSocket connections."""
        print(f"Starting {num_connections} concurrent connections for {duration}s...")
        
        # Create unique job IDs for each connection
        job_ids = [str(uuid4()) for _ in range(num_connections)]
        
        # Run connections concurrently
        start_time = time.time()
        tasks = [
            self.single_connection_test(job_id, duration)
            for job_id in job_ids
        ]
        
        results = await asyncio.gather(*tasks, return_exceptions=True)
        total_time = time.time() - start_time
        
        # Process results
        successful = [r for r in results if isinstance(r, dict) and r.get("success")]
        failed = [r for r in results if not (isinstance(r, dict) and r.get("success"))]
        
        if successful:
            connection_times = [r["connection_time"] for r in successful if r["connection_time"]]
            messages_per_second = [r["messages_per_second"] for r in successful]
            
            stats = {
                "total_connections": num_connections,
                "successful_connections": len(successful),
                "failed_connections": len(failed),
                "success_rate": len(successful) / num_connections * 100,
                "total_time": total_time,
                "avg_connection_time": statistics.mean(connection_times) if connection_times else 0,
                "max_connection_time": max(connection_times) if connection_times else 0,
                "min_connection_time": min(connection_times) if connection_times else 0,
                "avg_messages_per_second": statistics.mean(messages_per_second) if messages_per_second else 0,
                "total_messages_received": sum(r["messages_received"] for r in successful),
                "errors": [str(r) for r in failed if isinstance(r, Exception)]
            }
        else:
            stats = {
                "total_connections": num_connections,
                "successful_connections": 0,
                "failed_connections": num_connections,
                "success_rate": 0,
                "total_time": total_time,
                "errors": [str(r) for r in failed if isinstance(r, Exception)]
            }
        
        return stats
    
    async def ramp_up_test(
        self, 
        max_connections: int, 
        ramp_duration: int = 60,
        test_duration: int = 30
    ) -> dict:
        """Test gradual ramp-up of connections."""
        print(f"Ramping up to {max_connections} connections over {ramp_duration}s...")
        
        results = []
        start_time = time.time()
        ramp_interval = ramp_duration / max_connections
        
        for i in range(max_connections):
            # Add connections gradually
            job_id = str(uuid4())
            task = asyncio.create_task(
                self.single_connection_test(job_id, test_duration)
            )
            results.append(task)
            
            # Wait before next connection
            await asyncio.sleep(ramp_interval)
        
        # Wait for all connections to complete
        final_results = await asyncio.gather(*results, return_exceptions=True)
        total_time = time.time() - start_time
        
        successful = [r for r in final_results if isinstance(r, dict) and r.get("success")]
        
        return {
            "max_connections": max_connections,
            "ramp_duration": ramp_duration,
            "test_duration": test_duration,
            "total_time": total_time,
            "successful_connections": len(successful),
            "success_rate": len(successful) / max_connections * 100,
            "total_messages_received": sum(r["messages_received"] for r in successful)
        }


async def run_load_tests():
    """Run comprehensive WebSocket load tests."""
    tester = WebSocketLoadTester()
    
    print("=== WebSocket Load Testing ===\n")
    
    # Test 1: Single connection baseline
    print("1. Single connection baseline test...")
    single_result = await tester.single_connection_test(str(uuid4()), 10)
    print(f"   Success: {single_result['success']}")
    print(f"   Connection time: {single_result.get('connection_time', 0):.3f}s")
    print(f"   Messages/sec: {single_result.get('messages_per_second', 0):.2f}")
    print()
    
    # Test 2: Small concurrent load (10 connections)
    print("2. Small concurrent load test (10 connections)...")
    small_result = await tester.concurrent_connections_test(10, 15)
    print(f"   Success rate: {small_result['success_rate']:.1f}%")
    print(f"   Avg connection time: {small_result['avg_connection_time']:.3f}s")
    print(f"   Total messages: {small_result['total_messages_received']}")
    print()
    
    # Test 3: Medium concurrent load (50 connections)
    print("3. Medium concurrent load test (50 connections)...")
    medium_result = await tester.concurrent_connections_test(50, 20)
    print(f"   Success rate: {medium_result['success_rate']:.1f}%")
    print(f"   Avg connection time: {medium_result['avg_connection_time']:.3f}s")
    print(f"   Total messages: {medium_result['total_messages_received']}")
    print()
    
    # Test 4: High concurrent load (100 connections)
    print("4. High concurrent load test (100 connections)...")
    high_result = await tester.concurrent_connections_test(100, 20)
    print(f"   Success rate: {high_result['success_rate']:.1f}%")
    print(f"   Avg connection time: {high_result['avg_connection_time']:.3f}s")
    print(f"   Total messages: {high_result['total_messages_received']}")
    print()
    
    # Test 5: Ramp-up test
    print("5. Ramp-up test (50 connections over 30s)...")
    ramp_result = await tester.ramp_up_test(50, 30, 15)
    print(f"   Success rate: {ramp_result['success_rate']:.1f}%")
    print(f"   Total messages: {ramp_result['total_messages_received']}")
    print()
    
    # Summary
    print("=== Load Test Summary ===")
    print(f"Single connection: {'PASS' if single_result['success'] else 'FAIL'}")
    print(f"Small load (10): {'PASS' if small_result['success_rate'] >= 90 else 'FAIL'}")
    print(f"Medium load (50): {'PASS' if medium_result['success_rate'] >= 80 else 'FAIL'}")
    print(f"High load (100): {'PASS' if high_result['success_rate'] >= 70 else 'FAIL'}")
    print(f"Ramp-up test: {'PASS' if ramp_result['success_rate'] >= 80 else 'FAIL'}")
    
    return {
        "single": single_result,
        "small": small_result,
        "medium": medium_result,
        "high": high_result,
        "ramp": ramp_result
    }


if __name__ == "__main__":
    asyncio.run(run_load_tests())
