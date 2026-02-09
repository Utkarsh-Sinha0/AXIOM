# AXIOM Urban V4.0 - Comprehensive Product Requirements Document

> **AI-Powered Urban Traffic Corridor Intelligence Platform**

---

## 1. Executive Summary

**AXIOM Urban** is a professional-grade, AI-augmented traffic corridor analysis platform that transforms how Government Traffic Authorities and Urban Planning Consultants analyze, optimize, and redesign road networks. The platform combines:

- **Google Gemini 2.0 AI** for intelligent orchestration and document understanding
- **Physics-Based Simulation** (SUMO, LWR, HCM models) for accurate traffic modeling
- **RAG (Retrieval Augmented Generation)** for Indian Road Congress (IRC) compliance
- **Real-time WebSocket Streaming** for live analysis progress updates
- **Professional PDF Reports** with actionable, implementation-ready recommendations

### Mission Statement
Reduce traffic congestion-related economic losses and improve road safety by making sophisticated traffic engineering analysis accessible, fast, and compliant with IRC standards.

---

## 2. Target Users & Personas

| Persona | Role | Primary Goals | Pain Points |
|---------|------|---------------|-------------|
| 🏛️ **Aarav** | Government Traffic Authority Officer | Justify infrastructure budgets with data-driven analysis | Manual surveys take months; consultants are expensive |
| 🏙️ **Priya** | Urban Planner (Municipal Corp.) | Design junction improvements that reduce congestion | No access to simulation tools; relies on outdated design manuals |
| 👷 **Rahul** | Civil Engineer (Consulting) | Produce IRC-compliant traffic impact assessments | License costs for VISSIM/Synchro are prohibitive |
| 🔬 **Meera** | Transportation Researcher | Validate traffic models against real-world data | Lack of integrated tools for Braess paradox detection |
| ⚙️ **Admin** | IT Operations | Deploy, monitor, and scale the platform | Microservice complexity, observability gaps |

---

## 3. Core Capabilities

### 3.1 Agentic AI Orchestration
The platform uses a **multi-stage agentic pipeline** powered by Gemini 2.0:

```mermaid
graph LR
    A[User Input] --> B[Data Ingestion]
    B --> C[RAG Knowledge Retrieval]
    C --> D[Physics Simulation]
    D --> E[Design Generation]
    E --> F[Cost Estimation]
    F --> G[Report Generation]
```

**Key Tools Available to Agent:**
1. `fetch_osm_topology` - Road network from OpenStreetMap
2. `calculate_lwr_shockwaves` - LWR physics model for traffic flow
3. `run_braess_analysis` - Detect Braess paradox scenarios
4. `run_sumo_simulation` - Microsimulation with SUMO
5. `generate_design_alternatives` - IRC-compliant junction designs
6. `calculate_costs` - PWD rate-based cost estimation
7. `retrieve_knowledge` - RAG-based IRC code lookup
8. `generate_report` - Professional PDF generation

### 3.2 Physics Engine Capabilities

| Model | Purpose | Implementation |
|-------|---------|----------------|
| **LWR Model** | Traffic shockwave propagation | Lighthill-Whitham-Richards first-order flow model |
| **Queue Model** | Junction queue length estimation | HCM-based queue length formulas |
| **Braess Detector** | Identify counter-intuitive capacity issues | NetworkX graph analysis |
| **Pedestrian Model** | NMT crossing time analysis | IRC:103 pedestrian flow standards |
| **Stress Tester** | Peak load scenario analysis | +20% volume + adverse conditions |
| **SUMO Simulation** | Microscopic traffic simulation | TraCI integration with genetic optimization |

### 3.3 Design Generation Matrix

The system generates **17+ junction geometry types** including:

| Category | Designs |
|----------|---------|
| **Signalized** | 4-arm signal, 3-arm signal, Pelican crossing |
| **Roundabouts** | Mini, Normal, Turbo, Magic (Dutch) |
| **Grade Separated** | Flyover, Underpass, Cloverleaf |
| **Priority Control** | Stop control, Yield control, Channelized |
| **Innovative** | Diverging Diamond, Continuous Flow, Superstreet |

### 3.4 RAG Knowledge System

The platform includes a comprehensive knowledge base with:

- **IRC Standards**: IRC:65, IRC:92, IRC:103, IRC:106, IRC:119
- **International Standards**: MUTCD, UK DMRB, NACTO guidelines
- **Design Catalogs**: 30+ junction designs with applicability rules
- **Cost Databases**: PWD schedule of rates with inflation adjustment

---

## 4. Technical Architecture

