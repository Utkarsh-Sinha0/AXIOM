# AXIOM Urban V3.0 - Technical Specification

## Executive Summary

AXIOM Urban V3.0 is a professional-grade, AI-augmented traffic corridor analysis platform designed for **Government Traffic Authorities** and **Urban Planning Consultants**. The platform enables intelligent analysis of road networks by type, integrates SUMO traffic simulation with genetic algorithm optimization, and produces actionable, implementation-ready recommendations with verifiable cost-benefit metrics.

---

## Vision Statement

> Transform raw traffic data into **implementable infrastructure recommendations** backed by physics-based simulation, cost estimation, and future growth projections — enabling civil engineers and planners to make data-driven decisions with quantifiable outcomes.

---

## Core Capabilities

### 1. Smart Road Type Analysis
- Filter analysis by road classification (Highway, Arterial, Collector, Local)
- Automatic junction detection at road type intersections
- Multi-point analysis within radius

### 2. Hybrid Simulation Engine
- **Comparative Runner**: Discrete geometric changes (e.g., adding lanes, roundabout).
- **Genetic Algorithm (GA)**: Continuous optimization of signal timings (green splits).
- **Real-time Calibration**: Feedback loop using computer vision counts.

### 3. AI Document Ingestion
- **Source Agnostic**: PDF reports, CSV data, Satellite images.
- **Gemini 2.0 Vision**: Extracts structured traffic volume and geometry data.
- **Trust Scores**: Confidence rating for every extracted data point.

### 4. Advanced Visualization
- **3D Digital Twin**: Mapbox 3D buildings for urban context.
- **GIS Integration**: Upload custom GeoJSON zones/features.
- **Satellite Overlay**: High-resolution validation of assumptions.

### 5. Actionable Reports & Validation
- **Named Locations**: Automatic reverse geocoding of recommendations.
- **Tactical Urbanism**: "Trial First" mode with reversion cost analysis.
- **Validation**: 30-day monitor plan with QR code feedback mechanism.

---

## Technical Architecture

```
┌─────────────────────────────────────────────────────────────────────┐
│                         AXIOM Urban V3.0                            │
├─────────────────────────────────────────────────────────────────────┤
│  FRONTEND (Vanilla JS + Mapbox/Leaflet)                             │
│  ├── Map Modes: Street / Satellite / 3D / Night / GIS Upload        │
│  ├── Multi-Point Analysis Interface                                 │
│  ├── Before/After Split View                                        │
│  └── Document Upload & Preview                                      │
├─────────────────────────────────────────────────────────────────────┤
│  API GATEWAY (FastAPI + Nginx)                                      │
│  ├── /api/v1/analysis     - Analysis orchestration                  │
│  ├── /api/v1/simulate     - SUMO simulation control                 │
│  ├── /api/v1/documents    - Document ingestion                      │
│  └── /api/v1/reports      - Report generation                       │
├─────────────────────────────────────────────────────────────────────┤
│  SERVICES                                                           │
│  ├── Document Processor   - PDF/Image OCR + AI extraction           │
│  ├── Road Classifier      - OSM highway tag filtering               │
│  ├── SUMO Controller      - Simulation orchestration                │
│  ├── Physics Engine       - LWR, HCM, Webster, Queue models         │
│  ├── Cost Estimator       - PWD rates + inflation                   │
│  ├── Report Generator     - PDF with methodology                   │
│  └── Junction Library     - IRC + International designs             │
├─────────────────────────────────────────────────────────────────────┤
│  SIMULATION ENGINE (SUMO + TraCI)                                   │
│  ├── Network Builder      - OSM → SUMO .net.xml                     │
│  ├── Demand Generator     - Traffic patterns → .rou.xml             │
│  ├── Scenario Runner      - Multiple simulation runs                 │
│  └── Genetic Optimizer    - Parameter optimization                  │
├─────────────────────────────────────────────────────────────────────┤
│  DATA LAYER                                                         │
│  ├── PostgreSQL + PostGIS - Spatial queries                         │
│  ├── Redis                - Caching + Pub/Sub                       │
│  └── File Storage         - Reports, simulations, uploads           │
└─────────────────────────────────────────────────────────────────────┘
```

---

## Data Trust Framework

All user-provided data carries a trust level:

| Level | Badge | Description |
|-------|-------|-------------|
| **Verified** | ✓ | Official source (government data, sensor readings) |
| **Unverified** | ⚠ | User estimate/intuition |

Each data point includes:
- `confidence_score`: 0-100%
- `source_attribution`: Text describing source
- `is_verified`: Boolean flag

Reports clearly indicate when recommendations are based on unverified data.

---

## Sprint Breakdown

### Sprint 0: Foundation & Cleanup (1 week)
**Goal**: Stable foundation, centralized configuration, updated documentation

#### S0-T1: Centralize API Keys and Configuration
- **Description**: Move all API keys to `.env`, ensure `config.py` loads them, document in README
- **Files**: `.env`, `backend/app/config.py`, `README.md`
- **Validation**: Run `docker-compose config` to verify env vars resolve; API health check passes
- **Atomic commit**: "chore: centralize API keys in .env"

