#!/usr/bin/env python
"""
Sprint 8 Verification Script

Verifies that all Sprint 8 tasks are properly implemented:
- TASK-8.1: Redis Pub/Sub Service
- TASK-8.2: WebSocket Manager
- TASK-8.3: WebSocket Endpoint Implementation
- TASK-8.4: Thought Publishing Integration
- TASK-8.5: WebSocket Error Handling

Run with: python -m tests.sprint8_verification
"""

import asyncio
import inspect
import sys
from pathlib import Path

# Add backend to path
backend_path = Path(__file__).parent.parent
sys.path.insert(0, str(backend_path))


def check_imports():
    """Verify all Sprint 8 modules can be imported."""
    print("\n=== Checking Module Imports ===\n")
    
    results = {}
    
    # TASK-8.1: PubSub Service
    try:
        from app.infrastructure.messaging.pubsub import (
            PubSubService,
            get_pubsub,
            close_pubsub,
        )
        results["TASK-8.1 PubSubService"] = "[OK] Imported"
    except ImportError as e:
        results["TASK-8.1 PubSubService"] = f"[FAIL] Failed: {e}"
    
    # TASK-8.2: WebSocket Manager
    try:
        from app.application.services.websocket_manager import (
            WebSocketManager,
            ConnectionInfo,
            get_websocket_manager,
        )
        results["TASK-8.2 WebSocketManager"] = "[OK] Imported"
    except ImportError as e:
        results["TASK-8.2 WebSocketManager"] = f"[FAIL] Failed: {e}"
    
    # TASK-8.3: WebSocket Endpoint
    try:
        from app.interfaces.api.v1.endpoints.websocket import (
            router,
            websocket_endpoint,
            websocket_stats,
        )
        results["TASK-8.3 WebSocket Endpoint"] = "[OK] Imported"
    except ImportError as e:
        results["TASK-8.3 WebSocket Endpoint"] = f"[FAIL] Failed: {e}"
    
    # TASK-8.4: Thought Logger (existing)
    try:
        # Import directly to avoid agent __init__ imports
        import importlib.util
        spec = importlib.util.spec_from_file_location(
            "thought_logger",
            str(backend_path / "app" / "agent" / "thought_logger.py")
        )
        if spec and spec.loader:
            # Check the source code for _publish_thought method
            source = spec.loader.get_data(str(backend_path / "app" / "agent" / "thought_logger.py"))
            if source:
                source_str = source.decode('utf-8')
                if '_publish_thought' in source_str and 'publish_status_update' in source_str:
                    results["TASK-8.4 ThoughtLogger"] = "[OK] Has publish methods"
                else:
                    results["TASK-8.4 ThoughtLogger"] = "[FAIL] Missing publish methods"
            else:
                results["TASK-8.4 ThoughtLogger"] = "[FAIL] Could not read source"
        else:
            results["TASK-8.4 ThoughtLogger"] = "[FAIL] Could not find module"
    except Exception as e:
        results["TASK-8.4 ThoughtLogger"] = f"[FAIL] Failed: {e}"
    
    # TASK-8.5: Error Handling
    try:
        from app.interfaces.api.v1.endpoints.websocket import send_error_and_close
        results["TASK-8.5 Error Handling"] = "[OK] send_error_and_close exists"
    except ImportError as e:
        results["TASK-8.5 Error Handling"] = f"[FAIL] Failed: {e}"
    
    for task, status in results.items():
        print(f"  {task}: {status}")
    
    return all("[OK]" in status for status in results.values())


def check_pubsub_service():
    """Verify PubSubService implementation."""
    print("\n=== Checking PubSubService (TASK-8.1) ===\n")
    
    from app.infrastructure.messaging.pubsub import PubSubService
    
    checks = []
    
    # Check methods exist
    required_methods = [
        "connect",
        "close",
        "publish",
        "subscribe",
        "unsubscribe",
        "get_subscriber_count",
        "is_subscribed",
    ]
    
    for method in required_methods:
        if hasattr(PubSubService, method):
            print(f"  [OK] Method {method} exists")
            checks.append(True)
        else:
            print(f"  [FAIL] Method {method} missing")
            checks.append(False)
    
    # Check context manager support
    if hasattr(PubSubService, "__aenter__") and hasattr(PubSubService, "__aexit__"):
        print("  [OK] Context manager supported")
        checks.append(True)
    else:
        print("  [FAIL] Context manager not supported")
        checks.append(False)
    
    return all(checks)


def check_websocket_manager():
    """Verify WebSocketManager implementation."""
    print("\n=== Checking WebSocketManager (TASK-8.2) ===\n")
    
    from app.application.services.websocket_manager import WebSocketManager
    
    checks = []
    
    # Check methods exist
    required_methods = [
        "connect",
        "disconnect",
        "broadcast",
        "send_to_websocket",
        "close_job_connections",
        "is_connected",
        "get_connection_count",
        "get_total_connections",
        "get_active_jobs",
        "update_heartbeat",
        "get_connection_stats",
    ]
    
    for method in required_methods:
        if hasattr(WebSocketManager, method):
            print(f"  [OK] Method {method} exists")
            checks.append(True)
        else:
            print(f"  [FAIL] Method {method} missing")
            checks.append(False)
    
    return all(checks)


