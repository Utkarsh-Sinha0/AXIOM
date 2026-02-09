"""
AXIOM Urban V2.0 - Tool Schema Definitions

JSON schemas for all agent tools used in Gemini function calling.
"""

from typing import Any

# Tool 1: fetch_osm_topology
FETCH_OSM_TOPOLOGY_SCHEMA = {
    "name": "fetch_osm_topology",
    "description": (
        "Fetches road network topology from OpenStreetMap for the specified location. "
        "This tool queries the Overpass API to get highways, traffic signals, and nearby "
        "institutions (schools, hospitals) within the search radius. The data is parsed "
        "into a graph structure and persisted to the database. "
        "Returns corridor metadata including node/edge counts, junctions, and traffic signals."
    ),
    "parameters": {
        "type": "object",
        "properties": {
            "job_id": {
                "type": "string",
                "description": "UUID of the analysis job",
            },
            "lat": {
                "type": "number",
                "description": "Center latitude in WGS84 coordinates (e.g., 12.9172 for Bangalore)",
                "minimum": -90,
                "maximum": 90,
            },
            "lon": {
                "type": "number",
                "description": "Center longitude in WGS84 coordinates (e.g., 77.6412 for Bangalore)",
                "minimum": -180,
                "maximum": 180,
            },
            "radius_m": {
                "type": "integer",
                "description": "Search radius in meters. Minimum 50m, maximum 1500m.",
                "minimum": 50,
                "maximum": 1500,
            },
        },
        "required": ["job_id", "lat", "lon", "radius_m"],
    },
}

# Tool 2: calculate_lwr_shockwaves
CALCULATE_LWR_SHOCKWAVES_SCHEMA = {
    "name": "calculate_lwr_shockwaves",
    "description": (
        "Calculates traffic shockwave propagation using the Lighthill-Whitham-Richards (LWR) model "
        "with Greenshields fundamental diagram. Analyzes all links in the corridor to identify "
        "critical bottlenecks where shockwaves propagate upstream (wave_speed < -15 km/hr). "
        "Returns a list of critical links that need attention for traffic flow optimization."
    ),
    "parameters": {
        "type": "object",
        "properties": {
            "job_id": {
                "type": "string",
                "description": "UUID of the analysis job with imported corridor data",
            },
        },
        "required": ["job_id"],
    },
}

# Tool 3: detect_braess_paradox
DETECT_BRAESS_PARADOX_SCHEMA = {
    "name": "detect_braess_paradox",
    "description": (
        "Detects Braess's paradox risk for proposed road capacity improvements. "
        "Uses Frank-Wolfe algorithm to calculate Wardrop User Equilibrium before and after "
        "a hypothetical capacity increase. A positive system cost delta indicates that adding "
        "capacity could paradoxically INCREASE total travel time. "
        "Returns paradox_risk (0-1) and recommendation (ABORT/CAUTION/PROCEED)."
    ),
    "parameters": {
        "type": "object",
        "properties": {
            "job_id": {
                "type": "string",
                "description": "UUID of the analysis job",
            },
            "link_id": {
                "type": "integer",
                "description": "Database ID of the corridor link to test for paradox",
            },
            "capacity_increase": {
                "type": "number",
                "description": "Capacity multiplier for testing (default 1.5 = 50% increase)",
                "minimum": 1.0,
                "maximum": 3.0,
            },
        },
        "required": ["job_id", "link_id"],
    },
}