#### S0-T2: Update README with V3.0 Vision
- **Description**: Replace current README with updated vision, architecture, and setup instructions
- **Files**: `README.md`
- **Validation**: Visual review; all linked documentation exists
- **Atomic commit**: "docs: update README with V3.0 vision and architecture"

#### S0-T3: Fix Existing Z-Index and PDF Download Issues
- **Description**: Ensure results panel appears above map; PDF download works via nginx volume
- **Files**: `frontend/css/styles.css`, `docker-compose.yml`
- **Validation**: Manual test - run analysis, verify results panel visible, PDF downloads
- **Atomic commit**: "fix: results panel z-index and PDF download volume"

#### S0-T4: Add Mapbox Token and Fallback to Leaflet
- **Description**: Store Mapbox token in `.env`, update frontend to use Mapbox with Leaflet fallback
- **Files**: `.env`, `frontend/js/map.js`
- **Validation**: Load app, verify map renders with Mapbox tiles; remove token, verify Leaflet fallback works
- **Atomic commit**: "feat: add Mapbox integration with Leaflet fallback"

#### S0-T5: Smoke Test Suite
- **Description**: Create automated smoke tests validating Docker startup, health checks, and basic connectivity
- **Files**: `backend/tests/smoke/test_startup.py` [NEW]
- **Validation**: `pytest backend/tests/smoke/ -v` - all tests pass
- **Test command**: `pytest backend/tests/smoke/test_startup.py -v`
- **Atomic commit**: "test: add startup smoke test suite"

```python
# Example smoke test structure
def test_docker_containers_healthy():
    """Verify all containers report healthy status"""
    
def test_backend_health_endpoint():
    """Verify /health returns 200 OK"""
    
def test_database_connection():
    """Verify PostgreSQL connection works"""
    
def test_redis_connection():
    """Verify Redis connection works"""
```

---

### Sprint 1: Road Type Filtering System (2 weeks)
**Goal**: Users can select road type; analysis filters to only matching roads and junctions

#### S1-T1: Define Road Type Taxonomy
- **Description**: Create enum/constants for road types mapped to OSM highway tags
- **Files**: `backend/app/models/road_types.py` [NEW]
- **Validation**: Unit test asserting correct OSM tag → road type mapping
- **Test command**: `pytest backend/tests/test_road_types.py -v`
- **Atomic commit**: "feat: add road type taxonomy with OSM mappings"

```python
# Example structure
class RoadType(Enum):
    HIGHWAY = "highway"      # motorway, trunk
    ARTERIAL = "arterial"   # primary, secondary
    COLLECTOR = "collector"  # tertiary
    LOCAL = "local"         # residential, unclassified
```

#### S1-T2: Extend Overpass Query Builder for Road Type Filtering
- **Description**: Modify `OverpassClient` to accept `road_types` parameter and filter queries
- **Files**: `backend/app/agent/tools/overpass_client.py`
- **Validation**: Unit test with mock response; integration test against live Overpass API
- **Test command**: `pytest backend/tests/test_overpass_client.py::test_road_type_filter -v`
- **Atomic commit**: "feat: filter Overpass queries by road type"

#### S1-T3: Junction Detection at Road Type Boundaries
- **Description**: Identify junctions where selected road type meets other road types
- **Files**: `backend/app/services/junction_detector.py` [NEW]
- **Validation**: Unit test with sample network; verify junction extraction
- **Test command**: `pytest backend/tests/test_junction_detector.py -v`
- **Atomic commit**: "feat: automatic junction detection at road type boundaries"

#### S1-T4: Update Frontend with Road Type Selector
- **Description**: Add dropdown to select road type; pass to API; highlight selected roads on map
- **Files**: `frontend/index.html`, `frontend/js/app.js`, `frontend/css/styles.css`
- **Validation**: Manual test - select "Arterial", run analysis, verify only arterial roads highlighted
- **Atomic commit**: "feat: add road type selector to frontend"

#### S1-T5: Update API Endpoint to Accept Road Type
- **Description**: Extend `/api/v1/analysis` request schema to include `road_type` parameter
- **Files**: `backend/app/api/v1/endpoints/analysis.py`, `backend/app/models/requests.py`
- **Validation**: API test with road_type parameter
- **Test command**: `pytest backend/tests/test_analysis_api.py::test_road_type_param -v`
- **Atomic commit**: "feat: accept road_type parameter in analysis API"

#### S1-T6: Integration Test for Road Type Filtering
- **Description**: End-to-end test verifying full flow with road type filtering
- **Files**: `backend/tests/integration/test_road_type_flow.py` [NEW]
- **Validation**: Run integration test
- **Test command**: `pytest backend/tests/integration/test_road_type_flow.py -v`
- **Atomic commit**: "test: add integration test for road type filtering"

---

### Sprint 2: Document Ingestion System (2 weeks)
**Goal**: Users can upload CSV, PDF, images; system extracts structured data with trust levels

