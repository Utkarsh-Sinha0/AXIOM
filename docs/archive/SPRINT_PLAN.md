# AXIOM Urban V2.0 - Sprint Plan

## Overview

This document breaks down the AXIOM Urban V2.0 project into sprints with atomic, testable tasks. Each sprint produces a demoable piece of software that builds on previous work.

**Project Goal:** AI-augmented traffic corridor analysis platform using Gemini 2.0 for orchestration.

**Validation Principle:** Every task must have either automated tests or a clear validation method documented.

---

## Dependency Notation

Tasks use the following dependency notation:
- **Depends on:** Lists prerequisite tasks that must be completed first
- **Blocks:** Lists tasks that cannot start until this task completes

Sprint-level dependencies:
- Sprint 2 depends on Sprint 1 (API needs models/database)
- Sprint 3 can run in parallel with Sprint 2 (separate service)
- Sprint 4 depends on Sprints 1-2 (OSM tools need API layer)
- Sprint 5 depends on Sprints 3-4 (orchestrator needs physics + OSM)
- Sprint 6 depends on Sprint 5 (geometry/compliance are agent tools)
- Sprint 7 depends on Sprint 6 (reports need compliance data)
- Sprint 8 depends on Sprint 5 (WebSocket publishes agent thoughts)
- Sprint 9 depends on Sprint 7-8 (frontend consumes full API)
- Sprint 10 depends on all previous sprints

---

## Sprint 1: Foundation - Database & Models

**Goal:** Establish database schema with PostgreSQL/PostGIS, create SQLAlchemy ORM models, and run migrations. Demoable by connecting to database and creating/querying records.

### Tasks

#### TASK-1.1: PostgreSQL + PostGIS Docker Setup
**Description:** Create Docker Compose service for PostgreSQL 17 with PostGIS 3.5 extension.  
**Files:** `docker-compose.yml`, `scripts/init-db.sql`  
**Validation:**
```bash
docker-compose up -d postgres
docker-compose exec postgres psql -U axiom -c "SELECT PostGIS_Version();"
# Expected: Returns PostGIS version 3.5.x
```
**Acceptance Criteria:**
- [ ] PostgreSQL 17 container starts successfully
- [ ] PostGIS extension is enabled
- [ ] Database `axiom` is created with user `axiom`
- [ ] Container has health check that passes

---

#### TASK-1.2: SQLAlchemy Base Configuration
**Description:** Set up SQLAlchemy async engine with GeoAlchemy2 for spatial types.  
**Files:** `backend/app/models/base.py`, `backend/app/database.py`  
**Depends on:** TASK-1.1 (requires PostgreSQL running)  
**Validation:**
```python
# Test: test_database_connection.py
async def test_database_connection():
    async with engine.begin() as conn:
        result = await conn.execute(text("SELECT 1"))
        assert result.scalar() == 1
```
**Acceptance Criteria:**
- [ ] Async engine connects to PostgreSQL
- [ ] Session factory creates valid sessions
- [ ] Connection pooling is configured (pool_size=10)

---

#### TASK-1.3: AnalysisJob Model
**Description:** Create SQLAlchemy model for analysis_jobs table with spatial center_point field.  
**Files:** `backend/app/models/jobs.py`  
**Depends on:** TASK-1.2 (requires Base model class)  
**Schema:**
```sql
analysis_jobs (
    id UUID PRIMARY KEY,
    created_at TIMESTAMPTZ,
    started_at TIMESTAMPTZ,
    completed_at TIMESTAMPTZ,
    status VARCHAR(20) CHECK IN ('pending','running','completed','failed'),
    center_point GEOGRAPHY(POINT, 4326),
    radius_m INTEGER CHECK BETWEEN 500 AND 5000,
    input_params JSONB,
    error_message TEXT,
    retry_count INTEGER DEFAULT 0
)
```
**Validation:**
```python
# Test: test_models_jobs.py
async def test_create_analysis_job():
    job = AnalysisJob(
        center_point="POINT(77.6412 12.9172)",
        radius_m=2500,
        input_params={"lat": 12.9172, "lon": 77.6412}
    )
    session.add(job)
    await session.commit()
    assert job.id is not None
    assert job.status == "pending"
```
**Acceptance Criteria:**
- [ ] Model creates UUID automatically
- [ ] center_point accepts WKT POINT format
- [ ] status defaults to "pending"
- [ ] Constraints enforce valid radius range

---

#### TASK-1.4: Corridor Models (Corridor, Junction, Link)
**Description:** Create interconnected spatial models for road network topology.  
**Files:** `backend/app/models/corridors.py`  
**Validation:**
```python
# Test: test_models_corridors.py
async def test_corridor_with_junctions_and_links():
    corridor = Corridor(job_id=job.id, node_count=10, edge_count=15, ...)
    junction1 = CorridorJunction(corridor=corridor, location="POINT(77.64 12.91)")
    junction2 = CorridorJunction(corridor=corridor, location="POINT(77.65 12.92)")
    link = CorridorLink(
        corridor=corridor,
        from_junction=junction1,
        to_junction=junction2,
        path="LINESTRING(77.64 12.91, 77.65 12.92)",
        length_m=1500
    )
    # Assert relationships work
    assert link in corridor.links
    assert junction1.outgoing_links == [link]
```
**Acceptance Criteria:**
- [ ] Corridor has 1-to-many relationship with junctions and links
- [ ] Link references from_junction and to_junction
- [ ] Spatial indexes created on location and path fields
- [ ] CASCADE delete works (deleting corridor deletes junctions/links)

---

#### TASK-1.5: PhysicsResults Model
**Description:** Create model for storing LWR and Braess calculation results.  
**Files:** `backend/app/models/physics.py`  
**Validation:**
```python
# Test: test_models_physics.py
async def test_physics_results_unique_constraint():
    result1 = PhysicsResults(job_id=job.id, link_id=link.id, wave_speed=-18.5)
    session.add(result1)
    await session.commit()
    
    # Duplicate should fail
    result2 = PhysicsResults(job_id=job.id, link_id=link.id, wave_speed=-20.0)
    session.add(result2)
    with pytest.raises(IntegrityError):
        await session.commit()
```
**Acceptance Criteria:**
- [ ] Unique constraint on (job_id, link_id)
- [ ] paradox_risk validated between 0 and 1
- [ ] wave_speed accepts negative values (upstream shockwave)

---

#### TASK-1.6: AgentThoughts Model
**Description:** Create model for logging agent reasoning steps.  
**Files:** `backend/app/models/reports.py`  
**Validation:**
```python
# Test: test_models_thoughts.py
async def test_agent_thoughts_ordering():
    for i in range(5):
        thought = AgentThought(
            job_id=job.id,
            step_number=i,
            stage="PHYSICS_BASELINE",
            thought_text=f"Step {i}"
        )
        session.add(thought)
    await session.commit()
    
    thoughts = await session.execute(
        select(AgentThought)
        .where(AgentThought.job_id == job.id)
        .order_by(AgentThought.step_number)
    )
    assert [t.step_number for t in thoughts.scalars()] == [0, 1, 2, 3, 4]
```
**Acceptance Criteria:**
- [ ] tool_input and tool_output store valid JSONB
- [ ] timestamp defaults to current time
- [ ] execution_time_ms is nullable (null for INIT/DONE)

---

#### TASK-1.7: GeneratedReports Model
**Description:** Create model for storing final analysis outputs.  
**Files:** `backend/app/models/reports.py`  
**Validation:**
```python
# Test: test_models_reports.py
async def test_generated_report_compliance_score():
    report = GeneratedReport(
        job_id=job.id,
        compliance_score=87,
        summary_markdown="# Summary\nAnalysis complete.",
        geometry_svgs={"J1": "<svg>...</svg>"}
    )
    session.add(report)
    await session.commit()
    assert report.compliance_score == 87
    
    # Invalid score should fail
    report.compliance_score = 150
    with pytest.raises(IntegrityError):
        await session.commit()
```
**Acceptance Criteria:**
- [ ] compliance_score constrained 0-100
- [ ] geometry_svgs stores dict as JSONB
- [ ] Unique constraint on job_id (one report per job)

---

#### TASK-1.8: Alembic Migration Setup
**Description:** Initialize Alembic and create initial migration with all tables.  
**Files:** `backend/alembic.ini`, `backend/alembic/env.py`, `backend/alembic/versions/001_initial_schema.py`  
**Depends on:** TASK-1.3 through TASK-1.7 (requires all model definitions)  
**Validation:**
```bash
cd backend
alembic upgrade head
alembic current
# Expected: Shows revision 001
```
**Acceptance Criteria:**
- [ ] Alembic initialized with async PostgreSQL
- [ ] Migration creates all 8 tables
- [ ] PostGIS extensions enabled in migration
- [ ] Downgrade drops all tables cleanly

---

#### TASK-1.9: Model Export and Init
**Description:** Export all models from models package for easy importing.  
**Files:** `backend/app/models/__init__.py`  
**Validation:**
```python
# This should work without errors
from app.models import (
    AnalysisJob, Corridor, CorridorJunction, CorridorLink,
    PhysicsResults, AgentThought, GeneratedReport
)
```
**Acceptance Criteria:**
- [ ] All models importable from app.models
- [ ] No circular import issues

---

### Sprint 1 Demo

**Demo Script:**
```bash
# 1. Start database
docker-compose up -d postgres
docker-compose logs postgres | tail -5

# 2. Run migrations
cd backend
alembic upgrade head

# 3. Run tests
pytest tests/models/ -v

# 4. Interactive verification
python -c "
from app.models import AnalysisJob
from app.database import get_session
import asyncio

async def demo():
    async with get_session() as session:
        job = AnalysisJob(
            center_point='POINT(77.6412 12.9172)',
            radius_m=2500,
            input_params={'lat': 12.9172, 'lon': 77.6412}
        )
        session.add(job)
        await session.commit()
        print(f'Created job: {job.id}')
        print(f'Status: {job.status}')

asyncio.run(demo())
"
```

---

## Sprint 2: API Layer - REST Endpoints

**Goal:** Implement FastAPI REST endpoints for job creation and status. Demoable via Swagger UI and curl commands.

### Tasks

#### TASK-2.1: Database Session Dependency
**Description:** Create FastAPI dependency for database session injection.  
**Files:** `backend/app/dependencies.py`  
**Validation:**
```python
# Test: test_dependencies.py
async def test_get_db_session():
    async for session in get_db():
        result = await session.execute(text("SELECT 1"))
        assert result.scalar() == 1
```
**Acceptance Criteria:**
- [ ] Yields async session
- [ ] Properly closes session after request
- [ ] Handles exceptions with rollback

---

#### TASK-2.2: Analysis Job Service Layer
**Description:** Create service class for analysis job CRUD operations.  
**Files:** `backend/app/services/analysis_service.py`  
**Validation:**
```python
# Test: test_services_analysis.py
async def test_create_job():
    service = AnalysisService(session)
    job = await service.create_job(lat=12.9172, lon=77.6412, radius_m=2500)
    assert job.status == "pending"
    
async def test_get_job_by_id():
    job = await service.get_job(job_id)
    assert job is not None
    
async def test_update_job_status():
    await service.update_status(job_id, "running")
    job = await service.get_job(job_id)
    assert job.status == "running"
```
**Acceptance Criteria:**
- [ ] create_job returns AnalysisJob with UUID
- [ ] get_job returns None for non-existent ID
- [ ] update_status changes status and sets started_at/completed_at

---

#### TASK-2.3: POST /api/v1/analysis Endpoint
**Description:** Implement endpoint to create new analysis jobs.  
**Files:** `backend/app/api/v1/endpoints/analysis.py`  
**Validation:**
```python
# Test: test_api_analysis.py
async def test_create_analysis_success(client):
    response = await client.post("/api/v1/analysis", json={
        "lat": 12.9172,
        "lon": 77.6412,
        "radius_m": 2500
    })
    assert response.status_code == 202
    data = response.json()
    assert "job_id" in data
    assert data["status"] == "pending"

async def test_create_analysis_invalid_coords(client):
    response = await client.post("/api/v1/analysis", json={
        "lat": 999,  # Invalid
        "lon": 77.6412
    })
    assert response.status_code == 422
```
**Acceptance Criteria:**
- [ ] Returns 202 Accepted with job_id
- [ ] Validates lat/lon ranges
- [ ] Validates radius_m range (500-5000)
- [ ] Stores job in database

---

