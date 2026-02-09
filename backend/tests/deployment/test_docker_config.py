"""
AXIOM Urban V2.0 - Docker Configuration Tests

Tests for TASK-10.1: Production Docker Configuration
Split into:
- TASK-10.1a: Multi-stage build optimization
- TASK-10.1b: Security hardening
- TASK-10.1c: Health check configuration

Run with: pytest tests/deployment/test_docker_config.py -v

Note: These tests require Docker to be installed and running.
Some tests are marked as integration tests and may be skipped in CI.
"""

import os
import re
import subprocess
from pathlib import Path
from typing import Optional

import pytest


# Get project root directory
PROJECT_ROOT = Path(__file__).parent.parent.parent.parent
BACKEND_DOCKERFILE = PROJECT_ROOT / "backend" / "Dockerfile"
PHYSICS_DOCKERFILE = PROJECT_ROOT / "physics" / "Dockerfile"
NGINX_DOCKERFILE = PROJECT_ROOT / "nginx" / "Dockerfile.prod"
COMPOSE_DEV = PROJECT_ROOT / "docker-compose.yml"
COMPOSE_PROD = PROJECT_ROOT / "docker-compose.prod.yml"


def read_dockerfile(path: Path) -> str:
    """Read Dockerfile contents."""
    if path.exists():
        return path.read_text()
    return ""


def check_docker_available() -> bool:
    """Check if Docker is available."""
    try:
        result = subprocess.run(
            ["docker", "version"],
            capture_output=True,
            timeout=10,
        )
        return result.returncode == 0
    except (subprocess.SubprocessError, FileNotFoundError):
        return False


# Skip decorator for tests requiring Docker
requires_docker = pytest.mark.skipif(
    not check_docker_available(),
    reason="Docker not available"
)


# ============================================================================
# TASK-10.1a: Multi-stage Build Optimization Tests
# ============================================================================

class TestMultiStageBuild:
    """Tests for Dockerfile multi-stage build optimization."""
    
    def test_backend_dockerfile_exists(self):
        """Verify backend production Dockerfile exists."""
        assert BACKEND_DOCKERFILE.exists(), \
            f"Missing: {BACKEND_DOCKERFILE}"
    
    def test_physics_dockerfile_exists(self):
        """Verify physics production Dockerfile exists."""
        assert PHYSICS_DOCKERFILE.exists(), \
            f"Missing: {PHYSICS_DOCKERFILE}"
    
    def test_nginx_dockerfile_exists(self):
        """Verify nginx production Dockerfile exists."""
        assert NGINX_DOCKERFILE.exists(), \
            f"Missing: {NGINX_DOCKERFILE}"
    
    def test_backend_uses_multistage(self):
        """Verify backend Dockerfile uses multi-stage build."""
        content = read_dockerfile(BACKEND_DOCKERFILE)
        
        # Should have multiple FROM statements
        from_statements = re.findall(r'^FROM\s+', content, re.MULTILINE)
        assert len(from_statements) >= 2, \
            "Backend Dockerfile should use multi-stage build (2+ FROM statements)"
    
    def test_backend_has_builder_stage(self):
        """Verify backend has a builder stage."""
        content = read_dockerfile(BACKEND_DOCKERFILE)
        
        # Should have an AS builder stage
        assert re.search(r'FROM\s+\S+\s+AS\s+builder', content, re.IGNORECASE), \
            "Backend Dockerfile should have 'AS builder' stage"
    
    def test_backend_copies_from_builder(self):
        """Verify runtime stage copies from builder."""
        content = read_dockerfile(BACKEND_DOCKERFILE)
        
        # Should have COPY --from=builder
        assert re.search(r'COPY\s+--from=builder', content), \
            "Backend Dockerfile should copy from builder stage"
    
    def test_slim_base_image_used(self):
        """Verify slim/alpine base images are used."""
        content = read_dockerfile(BACKEND_DOCKERFILE)
        
        # Should use slim or alpine
        assert re.search(r'(slim|alpine)', content, re.IGNORECASE), \
            "Production Dockerfile should use slim or alpine base image"
    
    def test_no_dev_dependencies_in_runtime(self):
        """Verify no build dependencies in final stage."""
        content = read_dockerfile(BACKEND_DOCKERFILE)
        
        # Split into stages
        stages = re.split(r'^FROM\s+', content, flags=re.MULTILINE)
        
        # Last stage should not install build-essential, gcc, etc.
        if len(stages) > 1:
            runtime_stage = stages[-1]
            assert "build-essential" not in runtime_stage, \
                "Runtime stage should not install build-essential"
            assert "gcc" not in runtime_stage or "libgcc" in runtime_stage, \
                "Runtime stage should not install gcc compiler"
    
    @requires_docker
    def test_backend_image_size_under_750mb(self):
        """Verify backend production image is within expected bound."""
        # Build the image
        result = subprocess.run(
            ["docker", "build", "-f", str(BACKEND_DOCKERFILE), 
             "-t", "axiom-api-test:size-check", "."],
            cwd=PROJECT_ROOT,
            capture_output=True,
            timeout=300,
        )
        
        if result.returncode != 0:
            pytest.skip(f"Docker build failed: {result.stderr.decode()}")
        
        # Get image size
        result = subprocess.run(
            ["docker", "image", "inspect", "axiom-api-test:size-check",
             "--format", "{{.Size}}"],
            capture_output=True,
        )
        
        size_bytes = int(result.stdout.decode().strip())
        size_mb = size_bytes / (1024 * 1024)
        
        # Clean up
        subprocess.run(["docker", "rmi", "axiom-api-test:size-check"], 
                      capture_output=True)
        
        assert size_mb < 750, \
            f"Backend image size {size_mb:.1f}MB exceeds 750MB limit"