# Tool 4: generate_geometry_svg
GENERATE_GEOMETRY_SVG_SCHEMA = {
    "name": "generate_geometry_svg",
    "description": (
        "Generates SVG visualizations for junction redesign proposals. "
        "Supports seven design types: DDI (Diverging Diamond Interchange), "
        "TURBO (Turbo Roundabout), ROUNDABOUT (Standard/Mini Roundabout), "
        "SPUI (Single Point Urban Interchange), CFI (Continuous Flow Intersection), "
        "MUT (Median U-Turn), and SIGNAL (Signal Optimization Diagram). "
        "Creates geometrically accurate drawings based on the corridor data and "
        "stores them in the database for inclusion in the final report."
    ),
    "parameters": {
        "type": "object",
        "properties": {
            "job_id": {
                "type": "string",
                "description": "UUID of the analysis job",
            },
            "junction_ids": {
                "type": "array",
                "description": "List of junction IDs to generate designs for. If empty, generates for all critical junctions.",
                "items": {
                    "type": "integer",
                },
            },
            "design_type": {
                "type": "string",
                "description": "Type of design to generate",
                "enum": ["DDI", "TURBO", "ROUNDABOUT", "SPUI", "CFI", "MUT", "SIGNAL"],
            },
        },
        "required": ["job_id", "design_type"],
    },
}

# Tool 5: verify_irc_compliance
VERIFY_IRC_COMPLIANCE_SCHEMA = {
    "name": "verify_irc_compliance",
    "description": (
        "Verifies the proposed design against Indian Roads Congress standards. "
        "Checks IRC:106 (At-Grade Intersections) for lane widths, weaving lengths, and corner radii. "
        "Checks IRC:119 (Signal Design) for cycle times, minimum green times, and clearance intervals. "
        "Returns a compliance score (0-100) with -2 points per violation, plus detailed violation list."
    ),
    "parameters": {
        "type": "object",
        "properties": {
            "job_id": {
                "type": "string",
                "description": "UUID of the analysis job",
            },
            "standards": {
                "type": "array",
                "description": "List of IRC standards to check against",
                "items": {
                    "type": "string",
                    "enum": ["IRC:106", "IRC:119"],
                },
            },
        },
        "required": ["job_id"],
    },
}

# Tool 6: generate_report
GENERATE_REPORT_SCHEMA = {
    "name": "generate_report",
    "description": (
        "Generates a comprehensive PDF analysis report compiling all findings from previous stages. "
        "The report includes an executive summary, critical links analysis, Braess's paradox results, "
        "compliance score and violations, junction geometry designs, and prioritized recommendations. "
        "The PDF is saved to the file system and the URL is returned for download."
    ),
    "parameters": {
        "type": "object",
        "properties": {
            "job_id": {
                "type": "string",
                "description": "UUID of the analysis job",
            },
            "include_html": {
                "type": "boolean",
                "description": "Whether to also save an HTML version of the report",
            },
        },
        "required": ["job_id"],
    },
}

# Tool 7: compute_baseline
COMPUTE_BASELINE_SCHEMA = {
    "name": "compute_baseline",
    "description": (
        "Computes and stores a baseline scenario for the existing corridor geometry. "
        "Runs baseline physics (LWR shockwaves) and derives baseline queue and safety metrics. "
        "Returns stored baseline metrics for comparison with design alternatives."
    ),
    "parameters": {
        "type": "object",
        "properties": {
            "job_id": {
                "type": "string",
                "description": "UUID of the analysis job",
            },
        },
        "required": ["job_id"],
    },
}

# Tool 8: evaluate_design_batch
EVALUATE_DESIGN_BATCH_SCHEMA = {
    "name": "evaluate_design_batch",
    "description": (
        "Runs tiered evaluation (LWR/queue/compliance) for a batch of junction design types. "
        "Returns ranked scores for each design alternative."
    ),
    "parameters": {
        "type": "object",
        "properties": {
            "job_id": {
                "type": "string",
                "description": "UUID of the analysis job",
            },
            "junction_types": {
                "type": "array",
                "description": "List of junction design types to evaluate",
                "items": {"type": "string"},
            },
            "tier": {
                "type": "integer",
                "description": "Evaluation tier (1=fast screen, 2=stress, 3=SUMO)",
                "minimum": 1,
                "maximum": 3,
            },
        },
        "required": ["job_id", "junction_types", "tier"],
    },
}

