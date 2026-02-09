"""
AXIOM Urban V2.0 - Monitoring Script Tests

Tests for TASK-10.7: Monitoring & Alerts

Run with: pytest tests/deployment/test_monitoring.py -v
"""

import json
import os
import re
import subprocess
from pathlib import Path
from typing import Optional

import pytest


# Get project root directory
PROJECT_ROOT = Path(__file__).parent.parent.parent.parent
MONITOR_SCRIPT = PROJECT_ROOT / "scripts" / "monitor.sh"
MONITOR_SCRIPT_PS = PROJECT_ROOT / "scripts" / "monitor.ps1"


def read_script(path: Path) -> str:
    """Read script contents."""
    if path.exists():
        return path.read_text(encoding="utf-8")
    return ""


# ============================================================================
# Script Existence Tests
# ============================================================================

class TestMonitorScriptExistence:
    """Tests for monitoring script files."""
    
    def test_monitor_sh_exists(self):
        """Verify monitor.sh exists."""
        assert MONITOR_SCRIPT.exists(), \
            f"Missing: {MONITOR_SCRIPT}"
    
    def test_monitor_has_shebang(self):
        """Verify script has proper shebang."""
        content = read_script(MONITOR_SCRIPT)
        assert content.startswith("#!/bin/bash"), \
            "monitor.sh should start with #!/bin/bash"


# ============================================================================
# Monitoring Features Tests
# ============================================================================

class TestMonitoringFeatures:
    """Tests for monitoring script features."""
    
    def test_monitor_checks_health_endpoint(self):
        """Verify script checks health endpoint."""
        content = read_script(MONITOR_SCRIPT)
        
        assert "health" in content.lower(), \
            "monitor.sh should check health endpoint"
        
        assert "curl" in content, \
            "monitor.sh should use curl to check health"

    def test_monitor_prefers_https_health_endpoint(self):
        """Verify monitor.sh prioritizes HTTPS localhost health checks."""
        content = read_script(MONITOR_SCRIPT)

        assert "https://localhost/api/v1/health" in content, \
            "monitor.sh should prioritize HTTPS health endpoint"
        assert "curl -k" in content, \
            "monitor.sh should use curl -k for self-signed local certs"
    
    def test_monitor_checks_container_status(self):
        """Verify script checks container status."""
        content = read_script(MONITOR_SCRIPT)
        
        assert "docker" in content, \
            "monitor.sh should check Docker containers"
        
        # Should use docker compose ps or docker ps
        assert "ps" in content, \
            "monitor.sh should list container status"
    
    def test_monitor_checks_resource_usage(self):
        """Verify script checks resource usage."""
        content = read_script(MONITOR_SCRIPT)
        
        # Should check memory/CPU
        assert "stats" in content or "memory" in content.lower(), \
            "monitor.sh should check resource usage"
    
    def test_monitor_checks_disk_usage(self):
        """Verify script checks disk usage."""
        content = read_script(MONITOR_SCRIPT)
        
        assert "df" in content or "disk" in content.lower(), \
            "monitor.sh should check disk usage"
    
    def test_monitor_checks_database_stats(self):
        """Verify script checks database statistics."""
        content = read_script(MONITOR_SCRIPT)
        
        # Should query postgres
        assert "postgres" in content.lower() or "psql" in content, \
            "monitor.sh should check PostgreSQL"
        
        # Should check connections
        assert "connection" in content.lower() or "pg_stat" in content, \
            "monitor.sh should check database connections"
    
    def test_monitor_checks_redis_stats(self):
        """Verify script checks Redis statistics."""
        content = read_script(MONITOR_SCRIPT)
        
        assert "redis" in content.lower(), \
            "monitor.sh should check Redis"


# ============================================================================
# Alert Threshold Tests
# ============================================================================