#### S2-T1: Create Document Upload API Endpoint
- **Description**: POST `/api/v1/documents/upload` accepting multipart files (CSV, PDF, PNG, JPG)
- **Files**: `backend/app/api/v1/endpoints/documents.py` [NEW]
- **Validation**: Upload test file, verify stored correctly
- **Test command**: `pytest backend/tests/test_document_upload.py -v`
- **Atomic commit**: "feat: document upload API endpoint"

#### S2-T2: CSV Parser Service
- **Description**: Parse CSV files into structured traffic data with column detection
- **Files**: `backend/app/services/parsers/csv_parser.py` [NEW]
- **Validation**: Unit test with sample CSV files
- **Test command**: `pytest backend/tests/test_csv_parser.py -v`
- **Atomic commit**: "feat: CSV parser for traffic data"

#### S2-T3: PDF/Image OCR Service
- **Description**: Extract text from PDFs and images using Tesseract OCR
- **Files**: `backend/app/services/parsers/ocr_service.py` [NEW], `backend/Dockerfile`
- **Validation**: Unit test with sample scanned PDF
- **Test command**: `pytest backend/tests/test_ocr_service.py -v`
- **Atomic commit**: "feat: OCR service for PDF and image text extraction"

#### S2-T4: AI Data Extraction Service
- **Description**: Use Gemini to extract structured data from unstructured text
- **Files**: `backend/app/services/parsers/ai_extractor.py` [NEW]
- **Validation**: Unit test with mock Gemini responses
- **Test command**: `pytest backend/tests/test_ai_extractor.py -v`
- **Atomic commit**: "feat: AI-powered data extraction from documents"

#### S2-T5: Data Trust Level Model
- **Description**: Create model for storing data with trust levels and confidence scores
- **Files**: `backend/app/models/data_trust.py` [NEW]
- **Validation**: Unit test for model validation
- **Test command**: `pytest backend/tests/test_data_trust.py -v`
- **Atomic commit**: "feat: data trust level model with confidence scores"

#### S2-T6: Frontend Document Upload UI
- **Description**: Add drag-and-drop upload zone, file preview, trust level selector
- **Files**: `frontend/index.html`, `frontend/js/document-upload.js` [NEW], `frontend/css/styles.css`
- **Validation**: Manual test - upload CSV, PDF, image; verify preview displays
- **Atomic commit**: "feat: frontend document upload interface"

#### S2-T7: Integration Test for Document Pipeline
- **Description**: Full flow test: upload → parse → extract → store with trust levels
- **Files**: `backend/tests/integration/test_document_pipeline.py` [NEW]
- **Validation**: Run integration test
- **Test command**: `pytest backend/tests/integration/test_document_pipeline.py -v`
- **Atomic commit**: "test: integration test for document ingestion pipeline"

#### S2-T8: Sample Document Fixtures
- **Description**: Create sample test documents for reproducible testing across all parsers
- **Files**: 
  - `backend/tests/fixtures/sample_traffic_csv.csv` [NEW]
  - `backend/tests/fixtures/sample_traffic_study.pdf` [NEW]
  - `backend/tests/fixtures/sample_count_image.png` [NEW]
- **Validation**: Files exist and are used by parser tests
- **Atomic commit**: "test: add sample document fixtures for parser tests"

---

### Sprint 3: Enhanced Physics Engine (2 weeks)
**Goal**: Realistic queue models, pedestrian consideration, worst-case peak load analysis

#### S3-T1: HCM-Based Queue Length Model
- **Description**: Implement Highway Capacity Manual queue length formulas
- **Files**: `physics/queue_model.py` [NEW]
- **Validation**: Unit test comparing against HCM example calculations
- **Test command**: `pytest physics/tests/test_queue_model.py -v`
- **Atomic commit**: "feat: HCM-based queue length model"

#### S3-T2: Pedestrian/NMT Flow Model
- **Description**: Account for pedestrian crossing times and non-motorized traffic
- **Files**: `physics/pedestrian_model.py` [NEW]
- **Validation**: Unit test with sample junction configurations
- **Test command**: `pytest physics/tests/test_pedestrian_model.py -v`
- **Atomic commit**: "feat: pedestrian and NMT flow model"

#### S3-T3: Peak Load Stress Testing
- **Description**: Run physics models with worst-case peak traffic volumes
- **Files**: `physics/stress_test.py` [NEW]
- **Validation**: Unit test verifying peak multipliers applied correctly
- **Test command**: `pytest physics/tests/test_stress_test.py -v`
- **Atomic commit**: "feat: peak load stress testing mode"

#### S3-T4: Vehicle Growth Projection Model
- **Description**: Project future traffic volumes based on historical growth rates
- **Files**: `backend/app/services/growth_projector.py` [NEW]
- **Validation**: Unit test with sample growth rates
- **Test command**: `pytest backend/tests/test_growth_projector.py -v`
- **Atomic commit**: "feat: vehicle growth projection model"

#### S3-T5: SIAM/RTO Data Integration
- **Description**: Fetch vehicle registration statistics from public sources
- **Files**: `backend/app/services/external/vehicle_stats.py` [NEW]
- **Validation**: Integration test against data sources (with mocking for CI)
- **Test command**: `pytest backend/tests/test_vehicle_stats.py -v`
- **Atomic commit**: "feat: SIAM/RTO vehicle statistics integration"