#### TASK-2.4: GET /api/v1/analysis/{job_id} Endpoint
**Description:** Implement endpoint to get job status.  
**Files:** `backend/app/api/v1/endpoints/analysis.py`  
**Validation:**
```python
# Test: test_api_analysis.py
async def test_get_analysis_status(client, job_id):
    response = await client.get(f"/api/v1/analysis/{job_id}")
    assert response.status_code == 200
    data = response.json()
    assert data["job_id"] == str(job_id)
    assert data["status"] in ["pending", "running", "completed", "failed"]

async def test_get_analysis_not_found(client):
    fake_id = "00000000-0000-0000-0000-000000000000"
    response = await client.get(f"/api/v1/analysis/{fake_id}")
    assert response.status_code == 404
```
**Acceptance Criteria:**
- [ ] Returns job status with current_stage
- [ ] Calculates progress_percent based on stage
- [ ] Returns 404 for non-existent job

---

#### TASK-2.5: GET /api/v1/thoughts/{job_id} Endpoint
**Description:** Implement endpoint to retrieve agent reasoning steps.  
**Files:** `backend/app/api/v1/endpoints/thoughts.py`  
**Validation:**
```python
# Test: test_api_thoughts.py
async def test_get_thoughts(client, job_with_thoughts):
    response = await client.get(f"/api/v1/thoughts/{job_with_thoughts}")
    assert response.status_code == 200
    data = response.json()
    assert len(data["thoughts"]) > 0
    assert data["thoughts"][0]["step"] == 0
```
**Acceptance Criteria:**
- [ ] Returns thoughts ordered by step_number
- [ ] Includes tool_input and tool_output as JSON
- [ ] Returns empty list for job with no thoughts

---

#### TASK-2.6: GET /api/v1/health Endpoint
**Description:** Implement health check that verifies all dependencies.  
**Files:** `backend/app/api/v1/endpoints/health.py`  
**Validation:**
```python
# Test: test_api_health.py
async def test_health_all_healthy(client):
    response = await client.get("/api/v1/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "healthy"
    assert data["database"] == "connected"
```
**Acceptance Criteria:**
- [ ] Checks PostgreSQL connection
- [ ] Checks Redis connection (placeholder for now)
- [ ] Returns 503 if any dependency unhealthy

---

#### TASK-2.7: Rate Limiting Middleware
**Description:** Implement Redis-backed rate limiting (10 req/min per IP).  
**Files:** `backend/app/middleware/rate_limit.py`  
**Depends on:** TASK-2.8 and TASK-2.9 (requires Redis running and cache service)  
**Validation:**
```python
# Test: test_middleware_rate_limit.py
async def test_rate_limit_exceeded(client):
    # Make 11 requests rapidly
    for i in range(11):
        response = await client.post("/api/v1/analysis", json={...})
    assert response.status_code == 429
    assert "retry_after_sec" in response.json()
```
**Acceptance Criteria:**
- [ ] Counts requests per IP per minute
- [ ] Returns 429 with retry_after_sec when exceeded
- [ ] Uses Redis for distributed state

---

#### TASK-2.8: Redis Docker Setup
**Description:** Add Redis service to Docker Compose.  
**Files:** `docker-compose.yml`  
**Validation:**
```bash
docker-compose up -d redis
docker-compose exec redis redis-cli ping
# Expected: PONG
```
**Acceptance Criteria:**
- [ ] Redis 8 container starts
- [ ] Persistence enabled (appendonly)
- [ ] Memory limit set (1536MB)

---

#### TASK-2.9: Redis Connection Service
**Description:** Create async Redis client wrapper.  
**Files:** `backend/app/services/cache.py`  
**Validation:**
```python
# Test: test_services_cache.py
async def test_redis_set_get():
    cache = CacheService()
    await cache.set("test_key", "test_value", ttl=60)
    value = await cache.get("test_key")
    assert value == "test_value"
```
**Acceptance Criteria:**
- [ ] Async Redis connection
- [ ] set/get with TTL support
- [ ] Connection pooling

---

### Sprint 2 Demo

**Demo Script:**
```bash
# 1. Start services
docker-compose up -d postgres redis

# 2. Run migrations
cd backend && alembic upgrade head

# 3. Start API server
uvicorn app.main:app --reload &

# 4. Test via curl
curl -X POST http://localhost:8000/api/v1/analysis \
  -H "Content-Type: application/json" \
  -d '{"lat": 12.9172, "lon": 77.6412, "radius_m": 2500}'

# 5. Open Swagger UI
# http://localhost:8000/api/docs
```

---

## Sprint 3: Physics Engine - gRPC Service

**Goal:** Implement gRPC physics microservice with LWR shockwave model. Demoable by calling gRPC endpoints and verifying calculations.

### Tasks

#### TASK-3.1: Protocol Buffers Definition
**Description:** Define gRPC service and message types for physics calculations.  
**Files:** `physics/protos/physics.proto`  
**Validation:**
```bash
cd physics
python -m grpc_tools.protoc -I./protos --python_out=./app --grpc_python_out=./app protos/physics.proto
# Should generate physics_pb2.py and physics_pb2_grpc.py
```
**Acceptance Criteria:**
- [ ] LWRService with CalculateShockwaveBatch RPC
- [ ] BraessService with DetectParadox RPC
- [ ] Message types for requests and responses

---

#### TASK-3.2: gRPC Server Skeleton
**Description:** Create gRPC server with health checking.  
**Files:** `physics/app/server.py`  
**Validation:**
```bash
python -m app.server --port 50051 &
grpcurl -plaintext localhost:50051 list
# Expected: Lists available services
```
**Acceptance Criteria:**
- [ ] Server starts on configurable port
- [ ] Implements health checking protocol
- [ ] Graceful shutdown on SIGTERM

---

#### TASK-3.3: LWR Greenshields Model Implementation
**Description:** Implement Lighthill-Whitham-Richards model with Greenshields fundamental diagram.  
**Files:** `physics/app/lwr_model.py`  
**Validation:**
```python
# Test: test_lwr_model.py
def test_greenshields_speed_density():
    """u(k) = u_f * (1 - k/k_jam)"""
    lwr = LWRModel(u_f=60, k_jam=120)
    
    # Free flow (k=0)
    assert lwr.speed(k=0) == 60
    
    # Jam (k=k_jam)
    assert lwr.speed(k=120) == 0
    
    # Critical (k=k_jam/2)
    assert lwr.speed(k=60) == 30

def test_shockwave_speed():
    """w = (q2 - q1) / (k2 - k1)"""
    lwr = LWRModel(u_f=60, k_jam=120)
    
    # Upstream propagating shockwave
    w = lwr.shockwave_speed(k1=20, k2=80)
    assert w < 0  # Negative = upstream
    
def test_critical_threshold():
    """Shockwave < -15 km/hr indicates bottleneck"""
    lwr = LWRModel(u_f=60, k_jam=120)
    result = lwr.analyze_link(q_in=2000, q_out=1500, length_m=500)
    assert result.is_critical == (result.wave_speed < -15)
```
**Acceptance Criteria:**
- [ ] Greenshields speed-density relationship
- [ ] Flow calculation q = u * k
- [ ] Shockwave speed calculation
- [ ] Critical density at k_jam/2
- [ ] NumPy vectorized for batch processing

---

#### TASK-3.4: LWR Batch Calculation Service
**Description:** Implement gRPC service method for batch link analysis.  
**Files:** `physics/app/lwr_service.py`  
**Depends on:** TASK-3.1, TASK-3.2, TASK-3.3 (requires proto, server, and model)  
**Validation:**
```python
# Test: test_lwr_service.py
async def test_calculate_shockwave_batch():
    # Setup: Create corridor with links in database
    request = JobRequest(job_id=str(job_id))
    response = await lwr_service.CalculateShockwaveBatch(request, None)
    
    assert response.total_links_analyzed > 0
    assert len(response.critical_link_ids) >= 0
    assert response.execution_time_ms > 0
```
**Acceptance Criteria:**
- [ ] Queries corridor_links from database
- [ ] Calculates per-link shockwave metrics
- [ ] Inserts results to physics_results table
- [ ] Returns summary with critical link IDs

---

#### TASK-3.5: Braess Paradox - Network Graph Construction
**Description:** Build NetworkX graph from corridor data for equilibrium analysis.  
**Files:** `physics/app/braess_detector.py`  
**Validation:**
```python
# Test: test_braess_graph.py
def test_build_network_graph():
    detector = BraessDetector(session)
    graph = await detector.build_graph(corridor_id)
    
    assert graph.number_of_nodes() > 0
    assert graph.number_of_edges() > 0
    
    # Check edge attributes
    for u, v, data in graph.edges(data=True):
        assert "capacity" in data
        assert "free_flow_time" in data
```
**Acceptance Criteria:**
- [ ] Builds directed graph from corridor_links
- [ ] Edge attributes include capacity, free_flow_time, length
- [ ] Node attributes include junction type

---

#### TASK-3.6: Braess Paradox - BPR Cost Function
**Description:** Implement Bureau of Public Roads volume-delay function.  
**Files:** `physics/app/braess_detector.py`  
**Validation:**
```python
# Test: test_bpr_function.py
def test_bpr_cost():
    """t = t0 * (1 + alpha * (v/c)^beta)"""
    # Default: alpha=0.15, beta=4.0
    
    # No congestion (v=0)
    assert bpr_cost(t0=10, v=0, c=1000) == 10
    
    # At capacity (v=c)
    cost = bpr_cost(t0=10, v=1000, c=1000)
    assert cost == pytest.approx(10 * (1 + 0.15), rel=0.01)
    
    # Over capacity
    cost = bpr_cost(t0=10, v=2000, c=1000)
    assert cost > 10 * 2  # Significantly higher
```
**Acceptance Criteria:**
- [ ] Implements t = t0 * (1 + 0.15 * (v/c)^4)
- [ ] Handles edge cases (zero capacity, zero flow)

---

#### TASK-3.7: Braess Paradox - Frank-Wolfe Algorithm
**Description:** Implement Frank-Wolfe method for Wardrop User Equilibrium.  
**Files:** `physics/app/frank_wolfe.py`  
**Validation:**
```python
# Test: test_frank_wolfe.py
def test_frank_wolfe_convergence():
    """Algorithm converges within 50 iterations"""
    graph = create_test_network()
    demand = {("A", "D"): 1000}
    
    flows, iterations = frank_wolfe(graph, demand, max_iter=50, gap_threshold=0.01)
    
    assert iterations <= 50
    assert all(f >= 0 for f in flows.values())  # Non-negative flows

def test_braess_network():
    """Classic 4-node Braess network should show paradox"""
    # Build Braess's original network
    graph = create_braess_network()
    
    # Baseline (without paradox link)
    baseline_cost = calculate_system_cost(graph, demand)
    
    # Add the paradox-inducing link
    graph.add_edge("B", "C", ...)
    new_cost = calculate_system_cost(graph, demand)
    
    # Paradox: new cost should be HIGHER
    assert new_cost > baseline_cost
```
**Acceptance Criteria:**
- [ ] Implements all-or-nothing assignment
- [ ] Line search for step size
- [ ] Convergence check (relative gap < 0.01)
- [ ] Returns equilibrium flows

---

#### TASK-3.8: Braess Paradox Detection Service
**Description:** Implement gRPC service method for paradox detection.  
**Files:** `physics/app/braess_service.py`  
**Depends on:** TASK-3.5, TASK-3.6, TASK-3.7 (requires graph builder, BPR function, Frank-Wolfe)  
**Validation:**
```python
# Test: test_braess_service.py
async def test_detect_paradox():
    request = ParadoxRequest(
        job_id=str(job_id),
        improvement_link_id=7
    )
    response = await braess_service.DetectParadox(request, None)
    
    assert 0 <= response.paradox_risk <= 1
    assert response.recommendation in ["ABORT", "CAUTION", "PROCEED"]
    assert response.system_cost_delta_pct is not None
```
**Acceptance Criteria:**
- [ ] Runs baseline and improved scenarios
- [ ] Calculates paradox risk score
- [ ] Returns recommendation based on thresholds
- [ ] Updates physics_results with paradox_risk

---

#### TASK-3.9: Physics Engine Docker Setup
**Description:** Create Dockerfile and add to Docker Compose.  
**Files:** `physics/Dockerfile`, `docker-compose.yml`  
**Validation:**
```bash
docker-compose up -d physics
docker-compose logs physics | tail -5
# Expected: Shows gRPC server started on port 50051
```
**Acceptance Criteria:**
- [ ] Container builds successfully
- [ ] Connects to PostgreSQL
- [ ] Health check passes

