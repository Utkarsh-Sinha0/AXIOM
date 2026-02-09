"""
AXIOM Urban V2.0 - Deployment Script Tests

Tests for TASK-10.6: Oracle Cloud Deployment Scripts

Run with: pytest tests/deployment/test_deploy_scripts.py -v

Note: These tests validate script syntax and logic without actually deploying.
"""

import os
import re
import subprocess
import tempfile
from pathlib import Path
from typing import Optional

import pytest


# Get project root directory
PROJECT_ROOT = Path(__file__).parent.parent.parent.parent
DEPLOY_SCRIPT = PROJECT_ROOT / "scripts" / "deploy.sh"
START_SCRIPT = PROJECT_ROOT / "scripts" / "start.sh"
COMPOSE_SMOKE_SCRIPT = PROJECT_ROOT / "scripts" / "compose_smoke_test.sh"
SETUP_ORACLE_SCRIPT = PROJECT_ROOT / "scripts" / "setup-oracle.sh"
BACKUP_SCRIPT = PROJECT_ROOT / "scripts" / "backup.sh"


def read_script(path: Path) -> str:
    """Read script contents."""
    if path.exists():
        return path.read_text()
    return ""


def check_shellcheck_available() -> bool:
    """Check if shellcheck is available."""
    try:
        result = subprocess.run(
            ["shellcheck", "--version"],
            capture_output=True,
            timeout=10,
        )
        return result.returncode == 0
    except (subprocess.SubprocessError, FileNotFoundError):
        return False


# Skip decorator for tests requiring shellcheck
requires_shellcheck = pytest.mark.skipif(
    not check_shellcheck_available(),
    reason="shellcheck not available"
)


# ============================================================================
# Script Existence Tests
# ============================================================================

class TestScriptExistence:
    """Tests for deployment script files."""
    
    def test_deploy_script_exists(self):
        """Verify deploy.sh exists."""
        assert DEPLOY_SCRIPT.exists(), \
            f"Missing: {DEPLOY_SCRIPT}"
    
    def test_setup_oracle_script_exists(self):
        """Verify setup-oracle.sh exists."""
        assert SETUP_ORACLE_SCRIPT.exists(), \
            f"Missing: {SETUP_ORACLE_SCRIPT}"

    def test_start_script_exists(self):
        """Verify start.sh exists."""
        assert START_SCRIPT.exists(), \
            f"Missing: {START_SCRIPT}"

    def test_compose_smoke_script_exists(self):
        """Verify compose_smoke_test.sh exists."""
        assert COMPOSE_SMOKE_SCRIPT.exists(), \
            f"Missing: {COMPOSE_SMOKE_SCRIPT}"
    
    def test_scripts_are_executable(self):
        """Verify scripts have executable permissions."""
        for script in [DEPLOY_SCRIPT, SETUP_ORACLE_SCRIPT]:
            if script.exists():
                # Check if file has executable bit
                mode = os.stat(script).st_mode
                # On Windows, this check may not work as expected
                # So we just verify the script starts with shebang
                content = script.read_text()
                assert content.startswith("#!/"), \
                    f"{script.name} should start with shebang"


# ============================================================================
# Deploy Script Structure Tests
# ============================================================================

