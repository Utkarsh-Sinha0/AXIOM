# AXIOM Urban V4.0 - Architecture & Workflow Diagrams

## 1. High-Level System Architecture

```mermaid
graph TB
 subgraph Client["Client Layer"]
 BROWSER[Web Browser]
 MOBILE[Mobile Client]
 end
 
 subgraph Ingress["Ingress"]
 NGINX[nginx<br/>TLS + Routing]
 end
 
 subgraph Frontend["Frontend"]
 REACT[React 19 + Vite]
 MAPLIBRE[MapLibre GL]
 ZUSTAND[Zustand State]
 WS_CLIENT[WebSocket Client]
 end
 
 subgraph API["API Layer"]
 FASTAPI[FastAPI]
 WS_SERVER[WebSocket Server]
 AUTH[JWT Auth]
 end
 
 subgraph Orchestration["Orchestration"]
 AGENT[Agent Orchestrator]
 TOOL_ROUTER[Tool Router]
 THOUGHT_LOG[Thought Logger]
 STAGES[Stage Manager]
 end
 
 subgraph RAG["RAG System"]
 CHUNKER[Chunker]
 EMBEDDER[Embeddings]
 RETRIEVER[Hybrid Retriever]
 KB[Knowledge Base]
 end
 
 subgraph Physics["Physics Engine"]
 GRPC[gRPC Server]
 LWR[LWR Model]
 QUEUE[Queue Model]
 BRAESS[Braess Detector]
 PED[Pedestrian Model]
 SUMO[SUMO Simulation]
 end
 
 subgraph Worker["Worker"]
 REDIS_Q[Redis Queue]
 JOB_PROC[Job Processor]
 PDF_GEN[PDF Generator]
 end
 
 subgraph Data["Data Layer"]
 POSTGRES[(PostgreSQL<br/>+ PostGIS)]
 REDIS[(Redis)]
 FILES[File Storage]
 end
 
 subgraph External["External"]
 OSM[OpenStreetMap]
 GEMINI[Google Gemini 2.0]
 end
 
 BROWSER --> NGINX
 MOBILE --> NGINX
 NGINX --> REACT
 NGINX --> FASTAPI
 
 REACT --> MAPLIBRE
 REACT --> ZUSTAND
 REACT --> WS_CLIENT
 WS_CLIENT --> WS_SERVER
 
 FASTAPI --> AUTH
 FASTAPI --> AGENT
 WS_SERVER --> AGENT
 
 AGENT --> TOOL_ROUTER
 AGENT --> THOUGHT_LOG
 AGENT --> STAGES
 TOOL_ROUTER --> RAG
 TOOL_ROUTER --> GRPC
 
 CHUNKER --> EMBEDDER
 EMBEDDER --> RETRIEVER
 KB --> RETRIEVER
 
 GRPC --> LWR
 GRPC --> QUEUE
 GRPC --> BRAESS
 GRPC --> PED
 GRPC --> SUMO
 
 FASTAPI --> REDIS_Q
 REDIS_Q --> JOB_PROC
 JOB_PROC --> PDF_GEN
 
 FASTAPI --> POSTGRES
 FASTAPI --> REDIS
 JOB_PROC --> POSTGRES
 SUMO --> FILES
 PDF_GEN --> FILES
 
 AGENT --> GEMINI
 TOOL_ROUTER --> OSM
```

---

## 2. Workflow Orchestration Diagram