### 4.1 System Components

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                           AXIOM Urban V4.0                                   │
├─────────────────────────────────────────────────────────────────────────────┤
│  INGRESS LAYER                                                               │
│  └── nginx (TLS termination, routing, rate limiting)                        │
├─────────────────────────────────────────────────────────────────────────────┤
│  FRONTEND (React 19 + TypeScript + Vite)                                    │
│  ├── MapLibre GL for interactive mapping                                    │
│  ├── Zustand for state management                                           │
│  ├── Tailwind CSS for styling                                               │
│  └── WebSocket client for real-time updates                                 │
├─────────────────────────────────────────────────────────────────────────────┤
│  API LAYER (FastAPI + Async)                                                │
│  ├── /api/v1/analysis     - Analysis job management                        │
│  ├── /api/v1/documents    - Document upload & parsing                       │
│  ├── /api/v1/reports      - Report generation & download                    │
│  ├── /api/v1/health       - Health checks (live, ready, deep)               │
│  └── WebSocket /ws/analysis/{job_id} - Real-time progress                   │
├─────────────────────────────────────────────────────────────────────────────┤
│  ORCHESTRATION LAYER                                                        │
│  ├── Agent Orchestrator   - Gemini 2.0 multi-stage pipeline                 │
│  ├── Tool Router          - Function calling dispatch (12+ tools)           │
│  ├── Thought Logger       - Agent reasoning capture                         │
│  └── Stage Manager        - Pipeline state machine                          │
├─────────────────────────────────────────────────────────────────────────────┤
│  RAG LAYER                                                                   │
│  ├── Chunker              - Document segmentation                           │
│  ├── Indexer              - Sentence-transformers embeddings                │
│  ├── Retriever            - Hybrid BM25 + semantic search                   │
│  └── Knowledge Base       - IRC standards + design catalogs                 │
├─────────────────────────────────────────────────────────────────────────────┤
│  PHYSICS ENGINE (gRPC Server)                                                │
│  ├── LWR Service          - Shockwave propagation                           │
│  ├── Queue Service        - Junction queue analysis                         │
│  ├── Braess Service       - Paradox detection                               │
│  ├── Pedestrian Service   - NMT flow modeling                               │
│  ├── Stress Service       - Peak load testing                               │
│  └── SUMO Service         - Microsimulation                                 │
│      ├── Network Builder  - OSM → SUMO .net.xml                             │
│      ├── Demand Generator - Traffic patterns → .rou.xml                     │
│      ├── Simulation Runner- TraCI execution                                 │
│      ├── Metrics Extractor- Delay, queue, throughput                        │
│      └── Genetic Optimizer- Signal timing optimization                      │
├─────────────────────────────────────────────────────────────────────────────┤
│  WORKER LAYER (Background Processing)                                       │
│  ├── Redis Queue Consumer - Job processing                                  │
│  ├── Report Generator     - WeasyPrint PDF generation                       │
│  └── Cache Warmup         - Pre-computation                                 │
├─────────────────────────────────────────────────────────────────────────────┤
│  DATA LAYER                                                                  │
│  ├── PostgreSQL 17 + PostGIS 3.5 - Spatial database                         │
│  ├── Redis 8              - Cache, queue, pub/sub                           │
│  └── File Storage         - Reports, uploads, simulation artifacts          │
├─────────────────────────────────────────────────────────────────────────────┤
│  OBSERVABILITY                                                               │
│  ├── Prometheus           - Metrics collection                              │
│  ├── Grafana              - Dashboards                                      │
│  └── Structured Logging   - JSON logs with request tracing                  │
└─────────────────────────────────────────────────────────────────────────────┘
```

### 4.2 Container Topology

| Service | Role | Port | Health Check |
|---------|------|------|--------------|
| `nginx` | Ingress/reverse proxy | 443, 80 | TCP |
| `api` | FastAPI HTTP service | 8000 | `/api/v1/health/live` |
| `worker` | Background job runner | - | N/A (non-HTTP) |
| `physics` | gRPC simulation engine | 50051 | gRPC health |
| `frontend` | React app server | 5173 | TCP |
| `postgres` | Primary database | 5432 | pg_isready |
| `redis` | Cache + queue | 6379 | redis-cli ping |
| `migrate` | One-shot migrations | - | Exit 0 |
| `prometheus` | Metrics (optional) | 9090 | TCP |
| `grafana` | Dashboards (optional) | 3000 | TCP |

---

## 5. Feature Matrix

### P0 - Must Have (Current Release)

| # | Feature | Description | Status |
|---|---------|-------------|--------|
| F1 | Corridor Selection | Single/multi-junction selection on interactive map | ✅ Implemented |
| F2 | AI Orchestrator | Multi-stage Gemini pipeline with tool routing | ✅ Implemented |
| F3 | Physics Simulation | LWR, Queue, Pedestrian, Stress models via gRPC | ✅ Implemented |
| F4 | SUMO Integration | SUMO microsimulation with genetic optimization | ✅ Implemented |
| F5 | Braess Detection | Counter-intuitive capacity issue identification | ✅ Implemented |
| F6 | Design Alternatives | 17+ IRC-compliant junction geometry types | ✅ Implemented |
| F7 | IRC Compliance | Automated IRC:106 and IRC:119 checking | ✅ Implemented |
| F8 | Real-time Progress | WebSocket streaming of analysis stages | ✅ Implemented |
| F9 | PDF Reports | Professional WeasyPrint reports | ✅ Implemented |
| F10 | Authentication | JWT-based auth with RBAC | ✅ Implemented |
| F11 | Document Ingestion | PDF/CSV upload with AI extraction | ✅ Implemented |
| F12 | Cost Estimation | PWD rate-based projections | ✅ Implemented |

### P1 - Should Have (V4.1)

| # | Feature | Description | Status |
|---|---------|-------------|--------|
| F13 | Multi-user Collaboration | Shared sessions with role-based editing | 📋 Planned |
| F14 | Historical Comparison | Before/after metrics across time | 📋 Planned |
| F15 | 3D Visualization | Three.js junction rendering | 📋 Planned |

### P2 - Nice to Have (V5.0)

| # | Feature | Description | Status |
|---|---------|-------------|--------|
| F16 | Mobile Responsive | Full mobile/tablet support | 📋 Planned |
| F17 | Offline Mode | Service worker for offline viewing | 📋 Planned |
| F18 | Multi-language | Hindi, Tamil, Marathi localization | 📋 Planned |

---

## 6. Workflow Orchestration

### 6.1 Analysis Pipeline Stages

```mermaid
stateDiagram-v2
    [*] --> INGESTION
    INGESTION --> KNOWLEDGE_RETRIEVAL
    KNOWLEDGE_RETRIEVAL --> LWR_ANALYSIS
    LWR_ANALYSIS --> BRAESS_DETECTION
    BRAESS_DETECTION --> DESIGN_GENERATION
    DESIGN_GENERATION --> SUMO_SIMULATION
    SUMO_SIMULATION --> COST_ESTIMATION
    COST_ESTIMATION --> REPORT_GENERATION
    REPORT_GENERATION --> [*]
    
    note right of INGESTION
        OSM topology fetch
        Document parsing
        Data validation
    end note
    
    note right of KNOWLEDGE_RETRIEVAL
        IRC code lookup
        Design catalog search
        Context augmentation
    end note
    
    note right of SUMO_SIMULATION
        Baseline scenario
        Max Throughput
        Max Safety
        Balanced
    end note
