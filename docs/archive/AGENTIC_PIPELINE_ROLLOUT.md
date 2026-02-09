# Agentic Pipeline Multi-PR Rollout Plan

This plan breaks the full agentic pipeline redesign into multi-PR, multi-week phases.
Each PR is scoped to a single sprint deliverable and is independently testable.

## Phase 0: Sprint 1 — Baseline Establishment & Schema Foundation
**Goal:** Persist baseline scenario metrics and enable storage of design alternatives and comparisons.

**PR scope:**
- Add DB models: `BaselineScenario`, `DesignAlternative`, `DesignComparison`.
- Alembic migration for new tables + indexes.
- Baseline service to compute and store baseline metrics.
- Tool schema + tool router entry for `compute_baseline`.
- Unit tests for models, baseline service, and tool routing.

**Exit criteria:**
- Migration applies cleanly.
- Baseline scenario can be computed and persisted for an existing job.
- Tests for new models and service pass.

## Phase 1: Sprint 2 — RAG Overhaul
**Goal:** Inject RAG context into Gemini reasoning with reranking and dynamic weighting.

**PR scope:**
- Cross-encoder reranker in retriever.
- Dynamic source weighting based on corridor context.
- Add IRC standards to RAG index.
- New `RAGContextBuilder` service and integration in Gemini system instruction.
- Tests for retrieval improvements and context building.

**Exit criteria:**
- Retrieval outputs show reranking in tests.
- RAG context builder produces structured citations.

## Phase 2: Sprint 3 — Agentic Gemini Activation
**Goal:** Replace fixed stage pipeline with `generate_with_function_loop` and tool-driven orchestration.

**PR scope:**
- Orchestrator rewrite for function loop execution.
- Updated `SYSTEM_INSTRUCTION` with baseline-first policy.
- Tool schemas + router handlers for batch evaluation, SUMO detailed, comparisons, trial plan.
- WebSocket thought streaming for Gemini reasoning.
- Fallback to deterministic pipeline via `AXIOM_AGENTIC_MODE`.

**Exit criteria:**
- Mocked Gemini tool loop runs baseline → evaluate → SUMO → compare → trial.
- WebSocket receives reasoning events.

## Phase 3: Sprint 4 — Iterative Design Exploration Engine
**Goal:** Tiered design evaluation with persistence and Pareto ranking.

**PR scope:**
- Expand junction type library to 14+ types.
- `DesignExplorer` service: fast screen, stress screen, SUMO evaluate.
- Design parameter adapters + Pareto ranker utilities.
- Tool router integration for batch evaluation + SUMO detailed.
- Tests for tier filters, Pareto front, persistence.

**Exit criteria:**
- Tiered evaluation stores results in `DesignAlternative`.
- Pareto front computed from synthetic data.

## Phase 4: Sprint 5 — Professional SVG Engineering Drawings
**Goal:** Engineering-grade SVGs with annotations and DXF export.

**PR scope:**
- New generators for remaining junction types.
- Annotation layer: dimensions, signal phases, conflict points.
- Before/after SVG renderer + exporter (SVG/PNG/DXF).
- Update geometry tool to support all types.
- Visual regression tests for generated SVGs.

**Exit criteria:**
- All junction types render with annotations.
- SVG export artifacts match expected dimensions.

## Phase 5: Sprint 6 — Cost Estimation & 30-Day Trial Plan
**Goal:** Design-aware cost estimates and trial planning.

**PR scope:**
- Cost estimator enhancements by design type.
- Trial planner service + tool integration.
- Cost-benefit analyzer calculations.
- Tests for trial plan structure and cost metrics.

**Exit criteria:**
- Trial plan JSON generated for a design.
- Cost-benefit outputs include BCR and NPV.

## Phase 6: Sprint 7 — Report & Frontend Overhaul
**Goal:** Comprehensive engineering report + frontend comparison UI.

**PR scope:**
- Report template overhaul (baseline, alternatives, comparisons, trial plan).
- Report data builder updates for baseline + alternatives.
- Frontend components: comparison panel, Pareto chart, trial plan timeline.
- Store updates + WebSocket event handling.
- Snapshot/component tests for new UI.

**Exit criteria:**
- End-to-end flow shows evaluated designs and comparisons in UI.
- Report includes baseline and trial plan sections.

## Phase 7: Sprint 8 — Integration, Performance & Hardening
**Goal:** End-to-end reliability, performance, and monitoring.

**PR scope:**
- Deterministic fallback validation.
- SUMO concurrency limits + timeout handling.
- Gemini token budget tracking.
- RAG index warming + health checks.
- DB indexes + query tuning.
- Prometheus metrics + integration tests.

**Exit criteria:**
- Full workflow completes within target thresholds.
- Monitoring metrics exposed and validated.