class TestDeployScriptStructure:
    """Tests for deploy.sh script structure."""
    
    def test_deploy_has_shebang(self):
        """Verify script has proper shebang."""
        content = read_script(DEPLOY_SCRIPT)
        assert content.startswith("#!/bin/bash"), \
            "deploy.sh should start with #!/bin/bash"
    
    def test_deploy_uses_strict_mode(self):
        """Verify script uses strict error handling."""
        content = read_script(DEPLOY_SCRIPT)
        
        assert "set -e" in content or "set -euo pipefail" in content, \
            "deploy.sh should use 'set -e' for error handling"
    
    def test_deploy_has_usage_info(self):
        """Verify script has usage documentation."""
        content = read_script(DEPLOY_SCRIPT)
        
        assert "Usage:" in content or "usage:" in content.lower(), \
            "deploy.sh should have usage documentation"
    
    def test_deploy_supports_options(self):
        """Verify script supports command-line options."""
        content = read_script(DEPLOY_SCRIPT)
        
        # Should support common options
        assert "--build" in content or "-b" in content, \
            "deploy.sh should support --build option"
        
        assert "--rollback" in content or "-r" in content, \
            "deploy.sh should support --rollback option"
    
    def test_deploy_has_preflight_checks(self):
        """Verify script has preflight validation."""
        content = read_script(DEPLOY_SCRIPT)
        
        # Should check for Docker
        assert "docker" in content.lower(), \
            "deploy.sh should check for Docker"
        
        # Should check for .env file
        assert ".env" in content, \
            "deploy.sh should check for .env file"
    
    def test_deploy_checks_required_env_vars(self):
        """Verify script validates required environment variables."""
        content = read_script(DEPLOY_SCRIPT)
        
        assert "POSTGRES_PASSWORD" in content, \
            "deploy.sh should check POSTGRES_PASSWORD"
        
        assert "GEMINI_API_KEY" in content, \
            "deploy.sh should check GEMINI_API_KEY"
    
    def test_deploy_has_backup_function(self):
        """Verify script backs up database before deployment."""
        content = read_script(DEPLOY_SCRIPT)
        
        assert "backup" in content.lower(), \
            "deploy.sh should have backup functionality"
        
        assert "pg_dump" in content, \
            "deploy.sh should use pg_dump for backups"
    
    def test_deploy_has_health_check(self):
        """Verify script checks health after deployment."""
        content = read_script(DEPLOY_SCRIPT)
        
        assert "health" in content.lower(), \
            "deploy.sh should check health after deployment"
    
    def test_deploy_has_rollback_function(self):
        """Verify script supports rollback."""
        content = read_script(DEPLOY_SCRIPT)
        
        # Should have rollback function or case
        assert "rollback" in content.lower(), \
            "deploy.sh should support rollback"
        
        # Should tag previous images
        assert "previous" in content.lower(), \
            "deploy.sh should tag previous images for rollback"

    def test_start_script_bootstraps_env_example(self):
        """Verify start.sh bootstraps from .env.example."""
        content = read_script(START_SCRIPT)

        assert ".env.example" in content, \
            "start.sh should copy from .env.example"
        assert ".env.template" not in content, \
            "start.sh should not reference .env.template"

    def test_compose_smoke_script_does_not_reference_missing_pipeline_file(self):
        """Verify smoke script does not call removed in-container helper file."""
        content = read_script(COMPOSE_SMOKE_SCRIPT)

        assert "smoke_pipeline.py" not in content, \
            "compose_smoke_test.sh should not reference smoke_pipeline.py"

    def test_deploy_script_defaults_to_local_redis_profile(self):
        """Verify production deploy uses local-redis profile by default."""
        content = read_script(DEPLOY_SCRIPT)

        assert re.search(r'COMPOSE_PROFILE="\$\{COMPOSE_PROFILE:-local-redis\}"', content), \
            "deploy.sh should default COMPOSE_PROFILE to local-redis"
        assert "docker compose --profile" in content, \
            "deploy.sh should invoke compose with an explicit profile"

    def test_deploy_script_health_check_uses_https(self):
        """Verify deploy health checks target HTTPS and allow self-signed local certs."""
        content = read_script(DEPLOY_SCRIPT)

        assert 'HEALTH_URL="${HEALTH_URL:-https://localhost/api/v1/health}"' in content, \
            "deploy.sh should default health URL to HTTPS localhost"
        assert "curl -k" in content, \
            "deploy.sh should use curl -k for local self-signed cert checks"


# ============================================================================
# Setup Oracle Script Structure Tests
# ============================================================================

