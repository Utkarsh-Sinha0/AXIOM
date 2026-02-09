import hashlib
from pathlib import Path


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 64), b""):
            h.update(chunk)
    return h.hexdigest()


def test_physics_proto_copies_do_not_drift():
    """
    Proto hygiene: keep all copies of physics.proto identical.

    Source-of-truth for Docker builds is /app/protos/physics.proto, but the repo
    still carries legacy copies under backend/ and physics/ for developer tooling.
    """
    root = Path("/app")
    if (root / "protos" / "physics.proto").exists():
        paths = [
            root / "protos" / "physics.proto",
            root / "protos_backend" / "physics.proto",
            root / "protos_physics" / "physics.proto",
        ]
    else:
        # Host-path fallback for local pytest execution outside containerized /app layout.
        root = Path(__file__).resolve().parents[3]
        paths = [
            root / "protos" / "physics.proto",
            root / "backend" / "protos" / "physics.proto",
            root / "physics" / "protos" / "physics.proto",
        ]
    missing = [str(p) for p in paths if not p.exists()]
    assert not missing, f"Missing proto copies in test image: {missing}"

    hashes = {str(p): _sha256(p) for p in paths}
    unique = set(hashes.values())
    assert len(unique) == 1, f"physics.proto drift detected: {hashes}"
