"""
AXIOM Urban V3.0 - Physics Client Wrapper

Re-exports the gRPC client for agent tool usage.
"""

from app.infrastructure.external.physics_client import (
    PhysicsClient,
    get_physics_client,
    LWRResult,
    LWRBatchResult,
    ParadoxResult,
    SumoResult,
)


async def close_physics_client() -> None:
    client = get_physics_client()
    await client.close()
    try:
        from app.infrastructure.external import physics_client as physics_module
        physics_module._client = None
    except Exception:
        pass


__all__ = [
    "PhysicsClient",
    "get_physics_client",
    "close_physics_client",
    "LWRResult",
    "LWRBatchResult",
    "ParadoxResult",
    "SumoResult",
]