#### S3-T6: Physics Engine gRPC Protocol Update
- **Description**: Extend gRPC interface to include new models
- **Files**: `protos/physics.proto`, `physics/server.py`, `backend/app/agent/tools/physics_client.py`
- **Validation**: gRPC integration test
- **Test command**: `pytest backend/tests/test_physics_grpc.py -v`
- **Atomic commit**: "feat: extend physics gRPC protocol for new models"

#### S3-T7: Physics Demo Endpoint
- **Description**: Create demo API endpoint that runs all physics models on sample data for demonstration
- **Files**: `backend/app/api/v1/endpoints/demo.py` [NEW]
- **Validation**: `curl /api/v1/demo/physics` returns queue length, growth projections
- **Test command**: `pytest backend/tests/test_demo_endpoint.py -v`
- **Atomic commit**: "feat: physics demo endpoint for stakeholder demos"

#### S3-T8: Physics Visualization Page
- **Description**: Simple HTML page visualizing queue models and growth projections
- **Files**: `frontend/demo/physics.html` [NEW], `frontend/demo/physics.js` [NEW]
- **Validation**: Manual - open page, verify charts render with demo data
- **Atomic commit**: "feat: physics visualization demo page"

---

### Sprint 4: SUMO Integration - Basic (2 weeks)
**Goal**: Convert OSM to SUMO network, run single simulation, extract metrics

#### S4-T1: Install SUMO in Docker
- **Description**: Add SUMO to physics Docker image, verify `sumo` and `netconvert` available
- **Files**: `physics/Dockerfile`
- **Validation**: `docker exec axiom-physics sumo --version` succeeds
- **Atomic commit**: "feat: install SUMO in physics container"

#### S4-T2: OSM to SUMO Network Converter
- **Description**: Convert OSM XML to SUMO .net.xml using netconvert
- **Files**: `physics/sumo/network_builder.py` [NEW]
- **Validation**: Unit test with sample OSM data, verify .net.xml generated
- **Test command**: `pytest physics/tests/test_network_builder.py -v`
- **Atomic commit**: "feat: OSM to SUMO network conversion"

#### S4-T3: Traffic Demand Generator
- **Description**: Generate SUMO route files (.rou.xml) from user traffic data
- **Files**: `physics/sumo/demand_generator.py` [NEW]
- **Validation**: Unit test verifying route file structure
- **Test command**: `pytest physics/tests/test_demand_generator.py -v`
- **Atomic commit**: "feat: SUMO traffic demand generation"

#### S4-T4: SUMO Simulation Runner
- **Description**: Run SUMO simulation via TraCI, collect metrics
- **Files**: `physics/sumo/simulation_runner.py` [NEW]
- **Validation**: Integration test running minimal simulation
- **Test command**: `pytest physics/tests/test_simulation_runner.py -v`
- **Atomic commit**: "feat: SUMO simulation runner with TraCI"

#### S4-T5: Simulation Metrics Extractor
- **Description**: Extract key metrics (delay, queue length, throughput) from SUMO output
- **Files**: `physics/sumo/metrics_extractor.py` [NEW]
- **Validation**: Unit test with sample SUMO output files
- **Test command**: `pytest physics/tests/test_metrics_extractor.py -v`
- **Atomic commit**: "feat: SUMO simulation metrics extraction"

#### S4-T6: SUMO gRPC Service
- **Description**: Expose SUMO functionality via gRPC for API consumption
- **Files**: `protos/simulation.proto` [NEW], `physics/sumo/sumo_service.py` [NEW]
- **Validation**: gRPC integration test
- **Test command**: `pytest physics/tests/test_sumo_grpc.py -v`
- **Atomic commit**: "feat: SUMO gRPC service interface"

#### S4-T7: Sample Simulation Data Fixtures
- **Description**: Create sample OSM and expected SUMO network files for offline testing
- **Files**: 
  - `physics/tests/fixtures/sample_osm.xml` [NEW]
  - `physics/tests/fixtures/expected_network.net.xml` [NEW]
- **Validation**: Files exist and are used by network builder tests
- **Atomic commit**: "test: add sample SUMO simulation fixtures"

#### S4-T8: SUMO Visualization Export
- **Description**: Export SUMO simulation as animated GIF for visual demonstration
- **Files**: `physics/sumo/visualizer.py` [NEW]
- **Validation**: Unit test verifying GIF generation
- **Test command**: `pytest physics/tests/test_visualizer.py -v`
- **Atomic commit**: "feat: SUMO simulation visualization export"

---

### Sprint 5: SUMO Genetic Algorithm Optimization (2 weeks)
**Goal**: Run multiple simulations to find optimal signal timing and lane configuration

#### S5-T1: Define Optimization Parameters
- **Description**: Create parameter space for optimization (cycle times, green splits, lane counts)
- **Files**: `physics/sumo/optimization/parameters.py` [NEW]
- **Validation**: Unit test for parameter bounds validation
- **Test command**: `pytest physics/tests/test_optimization_params.py -v`
- **Atomic commit**: "feat: define SUMO optimization parameter space"