```

### 6.2 Stage Details

| Stage | Tools Used | Outputs |
|-------|------------|---------|
| **INGESTION** | `fetch_osm_topology`, Document Parser | Road network graph, junction detection |
| **KNOWLEDGE_RETRIEVAL** | RAG Retriever | IRC compliance rules, design guidelines |
| **LWR_ANALYSIS** | `calculate_lwr_shockwaves` | Critical links, congestion hotspots |
| **BRAESS_DETECTION** | `run_braess_analysis` | Paradox junctions, capacity warnings |
| **DESIGN_GENERATION** | `generate_design_alternatives` | 3+ ranked junction designs |
| **SUMO_SIMULATION** | `run_sumo_simulation` | Delay, queue length, throughput metrics |
| **COST_ESTIMATION** | `calculate_costs` | BOQ, labor, materials, inflation-adjusted |
| **REPORT_GENERATION** | `generate_report` | Professional PDF with geometry drawings |

---

## 7. Data Flow Architecture

```mermaid
flowchart TB
    subgraph User_Input["📍 User Input"]
        MAP[Map Selection]
        DOC[Document Upload]
        PARAMS[Analysis Parameters]
    end
    
    subgraph Ingestion["📥 Data Ingestion"]
        OSM[OpenStreetMap API]
        GEMINI_VISION[Gemini 2.0 Vision]
        VALIDATOR[Data Validator]
    end
    
    subgraph RAG["🧠 RAG Context"]
        CHUNKER[Chunker]
        EMBEDDER[Sentence Transformers]
        RETRIEVER[Hybrid Retriever]
        KB[Knowledge Base]
    end
    
    subgraph Physics["⚡ Physics Engine"]
        LWR[LWR Model]
        QUEUE[Queue Model]
        BRAESS[Braess Detector]
        PED[Pedestrian Model]
        STRESS[Stress Tester]
    end
    
    subgraph SUMO["🚗 SUMO Simulation"]
        NETBUILD[Network Builder]
        DEMAND[Demand Generator]
        RUNNER[Simulation Runner]
        GA[Genetic Optimizer]
        METRICS[Metrics Extractor]
    end
    
    subgraph Output["📊 Outputs"]
        DESIGNS[Design Alternatives]
        COSTS[Cost Estimates]
        REPORT[PDF Report]
    end
    
    MAP --> OSM
    DOC --> GEMINI_VISION
    PARAMS --> VALIDATOR
    
    OSM --> VALIDATOR
    GEMINI_VISION --> VALIDATOR
    
    VALIDATOR --> CHUNKER
    CHUNKER --> EMBEDDER
    EMBEDDER --> RETRIEVER
    KB --> RETRIEVER
    
    RETRIEVER --> LWR
    RETRIEVER --> QUEUE
    RETRIEVER --> BRAESS
    RETRIEVER --> PED
    
    LWR --> STRESS
    QUEUE --> STRESS
    BRAESS --> STRESS
    PED --> STRESS
    
    STRESS --> NETBUILD
    NETBUILD --> DEMAND
    DEMAND --> RUNNER
    RUNNER --> GA
    GA --> METRICS
    
    METRICS --> DESIGNS
    DESIGNS --> COSTS
    COSTS --> REPORT