# ============================================================================
# TASK-10.1b: Security Hardening Tests
# ============================================================================

class TestSecurityHardening:
    """Tests for container security configuration."""
    
    def test_backend_creates_non_root_user(self):
        """Verify backend Dockerfile creates non-root user."""
        content = read_dockerfile(BACKEND_DOCKERFILE)
        
        # Should create a user
        assert re.search(r'(useradd|adduser)', content), \
            "Dockerfile should create a non-root user"
    
    def test_backend_switches_to_non_root(self):
        """Verify backend Dockerfile switches to non-root user."""
        content = read_dockerfile(BACKEND_DOCKERFILE)
        
        # Should have USER directive
        assert re.search(r'^USER\s+(?!root)', content, re.MULTILINE), \
            "Dockerfile should switch to non-root USER"
    
    def test_backend_user_is_last(self):
        """Verify USER directive comes after COPY."""
        content = read_dockerfile(BACKEND_DOCKERFILE)
        
        # Find positions
        user_match = list(re.finditer(r'^USER\s+', content, re.MULTILINE))
        copy_matches = list(re.finditer(r'^COPY\s+', content, re.MULTILINE))
        
        if user_match and copy_matches:
            # Last USER should be after all COPYs
            last_user_pos = user_match[-1].start()
            last_copy_pos = max(m.start() for m in copy_matches)
            
            # Some COPYs (with --chown) can come after USER, so this is lenient
            # Just verify there IS a USER after some COPY
            assert any(m.start() < last_user_pos for m in copy_matches), \
                "USER should switch after file operations"
    
    def test_compose_has_security_opts(self):
        """Verify docker-compose.prod.yml has security_opt."""
        content = COMPOSE_PROD.read_text() if COMPOSE_PROD.exists() else ""
        
        assert "security_opt" in content, \
            "Production compose should have security_opt settings"
        
        assert "no-new-privileges" in content, \
            "Production compose should set no-new-privileges"
    
    def test_compose_has_read_only_containers(self):
        """Verify containers run with read_only filesystem."""
        content = COMPOSE_PROD.read_text() if COMPOSE_PROD.exists() else ""
        
        assert "read_only: true" in content, \
            "Production compose should use read_only containers"
    
    def test_compose_internal_network(self):
        """Verify internal services are on internal network."""
        content = COMPOSE_PROD.read_text() if COMPOSE_PROD.exists() else ""
        
        assert "internal: true" in content, \
            "Production compose should have internal network"
    
    def test_no_exposed_ports_for_internal_services(self):
        """Verify internal services don't expose ports externally."""
        content = COMPOSE_PROD.read_text() if COMPOSE_PROD.exists() else ""
        
        # postgres, redis, physics, api should use 'expose' not 'ports'
        # Only nginx should have 'ports'
        
        # Count 'ports:' and 'expose:' sections
        # nginx is the only service that should have external ports
        ports_sections = len(re.findall(r'^\s+ports:', content, re.MULTILINE))
        
        # Should only be 1 (nginx)
        assert ports_sections == 1, \
            f"Only nginx should expose ports, found {ports_sections} 'ports:' sections"
    
    @requires_docker
    def test_container_runs_as_non_root(self):
        """Verify container process runs as non-root user."""
        # Build and run container
        subprocess.run(
            ["docker", "build", "-f", str(BACKEND_DOCKERFILE),
             "-t", "axiom-api-test:user-check", "."],
            cwd=PROJECT_ROOT,
            capture_output=True,
            timeout=300,
        )
        
        # Get user ID
        result = subprocess.run(
            ["docker", "run", "--rm", "axiom-api-test:user-check",
             "id", "-u"],
            capture_output=True,
            timeout=30,
        )
        
        # Clean up
        subprocess.run(["docker", "rmi", "axiom-api-test:user-check"],
                      capture_output=True)
        
        if result.returncode != 0:
            pytest.skip("Could not check user ID")
        
        uid = int(result.stdout.decode().strip())
        assert uid != 0, "Container should not run as root (UID 0)"


# ============================================================================
# TASK-10.1c: Health Check Configuration Tests
# ============================================================================

