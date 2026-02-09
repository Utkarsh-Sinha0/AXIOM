"""
Axiom Urban - Compose Topology Lock Tests

Ensures docker compose files keep expected service topology and build targets.
"""

from pathlib import Path
import re


PROJECT_ROOT = Path(__file__).parent.parent.parent.parent
COMPOSE_DEV = PROJECT_ROOT / "docker-compose.yml"
COMPOSE_PROD = PROJECT_ROOT / "docker-compose.prod.yml"
COMPOSE_TEST = PROJECT_ROOT / "docker-compose.test.yml"


def _read(path: Path) -> str:
    if path.exists():
        return path.read_text(encoding="utf-8")
    return ""


def _extract_services(compose_text: str) -> list[str]:
    services: list[str] = []
    in_services = False

    for line in compose_text.splitlines():
        if not in_services:
            if line.strip() == "services:":
                in_services = True
            continue

        # Stop at next top-level section.
        if line and not line.startswith(" "):
            break

        match = re.match(r"^  ([A-Za-z0-9_-]+):\s*$", line)
        if match:
            services.append(match.group(1))

    return services


def _service_block(compose_text: str, service: str) -> str:
    # Capture from "  service:" until next peer-level service or next top-level section.
    pattern = rf"(?ms)^  {re.escape(service)}:\n(.*?)(?=^  [A-Za-z0-9_-]+:\n|^[A-Za-z0-9_-]+:\n|\Z)"
    match = re.search(pattern, compose_text)
    return match.group(1) if match else ""


def test_dev_compose_expected_services():
    content = _read(COMPOSE_DEV)
    services = set(_extract_services(content))
    expected = {
        "postgres",
        "redis",
        "physics",
        "migrate",
        "api",
        "worker",
        "schema-check",
        "frontend",
        "nginx",
    }
    assert expected.issubset(services), f"Dev compose missing services: {expected - services}"


def test_prod_compose_expected_services():
    content = _read(COMPOSE_PROD)
    services = set(_extract_services(content))
    expected = {
        "postgres",
        "redis",
        "physics",
        "migrate",
        "api",
        "worker",
        "frontend",
        "nginx",
        "prometheus",
        "grafana",
    }
    assert expected.issubset(services), f"Prod compose missing services: {expected - services}"


def test_test_compose_expected_services():
    content = _read(COMPOSE_TEST)
    services = set(_extract_services(content))
    expected = {"db", "api-test"}
    assert expected.issubset(services), f"Test compose missing services: {expected - services}"


def test_dev_compose_requires_runtime_targets():
    content = _read(COMPOSE_DEV)

    for service in ("api", "physics", "frontend"):
        block = _service_block(content, service)
        assert "target: production" in block, f"{service} should pin build.target: production"


def test_prod_compose_requires_runtime_targets():
    content = _read(COMPOSE_PROD)

    for service in ("api", "physics", "frontend", "migrate", "worker"):
        block = _service_block(content, service)
        assert "target: production" in block, f"{service} should pin build.target: production"


def test_test_compose_uses_test_target_and_name():
    content = _read(COMPOSE_TEST)
    block = _service_block(content, "api-test")

    assert re.search(r"^name:\s*axiom-test\s*$", content, re.MULTILINE), \
        "docker-compose.test.yml should declare name: axiom-test"
    assert "target: test" in block, "api-test should pin build.target: test"
    assert "version:" not in content, "docker-compose.test.yml should not use obsolete top-level version"


def test_prod_compose_redis_is_profile_scoped():
    content = _read(COMPOSE_PROD)
    block = _service_block(content, "redis")

    assert "profiles:" in block, "prod redis service should remain profile-scoped"
    assert "local-redis" in block, "prod redis service should use local-redis profile"


def test_prod_compose_enables_engine_strict_mode():
    content = _read(COMPOSE_PROD)
    api_block = _service_block(content, "api")
    worker_block = _service_block(content, "worker")

    assert "ENGINE_STRICT_MODE: \"true\"" in api_block, \
        "api should enable ENGINE_STRICT_MODE in production compose"
    assert "ENGINE_STRICT_MODE: \"true\"" in worker_block, \
        "worker should enable ENGINE_STRICT_MODE in production compose"
