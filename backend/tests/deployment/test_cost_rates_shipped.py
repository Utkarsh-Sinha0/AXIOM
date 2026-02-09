from pathlib import Path
import json


def test_pwd_rates_file_exists_and_is_valid_json():
    repo_root = Path(__file__).resolve().parents[3]
    rates = repo_root / "backend" / "data" / "pwd_rates.json"
    assert rates.exists(), "Missing backend/data/pwd_rates.json"

    data = json.loads(rates.read_text(encoding="utf-8"))
    assert isinstance(data.get("items"), list), "pwd_rates.json must contain an items[] list"
    assert isinstance(data.get("states"), dict), "pwd_rates.json must contain a states{} dict"
    # Ensure the codes referenced by the cost model exist.
    codes = {it.get("code") for it in data.get("items", []) if isinstance(it, dict)}
    for required in [
        "EW-004",
        "PV-001",
        "PV-002",
        "PV-003",
        "PV-004",
        "SG-001",
        "SG-004",
        "MK-001",
        "ST-001",
    ]:
        assert required in codes, f"Missing required cost code in rates file: {required}"


def test_backend_dockerfile_copies_rates_into_runtime_image():
    repo_root = Path(__file__).resolve().parents[3]
    dockerfile = repo_root / "backend" / "Dockerfile"
    text = dockerfile.read_text(encoding="utf-8")

    assert "COPY backend/data /app/data" in text or "COPY --chown=axiom:axiom backend/data /app/data" in text, (
        "backend/Dockerfile must copy backend/data to /app/data so runtime can load pwd_rates.json"
    )