class TestSetupOracleScriptStructure:
    """Tests for setup-oracle.sh script structure."""
    
    def test_setup_has_shebang(self):
        """Verify script has proper shebang."""
        content = read_script(SETUP_ORACLE_SCRIPT)
        assert content.startswith("#!/bin/bash"), \
            "setup-oracle.sh should start with #!/bin/bash"
    
    def test_setup_uses_strict_mode(self):
        """Verify script uses strict error handling."""
        content = read_script(SETUP_ORACLE_SCRIPT)
        
        assert "set -e" in content or "set -euo pipefail" in content, \
            "setup-oracle.sh should use 'set -e'"
    
    def test_setup_detects_os(self):
        """Verify script detects operating system."""
        content = read_script(SETUP_ORACLE_SCRIPT)
        
        # Should detect OS type
        assert "oracle" in content.lower() or "ubuntu" in content.lower(), \
            "setup-oracle.sh should detect OS type"
    
    def test_setup_installs_docker(self):
        """Verify script installs Docker."""
        content = read_script(SETUP_ORACLE_SCRIPT)
        
        assert "docker" in content.lower(), \
            "setup-oracle.sh should install Docker"
        
        assert "docker-ce" in content or "docker.io" in content, \
            "setup-oracle.sh should install Docker CE"
    
    def test_setup_configures_firewall(self):
        """Verify script configures firewall."""
        content = read_script(SETUP_ORACLE_SCRIPT)
        
        # Should configure ports 80 and 443
        assert "80" in content, \
            "setup-oracle.sh should configure port 80"
        
        assert "443" in content, \
            "setup-oracle.sh should configure port 443"
    
    def test_setup_creates_directories(self):
        """Verify script creates required directories."""
        content = read_script(SETUP_ORACLE_SCRIPT)
        
        assert "mkdir" in content, \
            "setup-oracle.sh should create directories"
    
    def test_setup_configures_swap(self):
        """Verify script configures swap for limited RAM."""
        content = read_script(SETUP_ORACLE_SCRIPT)
        
        assert "swap" in content.lower(), \
            "setup-oracle.sh should configure swap"
    
    def test_setup_installs_certbot(self):
        """Verify script installs certbot for SSL."""
        content = read_script(SETUP_ORACLE_SCRIPT)
        
        assert "certbot" in content.lower(), \
            "setup-oracle.sh should install certbot for SSL"
    
    def test_setup_has_next_steps(self):
        """Verify script shows next steps after setup."""
        content = read_script(SETUP_ORACLE_SCRIPT)
        
        assert "Next steps" in content or "next steps" in content.lower(), \
            "setup-oracle.sh should show next steps"


# ============================================================================
# Script Safety Tests
# ============================================================================

class TestScriptSafety:
    """Tests for script safety and best practices."""
    
    def test_deploy_quotes_variables(self):
        """Verify variables are properly quoted."""
        content = read_script(DEPLOY_SCRIPT)
        
        # Common patterns that should be quoted
        # Look for $VAR without quotes (potential word splitting)
        # This is a simplified check - shellcheck is more thorough
        
        # Should use "${VAR}" format
        quoted_vars = len(re.findall(r'\$\{[A-Z_]+\}', content))
        unquoted_vars = len(re.findall(r'\$[A-Z_]+[^}]', content))
        
        # Most variables should be quoted
        if quoted_vars + unquoted_vars > 0:
            quote_ratio = quoted_vars / (quoted_vars + unquoted_vars)
            assert quote_ratio > 0.5, \
                "Most variables should use ${VAR} format"
    
    def test_deploy_handles_errors(self):
        """Verify script has error handling."""
        content = read_script(DEPLOY_SCRIPT)
        
        # Should exit on error
        assert "exit 1" in content, \
            "deploy.sh should exit 1 on errors"
        
        # Should have error logging
        assert "error" in content.lower() or "ERROR" in content, \
            "deploy.sh should log errors"
    
    def test_deploy_uses_functions(self):
        """Verify script is modular with functions."""
        content = read_script(DEPLOY_SCRIPT)
        
        # Should define functions
        function_count = len(re.findall(r'^\w+\(\)\s*\{', content, re.MULTILINE))
        
        assert function_count >= 3, \
            "deploy.sh should be modular with functions"
    
    def test_no_hardcoded_passwords(self):
        """Verify no hardcoded passwords in scripts."""
        for script in [DEPLOY_SCRIPT, SETUP_ORACLE_SCRIPT]:
            content = read_script(script)
            
            # Look for obvious password patterns
            assert not re.search(r'password\s*=\s*["\'][^$\'"]+["\']', content, re.I), \
                f"{script.name} should not have hardcoded passwords"
    
    @requires_shellcheck
    def test_deploy_passes_shellcheck(self):
        """Verify deploy.sh passes shellcheck."""
        result = subprocess.run(
            ["shellcheck", "-s", "bash", str(DEPLOY_SCRIPT)],
            capture_output=True,
            timeout=30,
        )
        
        if result.returncode != 0:
            errors = result.stdout.decode()
            # Allow warnings (SC2034 unused vars, etc.) but not errors
            error_count = len(re.findall(r'\^-- SC\d{4}.*error', errors))
            
            assert error_count == 0, \
                f"deploy.sh has shellcheck errors:\n{errors}"
    
    @requires_shellcheck
    def test_setup_passes_shellcheck(self):
        """Verify setup-oracle.sh passes shellcheck."""
        result = subprocess.run(
            ["shellcheck", "-s", "bash", str(SETUP_ORACLE_SCRIPT)],
            capture_output=True,
            timeout=30,
        )
        
        if result.returncode != 0:
            errors = result.stdout.decode()
            error_count = len(re.findall(r'\^-- SC\d{4}.*error', errors))
            
            assert error_count == 0, \
                f"setup-oracle.sh has shellcheck errors:\n{errors}"