#### S5-T2: Fitness Function Implementation
- **Description**: Define fitness function combining safety, capacity, and delay metrics
- **Files**: `physics/sumo/optimization/fitness.py` [NEW]
- **Validation**: Unit test with sample metrics
- **Test command**: `pytest physics/tests/test_fitness.py -v`
- **Atomic commit**: "feat: optimization fitness function"

#### S5-T3: Genetic Algorithm Engine
- **Description**: Implement GA with selection, crossover, mutation operators
- **Files**: `physics/sumo/optimization/genetic.py` [NEW]
- **Validation**: Unit test with mock fitness function
- **Test command**: `pytest physics/tests/test_genetic.py -v`
- **Atomic commit**: "feat: genetic algorithm engine for SUMO optimization"

#### S5-T4: Multi-Scenario Runner
- **Description**: Run multiple SUMO simulations in parallel for GA population
- **Files**: `physics/sumo/optimization/runner.py` [NEW]
- **Validation**: Integration test running 10 scenarios
- **Test command**: `pytest physics/tests/test_multi_scenario.py -v`
- **Atomic commit**: "feat: parallel multi-scenario SUMO runner"

#### S5-T5: Optimization Result Ranker
- **Description**: Rank optimization results by safety (primary) then efficiency
- **Files**: `physics/sumo/optimization/ranker.py` [NEW]
- **Validation**: Unit test with sample results
- **Test command**: `pytest physics/tests/test_ranker.py -v`
- **Atomic commit**: "feat: optimization result ranking by safety priority"

#### S5-T6: Top 3 Recommendations Selector
- **Description**: Select and format top 3 recommendations from optimization
- **Files**: `physics/sumo/optimization/selector.py` [NEW]
- **Validation**: Unit test verifying top 3 selection logic
- **Test command**: `pytest physics/tests/test_selector.py -v`
- **Atomic commit**: "feat: top 3 recommendations selector"

#### S5-T7: Optimization Progress WebSocket
- **Description**: Create WebSocket endpoint for real-time GA progress updates
- **Files**: `backend/app/api/v1/endpoints/ws.py` [NEW]
- **Validation**: WebSocket integration test
- **Test command**: `pytest backend/tests/test_optimization_ws.py -v`
- **Atomic commit**: "feat: real-time optimization progress via WebSocket"

#### S5-T8: Optimization Caching
- **Description**: Cache simulation results by network hash to avoid redundant runs
- **Files**: `backend/app/services/optimization_cache.py` [NEW]
- **Validation**: Unit test verifying cache hit/miss behavior
- **Test command**: `pytest backend/tests/test_optimization_cache.py -v`
- **Atomic commit**: "feat: optimization result caching"

#### S5-T9: Demo Mode with Pre-computed Results
- **Description**: Store pre-computed optimization results for fast demo experience
- **Files**: `backend/data/demo_optimizations.json` [NEW], `backend/app/api/v1/endpoints/demo.py`
- **Validation**: Demo endpoint returns cached results in < 1 second
- **Atomic commit**: "feat: demo mode with pre-computed optimization results"

---

### Sprint 6: Junction Design Library (1.5 weeks)
**Goal**: Curated library of junction designs with IRC compliance metadata

#### S6-T1: Junction Design Database Schema
- **Description**: Create schema for storing junction designs with metadata
- **Files**: `backend/app/models/junction_designs.py` [NEW]
- **Validation**: Unit test for model validation
- **Test command**: `pytest backend/tests/test_junction_designs.py -v`
- **Atomic commit**: "feat: junction design database schema"

#### S6-T2: IRC Standard Designs Compilation
- **Description**: Compile 30+ junction designs from IRC:106, IRC:119, IRC:92
- **Files**: `backend/data/irc_junction_designs.json` [NEW]
- **Validation**: JSON schema validation; visual review
- **Atomic commit**: "data: compile IRC junction designs"

#### S6-T3: International Best Practice Designs
- **Description**: Add 20+ designs from MUTCD, UK DMRB, NACTO
- **Files**: `backend/data/international_junction_designs.json` [NEW]
- **Validation**: JSON schema validation
- **Atomic commit**: "data: compile international junction designs"

#### S6-T4: Junction Design Matcher
- **Description**: Match road conditions to appropriate junction designs
- **Files**: `backend/app/services/junction_matcher.py` [NEW]
- **Validation**: Unit test with sample conditions
- **Test command**: `pytest backend/tests/test_junction_matcher.py -v`
- **Atomic commit**: "feat: junction design matching algorithm"

#### S6-T5: AI Gap Filler for Custom Designs
- **Description**: Use Gemini to suggest modifications when no direct match exists
- **Files**: `backend/app/services/junction_ai.py` [NEW]
- **Validation**: Unit test with mock Gemini response
- **Test command**: `pytest backend/tests/test_junction_ai.py -v`
- **Atomic commit**: "feat: AI-powered junction design customization"

#### S6-T6: Junction Design Viewer UI
- **Description**: Frontend gallery page for browsing IRC and international junction designs
- **Files**: `frontend/junctions.html` [NEW], `frontend/js/junction-gallery.js` [NEW]
- **Validation**: Manual - navigate gallery, view design details, verify LHT adaptation notes
- **Atomic commit**: "feat: junction design gallery UI"

