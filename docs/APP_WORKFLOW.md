# AXIOM URBAN V4.0 - Application Workflow & User Guide

**Version:** 4.0 (Engineering Grade)
**Theme:** Google Antigravity (Physics-based, Light, Clean)

---

## 1. System Overview

AXIOM URBAN V4.0 is a professional traffic engineering platform that uses **Agentic AI** to design, simulate, and economic-test road infrastructure upgrades. Unlike wrappers that just "chat" about traffic, AXIOM physically rebuilds microscopic simulation models (SUMO) to test its ideas.

### Core Capabilities
*   **Geometric Mutation**: Programmatically adding lanes, widening roads, and changing junction types (Signal <-> Roundabout).
*   **Comparative Simulation**: Running "Base Case" vs. "Design A/B" vs. "Stress Test" in parallel.
*   **Economic ROI**: Calculating Payback Period and Benefit-Cost Ratio (BCR) using Indian Standard rates.

---

## 2. User Journey: Step-by-Step

### Phase 1: Setup & Input
**Interface:** `AnalysisSetupForm` (Draggable Left Panel)

1.  **Launch**: Open the dashboard. You will see a clean, interactive map.
2.  **Locate**: Type a natural language query in the floating search bar (e.g., *"Indiranagar 100ft Road Junction"*).
    *   *Backend*: `GeocodingService` resolves this to a Latitude/Longitude bounding box.
3.  **Scope**: Drag the **Radius Slider** to set your context [50m - 1000m].
    *   *Visual*: The map view updates to show the analysis circle.
    *   *Context*: The system automatically identifies "Context Features" (Schools, Hospitals) within this radius.
4.  **Constraints**:
    *   **Peak Timings**: Select "Morning Peak", "Evening Peak", or "Festival".
    *   **Future Growth**: Input expected annual traffic growth (default: 5%).

### Phase 2: Agent Processing (The "Brain")
**Interface:** WebSocket Progress Stream

Once you click **"Run Engineering Simulation"**, the Agent takes over:

0.  **Data Ingestion (Optional)**:
    *   **Drag & Drop**: PDF Reports, Traffic Surveys (CSV), or Intersection Images.
    *   **AI Extraction**: Gemini 2.0 Vision parses volumes and geometry with confidence scores.

1.  **Ingestion**:
    *   Fetches road network from **OpenStreetMap (OSM)** via `GISService`.
    *   **Custom Upload**: Merges user-uploaded GeoJSON zones if provided.
    *   Validates input data against **IRC (Indian Road Congress)** schemas.
2.  **Knowledge Retrieval**:
    *   Consults `KnowledgeBase` for relevant codes (e.g., *IRC:65 for Roundabouts*).
    *   Checks adaptation rules (e.g., *"Bus Priority is active"*).
3.  **Design Generation**:
    *   The Agent proposes 3 distinct candidates:
        *   **Option A**: Signal Optimization (Low Cost).
        *   **Option B**: Geometric Correction (Medium Cost).
        *   **Option C**: Infrastructure Overhaul (High Cost - e.g., Grade Separator).

### Phase 3: Physics Simulation (The "Engine")
**Interface:** Background Process (SUMO)

The `HybridSimulationEngine` executes simulations in parallel:

1.  **Genetic Optimizer (GA)**:
    *   Evolves signal timing plans (Green Splits) over 50 generations.
    *   Optimizes for *Total Delay Minimization*.
2.  **Comparative Runner**:
    *   Tests discrete geometric changes (Roundabout vs Signal).
    *   The `NetworkBuilder` physically modifies the `.net.xml` file.
    *   *Example*: `add_lane(edge="E1", width=3.5)` actually creates a new lane in the simulation.
3.  **Traffic Demand**:
    *   Trips are generated based on your input volumes + Future Growth %.
4.  **Stress Testing**:
    *   A "Worst Case" scenario is run (e.g., +20% volume spike + Rain friction).
5.  **Scoring**:
    *   **Safety Score**: Algorithm estimates conflicts (TTC - Time To Collision).
    *   **Efficiency**: Measures Average Delay per Vehicle.

### Phase 4: Economics & Reporting
**Interface:** `DesignReport` (Right Panel)

1.  **Cost Estimation**:
    *   `EconomicsEngine` calculates Bill of Quantities (BOQ).
    *   *Formula*: `(Asphalt_sqm * Rate) + (Kerb_m * Rate) + ...`
2.  **ROI Calculation**:
    *   *Benefits*: Value of Time Saved (₹150/hr) + Fuel Saved.
    *   *Payback*: Years to recover investment.
3.  **Visualization**:
    *   The Right Panel slides in with the results.
    *   **Tabs**: Toggle between "Safety Focus", "Efficiency Focus", and "Balanced".
    *   **Phasing Plan**: See the step-by-step construction guide.

---

## 3. Technical Architecture

### Component Interaction

```mermaid
graph TD
    User[User Input] --> Frontend(AnalysisSetupForm)
    Frontend --> BackendAPI(FastAPI)
    
    BackendAPI --> Agent(Gemini Orchestrator)
    
    Agent --> KB[Knowledge Base (IRC Codes)]
    Agent --> GIS[GIS Service (OSM)]
    
    Agent -- "Propose Designs" --> Physics(SUMO Engine)
    
    subgraph Physics Engine
        Mutator[Geometric Mutator]
        Sim[Comparative Runner]
        Stress[Stress Tester]
        Mutator --> Sim
        Sim --> Stress
    end
    
    Physics -- "Sim Results" --> Econ[Economics Engine]
    
    Econ --> Report[Design Report Generator]
    Report --> Frontend
```

### Key Python Modules
*   `backend/app/domain/schemas.py`: Strict data contracts.
*   `physics/sumo/network_builder.py`: Geometric reconstruction logic.
*   `physics/economics_engine.py`: Financial modeling.
*   `backend/app/agent/knowledge_base.py`: Digital library of IRC standards.

---

## 4. Troubleshooting

*   **"Radius too large"**: Keep radius under 2000m for micro-simulation accuracy.
*   **"No solution found"**: If constraints are too tight (e.g., "Non-removable Heritage Structure"), the Agent may report a conflict.
*   **Comparison Failed**: Ensure Base Case volumes are realistic; infinite queues in Base Case make comparison math invalid.