```

---

## 8. Non-Functional Requirements

### 8.1 Performance Targets

| Metric | Target | Current |
|--------|--------|---------|
| API response time (p95) | < 200ms | ~150ms |
| Analysis pipeline completion (500m) | < 5 min | ~2.5 min |
| WebSocket message latency | < 100ms | < 50ms |
| Map tile load time | < 1s | < 500ms |
| PDF generation time | < 30s | ~15s |
| SUMO simulation (basic) | < 60s | ~45s |

### 8.2 Scalability

| Metric | Target |
|--------|--------|
| Concurrent analysis jobs | 10 per instance |
| Concurrent users | 100 per instance |
| Database connections | 200 max (pooled) |
| Horizontal scaling | Stateless API; scale via replicas |

### 8.3 Security

| Requirement | Implementation |
|-------------|----------------|
| Authentication | JWT tokens with configurable expiry |
| Authorization | Role-based (analyst, admin) |
| Data at rest | PostgreSQL with data checksums |
| Data in transit | TLS 1.3 via nginx |
| Secret management | Environment variables only |
| Rate limiting | 10 req/min per IP (configurable) |
| CORS | Whitelist-only in production |

### 8.4 Reliability

| Metric | Target |
|--------|--------|
| Uptime | 99.5% (monthly) |
| RTO | < 1 hour |
| RPO | < 1 hour (Redis AOF + PG WAL) |
| Error rate | < 1% of requests |
| WebSocket reconnection | Exponential backoff, 8 retries |

---

## 9. Key Success Metrics

| KPI | Target (6 months) | Measurement |
|-----|-------------------|-------------|
| Monthly Active Users | 500 | Auth token issuance |
| Analyses completed/month | 2,000 | Job completion count |
| Analysis completion rate | > 90% | completed / total |
| User satisfaction (NPS) | > 40 | In-app survey |
| Report downloads/month | 1,000 | PDF endpoint hits |
| API uptime | > 99.5% | Prometheus/Grafana |

---

## 10. Competitive Differentiation

| Competitor | Strengths | AXIOM Advantages |
|------------|-----------|------------------|
| PTV VISSIM | Industry standard | Free/open; AI-powered; IRC compliance |
| Synchro/SimTraffic | Widely used | Web-based; real-time collaboration |
| SUMO (standalone) | Free; powerful | Integrated AI orchestration; auto-reporting |
| Google Maps | Real-time data | Simulation + design recommendations |

---

## 11. Roadmap

### V4.0 (Current)
- ✅ Full agentic AI pipeline
- ✅ SUMO genetic optimization
- ✅ JWT authentication
- ✅ Production Docker Compose
- ✅ Comprehensive documentation

### V4.1 (Q3 2026)
- 📋 Multi-user collaboration
- 📋 Historical comparison
- 📋 Enhanced mobile responsiveness

### V5.0 (Q1 2027)
- 📋 3D junction visualization
- 📋 Multi-language support
- 📋 Kubernetes deployment
- 📋 Google Maps traffic integration