---

### Sprint 7: Cost Estimation Engine (1.5 weeks)
**Goal**: Accurate cost estimates based on PWD rates with inflation adjustment

#### S7-T1: PWD Rate Database
- **Description**: Compile schedule of rates for road construction items
- **Files**: `backend/data/pwd_rates.json` [NEW]
- **Validation**: JSON schema validation; sample calculations
- **Atomic commit**: "data: PWD schedule of rates database"

#### S7-T2: Inflation Adjustment Module
- **Description**: Apply inflation based on RBI/CPI data
- **Files**: `backend/app/services/cost/inflation.py` [NEW]
- **Validation**: Unit test with known inflation rates
- **Test command**: `pytest backend/tests/test_inflation.py -v`
- **Atomic commit**: "feat: inflation adjustment for cost estimation"

#### S7-T3: Material Cost Calculator
- **Description**: Calculate material costs for road works
- **Files**: `backend/app/services/cost/material.py` [NEW]
- **Validation**: Unit test with sample BOQ
- **Test command**: `pytest backend/tests/test_material_cost.py -v`
- **Atomic commit**: "feat: material cost calculator"

#### S7-T4: Labor Cost Calculator
- **Description**: Calculate labor costs based on regional rates
- **Files**: `backend/app/services/cost/labor.py` [NEW]
- **Validation**: Unit test with sample work items
- **Test command**: `pytest backend/tests/test_labor_cost.py -v`
- **Atomic commit**: "feat: labor cost calculator"

#### S7-T5: Cost Estimation Aggregator
- **Description**: Combine material + labor + overhead into total estimate
- **Files**: `backend/app/services/cost/estimator.py` [NEW]
- **Validation**: Unit test comparing against manual calculation
- **Test command**: `pytest backend/tests/test_estimator.py -v`
- **Atomic commit**: "feat: cost estimation aggregator"

#### S7-T6: Cost Methodology Documentation
- **Description**: Generate methodology text explaining cost calculations
- **Files**: `backend/app/services/cost/methodology.py` [NEW]
- **Validation**: Unit test for output format
- **Test command**: `pytest backend/tests/test_methodology.py -v`
- **Atomic commit**: "feat: cost methodology documentation generator"

#### S7-T7: Cost Breakdown UI Component
- **Description**: Frontend component displaying itemized cost breakdown with material, labor, overhead
- **Files**: `frontend/js/cost-display.js` [NEW], `frontend/css/cost.css` [NEW]
- **Validation**: Manual - view cost breakdown in results panel, verify itemization
- **Atomic commit**: "feat: cost breakdown UI component"

---

### Sprint 8: Actionable Reports (2 weeks)
**Goal**: Professional PDF reports with named locations, metrics, and implementation steps

#### S8-T1: Reverse Geocoding Service
- **Description**: Convert coordinates to actual road/junction names
- **Files**: `backend/app/services/geocoding.py` [NEW]
- **Validation**: Integration test with sample coordinates
- **Test command**: `pytest backend/tests/test_geocoding.py -v`
- **Atomic commit**: "feat: reverse geocoding for named locations"

#### S8-T2: Report Data Model Enhancement
- **Description**: Extend report model with metrics, methodology, recommendations
- **Files**: `backend/app/models/reports.py`
- **Validation**: Unit test for new fields
- **Test command**: `pytest backend/tests/test_report_model.py -v`
- **Atomic commit**: "feat: enhanced report data model"

#### S8-T3: Before/After Metrics Formatter
- **Description**: Format metrics for before/after comparison
- **Files**: `backend/app/services/metrics_formatter.py` [NEW]
- **Validation**: Unit test with sample metrics
- **Test command**: `pytest backend/tests/test_metrics_formatter.py -v`
- **Atomic commit**: "feat: before/after metrics formatter"

#### S8-T4: Recommendation Formatter with Reasoning
- **Description**: Format recommendations with methodology explanation
- **Files**: `backend/app/services/recommendation_formatter.py` [NEW]
- **Validation**: Unit test for output structure
- **Test command**: `pytest backend/tests/test_recommendation_formatter.py -v`
- **Atomic commit**: "feat: recommendation formatter with reasoning"

#### S8-T5: Enhanced PDF Template
- **Description**: Update Jinja2 template with new sections
- **Files**: `backend/templates/report.html`
- **Validation**: Visual review; sample PDF generation
- **Atomic commit**: "feat: enhanced PDF report template"

#### S8-T6: 30-Day Validation Model Section
- **Description**: Add "30-day plastic/paint validation" section to recommendations
- **Files**: `backend/app/services/validation_model.py` [NEW]
- **Validation**: Unit test for output format
- **Test command**: `pytest backend/tests/test_validation_model.py -v`
- **Atomic commit**: "feat: 30-day validation model recommendations"