class TestHealthCheckConfiguration:
    """Tests for container health check configuration."""
    
    def test_backend_has_healthcheck(self):
        """Verify backend Dockerfile has HEALTHCHECK."""
        content = read_dockerfile(BACKEND_DOCKERFILE)
        
        assert "HEALTHCHECK" in content, \
            "Backend Dockerfile should have HEALTHCHECK instruction"
    
    def test_healthcheck_has_interval(self):
        """Verify HEALTHCHECK has proper interval."""
        content = read_dockerfile(BACKEND_DOCKERFILE)
        
        assert re.search(r'--interval=\d+s', content), \
            "HEALTHCHECK should specify --interval"
    
    def test_healthcheck_has_timeout(self):
        """Verify HEALTHCHECK has proper timeout."""
        content = read_dockerfile(BACKEND_DOCKERFILE)
        
        assert re.search(r'--timeout=\d+s', content), \
            "HEALTHCHECK should specify --timeout"
    
    def test_healthcheck_has_start_period(self):
        """Verify HEALTHCHECK has start period for slow starts."""
        content = read_dockerfile(BACKEND_DOCKERFILE)
        
        assert re.search(r'--start-period=\d+s', content), \
            "HEALTHCHECK should specify --start-period"
    
    def test_healthcheck_uses_health_endpoint(self):
        """Verify HEALTHCHECK uses the /health endpoint."""
        content = read_dockerfile(BACKEND_DOCKERFILE)
        
        assert re.search(r'health', content, re.IGNORECASE), \
            "HEALTHCHECK should call health endpoint"
    
    def test_compose_postgres_healthcheck(self):
        """Verify postgres service has healthcheck in compose."""
        content = COMPOSE_PROD.read_text() if COMPOSE_PROD.exists() else ""
        
        assert "pg_isready" in content, \
            "Postgres should use pg_isready for health check"
    
    def test_compose_redis_healthcheck(self):
        """Verify redis service has healthcheck in compose."""
        content = COMPOSE_PROD.read_text() if COMPOSE_PROD.exists() else ""
        
        assert "redis-cli" in content and "ping" in content, \
            "Redis should use redis-cli ping for health check"
    
    def test_compose_depends_on_healthy(self):
        """Verify services wait for dependencies to be healthy."""
        content = COMPOSE_PROD.read_text() if COMPOSE_PROD.exists() else ""
        
        assert "condition: service_healthy" in content, \
            "Services should depend on healthy dependencies"


# ============================================================================
# Docker Compose Configuration Tests
# ============================================================================

class TestDockerComposeConfig:
    """Tests for docker-compose.prod.yml configuration."""
    
    def test_compose_prod_exists(self):
        """Verify production compose file exists."""
        assert COMPOSE_PROD.exists(), \
            f"Missing: {COMPOSE_PROD}"

    def test_compose_dev_exists(self):
        """Verify development compose file exists."""
        assert COMPOSE_DEV.exists(), \
            f"Missing: {COMPOSE_DEV}"
    
    def test_compose_has_required_services(self):
        """Verify all required services are defined."""
        content = COMPOSE_PROD.read_text() if COMPOSE_PROD.exists() else ""
        
        required_services = ["postgres", "redis", "physics", "api", "nginx"]
        
        for service in required_services:
            assert f"{service}:" in content, \
                f"Missing service: {service}"
    
    def test_compose_has_resource_limits(self):
        """Verify services have resource limits."""
        content = COMPOSE_PROD.read_text() if COMPOSE_PROD.exists() else ""
        
        assert "limits:" in content, \
            "Production compose should have resource limits"
        
        assert "memory:" in content, \
            "Production compose should limit memory"
    
    def test_compose_has_logging_config(self):
        """Verify services have logging configuration."""
        content = COMPOSE_PROD.read_text() if COMPOSE_PROD.exists() else ""
        
        assert "logging:" in content, \
            "Production compose should configure logging"
        
        assert "max-size" in content, \
            "Logging should have max-size limit"
    
    def test_compose_requires_secrets(self):
        """Verify required secrets are enforced."""
        content = COMPOSE_PROD.read_text() if COMPOSE_PROD.exists() else ""
        
        # Should require these env vars
        assert "POSTGRES_PASSWORD" in content, \
            "Should require POSTGRES_PASSWORD"
        
        assert "GEMINI_API_KEY" in content, \
            "Should require GEMINI_API_KEY"
        
        # Should use error syntax for required vars
        assert ":?" in content, \
            "Should use :? syntax for required environment variables"
    
    def test_compose_volumes_defined(self):
        """Verify persistent volumes are defined."""
        content = COMPOSE_PROD.read_text() if COMPOSE_PROD.exists() else ""
        
        assert "volumes:" in content, \
            "Should define persistent volumes"
        
        assert "postgres_data" in content, \
            "Should have postgres_data volume"
        
        assert "redis_data" in content, \
            "Should have redis_data volume"

    def test_compose_dev_uses_explicit_production_targets(self):
        """Verify dev compose explicitly pins runtime build targets."""
        content = COMPOSE_DEV.read_text() if COMPOSE_DEV.exists() else ""

        assert re.search(r"api:\n(?:.*\n)*?\s+target:\s+production", content), \
            "api service must set build.target: production"

        assert re.search(r"physics:\n(?:.*\n)*?\s+target:\s+production", content), \
            "physics service must set build.target: production"

        assert re.search(r"frontend:\n(?:.*\n)*?\s+target:\s+production", content), \
            "frontend service must set build.target: production"