---

### Sprint 3 Demo

**Demo Script:**
```bash
# 1. Start all services
docker-compose up -d

# 2. Create test corridor data
python scripts/seed_test_corridor.py

# 3. Test LWR calculation
grpcurl -plaintext -d '{"job_id": "test-job-id"}' \
  localhost:50051 physics.LWRService/CalculateShockwaveBatch

# 4. Test Braess detection
grpcurl -plaintext -d '{"job_id": "test-job-id", "improvement_link_id": 7}' \
  localhost:50051 physics.BraessService/DetectParadox

# 5. Verify results in database
psql -U axiom -c "SELECT link_id, wave_speed, paradox_risk FROM physics_results LIMIT 5;"
```

---

## Sprint 4: OSM Integration & Corridor Ingestion

**Goal:** Fetch real road networks from OpenStreetMap Overpass API, parse into NetworkX graph, and persist to PostGIS. Demoable by entering coordinates and visualizing the imported network.

### Tasks

#### TASK-4.1: Overpass API Client
**Description:** Create async HTTP client for OpenStreetMap Overpass API.  
**Files:** `backend/app/services/overpass_client.py`  
**Validation:**
```python
# Test: test_overpass_client.py
async def test_fetch_highway_network():
    client = OverpassClient()
    data = await client.fetch_highways(
        lat=12.9172, lon=77.6412, radius_m=500
    )
    
    assert "elements" in data
    assert len(data["elements"]) > 0
    # Should contain nodes and ways
    element_types = {e["type"] for e in data["elements"]}
    assert "node" in element_types
    assert "way" in element_types
```
**Acceptance Criteria:**
- [ ] Constructs Overpass QL query for highways
- [ ] Filters by highway type (primary/secondary/tertiary)
- [ ] Includes traffic signals and institutions
- [ ] Timeout handling (30s)
- [ ] Retry logic (2 attempts)

---

#### TASK-4.2: OSM Response Parser
**Description:** Parse Overpass JSON into structured Python objects.  
**Files:** `backend/app/services/osm_parser.py`  
**Validation:**
```python
# Test: test_osm_parser.py
def test_parse_ways_and_nodes():
    parser = OSMParser()
    nodes, ways = parser.parse(overpass_response)
    
    assert len(nodes) > 0
    assert len(ways) > 0
    
    # Nodes have coordinates
    for node_id, node in nodes.items():
        assert "lat" in node
        assert "lon" in node
    
    # Ways reference nodes
    for way in ways:
        assert "nodes" in way
        assert all(n in nodes for n in way["nodes"])
```
**Acceptance Criteria:**
- [ ] Extracts nodes with lat/lon
- [ ] Extracts ways with node references
- [ ] Parses highway type from tags
- [ ] Detects traffic signals

---

#### TASK-4.3: NetworkX Graph Builder
**Description:** Convert parsed OSM data to NetworkX directed graph.  
**Files:** `backend/app/services/graph_builder.py`  
**Depends on:** TASK-4.2 (requires parsed OSM data structures)  
**Validation:**
```python
# Test: test_graph_builder.py
def test_build_networkx_graph():
    builder = GraphBuilder()
    graph = builder.build(nodes, ways)
    
    assert isinstance(graph, nx.DiGraph)
    assert graph.number_of_nodes() > 0
    assert graph.number_of_edges() > 0
    
    # Edges have required attributes
    for u, v, data in graph.edges(data=True):
        assert "length_m" in data
        assert "highway_type" in data
        assert "geometry" in data  # LineString

def test_intersection_detection():
    """Nodes with degree > 2 are intersections"""
    builder = GraphBuilder()
    graph = builder.build(nodes, ways)
    junctions = builder.find_junctions(graph)
    
    for j in junctions:
        assert graph.degree(j) > 2
```
**Acceptance Criteria:**
- [ ] Creates directed graph (both directions for two-way streets)
- [ ] Calculates edge lengths using Haversine
- [ ] Detects intersection nodes
- [ ] Assigns default capacity based on highway type

---

#### TASK-4.4: Institution Detection
**Description:** Query and associate nearby institutions (schools, hospitals) with junctions.  
**Files:** `backend/app/services/osm_parser.py`  
**Validation:**
```python
# Test: test_institution_detection.py
async def test_detect_nearby_institutions():
    parser = OSMParser()
    # Overpass query includes amenity=school, hospital
    institutions = parser.find_institutions(overpass_response)
    
    # Associate with junctions within 200m
    junction_institutions = parser.associate_institutions(
        junctions, institutions, max_distance_m=200
    )
    
    for junction_id, nearby in junction_institutions.items():
        for inst in nearby:
            assert inst["distance_m"] <= 200
            assert inst["type"] in ["school", "hospital"]
```
**Acceptance Criteria:**
- [ ] Queries amenity=school, amenity=hospital
- [ ] Calculates distance to each junction
- [ ] Associates institutions within 200m
- [ ] Stores in nearby_institutions JSONB field

---

#### TASK-4.5: Corridor Persistence Service
**Description:** Save NetworkX graph to PostGIS tables.  
**Files:** `backend/app/services/corridor_service.py`  
**Depends on:** TASK-4.3, TASK-4.4 (requires graph builder and institution detection)  
**Validation:**
```python
# Test: test_corridor_service.py
async def test_persist_corridor():
    service = CorridorService(session)
    
    corridor_id = await service.persist(
        job_id=job.id,
        graph=networkx_graph,
        raw_osm=overpass_response
    )
    
    # Verify corridor created
    corridor = await session.get(Corridor, corridor_id)
    assert corridor.node_count == networkx_graph.number_of_nodes()
    assert corridor.edge_count == networkx_graph.number_of_edges()
    
    # Verify junctions and links created
    junctions = await session.execute(
        select(CorridorJunction).where(CorridorJunction.corridor_id == corridor_id)
    )
    assert junctions.scalars().all()
```
**Acceptance Criteria:**
- [ ] Creates Corridor record with metadata
- [ ] Creates CorridorJunction for each graph node
- [ ] Creates CorridorLink for each graph edge
- [ ] Stores WKT geometry for spatial fields
- [ ] Calculates bounding box

---

#### TASK-4.6: OSM Cache Service
**Description:** Cache Overpass responses in Redis to avoid repeated API calls.  
**Files:** `backend/app/services/cache.py`  
**Validation:**
```python
# Test: test_osm_cache.py
async def test_osm_cache():
    cache = CacheService()
    key = cache.osm_key(lat=12.9172, lon=77.6412, radius_m=2500)
    
    # First call - cache miss
    result1 = await cache.get_osm(key)
    assert result1 is None
    
    # Store
    await cache.set_osm(key, overpass_response, ttl=86400)
    
    # Second call - cache hit
    result2 = await cache.get_osm(key)
    assert result2 == overpass_response
```
**Acceptance Criteria:**
- [ ] Key format: osm:{lat_rounded}:{lon_rounded}:{radius}
- [ ] TTL of 24 hours
- [ ] JSON serialization/deserialization

---

#### TASK-4.7: fetch_osm_topology Agent Tool
**Description:** Implement the agent tool that orchestrates OSM fetching.  
**Files:** `backend/app/agent/tools/osm_fetch.py`  
**Depends on:** TASK-4.1 through TASK-4.6 (orchestrates all OSM components)  
**Validation:**
```python
# Test: test_tool_osm_fetch.py
async def test_fetch_osm_topology():
    tool = FetchOSMTopologyTool(session, cache, overpass_client)
    
    result = await tool.execute(
        job_id=str(job.id),
        lat=12.9172,
        lon=77.6412,
        radius_m=2500
    )
    
    assert result["node_count"] > 10
    assert result["edge_count"] > 15
    assert "corridor_id" in result
    
    # Verify persisted
    corridor = await session.get(Corridor, result["corridor_id"])
    assert corridor is not None
```
**Acceptance Criteria:**
- [ ] Checks cache first
- [ ] Fetches from Overpass if cache miss
- [ ] Parses response to NetworkX
- [ ] Persists to database
- [ ] Returns metadata summary

---

#### TASK-4.8: OSM Error Handling
**Description:** Implement comprehensive error handling for OSM operations.  
**Files:** `backend/app/services/overpass_client.py`, `backend/app/agent/tools/osm_fetch.py`  
**Validation:**
```python
# Test: test_osm_errors.py
async def test_overpass_timeout_handling():
    """Timeout should return graceful error, not crash"""
    client = OverpassClient(timeout_sec=0.001)  # Force timeout
    result = await client.fetch_highways(lat=12.9, lon=77.6, radius_m=500)
    # Should return error result, not raise exception
    
async def test_osm_empty_area_handling():
    """Empty areas should return clear message"""
    tool = FetchOSMTopologyTool(...)
    result = await tool.execute(job_id=..., lat=0, lon=0, radius_m=500)  # Ocean
    assert result["success"] is False
    assert "no road network" in result["error"].lower()

async def test_osm_invalid_response_handling():
    """Malformed JSON should be caught"""
    with mock_response(status=200, body="not json"):
        result = await client.fetch_highways(...)
        assert result is None or "error" in result
```
**Acceptance Criteria:**
- [ ] Overpass API timeout returns error result (not exception)
- [ ] Empty/ocean areas return user-friendly message
- [ ] Malformed API responses are caught and logged
- [ ] Partial failures during parsing don't crash the tool
- [ ] All errors logged with context (lat/lon, job_id)

---

### Sprint 4 Demo

**Demo Script:**
```bash
# 1. Start services
docker-compose up -d

# 2. Test OSM fetch via API
curl -X POST http://localhost:8000/api/v1/analysis \
  -H "Content-Type: application/json" \
  -d '{"lat": 12.9172, "lon": 77.6412, "radius_m": 1000}'

# 3. Visualize in database
psql -U axiom -c "
  SELECT 
    c.id, c.node_count, c.edge_count, 
    ST_AsText(c.center) as center
  FROM corridors c 
  ORDER BY c.imported_at DESC 
  LIMIT 1;
"

# 4. Export GeoJSON for visualization
psql -U axiom -c "
  SELECT json_build_object(
    'type', 'FeatureCollection',
    'features', json_agg(
      json_build_object(
        'type', 'Feature',
        'geometry', ST_AsGeoJSON(path)::json,
        'properties', json_build_object('highway_type', highway_type)
      )
    )
  )
  FROM corridor_links
  WHERE corridor_id = 'xxx';
" > corridor.geojson

# 5. View in geojson.io or similar
```

---

## Sprint 5: Agent Orchestrator & Gemini Integration

**Goal:** Implement the agent state machine that uses Gemini 2.0 function calling to orchestrate the analysis pipeline. Demoable by running a complete analysis job end-to-end.

### Tasks

#### TASK-5.1: Stage Enum Definition
**Description:** Define the 7 analysis stages as a Python enum.  
**Files:** `backend/app/agent/stages.py`  
**Validation:**
```python
# Test: test_stages.py
def test_stage_order():
    stages = list(Stage)
    assert stages[0] == Stage.INIT
    assert stages[-1] == Stage.DONE
    assert len(stages) == 8

def test_stage_progress():
    assert Stage.progress_percent(Stage.INIT) == 0
    assert Stage.progress_percent(Stage.PHYSICS_BASELINE) == 28
    assert Stage.progress_percent(Stage.DONE) == 100
```
**Acceptance Criteria:**
- [ ] INIT, OSM_FETCH, PHYSICS_BASELINE, BRAESS_ANALYSIS, GEOMETRY_DESIGN, COMPLIANCE, REPORT, DONE
- [ ] progress_percent() method for each stage
- [ ] is_terminal() method (DONE, FAILED)

---

#### TASK-5.2: Gemini Client Wrapper
**Description:** Create wrapper for google-genai SDK with function calling.  
**Files:** `backend/app/agent/gemini_client.py`  
**Validation:**
```python
# Test: test_gemini_client.py
async def test_gemini_function_call():
    client = GeminiClient(api_key=settings.gemini_api_key)
    
    # Define test tool
    tools = [{"name": "test_tool", "description": "...", "parameters": {...}}]
    
    response = await client.generate(
        system_instruction="You are a test agent.",
        messages=[{"role": "user", "content": "Call test_tool with value 42"}],
        tools=tools
    )
    
    assert response.function_call is not None
    assert response.function_call.name == "test_tool"
```
**Acceptance Criteria:**
- [ ] Uses google-genai SDK (not deprecated google-generativeai)
- [ ] Supports function calling
- [ ] Handles rate limits with retry
- [ ] Configurable model (gemini-2.0-flash)