#### S8-T7: PDF Visual Regression Test
- **Description**: Automated PDF comparison test against golden copy to detect layout changes
- **Files**: `backend/tests/test_pdf_regression.py` [NEW], `backend/tests/fixtures/golden_report.pdf` [NEW]
- **Validation**: Test compares generated PDF against baseline
- **Test command**: `pytest backend/tests/test_pdf_regression.py -v`
- **Atomic commit**: "test: PDF visual regression test"

---

### Sprint 9: Frontend Enhancements (2 weeks)
**Goal**: Map modes, before/after view, multi-point analysis

#### S9-T1: Mapbox 3D Integration
- **Description**: Add 3D building extrusion and terrain
- **Files**: `frontend/js/map.js`
- **Validation**: Manual test - toggle 3D mode, verify buildings render
- **Atomic commit**: "feat: Mapbox 3D building and terrain mode"

#### S9-T2: Map Style Switcher (Day/Night/Satellite)
- **Description**: Add UI to switch between map styles
- **Files**: `frontend/js/map.js`, `frontend/index.html`, `frontend/css/styles.css`
- **Validation**: Manual test - switch all styles, verify rendering
- **Atomic commit**: "feat: map style switcher"

#### S9-T3: GIS File Upload and Overlay
- **Description**: Allow upload of GeoJSON/Shapefile for custom map layers
- **Files**: `frontend/js/gis-upload.js` [NEW], `frontend/index.html`
- **Validation**: Manual test - upload sample GeoJSON, verify overlay
- **Atomic commit**: "feat: GIS file upload and overlay"

#### S9-T4: Before/After Split View
- **Description**: Side-by-side comparison of current vs proposed state
- **Files**: `frontend/js/comparison.js` [NEW], `frontend/index.html`, `frontend/css/styles.css`
- **Validation**: Manual test - run analysis, toggle comparison view
- **Atomic commit**: "feat: before/after split view comparison"

#### S9-T5: Multi-Point Analysis Mode
- **Description**: Allow users to add multiple analysis points within radius
- **Files**: `frontend/js/app.js`, `frontend/index.html`
- **Validation**: Manual test - add 3 points, verify all analyzed
- **Atomic commit**: "feat: multi-point analysis mode"

#### S9-T6: Enhanced Results Panel
- **Description**: Display top 3 recommendations with expandable methodology
- **Files**: `frontend/js/results.js` [NEW], `frontend/css/styles.css`
- **Validation**: Manual test - verify results layout matches design
- **Atomic commit**: "feat: enhanced results panel with methodology"

#### S9-T7: Multi-Point Analysis API
- **Description**: Backend endpoint to handle batch analysis of multiple points
- **Files**: `backend/app/api/v1/endpoints/analysis.py`
- **Validation**: Unit test for batch endpoint
- **Test command**: `pytest backend/tests/test_multipoint_api.py -v`
- **Atomic commit**: "feat: multi-point analysis batch API"

> **Note**: S9-T7 is a prerequisite for S9-T5 (frontend multi-point mode)

#### S9-T8: E2E Test Suite for Frontend
- **Description**: Playwright tests automating all Sprint 9 frontend features
- **Files**: `tests/e2e/frontend.spec.js` [NEW]
- **Validation**: `npx playwright test tests/e2e/frontend.spec.js`
- **Atomic commit**: "test: E2E test suite for frontend features"

```javascript
// Example E2E test structure
test.describe('Sprint 9 Features', () => {
  test('3D mode toggles buildings', async ({ page }) => { /* ... */ });
  test('style switcher changes map tiles', async ({ page }) => { /* ... */ });
  test('GIS upload adds overlay layer', async ({ page }) => { /* ... */ });
  test('split view shows before/after', async ({ page }) => { /* ... */ });
  test('multi-point adds multiple markers', async ({ page }) => { /* ... */ });
});
```

#### S9-T9: Performance Baseline Measurement
- **Description**: Document current response times before Sprint 10 optimizations
- **Files**: `docs/performance_baseline.md` [NEW]
- **Validation**: Document exists with measured values
- **Atomic commit**: "docs: performance baseline measurement"

---

### Sprint 10: Integration & Polish (1.5 weeks)
**Goal**: End-to-end testing, performance optimization, documentation

#### S10-T0: Cross-Sprint Integration Tests
- **Description**: Tests verifying data flows correctly between sprint modules
- **Files**: `backend/tests/integration/test_cross_sprint.py` [NEW]
- **Validation**: All cross-sprint tests pass
- **Test command**: `pytest backend/tests/integration/test_cross_sprint.py -v`
- **Atomic commit**: "test: cross-sprint integration tests"

```python
# Example cross-sprint test structure
def test_document_data_feeds_physics():
    """S2 → S3: Document data feeding physics engine"""
    
def test_optimization_matches_junction_designs():
    """S5 → S6: GA results matching junction designs"""
    
def test_junction_designs_feed_cost_estimates():
    """S6 → S7: Junction designs feeding cost estimates"""
    
def test_costs_appear_in_reports():
    """S7 → S8: Costs appearing in reports"""
```

#### S10-T1: Full Integration Test Suite
- **Description**: End-to-end tests covering all major flows
- **Files**: `backend/tests/integration/test_full_flow.py` [NEW]
- **Validation**: All integration tests pass
- **Test command**: `pytest backend/tests/integration/ -v`
- **Atomic commit**: "test: comprehensive integration test suite"