# Tool 9: run_sumo_detailed
RUN_SUMO_DETAILED_SCHEMA = {
    "name": "run_sumo_detailed",
    "description": (
        "Runs SUMO microsimulation for a specific design alternative and scenarios. "
        "Returns detailed SUMO metrics for comparison."
    ),
    "parameters": {
        "type": "object",
        "properties": {
            "job_id": {
                "type": "string",
                "description": "UUID of the analysis job",
            },
            "design_alternative_id": {
                "type": "integer",
                "description": "Design alternative ID to simulate",
            },
            "scenarios": {
                "type": "array",
                "description": "Scenario names to simulate",
                "items": {"type": "string"},
            },
            "corridor_id": {
                "type": "string",
                "description": "Optional corridor UUID to use for SUMO network generation",
            },
            "design_parameters": {
                "type": "object",
                "description": "Optional design parameters (lane/speed overrides) for SUMO.",
                "additionalProperties": {"type": "number"},
            },
            "simulation_duration_sec": {
                "type": "number",
                "description": "Optional simulation duration override in seconds",
                "minimum": 1,
            },
            "osm_xml": {
                "type": "string",
                "description": "Optional OSM XML payload for real-world network input",
            },
            "od_pairs": {
                "type": "array",
                "description": "Optional origin-destination pairs for demand generation",
                "items": {
                    "type": "object",
                    "properties": {
                        "origin_edge_id": {"type": "string"},
                        "destination_edge_id": {"type": "string"},
                        "vehicle_count": {"type": "integer", "minimum": 1},
                        "start_time_sec": {"type": "number", "minimum": 0},
                        "end_time_sec": {"type": "number", "minimum": 0},
                        "vehicle_type": {"type": "string"},
                    },
                    "required": ["origin_edge_id", "destination_edge_id", "vehicle_count"],
                },
            },
            "ga_config": {
                "type": "object",
                "description": "Optional genetic algorithm settings for signalized designs.",
                "properties": {
                    "population_size": {"type": "integer", "minimum": 2},
                    "generations": {"type": "integer", "minimum": 1},
                    "tournament_size": {"type": "integer", "minimum": 2},
                    "elitism_count": {"type": "integer", "minimum": 0},
                    "crossover_rate": {"type": "number", "minimum": 0, "maximum": 1},
                    "mutation_rate": {"type": "number", "minimum": 0, "maximum": 1},
                    "mutation_strength": {"type": "number", "minimum": 0},
                    "convergence_threshold": {"type": "number", "minimum": 0},
                    "stagnation_limit": {"type": "integer", "minimum": 1},
                },
            },
        },
        "required": ["job_id", "design_alternative_id"],
    },
}

# Tool 10: compare_designs
COMPARE_DESIGNS_SCHEMA = {
    "name": "compare_designs",
    "description": (
        "Compare design alternatives against the baseline scenario and compute deltas."
    ),
    "parameters": {
        "type": "object",
        "properties": {
            "job_id": {
                "type": "string",
                "description": "UUID of the analysis job",
            },
            "design_alternative_ids": {
                "type": "array",
                "description": "List of design alternative IDs to compare",
                "items": {"type": "integer"},
            },
            "comparative_request": {
                "type": "object",
                "description": "Optional inputs for SUMO comparative simulation.",
                "properties": {
                    "base_net": {"type": "string"},
                    "design_nets": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "properties": {
                                "name": {"type": "string"},
                                "net": {"type": "string"},
                            },
                        },
                    },
                    "route_file": {"type": "string"},
                    "config": {
                        "type": "object",
                        "properties": {
                            "step_length": {"type": "number"},
                            "end_time": {"type": "number"},
                            "begin_time": {"type": "number"},
                        },
                    },
                },
            },
        },
        "required": ["job_id", "design_alternative_ids"],
    },
}