---

#### TASK-5.3: Tool Schema Definitions
**Description:** Define JSON schemas for all 5 agent tools.  
**Files:** `backend/app/agent/tool_schemas.py`  
**Validation:**
```python
# Test: test_tool_schemas.py
def test_tool_schemas_valid():
    for schema in TOOL_SCHEMAS:
        assert "name" in schema
        assert "description" in schema
        assert "parameters" in schema
        
        # Validate against JSON Schema spec
        jsonschema.validate(schema["parameters"], JSON_SCHEMA_DRAFT)
```
**Acceptance Criteria:**
- [ ] fetch_osm_topology schema
- [ ] calculate_lwr_shockwaves schema
- [ ] detect_braess_paradox schema
- [ ] generate_geometry_svg schema
- [ ] verify_irc_compliance schema

---

#### TASK-5.4: Tool Router
**Description:** Route Gemini function calls to corresponding tool implementations.  
**Files:** `backend/app/agent/tool_router.py`  
**Depends on:** TASK-5.3 (requires tool schemas for validation)  
**Validation:**
```python
# Test: test_tool_router.py
async def test_route_tool_call():
    router = ToolRouter(session, cache, physics_client)
    
    result = await router.execute(
        tool_name="calculate_lwr_shockwaves",
        tool_input={"job_id": str(job.id)}
    )
    
    assert "critical_link_ids" in result
```
**Acceptance Criteria:**
- [ ] Maps tool names to implementations
- [ ] Validates tool input against schema
- [ ] Returns serializable result
- [ ] Handles tool execution errors

---

#### TASK-5.5: Thought Persistence
**Description:** Log each agent step to database and publish via Redis.  
**Files:** `backend/app/agent/thought_logger.py`  
**Validation:**
```python
# Test: test_thought_logger.py
async def test_log_thought():
    logger = ThoughtLogger(session, redis)
    
    await logger.log(
        job_id=job.id,
        step_number=1,
        stage=Stage.OSM_FETCH,
        thought_text="Fetching OSM data...",
        tool_name="fetch_osm_topology",
        tool_input={"lat": 12.9, "lon": 77.6},
        tool_output={"node_count": 45},
        execution_time_ms=14000
    )
    
    # Verify in database
    thought = await session.execute(
        select(AgentThought).where(AgentThought.job_id == job.id)
    )
    assert thought.scalar_one().thought_text == "Fetching OSM data..."
    
    # Verify Redis publish called
    assert redis.publish.called_with(f"ws:job:{job.id}", ...)
```
**Acceptance Criteria:**
- [ ] Inserts AgentThought record
- [ ] Publishes to Redis channel ws:job:{job_id}
- [ ] Captures execution time

---

#### TASK-5.6: Orchestrator State Machine
**Description:** Main agent loop that executes stages in sequence.  
**Files:** `backend/app/agent/orchestrator.py`  
**Depends on:** TASK-5.1 through TASK-5.5 (requires stages, Gemini client, schemas, router, logger)  
**Validation:**
```python
# Test: test_orchestrator.py
async def test_orchestrator_full_run(mock_gemini, mock_physics):
    orchestrator = Orchestrator(...)
    
    await orchestrator.run(job_id)
    
    # Verify all stages executed
    job = await session.get(AnalysisJob, job_id)
    assert job.status == "completed"
    
    thoughts = await session.execute(
        select(AgentThought).where(AgentThought.job_id == job_id)
    )
    stages_executed = {t.stage for t in thoughts.scalars()}
    assert Stage.INIT.name in stages_executed
    assert Stage.DONE.name in stages_executed

async def test_orchestrator_error_handling():
    """Job should fail gracefully on error"""
    orchestrator = Orchestrator(...)
    
    # Inject failure
    mock_physics.CalculateShockwaveBatch.side_effect = Exception("gRPC timeout")
    
    await orchestrator.run(job_id)
    
    job = await session.get(AnalysisJob, job_id)
    assert job.status == "failed"
    assert "gRPC timeout" in job.error_message
```
**Acceptance Criteria:**
- [ ] Executes stages in order
- [ ] Calls Gemini for each stage
- [ ] Routes function calls to tools
- [ ] Logs thoughts for each step
- [ ] Updates job status on completion/failure
- [ ] Self-correction: switches strategy if Braess risk > 0.7

---

#### TASK-5.7: gRPC Physics Client
**Description:** Async gRPC client for physics engine from API service.  
**Files:** `backend/app/agent/tools/physics_client.py`  
**Validation:**
```python
# Test: test_physics_client.py
async def test_grpc_lwr_call():
    client = PhysicsClient(settings.physics_grpc_url)
    
    response = await client.calculate_lwr(job_id)
    
    assert response.total_links_analyzed > 0
    assert isinstance(response.critical_link_ids, list)
```
**Acceptance Criteria:**
- [ ] Async gRPC channel
- [ ] Timeout configuration (90s for Braess)
- [ ] Connection retry logic
- [ ] Proper channel cleanup

---

#### TASK-5.8: Background Task Integration
**Description:** Queue agent execution as FastAPI BackgroundTask.  
**Files:** `backend/app/api/v1/endpoints/analysis.py`  
**Depends on:** TASK-5.6 (requires orchestrator to execute)  
**Validation:**
```python
# Test: test_background_task.py
async def test_analysis_triggers_background_task(client, mock_orchestrator):
    response = await client.post("/api/v1/analysis", json={...})
    
    assert response.status_code == 202
    
    # Wait briefly for background task to start
    await asyncio.sleep(0.1)
    
    assert mock_orchestrator.run.called
```
**Acceptance Criteria:**
- [ ] BackgroundTask starts agent after response sent
- [ ] Job status updated to "running" when agent starts
- [ ] Error in background task doesn't crash server

---

#### TASK-5.9: Agent Error Recovery
**Description:** Implement error recovery and retry logic in the orchestrator.  
**Files:** `backend/app/agent/orchestrator.py`, `backend/app/agent/tool_router.py`  
**Depends on:** TASK-5.6 (enhances orchestrator)  
**Validation:**
```python
# Test: test_agent_errors.py
async def test_tool_failure_marks_job_failed():
    """Tool failure should mark job as failed with error message"""
    mock_router.execute.side_effect = Exception("gRPC timeout")
    
    await orchestrator.run(job_id)
    
    job = await session.get(AnalysisJob, job_id)
    assert job.status == "failed"
    assert "gRPC timeout" in job.error_message

async def test_gemini_rate_limit_retry():
    """Gemini rate limits should trigger retry with backoff"""
    mock_gemini.generate.side_effect = [RateLimitError(), valid_response]
    
    response = await gemini_client.generate(...)
    assert response.function_call is not None  # Succeeded on retry

async def test_partial_progress_preserved():
    """Failure mid-pipeline should preserve completed stages"""
    # Complete OSM_FETCH, fail on PHYSICS_BASELINE
    mock_router.execute.side_effect = [osm_result, Exception("Physics failed")]
    
    await orchestrator.run(job_id)
    
    thoughts = await get_thoughts(job_id)
    assert any(t.stage == "OSM_FETCH" for t in thoughts)  # Preserved
```
**Acceptance Criteria:**
- [ ] Tool failures mark job as failed with error message
- [ ] Gemini rate limits trigger exponential backoff (max 3 retries)
- [ ] Partial progress (completed stages) is preserved on failure
- [ ] Error thoughts are logged for debugging
- [ ] Job status update is atomic (no partial state)

---

### Sprint 5 Demo

**Demo Script:**
```bash
# 1. Start all services
docker-compose up -d

# 2. Set Gemini API key
export GEMINI_API_KEY=your_key_here

# 3. Start analysis
JOB_ID=$(curl -s -X POST http://localhost:8000/api/v1/analysis \
  -H "Content-Type: application/json" \
  -d '{"lat": 12.9172, "lon": 77.6412, "radius_m": 1500}' | jq -r '.job_id')

echo "Job ID: $JOB_ID"

# 4. Monitor progress
watch -n 2 "curl -s http://localhost:8000/api/v1/analysis/$JOB_ID | jq"

# 5. View agent thoughts
curl -s http://localhost:8000/api/v1/thoughts/$JOB_ID | jq '.thoughts[] | {step, stage, text}'
```

---

## Sprint 6: Geometry & Compliance Tools

**Goal:** Implement geometric SVG generation and IRC compliance verification. Demoable by generating junction redesign visualizations.

### Tasks

#### TASK-6.1: SVG Generator Base
**Description:** Create base class for parametric SVG generation.  
**Files:** `backend/app/services/svg_generator.py`  
**Validation:**
```python
# Test: test_svg_generator.py
def test_svg_base():
    svg = SVGGenerator(width=800, height=600)
    svg.add_line(x1=0, y1=0, x2=100, y2=100, stroke="black")
    svg.add_circle(cx=50, cy=50, r=10, fill="red")
    
    output = svg.render()
    assert output.startswith("<svg")
    assert "</svg>" in output
    assert 'line' in output
    assert 'circle' in output
```
**Acceptance Criteria:**
- [ ] SVG with configurable dimensions
- [ ] Methods for line, circle, arc, path, text
- [ ] Stroke and fill styling
- [ ] Returns valid SVG string

---

#### TASK-6.2: DDI (Diverging Diamond) Generator
**Description:** Generate Diverging Diamond Interchange layout.  
**Files:** `backend/app/services/geometry/ddi_generator.py`  
**Validation:**
```python
# Test: test_ddi_generator.py
def test_generate_ddi():
    gen = DDIGenerator()
    svg = gen.generate(
        lane_count=4,
        crossing_angle=30,
        weaving_length_m=200
    )
    
    assert "<svg" in svg
    # Should contain lane markings, crossover points
    assert "lane" in svg.lower() or "path" in svg
```
**Acceptance Criteria:**
- [ ] Parametric based on lane count
- [ ] Configurable crossing angle
- [ ] Weaving section length
- [ ] Lane markings and labels

---

#### TASK-6.3: Turbo Roundabout Generator
**Description:** Generate Turbo Roundabout layout with spiral lanes.  
**Files:** `backend/app/services/geometry/turbo_generator.py`  
**Validation:**
```python
# Test: test_turbo_generator.py
def test_generate_turbo():
    gen = TurboRoundaboutGenerator()
    svg = gen.generate(
        inner_radius_m=25,
        lane_width_m=3.5,
        entry_count=4
    )
    
    assert "<svg" in svg
    # Should have spiral lanes
    assert "path" in svg  # Spirals use path elements
```
**Acceptance Criteria:**
- [ ] Spiral lane geometry
- [ ] Configurable radii
- [ ] Entry/exit lanes
- [ ] Splitter islands

---

#### TASK-6.4: Signal Optimization Diagram Generator
**Description:** Generate signal phasing diagram.  
**Files:** `backend/app/services/geometry/signal_generator.py`  
**Validation:**
```python
# Test: test_signal_generator.py
def test_generate_signal_diagram():
    gen = SignalDiagramGenerator()
    svg = gen.generate(
        phases=[
            {"name": "Phase 1", "duration_sec": 30, "movements": ["N-S", "S-N"]},
            {"name": "Phase 2", "duration_sec": 25, "movements": ["E-W", "W-E"]},
        ],
        cycle_time_sec=90
    )
    
    assert "<svg" in svg
    assert "Phase 1" in svg
```
**Acceptance Criteria:**
- [ ] Phase timing diagram
- [ ] Movement arrows
- [ ] Cycle time annotation

---

#### TASK-6.5: generate_geometry_svg Agent Tool
**Description:** Implement the agent tool for geometry generation.  
**Files:** `backend/app/agent/tools/geometry.py`  
**Depends on:** TASK-6.1 through TASK-6.4 (requires all geometry generators)  
**Validation:**
```python
# Test: test_tool_geometry.py
async def test_generate_geometry():
    tool = GenerateGeometryTool(session)
    
    result = await tool.execute(
        job_id=str(job.id),
        design_type="DDI"
    )
    
    assert "svg_count" in result
    assert result["svg_count"] > 0
    
    # Verify stored in database
    report = await session.execute(
        select(GeneratedReport).where(GeneratedReport.job_id == job.id)
    )
    assert report.scalar_one().geometry_svgs is not None
```
**Acceptance Criteria:**
- [ ] Routes to correct generator based on design_type
- [ ] Generates for critical junctions
- [ ] Stores in generated_reports.geometry_svgs
- [ ] Returns count of SVGs generated

---