```mermaid
flowchart TB
 subgraph Input["Step 1: Map Markings / Data Ingestion"]
 A1[User selects junction on map]
 A2[Upload PDF/Images/CSV]
 A3[Set analysis parameters]
 end
 
 subgraph Context["Step 2: Gemini + RAG Context"]
 B1[Gemini Vision extracts data]
 B2[OCR on uploaded documents]
 B3[Parse traffic volumes]
 B4[RAG retrieves IRC codes]
 B5[Context augmentation]
 end
 
 subgraph Physics["Step 3: Physics Engine + SUMO"]
 C1[Fetch OSM topology]
 C2[RAG provides context]
 C3[LWR shockwave analysis]
 C4[Queue length calculation]
 C5[Braess paradox detection]
 C6[Pedestrian flow modeling]
 end
 
 subgraph Geometry["Step 4: Junction Geometry Forms"]
 D1[Analyze current geometry]
 D2[Match to IRC designs]
 D3[Generate alternatives]
 D4[Track/road combinations]
 end
 
 subgraph Simulation["Step 5: Generate Scenarios"]
 E1[Build SUMO network]
 E2[Generate demand patterns]
 E3[Run simulations]
 E4[Extract metrics]
 end
 
 subgraph Scenarios["Step 6: Scenario Analysis"]
 F1[Baseline simulation]
 F2[Max Throughput scenario]
 F3[Max Safety scenario]
 F4[Balanced scenario]
 F5[Genetic optimization]
 end
 
 subgraph Report["Step 7: Comprehensive Report"]
 G1[Cost estimation - PWD rates]
 G2[Gemini synthesizes insights]
 G3[3D visualization plans]
 G4[Implementation phases]
 G5[Separate metrics per model]
 G6[PDF report generation]
 end
 
 A1 --> B1
 A2 --> B2
 A3 --> B4
 
 B1 --> B3
 B2 --> B3
 B3 --> B5
 B4 --> B5
 
 B5 --> C1
 C1 --> C2
 C2 --> C3
 C3 --> C4
 C4 --> C5
 C5 --> C6
 C6 --> D1
 
 D1 --> D2
 D2 --> D3
 D3 --> D4
 
 D4 --> E1
 E1 --> E2
 E2 --> E3
 E3 --> E4
 
 E4 --> F1
 F1 --> F2
 F2 --> F3
 F3 --> F4
 F4 --> F5
 
 F5 --> G1
 G1 --> G2
 G2 --> G3
 G3 --> G4
 G4 --> G5
 G5 --> G6
```

---

## 3. Component Interaction Diagram

```mermaid
sequenceDiagram
 participant U as User
 participant F as Frontend
 participant A as API
 participant O as Orchestrator
 participant G as Gemini AI
 participant R as RAG
 participant P as Physics gRPC
 participant S as SUMO
 participant D as Database
 
 U->>F: Select junction + params
 F->>A: POST /analysis
 A->>D: Create job
 A->>F: job_id
 F->>A: WebSocket connect
 
 A->>O: Start pipeline
 
 O->>G: System prompt + tools
 G->>O: Call fetch_osm_topology
 O->>P: gRPC: FetchTopology
 P-->>O: Road network
 O->>D: Store topology
 
 O->>G: Topology result
 G->>O: Call retrieve_knowledge
 O->>R: Query IRC codes
 R-->>O: Compliance rules
 
 O->>G: Knowledge context
 G->>O: Call calculate_lwr
 O->>P: gRPC: RunLWR
 P-->>O: Shockwave analysis
 O->>F: WS: Stage update
 
 O->>G: LWR result
 G->>O: Call run_braess
 O->>P: gRPC: BraessAnalysis
 P-->>O: Paradox detection
 
 O->>G: Braess result
 G->>O: Call generate_designs
 O->>D: Query design catalog
 D-->>O: Matching designs
 O->>F: WS: Stage update
 
 O->>G: Designs ready
 G->>O: Call run_sumo
 O->>S: gRPC: RunSimulation
 S->>S: Build network
 S->>S: Generate demand
 S->>S: Execute scenarios
 S-->>O: Metrics
 O->>F: WS: Stage update
 
 O->>G: SUMO results
 G->>O: Call calculate_costs
 O->>D: Query PWD rates
 D-->>O: Cost breakdown
 
 O->>G: Cost estimates
 G->>O: Call generate_report
 O->>D: Compile report data
 O->>D: Generate PDF
 O->>F: WS: Complete
 
 F->>U: Display results
 U->>F: Download PDF
 F->>A: GET /reports/{id}/pdf
 A-->>F: PDF file
```

---

## 4. Comparison with Handwritten Workflow

### Your Handwritten Design (Interpreted):

