# Agent Tools - Function Calling Implementations
"""
AXIOM Urban V4.0 - Agent Tools

Tools available for Gemini function calling.
"""

from app.infrastructure.external.physics_client import (
    PhysicsClient,
    get_physics_client,
    LWRResult,
    LWRBatchResult,
    ParadoxResult,
    SumoResult,
)

from app.agent.tools.osm_fetch import (
    FetchOSMTopologyTool,
    OSM_FETCH_TOOL_SCHEMA,
)

from app.agent.tools.geometry import (
    GenerateGeometryTool,
    GeometryResult,
    DesignType,
    GEOMETRY_TOOL_SCHEMA,
)

from app.agent.tools.compliance import (
    VerifyComplianceTool,
    ComplianceResult,
    COMPLIANCE_TOOL_SCHEMA,
)

from app.agent.tools.report import (
    ReportGenerationTool,
)

__all__ = [
    # Physics
    "PhysicsClient",
    "get_physics_client",
    "LWRResult",
    "LWRBatchResult",
    "ParadoxResult",
    "SumoResult",
    # OSM Fetch
    "FetchOSMTopologyTool",
    "OSM_FETCH_TOOL_SCHEMA",
    # Geometry
    "GenerateGeometryTool",
    "GeometryResult",
    "DesignType",
    "GEOMETRY_TOOL_SCHEMA",
    # Compliance
    "VerifyComplianceTool",
    "ComplianceResult",
    "COMPLIANCE_TOOL_SCHEMA",
    # Report
    "ReportGenerationTool",
]