#### TASK-6.6: IRC:106 Compliance Rules
**Description:** Implement Indian Roads Congress standard checks.  
**Files:** `backend/app/services/compliance/irc106.py`  
**Validation:**
```python
# Test: test_irc106_rules.py
def test_lane_width_check():
    checker = IRC106Checker()
    
    # Valid
    result = checker.check_lane_width(lane_width_m=3.5, highway_type="primary")
    assert result.passed == True
    
    # Invalid
    result = checker.check_lane_width(lane_width_m=2.8, highway_type="primary")
    assert result.passed == False
    assert "3.5m minimum" in result.message

def test_weaving_length_check():
    checker = IRC106Checker()
    
    # Valid
    result = checker.check_weaving_length(length_m=180, capacity_vph=3500)
    assert result.passed == True
    
    # Invalid (>3000 vph requires >150m)
    result = checker.check_weaving_length(length_m=100, capacity_vph=3500)
    assert result.passed == False
```
**Acceptance Criteria:**
- [ ] Lane width >= 3.5m for arterials
- [ ] Weaving length >= 150m for capacity > 3000 vph
- [ ] Corner radii checks
- [ ] Returns CheckResult with passed/failed and message

---

#### TASK-6.7: IRC:119 Signal Timing Rules
**Description:** Implement signal timing compliance checks.  
**Files:** `backend/app/services/compliance/irc119.py`  
**Validation:**
```python
# Test: test_irc119_rules.py
def test_cycle_time_check():
    checker = IRC119Checker()
    
    # Optimal range
    result = checker.check_cycle_time(cycle_time_sec=90)
    assert result.passed == True
    
    # Too short
    result = checker.check_cycle_time(cycle_time_sec=45)
    assert result.passed == False
    assert "60-120 seconds" in result.message
```
**Acceptance Criteria:**
- [ ] Cycle time 60-120 seconds
- [ ] Minimum green time per phase
- [ ] Amber/all-red clearance

---

#### TASK-6.8: Compliance Scoring Service
**Description:** Aggregate compliance checks and calculate score.  
**Files:** `backend/app/services/compliance/scoring.py`  
**Validation:**
```python
# Test: test_compliance_scoring.py
async def test_calculate_compliance_score():
    scorer = ComplianceScorer(session)
    
    result = await scorer.calculate(job_id, standards=["IRC:106", "IRC:119"])
    
    assert 0 <= result.score <= 100
    assert isinstance(result.violations, list)
    
    # Score decreases with violations
    assert result.score == 100 - (2 * len(result.violations))
```
**Acceptance Criteria:**
- [ ] Runs all applicable checks
- [ ] -2 points per violation
- [ ] Returns score and violations list
- [ ] Violations include severity and remediation

---

#### TASK-6.9: verify_irc_compliance Agent Tool
**Description:** Implement the agent tool for compliance verification.  
**Files:** `backend/app/agent/tools/compliance.py`  
**Depends on:** TASK-6.6 through TASK-6.8 (requires IRC checkers and scoring)  
**Validation:**
```python
# Test: test_tool_compliance.py
async def test_verify_compliance():
    tool = VerifyComplianceTool(session)
    
    result = await tool.execute(
        job_id=str(job.id),
        standards=["IRC:106", "IRC:119"]
    )
    
    assert "compliance_score" in result
    assert "violation_count" in result
```
**Acceptance Criteria:**
- [ ] Runs compliance scorer
- [ ] Updates generated_reports with score
- [ ] Returns score and violation summary

---

#### TASK-6.10: Geometry & Compliance Error Handling
**Description:** Handle edge cases in geometry generation and compliance checking.  
**Files:** `backend/app/agent/tools/geometry.py`, `backend/app/agent/tools/compliance.py`  
**Validation:**
```python
# Test: test_geometry_errors.py
def test_insufficient_data_for_geometry():
    """Missing junction data should return error, not crash"""
    tool = GenerateGeometryTool(session)
    result = await tool.execute(job_id=..., design_type="DDI", junction_ids=[9999])
    assert result["success"] is False
    assert "junction not found" in result["error"].lower()

def test_invalid_design_type_handling():
    """Invalid design type should return clear error"""
    result = await tool.execute(job_id=..., design_type="INVALID")
    assert result["success"] is False
    assert "design_type" in result["error"]

# Test: test_compliance_errors.py
def test_missing_corridor_data():
    """Compliance check without corridor data should fail gracefully"""
    result = await compliance_tool.execute(job_id=new_job_id)
    assert result["success"] is False
    assert "corridor" in result["error"].lower()
```
**Acceptance Criteria:**
- [ ] Missing junction data returns error result (not exception)
- [ ] Invalid design types are caught at validation
- [ ] Compliance check without corridor data fails gracefully
- [ ] SVG generation errors don't crash the tool
- [ ] Partial results returned when possible (some junctions succeed)

---

### Sprint 6 Demo

**Demo Script:**
```bash
# 1. Run analysis with geometry generation
curl -X POST http://localhost:8000/api/v1/analysis \
  -d '{"lat": 12.9172, "lon": 77.6412, "radius_m": 1500}'

# 2. Wait for completion, then get results
curl http://localhost:8000/api/v1/results/$JOB_ID | jq '.geometry_svgs'

# 3. View SVG in browser
# Extract SVG and open in browser

# 4. Check compliance score
curl http://localhost:8000/api/v1/results/$JOB_ID | jq '{score: .compliance_score, violations: .recommendations}'
```

---

## Sprint 7: Report Generation & Results API

**Goal:** Generate PDF reports and complete the results API. Demoable by downloading a professional PDF report.

### Tasks

#### TASK-7.1: Jinja2 HTML Template
**Description:** Create HTML template for PDF report.  
**Files:** `backend/app/templates/report.html`  
**Validation:**
```python
# Test: test_report_template.py
def test_render_template():
    template = jinja_env.get_template("report.html")
    html = template.render(
        job_id="test-id",
        summary="Test summary",
        critical_links=[...],
        compliance_score=87
    )
    
    assert "test-id" in html
    assert "Test summary" in html
    assert "87" in html
```
**Acceptance Criteria:**
- [ ] Executive summary section
- [ ] Critical links table
- [ ] Braess analysis section (conditional)
- [ ] Embedded SVG geometry
- [ ] Compliance matrix
- [ ] Professional styling

---

#### TASK-7.2: WeasyPrint PDF Renderer
**Description:** Convert HTML to PDF using WeasyPrint.  
**Files:** `backend/app/services/pdf_generator.py`  
**Validation:**
```python
# Test: test_pdf_generator.py
async def test_generate_pdf():
    generator = PDFGenerator(template_dir="templates")
    
    pdf_bytes = await generator.generate(
        template="report.html",
        context={...}
    )
    
    # Verify it's a valid PDF
    assert pdf_bytes.startswith(b"%PDF")
    assert len(pdf_bytes) > 1000
```
**Acceptance Criteria:**
- [ ] Renders HTML to PDF
- [ ] Proper page sizing (A4)
- [ ] Handles embedded SVGs
- [ ] Returns bytes

---

#### TASK-7.3: Report Storage Service
**Description:** Save PDF to filesystem and record path in database.  
**Files:** `backend/app/services/report_storage.py`  
**Validation:**
```python
# Test: test_report_storage.py
async def test_store_report():
    storage = ReportStorage(base_dir=settings.reports_dir)
    
    path = await storage.save(
        job_id=job.id,
        pdf_bytes=pdf_data
    )
    
    assert path.endswith(".pdf")
    assert os.path.exists(path)
    
    # Verify database updated
    report = await session.get(GeneratedReport, ...)
    assert report.pdf_path == path
```
**Acceptance Criteria:**
- [ ] Saves to /var/lib/axiom/reports/{job_id}.pdf
- [ ] Updates generated_reports.pdf_path
- [ ] Calculates and stores file_size_kb

---

#### TASK-7.4: Report Generation Agent Step
**Description:** Integrate report generation into agent pipeline (Stage 6: REPORT).  
**Files:** `backend/app/agent/orchestrator.py`  
**Depends on:** TASK-7.1 through TASK-7.3 (requires template, PDF renderer, storage)  
**Validation:**
```python
# Test: test_report_stage.py
async def test_report_stage_generates_pdf():
    orchestrator = Orchestrator(...)
    
    # Run through to REPORT stage
    await orchestrator.run_stage(Stage.REPORT, job_id)
    
    report = await session.execute(
        select(GeneratedReport).where(GeneratedReport.job_id == job_id)
    )
    assert report.scalar_one().pdf_path is not None
```
**Acceptance Criteria:**
- [ ] Gathers all data from previous stages
- [ ] Renders HTML with Jinja2
- [ ] Generates PDF with WeasyPrint
- [ ] Stores PDF and updates database

---

#### TASK-7.5: GET /api/v1/results/{job_id} Implementation
**Description:** Complete the results endpoint with all data.  
**Files:** `backend/app/api/v1/endpoints/results.py`  
**Validation:**
```python
# Test: test_api_results.py
async def test_get_results_complete(client, completed_job):
    response = await client.get(f"/api/v1/results/{completed_job}")
    
    assert response.status_code == 200
    data = response.json()
    
    assert "summary" in data
    assert "compliance_score" in data
    assert "critical_links" in data
    assert "pdf_url" in data
    assert len(data["critical_links"]) > 0
    
    # GeoJSON in critical links
    for link in data["critical_links"]:
        assert "geojson" in link
        assert link["geojson"]["type"] == "LineString"
```
**Acceptance Criteria:**
- [ ] Returns 404 if job not completed
- [ ] Includes all result fields per schema
- [ ] Critical links have GeoJSON geometry
- [ ] pdf_url points to valid file

---

#### TASK-7.6: Static File Serving for Reports
**Description:** Serve PDF reports via nginx or FastAPI.  
**Files:** `nginx/nginx.conf`, `backend/app/main.py`  
**Validation:**
```bash
# Test via curl
curl -I http://localhost/static/reports/test-job-id.pdf
# Expected: 200 OK, Content-Type: application/pdf
```
**Acceptance Criteria:**
- [ ] PDFs accessible at /static/reports/{job_id}.pdf
- [ ] Proper Content-Type header
- [ ] Content-Disposition for download

---

#### TASK-7.7: Report Generation Error Handling
**Description:** Handle errors during PDF generation and storage.  
**Files:** `backend/app/services/pdf_generator.py`, `backend/app/services/report_storage.py`  
**Validation:**
```python
# Test: test_report_errors.py
async def test_pdf_generation_failure():
    """WeasyPrint failure should return error, not crash"""
    with patch('weasyprint.HTML') as mock_html:
        mock_html.side_effect = Exception("Font not found")
        
        result = await pdf_generator.generate(template="report.html", context={...})
        assert result is None or isinstance(result, ErrorResult)

async def test_storage_permission_denied():
    """Storage permission errors should be caught"""
    with patch('builtins.open', side_effect=PermissionError):
        result = await storage.save(job_id=..., pdf_bytes=b"...")
        assert result["success"] is False
        assert "permission" in result["error"].lower()

async def test_report_without_required_data():
    """Report generation without compliance data should handle gracefully"""
    result = await generate_report(job_id=incomplete_job_id)
    # Should either fail gracefully or generate partial report
```
**Acceptance Criteria:**
- [ ] WeasyPrint failures return error (not exception)
- [ ] Storage permission errors are caught and logged
- [ ] Missing template variables use defaults or fail gracefully
- [ ] Disk full errors are caught and reported
- [ ] Partial report generation when some data missing (with warnings)

---

### Sprint 7 Demo

**Demo Script:**
```bash
# 1. Complete an analysis
JOB_ID=$(curl -s -X POST http://localhost:8000/api/v1/analysis \
  -d '{"lat": 12.9172, "lon": 77.6412, "radius_m": 1500}' | jq -r '.job_id')

# 2. Wait for completion
while true; do
  STATUS=$(curl -s http://localhost:8000/api/v1/analysis/$JOB_ID | jq -r '.status')
  echo "Status: $STATUS"
  [ "$STATUS" = "completed" ] && break
  sleep 5
done

# 3. Get results
curl -s http://localhost:8000/api/v1/results/$JOB_ID | jq

# 4. Download PDF
PDF_URL=$(curl -s http://localhost:8000/api/v1/results/$JOB_ID | jq -r '.pdf_url')
curl -o report.pdf "http://localhost:8000$PDF_URL"

# 5. Open PDF
start report.pdf  # Windows
# open report.pdf  # macOS
```

---

## Sprint 8: WebSocket & Real-time Updates