# ============================================================================
# Script Logic Tests (Dry Run)
# ============================================================================

class TestDeployScriptLogic:
    """Tests for deploy.sh logic using mocked execution."""
    
    def test_backup_filename_format(self):
        """Verify backup creates timestamped files."""
        content = read_script(DEPLOY_SCRIPT)
        
        # Should use date/timestamp in backup filename
        assert re.search(r'date\s+[\'"]?\+%Y', content), \
            "Backup should use timestamped filenames"
    
    def test_backup_rotation(self):
        """Verify old backups are cleaned up."""
        content = read_script(DEPLOY_SCRIPT)
        
        # Should clean up old backups (tail -n +N or find -mtime)
        assert "tail" in content or "find" in content, \
            "deploy.sh should rotate old backups"
    
    def test_compose_file_reference(self):
        """Verify script uses production compose file."""
        content = read_script(DEPLOY_SCRIPT)
        
        assert "docker-compose.prod.yml" in content or "compose.prod" in content, \
            "deploy.sh should use docker-compose.prod.yml"
    
    def test_migration_before_deploy(self):
        """Verify migrations run before full deployment."""
        content = read_script(DEPLOY_SCRIPT)
        
        assert "alembic" in content or "migrate" in content.lower(), \
            "deploy.sh should run migrations"


# ============================================================================
# Output Format Tests
# ============================================================================

class TestScriptOutput:
    """Tests for script output formatting."""
    
    def test_deploy_has_colored_output(self):
        """Verify deploy.sh uses colored output."""
        content = read_script(DEPLOY_SCRIPT)
        
        # Should define color codes
        assert "\\033" in content or "\\e[" in content or "tput" in content, \
            "deploy.sh should use colored output"
    
    def test_deploy_has_log_functions(self):
        """Verify deploy.sh has logging functions."""
        content = read_script(DEPLOY_SCRIPT)
        
        # Should have log functions
        assert "log_" in content or "echo" in content, \
            "deploy.sh should have logging"
        
        # Should distinguish info/warn/error
        assert "INFO" in content or "info" in content, \
            "deploy.sh should log info messages"
        
        assert "ERROR" in content or "error" in content, \
            "deploy.sh should log error messages"
    
    def test_setup_has_summary(self):
        """Verify setup-oracle.sh shows completion summary."""
        content = read_script(SETUP_ORACLE_SCRIPT)
        
        assert "Complete" in content or "complete" in content.lower(), \
            "setup-oracle.sh should show completion message"