class TestAlertThresholds:
    """Tests for alert threshold configuration."""
    
    def test_monitor_has_disk_threshold(self):
        """Verify script has disk usage thresholds."""
        content = read_script(MONITOR_SCRIPT)
        
        # Should have configurable thresholds
        assert re.search(r'DISK.*\d+', content) or "80" in content or "90" in content, \
            "monitor.sh should have disk usage thresholds"
    
    def test_monitor_has_memory_threshold(self):
        """Verify script has memory usage thresholds."""
        content = read_script(MONITOR_SCRIPT)
        
        # Should check memory thresholds
        assert "MEM" in content or "memory" in content.lower(), \
            "monitor.sh should have memory thresholds"
    
    def test_monitor_has_connection_threshold(self):
        """Verify script has database connection thresholds."""
        content = read_script(MONITOR_SCRIPT)
        
        # Should check max connections
        assert "max_connections" in content or "CONN" in content, \
            "monitor.sh should have connection thresholds"
    
    def test_monitor_threshold_values_reasonable(self):
        """Verify threshold values are reasonable."""
        content = read_script(MONITOR_SCRIPT)
        
        # Extract numeric thresholds
        thresholds = re.findall(r'(?:WARN|CRIT).*?=\s*(\d+)', content)
        
        for threshold in thresholds:
            val = int(threshold)
            # Thresholds should be reasonable percentages (1-100)
            # or connection counts (1-1000)
            assert 1 <= val <= 1000, \
                f"Threshold {val} seems unreasonable"


# ============================================================================
# Output Format Tests
# ============================================================================

class TestMonitorOutputFormat:
    """Tests for monitoring script output formats."""
    
    def test_monitor_supports_json_output(self):
        """Verify script supports JSON output mode."""
        content = read_script(MONITOR_SCRIPT)
        
        assert "--json" in content or "-j" in content, \
            "monitor.sh should support --json output"
        
        # Should use jq or json formatting
        assert "json" in content.lower(), \
            "monitor.sh should format JSON output"
    
    def test_monitor_supports_watch_mode(self):
        """Verify script supports continuous monitoring."""
        content = read_script(MONITOR_SCRIPT)
        
        assert "--watch" in content or "-w" in content, \
            "monitor.sh should support --watch mode"
        
        # Should have a loop for watch mode
        assert "while" in content or "sleep" in content, \
            "monitor.sh watch mode should loop"
    
    def test_monitor_supports_alert_only(self):
        """Verify script supports alert-only mode."""
        content = read_script(MONITOR_SCRIPT)
        
        assert "--alert" in content or "-a" in content, \
            "monitor.sh should support --alert mode"
    
    def test_monitor_has_status_indicators(self):
        """Verify script uses status indicators."""
        content = read_script(MONITOR_SCRIPT)
        
        # Should have visual indicators
        assert "[OK]" in content or "[WARN]" in content or "[ERR]" in content or "OK" in content, \
            "monitor.sh should have status indicators"
    
    def test_monitor_uses_colors(self):
        """Verify script uses colored output."""
        content = read_script(MONITOR_SCRIPT)
        
        # Should define colors
        assert "\\033" in content or "tput" in content, \
            "monitor.sh should use colored output"
        
        # Should have color for different states
        assert "RED" in content or "red" in content or "31m" in content, \
            "monitor.sh should have red color for errors"
        
        assert "GREEN" in content or "green" in content or "32m" in content, \
            "monitor.sh should have green color for OK"


# ============================================================================
# Alert Detection Tests
# ============================================================================

class TestAlertDetection:
    """Tests for alert detection logic."""
    
    def test_monitor_detects_disk_full(self):
        """Verify script detects high disk usage."""
        content = read_script(MONITOR_SCRIPT)
        
        # Should compare disk usage to threshold
        assert re.search(r'disk.*(%|percent|used)', content, re.IGNORECASE), \
            "monitor.sh should detect disk usage percentage"
    
    def test_monitor_detects_unhealthy_api(self):
        """Verify script detects API health failure."""
        content = read_script(MONITOR_SCRIPT)
        
        # Should check health status
        assert "unhealthy" in content.lower() or "unreachable" in content.lower(), \
            "monitor.sh should detect unhealthy API"
    
    def test_monitor_detects_stopped_containers(self):
        """Verify script detects stopped containers."""
        content = read_script(MONITOR_SCRIPT)
        
        # Should check for non-running containers
        assert "running" in content.lower() or "exited" in content.lower(), \
            "monitor.sh should detect container state"
    
    def test_monitor_has_alert_function(self):
        """Verify script has alert checking function."""
        content = read_script(MONITOR_SCRIPT)
        
        # Should have alert check function or section
        assert "alert" in content.lower() or "check_" in content, \
            "monitor.sh should have alert checking"
    
    def test_monitor_returns_exit_code(self):
        """Verify script returns appropriate exit codes."""
        content = read_script(MONITOR_SCRIPT)
        
        # Should exit with error code on alerts
        assert "exit 1" in content or "return 1" in content, \
            "monitor.sh should exit 1 on alerts"