**Goal:** Implement real-time progress streaming via WebSocket. Demoable by watching agent progress live in browser.

### Tasks

#### TASK-8.1: Redis Pub/Sub Service
**Description:** Create pub/sub wrapper for WebSocket broadcasting.  
**Files:** `backend/app/services/pubsub.py`  
**Validation:**
```python
# Test: test_pubsub.py
async def test_pubsub():
    pubsub = PubSubService(redis)
    
    received = []
    async def handler(message):
        received.append(message)
    
    await pubsub.subscribe("test:channel", handler)
    await pubsub.publish("test:channel", {"data": "test"})
    
    await asyncio.sleep(0.1)
    assert len(received) == 1
    assert received[0]["data"] == "test"
```
**Acceptance Criteria:**
- [ ] Async subscribe/unsubscribe
- [ ] JSON message serialization
- [ ] Multiple subscribers per channel

---

#### TASK-8.2: WebSocket Manager
**Description:** Manage WebSocket connections and message routing.  
**Files:** `backend/app/services/websocket_manager.py`  
**Validation:**
```python
# Test: test_websocket_manager.py
async def test_websocket_manager():
    manager = WebSocketManager()
    
    # Mock WebSocket
    mock_ws = AsyncMock()
    
    await manager.connect(job_id, mock_ws)
    assert manager.is_connected(job_id)
    
    await manager.broadcast(job_id, {"type": "thought", "text": "test"})
    mock_ws.send_json.assert_called_once()
    
    await manager.disconnect(job_id, mock_ws)
    assert not manager.is_connected(job_id)
```
**Acceptance Criteria:**
- [ ] Track connections per job_id
- [ ] Multiple connections per job
- [ ] Broadcast to all connections
- [ ] Clean disconnect handling

---

#### TASK-8.3: WebSocket Endpoint Implementation
**Description:** Complete the WebSocket endpoint with Redis subscription.  
**Files:** `backend/app/api/v1/endpoints/websocket.py`  
**Depends on:** TASK-8.1 and TASK-8.2 (requires pub/sub and manager services)  
**Validation:**
```python
# Test: test_websocket_endpoint.py
async def test_websocket_receives_thoughts(client, job_id):
    async with client.websocket_connect(f"/api/v1/ws/{job_id}") as ws:
        # Simulate thought publication
        await redis.publish(f"ws:job:{job_id}", json.dumps({
            "type": "thought",
            "step": 1,
            "text": "Test thought"
        }))
        
        message = await asyncio.wait_for(ws.receive_json(), timeout=5)
        assert message["type"] == "thought"
        assert message["text"] == "Test thought"
```
**Acceptance Criteria:**
- [ ] Subscribes to Redis channel on connect
- [ ] Forwards messages to WebSocket client
- [ ] Unsubscribes on disconnect
- [ ] Handles job completion (close code 1000)

---

#### TASK-8.4: Integrate Thought Publishing
**Description:** Publish thoughts to Redis in ThoughtLogger.  
**Files:** `backend/app/agent/thought_logger.py`  
**Validation:**
```python
# Test: test_thought_publishing.py
async def test_thought_published_to_redis(mock_redis):
    logger = ThoughtLogger(session, mock_redis)
    
    await logger.log(
        job_id=job.id,
        step_number=1,
        stage=Stage.OSM_FETCH,
        thought_text="Test thought",
        ...
    )
    
    mock_redis.publish.assert_called_once()
    call_args = mock_redis.publish.call_args
    assert call_args[0][0] == f"ws:job:{job.id}"
```
**Acceptance Criteria:**
- [ ] Every thought triggers Redis publish
- [ ] Message includes type, step, stage, text, timestamp
- [ ] Publication doesn't block agent execution

---

#### TASK-8.5: WebSocket Error Handling
**Description:** Handle WebSocket connection errors and Redis failures.  
**Files:** `backend/app/api/v1/endpoints/websocket.py`, `backend/app/services/websocket_manager.py`  
**Validation:**
```python
# Test: test_websocket_errors.py
async def test_redis_connection_lost():
    """Redis disconnect should not crash WebSocket connections"""
    async with client.websocket_connect(f"/api/v1/ws/{job_id}") as ws:
        # Simulate Redis going down
        mock_redis.subscribe.side_effect = ConnectionError()
        
        # WebSocket should send error message and close gracefully
        message = await ws.receive_json()
        assert message["type"] == "error"
        assert "redis" in message["message"].lower()

async def test_invalid_job_id_connection():
    """Connecting to non-existent job should return error"""
    fake_id = "00000000-0000-0000-0000-000000000000"
    async with client.websocket_connect(f"/api/v1/ws/{fake_id}") as ws:
        message = await ws.receive_json()
        assert message["type"] == "error"

async def test_client_disconnect_cleanup():
    """Client disconnect should clean up subscriptions"""
    async with client.websocket_connect(f"/api/v1/ws/{job_id}") as ws:
        pass  # Disconnect immediately
    
    # Subscription should be cleaned up
    assert not manager.is_connected(job_id)
```
**Acceptance Criteria:**
- [ ] Redis connection loss sends error message (not crash)
- [ ] Invalid job_id returns error on connect
- [ ] Client disconnect triggers proper cleanup
- [ ] Heartbeat/ping keeps connections alive
- [ ] Reconnection advice sent on recoverable errors

---

### Sprint 8 Demo

**Demo Script:**
```bash
# 1. Start analysis and get job ID
JOB_ID=$(curl -s -X POST http://localhost:8000/api/v1/analysis \
  -d '{"lat": 12.9172, "lon": 77.6412, "radius_m": 1500}' | jq -r '.job_id')

# 2. Connect via WebSocket (using wscat or websocat)
wscat -c "ws://localhost:8000/api/v1/ws/$JOB_ID"

# 3. Watch real-time progress
# Messages will appear as agent executes each stage
```

---

## Sprint 9: Frontend - Web UI

**Goal:** Build responsive web frontend with Leaflet map and real-time timeline. Demoable as complete user experience.

### Tasks

#### TASK-9.1: HTML Structure
**Description:** Create main page layout with form, map, and timeline sections.  
**Files:** `frontend/index.html`  
**Validation:**
```javascript
// Test: tests/e2e/test_html_structure.spec.ts (Playwright)
test('page has all required sections', async ({ page }) => {
  await page.goto('/');
  
  // Header
  await expect(page.locator('header')).toBeVisible();
  await expect(page.locator('header')).toContainText('AXIOM');
  
  // Form
  await expect(page.locator('input[name="lat"]')).toBeVisible();
  await expect(page.locator('input[name="lon"]')).toBeVisible();
  await expect(page.locator('input[name="radius"]')).toBeVisible();
  await expect(page.locator('button[type="submit"]')).toBeVisible();
  
  // Map container
  await expect(page.locator('#map')).toBeVisible();
  
  // Timeline
  await expect(page.locator('#timeline')).toBeVisible();
  
  // Results (hidden initially)
  await expect(page.locator('#results')).toBeHidden();
});
```
**Acceptance Criteria:**
- [ ] Header with logo/title
- [ ] Input form (lat, lon, radius)
- [ ] Map container (Leaflet)
- [ ] Agent timeline panel
- [ ] Results section (hidden initially)

---

#### TASK-9.2: CSS Styling
**Description:** Professional dark theme with responsive layout.  
**Files:** `frontend/css/styles.css`  
**Validation:**
```javascript
// Test: tests/e2e/test_styling.spec.ts (Playwright)
test('dark theme applied', async ({ page }) => {
  await page.goto('/');
  
  const body = page.locator('body');
  const bgColor = await body.evaluate(el => 
    getComputedStyle(el).backgroundColor
  );
  // Dark theme should have dark background
  expect(bgColor).toMatch(/rgb\((\d+), (\d+), (\d+)\)/);
  const [, r, g, b] = bgColor.match(/rgb\((\d+), (\d+), (\d+)\)/)!;
  expect(parseInt(r) + parseInt(g) + parseInt(b)).toBeLessThan(200);
});

test('responsive layout on mobile', async ({ page }) => {
  await page.setViewportSize({ width: 375, height: 667 });
  await page.goto('/');
  
  // Form should stack vertically
  const form = page.locator('form');
  await expect(form).toBeVisible();
  
  // Map should be full width
  const map = page.locator('#map');
  const mapBox = await map.boundingBox();
  expect(mapBox!.width).toBeGreaterThan(350);
});

test('loading animation exists', async ({ page }) => {
  await page.goto('/');
  
  // Trigger loading state
  await page.locator('input[name="lat"]').fill('12.9172');
  await page.locator('input[name="lon"]').fill('77.6412');
  await page.locator('button[type="submit"]').click();
  
  // Loading indicator should appear
  await expect(page.locator('.loading, .spinner, [data-loading]')).toBeVisible();
});
```
**Acceptance Criteria:**
- [ ] Dark theme color scheme
- [ ] Responsive grid layout
- [ ] Stage indicators with colors
- [ ] Loading animations
- [ ] Print-friendly styles

---

#### TASK-9.3: Leaflet Map Integration
**Description:** Initialize interactive map with zoom controls.  
**Files:** `frontend/js/map.js`  
**Validation:**
```javascript
// Test: tests/e2e/test_map.spec.ts (Playwright)
test('map initializes with correct center', async ({ page }) => {
  await page.goto('/');
  
  // Wait for map tiles to load
  await page.waitForSelector('.leaflet-tile-loaded');
  
  // Get map center via exposed function
  const center = await page.evaluate(() => window.map.getCenter());
  expect(center.lat).toBeCloseTo(20.5937, 0);  // India center
  expect(center.lng).toBeCloseTo(78.9629, 0);
});

test('click on map sets location', async ({ page }) => {
  await page.goto('/');
  await page.waitForSelector('.leaflet-tile-loaded');
  
  // Click on map
  await page.locator('#map').click({ position: { x: 200, y: 200 } });
  
  // Form inputs should be populated
  const lat = await page.locator('input[name="lat"]').inputValue();
  const lon = await page.locator('input[name="lon"]').inputValue();
  expect(parseFloat(lat)).not.toBe(0);
  expect(parseFloat(lon)).not.toBe(0);
});

test('zoom controls visible and functional', async ({ page }) => {
  await page.goto('/');
  
  // Zoom controls exist
  await expect(page.locator('.leaflet-control-zoom-in')).toBeVisible();
  await expect(page.locator('.leaflet-control-zoom-out')).toBeVisible();
  
  // Zoom in works
  const initialZoom = await page.evaluate(() => window.map.getZoom());
  await page.locator('.leaflet-control-zoom-in').click();
  const newZoom = await page.evaluate(() => window.map.getZoom());
  expect(newZoom).toBeGreaterThan(initialZoom);
});
```
**Acceptance Criteria:**
- [ ] Map centered on India by default
- [ ] Click to set analysis location
- [ ] Zoom controls
- [ ] OpenStreetMap tile layer

---

#### TASK-9.4: Form Submission Handler
**Description:** Submit analysis request and track job.  
**Files:** `frontend/js/app.js`  
**Validation:**
```javascript
// Test: tests/e2e/test_form_submission.spec.ts (Playwright)
test('form validates required fields', async ({ page }) => {
  await page.goto('/');
  
  // Submit empty form
  await page.locator('button[type="submit"]').click();
  
  // Should show validation errors
  await expect(page.locator('.error, [data-error]')).toBeVisible();
});

test('form submits and receives job_id', async ({ page }) => {
  await page.goto('/');
  
  // Fill valid data
  await page.locator('input[name="lat"]').fill('12.9172');
  await page.locator('input[name="lon"]').fill('77.6412');
  await page.locator('input[name="radius"]').fill('2500');
  
  // Intercept API call
  const responsePromise = page.waitForResponse(
    resp => resp.url().includes('/api/v1/analysis') && resp.status() === 202
  );
  
  await page.locator('button[type="submit"]').click();
  
  const response = await responsePromise;
  const data = await response.json();
  expect(data.job_id).toBeDefined();
});

test('loading state shown during submission', async ({ page }) => {
  await page.goto('/');
  
  await page.locator('input[name="lat"]').fill('12.9172');
  await page.locator('input[name="lon"]').fill('77.6412');
  
  // Mock slow API
  await page.route('**/api/v1/analysis', async route => {
    await new Promise(r => setTimeout(r, 1000));
    await route.fulfill({ status: 202, json: { job_id: 'test' } });
  });
  
  await page.locator('button[type="submit"]').click();
  
  // Button should show loading state
  await expect(page.locator('button[type="submit"]')).toBeDisabled();
});
```
**Acceptance Criteria:**
- [ ] Validates inputs before submit
- [ ] Sends POST request
- [ ] Stores job_id for tracking
- [ ] Shows loading state