| Step | Your Description | System Implementation |
|------|------------------|----------------------|
| **1** | Map markings / Data Ingestion Gemini coded context + uploaded data, images + PDF + DEN maps files | **INGESTION Stage**: OSM topology fetch, Document upload with Gemini Vision extraction, PDF parsing |
| **2** | Physics Engine + SUMO RAG context | **LWR_ANALYSIS + SUMO_SIMULATION**: Physics gRPC calls with RAG-augmented context from IRC knowledge base |
| **3** | Forms actual junction geometry that junction/track or combination of them | **DESIGN_GENERATION**: Matches current junction to 17+ IRC/international junction types, generates alternatives |
| **4** | Generate on the city some geometry of all selected junction (for each junction/roads) | **Network Builder**: Converts OSM to SUMO .net.xml, applies geometric mutations per design |
| **5** | Subject, Fastest, Balanced + Baseline simulations - makes | **SUMO Scenarios**: Runs 4 scenarios: `baseline`, `max_throughput`, `max_safety`, `balanced` |
| **6** | Using all information & cost engine + Gemini additions context forms comprehensive report with 3D maps, placement of plans, both models & two actual implementation plans & separate metrics | **REPORT_GENERATION**: Cost estimation (PWD rates), Gemini synthesis, design drawings, implementation phases, per-design metrics |

### Architecture Alignment:

```mermaid
graph LR
 subgraph Your_Design["Your Handwritten Flow"]
 H1[1. Map Markings<br/>Data Ingestion]
 H2[2. Physics + SUMO<br/>+ RAG Context]
 H3[3. Junction Geometry<br/>Forms]
 H4[4. Generate All<br/>Junctions]
 H5[5. Scenario<br/>Simulations]
 H6[6. Comprehensive<br/>Report]
 end
 
 subgraph Actual_System["AXIOM Implementation"]
 S1[INGESTION<br/>Stage]
 S2[LWR + BRAESS<br/>+ RAG]
 S3[DESIGN_GENERATION<br/>Stage]
 S4[Network Builder<br/>+ Demand Gen]
 S5[SUMO 4-Scenario<br/>Runner]
 S6[COST + REPORT<br/>Generation]
 end
 
 H1 -.->|matches| S1
 H2 -.->|matches| S2
 H3 -.->|matches| S3
 H4 -.->|matches| S4
 H5 -.->|matches| S5
 H6 -.->|matches| S6
```

### Verdict: **Architecture Alignment is STRONG**

Your handwritten workflow **closely matches** the implemented system:

| Aspect | Alignment | Notes |
|--------|-----------|-------|
| Data Ingestion | 100% | Map + PDF + Images supported |
| RAG Integration | 100% | IRC knowledge base with hybrid retrieval |
| Physics Engine | 100% | LWR, Queue, Braess, Pedestrian models |
| Junction Geometry | 100% | 17+ design types with mutation support |
| Scenario Simulations | 100% | 4 scenarios: baseline, throughput, safety, balanced |
| Cost + Report | 100% | PWD rates, separate metrics, PDF with drawings |

---

## 5. Deployment Architecture

```mermaid
graph TB
 subgraph Production["Production (Docker Compose)"]
 subgraph Public["Public Network"]
 LB[Load Balancer / nginx]
 end
 
 subgraph App["Application Network"]
 API1[api:8000]
 API2[api:8000]
 WORKER1[worker]
 WORKER2[worker]
 FRONTEND[frontend:3000]
 end
 
 subgraph Physics_Net["Physics Network"]
 PHYSICS[physics:50051]
 end
 
 subgraph Data_Net["Data Network"]
 PG[(postgres:5432)]
 REDIS[(redis:6379)]
 VOL[Volumes]
 end
 
 subgraph Monitoring["Monitoring Network"]
 PROM[prometheus:9090]
 GRAF[grafana:3000]
 end
 end
 
 LB --> API1
 LB --> API2
 LB --> FRONTEND
 
 API1 --> REDIS
 API2 --> REDIS
 REDIS --> WORKER1
 REDIS --> WORKER2
 
 API1 --> PG
 API2 --> PG
 WORKER1 --> PG
 WORKER2 --> PG
 
 API1 --> PHYSICS
 API2 --> PHYSICS
 WORKER1 --> PHYSICS
 WORKER2 --> PHYSICS
 
 PHYSICS --> VOL
 WORKER1 --> VOL
 WORKER2 --> VOL
 
 API1 --> PROM
 API2 --> PROM
 PHYSICS --> PROM
 PROM --> GRAF
```