#### S10-T1.5: Failure Mode Test Suite
- **Description**: Tests for graceful degradation when external services fail
- **Files**: `backend/tests/test_failure_modes.py` [NEW]
- **Validation**: All failure mode tests pass
- **Test command**: `pytest backend/tests/test_failure_modes.py -v`
- **Atomic commit**: "test: failure mode test suite"

```python
# Example failure mode tests
def test_overpass_timeout_graceful():
    """Verify user-friendly message on Overpass API timeout"""
    
def test_gemini_rate_limit_fallback():
    """Verify graceful degradation when Gemini rate limited"""
    
def test_sumo_crash_recovery():
    """Verify clear error message when SUMO simulation fails"""
    
def test_database_connection_lost():
    """Verify user message on database connection failure"""
```

#### S10-T2: Performance Optimization
- **Description**: Profile and optimize slow paths to meet performance targets
- **Files**: Various, `scripts/benchmark.py` [NEW]
- **Performance Targets**:
  - Single junction analysis: < 10s
  - Multi-point analysis (3 points): < 30s
  - PDF report generation: < 5s
  - SUMO simulation (basic): < 60s
- **Validation**: All benchmarks pass
- **Test command**: `python scripts/benchmark.py`
- **Atomic commit**: "perf: optimize critical paths"

#### S10-T3: Error Handling Enhancement
- **Description**: Improve error messages and recovery
- **Files**: `backend/app/exceptions.py`, `frontend/js/app.js`
- **Validation**: `pytest backend/tests/test_error_handling.py -v`
- **Atomic commit**: "feat: enhanced error handling and messaging"

#### S10-T4: API Documentation Update
- **Description**: Update OpenAPI docs with all new endpoints
- **Files**: Various docstrings
- **Validation**: Review `/api/docs` page
- **Atomic commit**: "docs: update API documentation"

#### S10-T5: User Guide Documentation
- **Description**: Create user guide with screenshots
- **Files**: `docs/USER_GUIDE.md` [NEW]
- **Validation**: Visual review
- **Atomic commit**: "docs: add user guide"

#### S10-T6: Railway Deployment Preparation
- **Description**: Create railway.toml and deployment docs
- **Files**: `railway.toml` [NEW], `docs/DEPLOYMENT.md` [NEW]
- **Validation**: Dry run deployment
- **Atomic commit**: "deploy: Railway deployment configuration"

#### S10-T7: Production Smoke Test
- **Description**: Smoke tests running against deployed production instance
- **Files**: `tests/smoke/test_production.py` [NEW]
- **Validation**: All production smoke tests pass
- **Test command**: `pytest tests/smoke/test_production.py -v --base-url=https://axiom.railway.app`
- **Atomic commit**: "test: production smoke test suite"

---

## API Key Management

All secrets stored in `.env`:

```env
# AI
GEMINI_API_KEY=your_gemini_key

# Maps
MAPBOX_PUBLIC_TOKEN=your_mapbox_public_token
# Keep any Mapbox secret tokens out of the repo (store in a secrets manager / local env only).

# Database
POSTGRES_USER=axiom
POSTGRES_PASSWORD=axiom_secret
POSTGRES_DB=axiom

# Redis
REDIS_URL=redis://redis:6379/0
```

---

## Testing Strategy

| Type | Framework | Location | Command |
|------|-----------|----------|---------|
| Unit Tests | pytest | `*/tests/test_*.py` | `pytest -v` |
| Integration Tests | pytest | `*/tests/integration/` | `pytest tests/integration/ -v` |
| API Tests | pytest + httpx | `backend/tests/test_api_*.py` | `pytest -k api -v` |
| Frontend Tests | Manual | N/A | Visual verification |
| E2E Tests | Playwright | `tests/e2e/` | `npx playwright test` |

---

## Validation Checklist

Each sprint must pass before proceeding:

- [ ] All unit tests pass
- [ ] All integration tests pass
- [ ] Docker containers build successfully
- [ ] Health checks pass
- [ ] Manual verification complete
- [ ] Documentation updated

---

## Risk Mitigation

| Risk | Mitigation |
|------|------------|
| SUMO complexity | Start with basic simulation, iterate |
| OCR accuracy | Use AI extraction as fallback |
| Cost data staleness | Include inflation adjustment, date stamps |
| Performance | Async processing, caching, background jobs |

---

## Success Metrics

- **Analysis completion**: < 60 seconds for typical corridor
- **Report quality**: All recommendations have cost + methodology
- **Data trust**: 100% of data points have trust level assigned
- **Simulation accuracy**: SUMO results within 15% of field observations

---

## Dependencies

| Component | Version | Purpose |
|-----------|---------|---------|
| Python | 3.12 | Backend runtime |
| FastAPI | 0.115+ | API framework |
| SUMO | 1.18+ | Traffic simulation |
| Tesseract | 5.0+ | OCR |
| PostgreSQL | 17+ | Database |
| Redis | 8+ | Caching |
| Mapbox GL JS | 3.0+ | Map rendering |