---

#### TASK-9.5: WebSocket Client
**Description:** Connect to WebSocket and display real-time updates.  
**Files:** `frontend/js/websocket.js`  
**Validation:**
```javascript
// Test: tests/e2e/test_websocket.spec.ts (Playwright)
test('websocket connects after form submission', async ({ page }) => {
  await page.goto('/');
  
  // Track WebSocket connections
  const wsPromise = page.waitForEvent('websocket');
  
  // Mock API response
  await page.route('**/api/v1/analysis', route => route.fulfill({
    status: 202,
    json: { job_id: 'test-job-123' }
  }));
  
  await page.locator('input[name="lat"]').fill('12.9172');
  await page.locator('input[name="lon"]').fill('77.6412');
  await page.locator('button[type="submit"]').click();
  
  const ws = await wsPromise;
  expect(ws.url()).toContain('/api/v1/ws/test-job-123');
});

test('websocket messages appear in timeline', async ({ page }) => {
  await page.goto('/');
  
  // Mock WebSocket with test messages
  await page.addInitScript(() => {
    const originalWebSocket = window.WebSocket;
    window.WebSocket = function(url) {
      const ws = { onmessage: null, send: () => {} };
      setTimeout(() => {
        if (ws.onmessage) {
          ws.onmessage({ data: JSON.stringify({
            type: 'thought',
            step: 0,
            stage: 'OSM_FETCH',
            text: 'Fetching road network...'
          })});
        }
      }, 100);
      return ws;
    };
  });
  
  // Trigger connection
  await page.evaluate(() => window.connectWebSocket('test-job'));
  
  // Message should appear in timeline
  await expect(page.locator('#timeline')).toContainText('Fetching road network');
});
```
**Acceptance Criteria:**
- [ ] Connects to /api/v1/ws/{job_id}
- [ ] Parses JSON messages
- [ ] Appends to timeline UI
- [ ] Handles disconnect/reconnect

---

#### TASK-9.6: Timeline UI Component
**Description:** Display agent thoughts in timeline format.  
**Files:** `frontend/js/app.js`, `frontend/css/styles.css`  
**Validation:**
```javascript
// Test: tests/e2e/test_timeline.spec.ts (Playwright)
test('timeline displays thoughts in order', async ({ page }) => {
  await page.goto('/');
  
  // Add multiple thoughts
  await page.evaluate(() => {
    window.addThought({ step: 0, stage: 'INIT', text: 'Starting...' });
    window.addThought({ step: 1, stage: 'OSM_FETCH', text: 'Fetching...' });
    window.addThought({ step: 2, stage: 'PHYSICS', text: 'Calculating...' });
  });
  
  const items = await page.locator('#timeline .thought-item').all();
  expect(items.length).toBe(3);
  
  // Check order
  const texts = await Promise.all(items.map(i => i.textContent()));
  expect(texts[0]).toContain('Starting');
});

test('timeline shows stage colors', async ({ page }) => {
  await page.goto('/');
  
  await page.evaluate(() => {
    window.addThought({ step: 0, stage: 'OSM_FETCH', text: 'Test' });
  });
  
  const indicator = page.locator('#timeline .stage-indicator').first();
  const bgColor = await indicator.evaluate(el => getComputedStyle(el).backgroundColor);
  expect(bgColor).not.toBe('rgba(0, 0, 0, 0)');  // Has color
});

test('timeline auto-scrolls to latest', async ({ page }) => {
  await page.goto('/');
  
  // Add many thoughts to force scroll
  await page.evaluate(() => {
    for (let i = 0; i < 20; i++) {
      window.addThought({ step: i, stage: 'TEST', text: `Thought ${i}` });
    }
  });
  
  // Last item should be visible
  const lastItem = page.locator('#timeline .thought-item').last();
  await expect(lastItem).toBeInViewport();
});
```
**Acceptance Criteria:**
- [ ] Chronological order (newest at top or bottom)
- [ ] Stage icon/color coding
- [ ] Timestamp display
- [ ] Auto-scroll to latest

---

#### TASK-9.7: Results Display
**Description:** Show analysis results with map overlay.  
**Files:** `frontend/js/app.js`, `frontend/js/map.js`  
**Validation:**
```javascript
// Test: tests/e2e/test_results.spec.ts (Playwright)
test('results section shows on completion', async ({ page }) => {
  await page.goto('/');
  
  // Mock completed job results
  await page.route('**/api/v1/results/*', route => route.fulfill({
    status: 200,
    json: {
      summary: 'Analysis complete',
      compliance_score: 85,
      critical_links: [{ id: 1, geojson: { type: 'LineString', coordinates: [] } }],
      pdf_url: '/static/reports/test.pdf',
      recommendations: ['Add signal', 'Widen lane']
    }
  }));
  
  // Simulate completion
  await page.evaluate(() => window.showResults('test-job-id'));
  
  // Results section visible
  await expect(page.locator('#results')).toBeVisible();
  await expect(page.locator('#results')).toContainText('Analysis complete');
  await expect(page.locator('.compliance-score')).toContainText('85');
});

test('critical links displayed on map', async ({ page }) => {
  await page.goto('/');
  await page.waitForSelector('.leaflet-tile-loaded');
  
  await page.evaluate(() => {
    window.displayCriticalLinks([
      { id: 1, geojson: { type: 'LineString', coordinates: [[77.6, 12.9], [77.7, 13.0]] } }
    ]);
  });
  
  // GeoJSON layer should be added
  const layers = await page.evaluate(() => 
    Object.keys(window.map._layers).length
  );
  expect(layers).toBeGreaterThan(1);  // Base + critical links
});

test('PDF download link works', async ({ page }) => {
  await page.goto('/');
  
  await page.evaluate(() => window.showResults('test-job-id'));
  
  const downloadLink = page.locator('a[href*=".pdf"], button:has-text("Download")');
  await expect(downloadLink).toBeVisible();
});
```
**Acceptance Criteria:**
- [ ] Summary text
- [ ] Compliance score badge
- [ ] Critical links on map (color-coded)
- [ ] PDF download button
- [ ] Recommendations list

---

#### TASK-9.8: Error Handling UI
**Description:** Display errors gracefully.  
**Files:** `frontend/js/app.js`  
**Validation:**
```javascript
// Test: tests/e2e/test_error_handling.spec.ts (Playwright)
test('API error displays user-friendly message', async ({ page }) => {
  await page.goto('/');
  
  // Mock API failure
  await page.route('**/api/v1/analysis', route => route.fulfill({
    status: 500,
    json: { detail: 'Internal server error' }
  }));
  
  await page.locator('input[name="lat"]').fill('12.9172');
  await page.locator('input[name="lon"]').fill('77.6412');
  await page.locator('button[type="submit"]').click();
  
  // Error message visible
  await expect(page.locator('.error-message, [role="alert"]')).toBeVisible();
  await expect(page.locator('.error-message, [role="alert"]')).toContainText(/error|failed/i);
});

test('network error shows offline message', async ({ page }) => {
  await page.goto('/');
  
  // Simulate offline
  await page.route('**/api/**', route => route.abort());
  
  await page.locator('input[name="lat"]').fill('12.9172');
  await page.locator('input[name="lon"]').fill('77.6412');
  await page.locator('button[type="submit"]').click();
  
  await expect(page.locator('.error-message, [role="alert"]')).toContainText(/network|offline|connection/i);
});

test('retry button appears for recoverable errors', async ({ page }) => {
  await page.goto('/');
  
  await page.route('**/api/v1/analysis', route => route.fulfill({ status: 503 }));
  
  await page.locator('input[name="lat"]').fill('12.9172');
  await page.locator('input[name="lon"]').fill('77.6412');
  await page.locator('button[type="submit"]').click();
  
  await expect(page.locator('button:has-text("Retry"), button:has-text("Try Again")')).toBeVisible();
});
```
**Acceptance Criteria:**
- [ ] API error messages displayed
- [ ] WebSocket disconnect notification
- [ ] Retry button for recoverable errors

---

### Sprint 9 Demo

**Demo Script:**
```bash
# 1. Open browser to http://localhost

# 2. Enter coordinates:
#    Lat: 12.9172
#    Lon: 77.6412
#    Radius: 1500

# 3. Click "Analyze"

# 4. Watch:
#    - Timeline updates in real-time
#    - Progress indicator advances
#    - Map shows corridor when OSM fetch completes

# 5. When complete:
#    - View results summary
#    - Click critical links on map
#    - Download PDF report
```

---

## Sprint 10: Deployment & Polish

**Goal:** Production-ready deployment with proper error handling, logging, and documentation. Demoable by deploying to Oracle Cloud Free Tier.

**Depends on:** All previous sprints (1-9) must be complete.

### Tasks

#### TASK-10.1a: Multi-stage Build Optimization
**Description:** Optimize Dockerfiles with multi-stage builds to minimize image size.  
**Files:** `backend/Dockerfile.prod`, `physics/Dockerfile.prod`, `nginx/Dockerfile.prod`  
**Test File:** `backend/tests/deployment/test_docker_config.py::TestMultiStageBuild`  
**Validation:**
```python
# Test: tests/deployment/test_docker_config.py
def test_backend_uses_multistage():
    """Verify backend Dockerfile uses multi-stage build."""
    content = read_dockerfile(BACKEND_DOCKERFILE)
    from_statements = re.findall(r'^FROM\\s+', content, re.MULTILINE)
    assert len(from_statements) >= 2

def test_backend_image_size_under_500mb():
    """Verify backend production image is under 500MB."""
    # Build and check image size
    size_mb = get_image_size("axiom-api:latest")
    assert size_mb < 500
```
**Acceptance Criteria:**
- [ ] All Dockerfiles use multi-stage builds (2+ FROM statements)
- [ ] Builder stage installs dependencies, runtime stage is slim
- [ ] Uses slim/alpine base images
- [ ] Backend image < 500MB, Physics < 400MB, Nginx < 50MB
- [ ] No build dependencies (gcc, build-essential) in runtime stage

---

#### TASK-10.1b: Security Hardening
**Description:** Harden containers with non-root users, read-only filesystems, and security options.  
**Files:** `backend/Dockerfile.prod`, `physics/Dockerfile.prod`, `docker-compose.prod.yml`  
**Test File:** `backend/tests/deployment/test_docker_config.py::TestSecurityHardening`  
**Validation:**
```python
# Test: tests/deployment/test_docker_config.py
def test_backend_creates_non_root_user():
    """Verify backend Dockerfile creates non-root user."""
    content = read_dockerfile(BACKEND_DOCKERFILE)
    assert re.search(r'(useradd|adduser)', content)

def test_container_runs_as_non_root():
    """Verify container process runs as non-root user."""
    uid = get_container_uid("axiom-api:latest")
    assert uid != 0  # Not root

def test_compose_has_security_opts():
    """Verify docker-compose.prod.yml has security_opt."""
    content = COMPOSE_PROD.read_text()
    assert "no-new-privileges" in content
    assert "read_only: true" in content
```
**Acceptance Criteria:**
- [ ] All Dockerfiles create non-root user (uid 1000)
- [ ] USER directive switches to non-root before CMD
- [ ] docker-compose.prod.yml has `security_opt: [no-new-privileges:true]`
- [ ] API, Physics containers use `read_only: true`
- [ ] Internal services use `expose:` not `ports:`
- [ ] Internal network marked as `internal: true`

---

#### TASK-10.1c: Health Check Configuration
**Description:** Configure health checks for all containers.  
**Files:** `backend/Dockerfile.prod`, `docker-compose.prod.yml`  
**Test File:** `backend/tests/deployment/test_docker_config.py::TestHealthCheckConfiguration`  
**Validation:**
```python
# Test: tests/deployment/test_docker_config.py
def test_backend_has_healthcheck():
    """Verify backend Dockerfile has HEALTHCHECK."""
    content = read_dockerfile(BACKEND_DOCKERFILE)
    assert "HEALTHCHECK" in content
    assert re.search(r'--interval=\\d+s', content)
    assert re.search(r'--timeout=\\d+s', content)
    assert re.search(r'--start-period=\\d+s', content)

def test_compose_depends_on_healthy():
    """Verify services wait for dependencies to be healthy."""
    content = COMPOSE_PROD.read_text()
    assert "condition: service_healthy" in content
```
**Acceptance Criteria:**
- [ ] Backend HEALTHCHECK with --interval=30s, --timeout=10s, --start-period=15s
- [ ] HEALTHCHECK uses curl to /api/v1/health
- [ ] Postgres health check uses pg_isready
- [ ] Redis health check uses redis-cli ping
- [ ] Services use `depends_on: condition: service_healthy`

