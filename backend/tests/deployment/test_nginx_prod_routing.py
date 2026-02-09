"""
Axiom Urban - Production Nginx Routing Lock Tests

Verifies nginx production config reflects the intended ingress contract:
- API routes proxy to api backend
- Frontend routes proxy to frontend backend
- Reports static alias remains intact
"""

import re
from pathlib import Path


PROJECT_ROOT = Path(__file__).parent.parent.parent.parent
NGINX_PROD_CONF = PROJECT_ROOT / "nginx" / "nginx.prod.conf"


def _read() -> str:
    if NGINX_PROD_CONF.exists():
        return NGINX_PROD_CONF.read_text(encoding="utf-8")
    return ""


def test_nginx_prod_conf_exists():
    assert NGINX_PROD_CONF.exists(), f"Missing: {NGINX_PROD_CONF}"


def test_frontend_upstream_defined():
    content = _read()
    # Accept either classic upstream{} blocks or variable-based proxy_pass targets.
    assert ("upstream frontend_backend" in content) or ("set $frontend_upstream" in content)
    assert "frontend:3000" in content


def test_root_location_proxies_to_frontend():
    content = _read()
    assert re.search(
        r"location /\s*\{\s*proxy_pass (http://frontend_backend|\$frontend_upstream);",
        content,
        re.DOTALL,
    ), "location / should proxy to frontend_backend"


def test_assets_location_proxies_to_frontend():
    content = _read()
    assert re.search(
        r"location /assets/\s*\{\s*proxy_pass (http://frontend_backend|\$frontend_upstream);",
        content,
        re.DOTALL,
    ), "location /assets/ should proxy to frontend_backend"


def test_api_routes_still_proxy_to_api_backend():
    content = _read()
    assert re.search(
        r"location /api/v1/\s*\{\s*.*proxy_pass (http://api_backend|\$api_upstream);",
        content,
        re.DOTALL,
    ), "location /api/v1/ should proxy to api_backend"
    assert re.search(
        r"location /api/v1/ws/\s*\{\s*.*proxy_pass (http://api_backend|\$api_upstream);",
        content,
        re.DOTALL,
    ), "location /api/v1/ws/ should proxy to api_backend"


def test_reports_alias_unchanged():
    content = _read()
    assert re.search(
        r"location /static/reports/\s*\{\s*alias /var/lib/axiom/reports/;",
        content,
        re.DOTALL,
    ), "location /static/reports/ should keep alias to reports volume"