# Tool 11: generate_trial_plan
GENERATE_TRIAL_PLAN_SCHEMA = {
    "name": "generate_trial_plan",
    "description": (
        "Generate a 30-day trial plan for the recommended design alternative."
    ),
    "parameters": {
        "type": "object",
        "properties": {
            "job_id": {
                "type": "string",
                "description": "UUID of the analysis job",
            },
            "recommended_design_id": {
                "type": "integer",
                "description": "Design alternative ID selected for trial",
            },
        },
        "required": ["job_id", "recommended_design_id"],
    },
}

# Tool 12: validate_corridor_data
VALIDATE_CORRIDOR_DATA_SCHEMA = {
    "name": "validate_corridor_data",
    "description": (
        "Validates that sufficient input data exists before running expensive physics "
        "computations. Checks corridor geometry completeness (links and junctions), "
        "traffic data sufficiency (AADT or volume present), and document trust scores. "
        "Returns a validation result with pass/fail status and details of any gaps."
    ),
    "parameters": {
        "type": "object",
        "properties": {
            "job_id": {
                "type": "string",
                "description": "UUID of the analysis job to validate",
            },
        },
        "required": ["job_id"],
    },
}

# All tool schemas
TOOL_SCHEMAS: list[dict[str, Any]] = [
    VALIDATE_CORRIDOR_DATA_SCHEMA,
    FETCH_OSM_TOPOLOGY_SCHEMA,
    CALCULATE_LWR_SHOCKWAVES_SCHEMA,
    DETECT_BRAESS_PARADOX_SCHEMA,
    GENERATE_GEOMETRY_SVG_SCHEMA,
    VERIFY_IRC_COMPLIANCE_SCHEMA,
    GENERATE_REPORT_SCHEMA,
    COMPUTE_BASELINE_SCHEMA,
    EVALUATE_DESIGN_BATCH_SCHEMA,
    RUN_SUMO_DETAILED_SCHEMA,
    COMPARE_DESIGNS_SCHEMA,
    GENERATE_TRIAL_PLAN_SCHEMA,
]

# Tool name to schema mapping
TOOL_SCHEMA_MAP: dict[str, dict[str, Any]] = {
    schema["name"]: schema for schema in TOOL_SCHEMAS
}


def get_tool_schema(name: str) -> dict[str, Any] | None:
    """Get tool schema by name."""
    return TOOL_SCHEMA_MAP.get(name)


def get_all_tool_schemas() -> list[dict[str, Any]]:
    """Get all tool schemas."""
    return TOOL_SCHEMAS.copy()


def validate_tool_input(name: str, args: dict[str, Any]) -> tuple[bool, str]:
    """
    Validate tool input against schema.
    
    Args:
        name: Tool name
        args: Tool arguments
    
    Returns:
        (is_valid, error_message)
    """
    schema = get_tool_schema(name)
    if not schema:
        return False, f"Unknown tool: {name}"
    
    params = schema.get("parameters", {})
    required = params.get("required", [])
    properties = params.get("properties", {})
    
    # Check required fields
    for field in required:
        if field not in args:
            return False, f"Missing required field: {field}"
    
    # Validate field types and constraints
    for field, value in args.items():
        if field not in properties:
            continue  # Extra fields are allowed
        
        prop = properties[field]
        expected_type = prop.get("type")
        
        # Type validation
        if expected_type == "string" and not isinstance(value, str):
            return False, f"Field {field} must be a string"
        elif expected_type == "number" and not isinstance(value, (int, float)):
            return False, f"Field {field} must be a number"
        elif expected_type == "integer" and not isinstance(value, int):
            return False, f"Field {field} must be an integer"
        elif expected_type == "array" and not isinstance(value, list):
            return False, f"Field {field} must be an array"
        
        # Constraint validation
        if "minimum" in prop and isinstance(value, (int, float)):
            if value < prop["minimum"]:
                return False, f"Field {field} must be >= {prop['minimum']}"
        if "maximum" in prop and isinstance(value, (int, float)):
            if value > prop["maximum"]:
                return False, f"Field {field} must be <= {prop['maximum']}"
        if "enum" in prop and value not in prop["enum"]:
            return False, f"Field {field} must be one of: {prop['enum']}"
    
    return True, ""