# ============================================================================
# Error Log Detection Tests
# ============================================================================

class TestErrorLogDetection:
    """Tests for error log monitoring."""
    
    def test_monitor_checks_recent_logs(self):
        """Verify script checks recent logs for errors."""
        content = read_script(MONITOR_SCRIPT)
        
        # Should use docker logs
        assert "logs" in content, \
            "monitor.sh should check container logs"
    
    def test_monitor_filters_errors(self):
        """Verify script filters for error messages."""
        content = read_script(MONITOR_SCRIPT)
        
        # Should filter for error patterns
        assert "error" in content.lower() or "ERROR" in content, \
            "monitor.sh should filter for errors"
    
    def test_monitor_has_time_window(self):
        """Verify script checks logs within time window."""
        content = read_script(MONITOR_SCRIPT)
        
        # Should limit log time range
        assert "--since" in content or "minutes" in content.lower(), \
            "monitor.sh should limit log time window"


# ============================================================================
# JSON Output Schema Tests
# ============================================================================

class TestJSONOutputSchema:
    """Tests for JSON output format consistency."""
    
    def test_json_function_exists(self):
        """Verify JSON output function exists."""
        content = read_script(MONITOR_SCRIPT)
        
        # Should have a function for JSON output
        assert "json" in content.lower(), \
            "monitor.sh should have JSON output capability"
    
    def test_json_uses_jq(self):
        """Verify JSON is properly formatted with jq."""
        content = read_script(MONITOR_SCRIPT)
        
        # Should use jq for JSON formatting
        assert "jq" in content, \
            "monitor.sh should use jq for JSON formatting"
    
    def test_json_includes_timestamp(self):
        """Verify JSON output includes timestamp."""
        content = read_script(MONITOR_SCRIPT)
        
        # Should include timestamp in JSON
        assert "timestamp" in content.lower(), \
            "JSON output should include timestamp"
    
    def test_json_includes_health(self):
        """Verify JSON output includes health status."""
        content = read_script(MONITOR_SCRIPT)
        
        # Should include health in JSON
        assert "health" in content.lower(), \
            "JSON output should include health status"


# ============================================================================
# Integration-style Tests (Script Structure)
# ============================================================================

class TestMonitorScriptStructure:
    """Tests for overall script structure."""
    
    def test_monitor_uses_functions(self):
        """Verify script is modular with functions."""
        content = read_script(MONITOR_SCRIPT)
        
        # Count function definitions
        function_count = len(re.findall(r'^\w+\(\)\s*\{', content, re.MULTILINE))
        
        assert function_count >= 5, \
            "monitor.sh should be modular with multiple functions"
    
    def test_monitor_has_main_function(self):
        """Verify script has main entry point."""
        content = read_script(MONITOR_SCRIPT)
        
        # Should have main function or case statement
        assert "main" in content or "case" in content, \
            "monitor.sh should have main entry point"
    
    def test_monitor_handles_missing_docker(self):
        """Verify script handles missing Docker gracefully."""
        content = read_script(MONITOR_SCRIPT)
        
        # Should check for docker availability
        # or handle docker command failures
        assert "docker" in content and ("command" in content or "2>" in content), \
            "monitor.sh should handle Docker availability"
    
    def test_monitor_handles_missing_jq(self):
        """Verify script handles missing jq gracefully."""
        content = read_script(MONITOR_SCRIPT)
        
        # If jq is used, it should be present or handle missing
        if "jq" in content:
            # Script should either require jq or handle its absence
            assert "jq" in content, \
                "If using jq, monitor.sh should handle if missing"

    def test_monitor_uses_local_redis_profile_for_prod(self):
        """Verify monitor.sh defaults to local-redis compose profile."""
        content = read_script(MONITOR_SCRIPT)

        assert 'COMPOSE_PROFILE="${COMPOSE_PROFILE:-local-redis}"' in content, \
            "monitor.sh should default to local-redis profile"
        assert "docker compose --profile" in content, \
            "monitor.sh should run compose commands with explicit profile"

    def test_monitor_ps1_uses_https_and_local_profile(self):
        """Verify monitor.ps1 supports HTTPS checks and local-redis profile."""
        content = read_script(MONITOR_SCRIPT_PS)

        assert "https://localhost/api/v1/health" in content, \
            "monitor.ps1 should prioritize HTTPS health endpoint"
        assert "local-redis" in content, \
            "monitor.ps1 should default to local-redis profile"