def check_websocket_endpoint():
    """Verify WebSocket endpoint implementation."""
    print("\n=== Checking WebSocket Endpoint (TASK-8.3) ===\n")
    
    from app.interfaces.api.v1.endpoints.websocket import router
    
    checks = []
    
    # Check routes exist
    routes = [r.path for r in router.routes]
    
    if "/{job_id}" in routes:
        print("  [OK] WebSocket route /{job_id} exists")
        checks.append(True)
    else:
        print("  [FAIL] WebSocket route /{job_id} missing")
        checks.append(False)
    
    if "/stats" in routes:
        print("  [OK] Stats route /stats exists")
        checks.append(True)
    else:
        print("  [FAIL] Stats route /stats missing")
        checks.append(False)
    
    return all(checks)


def check_thought_publishing():
    """Verify thought logger publishes to Redis."""
    print("\n=== Checking Thought Publishing (TASK-8.4) ===\n")
    
    checks = []
    
    # Read the source file directly to avoid dependency issues
    thought_logger_path = backend_path / "app" / "agent" / "thought_logger.py"
    
    try:
        with open(thought_logger_path, 'r', encoding='utf-8') as f:
            source = f.read()
        
        # Check _publish_thought exists
        if 'async def _publish_thought' in source:
            print("  [OK] _publish_thought method exists and is async")
            checks.append(True)
        elif '_publish_thought' in source:
            print("  [FAIL] _publish_thought exists but may not be async")
            checks.append(False)
        else:
            print("  [FAIL] _publish_thought method missing")
            checks.append(False)
        
        # Check publish_status_update exists
        if 'async def publish_status_update' in source:
            print("  [OK] publish_status_update method exists")
            checks.append(True)
        else:
            print("  [FAIL] publish_status_update method missing")
            checks.append(False)
        
        # Check it uses cache.publish
        if 'cache.publish' in source or 'self.cache.publish' in source:
            print("  [OK] Uses cache.publish for Redis")
            checks.append(True)
        else:
            print("  [FAIL] Does not use cache.publish")
            checks.append(False)
            
    except Exception as e:
        print(f"  [FAIL] Could not read source: {e}")
        checks.append(False)
    
    return all(checks)


def check_error_handling():
    """Verify error handling in WebSocket components."""
    print("\n=== Checking Error Handling (TASK-8.5) ===\n")
    
    checks = []
    
    # Check send_error_and_close function
    from app.interfaces.api.v1.endpoints.websocket import send_error_and_close
    
    if asyncio.iscoroutinefunction(send_error_and_close):
        print("  [OK] send_error_and_close is async")
        checks.append(True)
    else:
        print("  [FAIL] send_error_and_close is not async")
        checks.append(False)
    
    # Check websocket endpoint file for error handling patterns
    import app.interfaces.api.v1.endpoints.websocket as ws_module
    source = inspect.getsource(ws_module)
    
    error_patterns = [
        ("JOB_NOT_FOUND", "Invalid job ID handling"),
        ("REDIS_ERROR", "Redis connection error handling"),
        ("DATABASE_", "Database error handling"),
        ("heartbeat", "Heartbeat/keepalive"),
    ]
    
    for pattern, desc in error_patterns:
        if pattern in source:
            print(f"  [OK] {desc} found ({pattern})")
            checks.append(True)
        else:
            print(f"  [FAIL] {desc} missing ({pattern})")
            checks.append(False)
    
    return all(checks)


def main():
    """Run all verification checks."""
    print("=" * 60)
    print("         SPRINT 8 VERIFICATION")
    print("    WebSocket & Real-time Updates")
    print("=" * 60)
    
    results = {
        "Module Imports": check_imports(),
        "PubSub Service": check_pubsub_service(),
        "WebSocket Manager": check_websocket_manager(),
        "WebSocket Endpoint": check_websocket_endpoint(),
        "Thought Publishing": check_thought_publishing(),
        "Error Handling": check_error_handling(),
    }
    
    print("\n" + "=" * 60)
    print("                 SUMMARY")
    print("=" * 60 + "\n")
    
    all_passed = True
    for check, passed in results.items():
        status = "[OK] PASS" if passed else "[FAIL] FAIL"
        print(f"  {check}: {status}")
        if not passed:
            all_passed = False
    
    print("\n" + "=" * 60)
    
    if all_passed:
        print("  All Sprint 8 checks PASSED!")
        print("=" * 60)
        return 0
    else:
        print("  Some checks FAILED. Review above output.")
        print("=" * 60)
        return 1


if __name__ == "__main__":
    sys.exit(main())