---

#### TASK-10.2: Structured Logging
**Description:** Implement JSON structured logging with request/job ID correlation.  
**Files:** `backend/app/logging_config.py`  
**Test File:** `backend/tests/test_logging_config.py`  
**Validation:**
```python
# Test: tests/test_logging_config.py
def test_json_output_has_required_fields():
    """Verify JSON contains timestamp, level, logger, message."""
    formatter = JSONFormatter()
    record = create_log_record(level=logging.INFO, msg="Test")
    output = formatter.format(record)
    parsed = json.loads(output)
    
    assert "timestamp" in parsed
    assert "level" in parsed
    assert "logger" in parsed
    assert "message" in parsed

def test_request_id_included_when_set():
    """Verify request_id appears in log when set in context."""
    set_request_id("test-request-123")
    output = formatter.format(record)
    parsed = json.loads(output)
    assert parsed["request_id"] == "test-request-123"

def test_job_id_included_when_set():
    """Verify job_id appears in log when set in context."""
    set_job_id("job-456-uuid")
    output = formatter.format(record)
    parsed = json.loads(output)
    assert parsed["job_id"] == "job-456-uuid"

def test_setup_logging_respects_level():
    """Verify log level is correctly applied."""
    setup_logging(log_level="WARNING", log_format="json")
    root_logger = logging.getLogger()
    assert root_logger.level == logging.WARNING
```
**Acceptance Criteria:**
- [ ] JSONFormatter produces valid JSON with timestamp, level, logger, message
- [ ] Timestamp is ISO 8601 format with Z suffix
- [ ] request_id from context var appears in logs when set
- [ ] job_id from context var appears in logs when set
- [ ] ERROR level logs include source (file, line, function)
- [ ] Exception info is captured in logs
- [ ] ConsoleFormatter provides colored dev output
- [ ] setup_logging() configures level from env var
- [ ] RequestLoggingMiddleware extracts X-Request-ID header

---

#### TASK-10.3: Error Response Standardization
**Description:** Consistent error response format across all API endpoints.  
**Files:** `backend/app/exceptions.py`, `backend/app/main.py`  
**Test File:** `backend/tests/test_exceptions.py`  
**Validation:**
```python
# Test: tests/test_exceptions.py
def test_all_custom_exceptions_have_unique_error_codes():
    """Verify each exception type has unique error_code."""
    exceptions = [
        AnalysisNotFoundError(job_id="x"),
        AnalysisAlreadyExistsError(job_id="x"),
        # ... all custom exceptions
    ]
    error_codes = [exc.error_code for exc in exceptions]
    assert len(error_codes) == len(set(error_codes))

async def test_axiom_exception_handler_format():
    """Verify axiom_exception_handler returns correct format."""
    exc = AnalysisNotFoundError(job_id="test-123")
    response = await axiom_exception_handler(mock_request, exc)
    body = json.loads(response.body)
    
    assert body["error_code"] == "ANALYSIS_NOT_FOUND"
    assert "request_id" in body

async def test_rate_limit_handler_includes_retry_header():
    """Verify rate limit response includes Retry-After header."""
    exc = RateLimitExceededError(retry_after_sec=45)
    response = await axiom_exception_handler(mock_request, exc)
    assert response.headers.get("Retry-After") == "45"
```
**Acceptance Criteria:**
- [ ] All custom exceptions inherit from AXIOMException
- [ ] Each exception has unique error_code
- [ ] ErrorResponse model: {detail, error_code, request_id, errors?}
- [ ] RateLimitExceededError includes Retry-After header
- [ ] ValidationError includes field-level errors list
- [ ] Generic exception handler hides internal details
- [ ] All handlers registered via register_exception_handlers()

---

#### TASK-10.4: API Documentation
**Description:** Complete OpenAPI documentation with examples.  
**Files:** All endpoint files in `backend/app/api/v1/endpoints/`  
**Test File:** `backend/tests/integration/test_full_workflow.py::TestOpenAPIDocumentation`  
**Validation:**
```python
# Test: tests/integration/test_full_workflow.py
async def test_openapi_json_available(test_client):
    """OpenAPI JSON spec is accessible."""
    response = await test_client.get("/api/openapi.json")
    assert response.status_code == 200
    data = response.json()
    assert "openapi" in data
    assert "paths" in data

async def test_openapi_has_all_endpoints(test_client):
    """OpenAPI spec documents all endpoints."""
    response = await test_client.get("/api/openapi.json")
    paths = response.json()["paths"]
    
    assert "/api/v1/analysis" in paths
    assert "/api/v1/health" in paths
    assert "/api/v1/results/{job_id}" in paths
```
**Acceptance Criteria:**
- [ ] OpenAPI JSON available at /api/openapi.json
- [ ] Swagger UI available at /api/docs
- [ ] All endpoints documented with descriptions
- [ ] Request/response schemas with examples
- [ ] Error responses (4xx, 5xx) documented

---

#### TASK-10.5: Integration Test Suite
**Description:** End-to-end tests covering full analysis workflow.  
**Files:** `backend/tests/integration/test_full_workflow.py`  
**Validation:**
```bash
pytest tests/integration/ -v --asyncio-mode=auto
# All tests pass
```
**Acceptance Criteria:**
- [ ] TestHealthEndpoints: health, liveness, readiness probes
- [ ] TestAnalysisCreation: create job, validate inputs, concurrent creation
- [ ] TestAnalysisStatus: get status, 404 for missing, progress tracking
- [ ] TestAnalysisCancellation: cancel pending, cannot cancel completed
- [ ] TestResultsRetrieval: get results, 404 for incomplete
- [ ] TestAgentThoughts: retrieve ordered thoughts
- [ ] TestErrorHandling: error format, validation errors
- [ ] TestConcurrentAccess: 10+ parallel requests handled
- [ ] Uses isolated test database (TEST_DATABASE_URL)

---

#### TASK-10.6: Oracle Cloud Deployment Scripts
**Description:** Scripts for deploying to Oracle Free Tier with validation.  
**Files:** `scripts/deploy.sh`, `scripts/setup-oracle.sh`  
**Test File:** `backend/tests/deployment/test_deploy_scripts.py`  
**Validation:**
```python
# Test: tests/deployment/test_deploy_scripts.py
def test_deploy_has_preflight_checks():
    """Verify script has preflight validation."""
    content = read_script(DEPLOY_SCRIPT)
    assert "docker" in content.lower()
    assert ".env" in content

def test_deploy_checks_required_env_vars():
    """Verify script validates required environment variables."""
    content = read_script(DEPLOY_SCRIPT)
    assert "POSTGRES_PASSWORD" in content
    assert "GEMINI_API_KEY" in content

def test_deploy_has_rollback_function():
    """Verify script supports rollback."""
    content = read_script(DEPLOY_SCRIPT)
    assert "rollback" in content.lower()
    assert "previous" in content.lower()  # Tags previous images

@requires_shellcheck
def test_deploy_passes_shellcheck():
    """Verify deploy.sh passes shellcheck."""
    result = subprocess.run(["shellcheck", "-s", "bash", str(DEPLOY_SCRIPT)])
    assert result.returncode == 0
```
**Acceptance Criteria:**
- [ ] deploy.sh uses `set -euo pipefail` for strict mode
- [ ] Preflight checks: Docker, .env file, required env vars, disk space
- [ ] Database backup before deployment (timestamped pg_dump)
- [ ] Old backup rotation (keep last 7)
- [ ] Rollback support with `--rollback` flag (tags previous images)
- [ ] Health check after deployment
- [ ] setup-oracle.sh: OS detection (Oracle Linux, Ubuntu)
- [ ] setup-oracle.sh: Docker installation, firewall, swap, certbot
- [ ] Scripts pass shellcheck with no errors

---

#### TASK-10.7: Monitoring & Alerts
**Description:** Health monitoring script with alert thresholds.  
**Files:** `scripts/monitor.sh`  
**Test File:** `backend/tests/deployment/test_monitoring.py`  
**Validation:**
```python
# Test: tests/deployment/test_monitoring.py
def test_monitor_checks_health_endpoint():
    """Verify script checks health endpoint."""
    content = read_script(MONITOR_SCRIPT)
    assert "health" in content.lower()
    assert "curl" in content

def test_monitor_has_disk_threshold():
    """Verify script has disk usage thresholds."""
    content = read_script(MONITOR_SCRIPT)
    assert re.search(r'DISK.*\\d+', content)  # DISK_WARN_PERCENT etc.

def test_monitor_supports_json_output():
    """Verify script supports JSON output mode."""
    content = read_script(MONITOR_SCRIPT)
    assert "--json" in content or "-j" in content
    assert "jq" in content

def test_monitor_returns_exit_code():
    """Verify script returns appropriate exit codes."""
    content = read_script(MONITOR_SCRIPT)
    assert "exit 1" in content  # Exit 1 on alerts
```
**Acceptance Criteria:**
- [ ] Health endpoint check with status display
- [ ] Container status (running/stopped/unhealthy)
- [ ] Resource usage (CPU, memory per container)
- [ ] Disk usage with thresholds (WARN at 80%, CRIT at 90%)
- [ ] PostgreSQL stats (connections, database size, job counts)
- [ ] Redis stats (memory, connected clients)
- [ ] Recent error log extraction (last 10 minutes)
- [ ] --json output mode for automation
- [ ] --watch mode for continuous monitoring
- [ ] --alert mode returns exit 1 if any alerts triggered
- [ ] Colored terminal output with status indicators

---

### Sprint 10 Demo

**Final Demo Script:**
```bash
# 1. Run all Sprint 10 tests
cd backend
pytest tests/test_logging_config.py tests/test_exceptions.py tests/deployment/ -v
# All tests pass

# 2. Deploy to Oracle Cloud
ssh oracle-vm 'cd /opt/axiom && ./scripts/deploy.sh'

# 3. Verify health
curl https://axiom.example.com/api/v1/health
# Returns: {"status": "healthy", "database": "connected", ...}

# 4. Run monitoring
ssh oracle-vm './scripts/monitor.sh --json' | jq
# Returns JSON with all health metrics

# 5. Run analysis from browser
# Navigate to https://axiom.example.com
# Complete full analysis workflow

# 6. Show:
#    - Real-time progress updates (WebSocket)
#    - Interactive map with critical links (Leaflet)
#    - Generated PDF report (WeasyPrint)
#    - Agent reasoning timeline (Gemini function calls)

# 7. Demonstrate:
#    - Sub-3-minute completion time
#    - Braess's paradox detection
#    - IRC compliance scoring
#    - JSON structured logs in container output
```

---

## Appendix: Task Summary

| Sprint | Tasks | Goal | New in Update |
|--------|-------|------|---------------|
| 1 | 9 tasks | Database & Models | Dependencies added |
| 2 | 9 tasks | REST API Layer | Dependencies added |
| 3 | 9 tasks | Physics Engine | Dependencies added |
| 4 | 8 tasks | OSM Integration | +TASK-4.8 (Error Handling) |
| 5 | 9 tasks | Agent Orchestrator | +TASK-5.9 (Error Recovery) |
| 6 | 10 tasks | Geometry & Compliance | +TASK-6.10 (Error Handling) |
| 7 | 7 tasks | Report Generation | +TASK-7.7 (Error Handling) |
| 8 | 5 tasks | WebSocket Real-time | +TASK-8.5 (Error Handling) |
| 9 | 8 tasks | Frontend UI | Automated tests (Playwright) |
| 10 | 9 tasks | Deployment & Polish | Split TASK-10.1, added tests |

**Total: 83 atomic tasks across 10 sprints**

### Key Updates

1. **Explicit Dependencies:** ~15 tasks now have explicit `Depends on:` annotations
2. **Error Handling Tasks:** 5 new tasks added (Sprints 4-8) for comprehensive error handling
3. **Frontend Testing:** All "visual inspection" replaced with Playwright E2E tests
4. **Sprint Dependencies:** High-level sprint dependency graph added to Overview
5. **Sprint 10 Enhancement:**
   - TASK-10.1 split into 10.1a, 10.1b, 10.1c for atomicity
   - All tasks now have dedicated test files
   - Test files: `test_logging_config.py`, `test_exceptions.py`, `tests/deployment/`

Each sprint builds on previous work, producing a testable, demoable increment.
