from __future__ import annotations

from types import SimpleNamespace
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.infrastructure.database.session import get_db

pytest.importorskip("ezdxf")


class _FakeDb:
    def __init__(self, report: object, job: object) -> None:
        self._report = report
        self._job = job

    async def scalar(self, query):  # noqa: ANN001 - signature matches SQLAlchemy usage
        return self._report

    async def get(self, model, key):  # noqa: ANN001 - signature matches SQLAlchemy usage
        return self._job


def test_download_dxf_parametric_key_returns_dxf_bytes() -> None:
    job_id = uuid4()
    fake_report = SimpleNamespace(geometry_svgs={"J1_ddi": "<svg/>"})
    fake_job = SimpleNamespace(input_params={"traffic_side": "left"})
    fake_db = _FakeDb(report=fake_report, job=fake_job)

    async def _override_get_db():
        yield fake_db

    app.dependency_overrides[get_db] = _override_get_db
    try:
        with TestClient(app) as client:
            resp = client.get(f"/api/v1/results/{job_id}/dxf/J1_ddi")
        assert resp.status_code == 200
        assert "application/dxf" in (resp.headers.get("content-type") or "")
        assert resp.headers.get("content-disposition", "").endswith(".dxf\"")
        assert len(resp.content) > 200
        # DXF is ASCII-ish and should contain a SECTION header.
        assert b"SECTION" in resp.content[:2000]
    finally:
        app.dependency_overrides.pop(get_db, None)


def test_download_dxf_missing_key_returns_404() -> None:
    job_id = uuid4()
    fake_report = SimpleNamespace(geometry_svgs={"J1_ddi": "<svg/>"})
    fake_job = SimpleNamespace(input_params={"traffic_side": "left"})
    fake_db = _FakeDb(report=fake_report, job=fake_job)

    async def _override_get_db():
        yield fake_db

    app.dependency_overrides[get_db] = _override_get_db
    try:
        with TestClient(app) as client:
            resp = client.get(f"/api/v1/results/{job_id}/dxf/J1_missing")
        assert resp.status_code == 404
    finally:
        app.dependency_overrides.pop(get_db, None)
