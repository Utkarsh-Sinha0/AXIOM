# Performance Baseline - AXIOM Urban V3.0

## Measurement Date
**2026-02-01** (Sprint 9, Task S9-T9)

---

## Performance Targets

| Operation | Target | Current | Status |
|-----------|--------|---------|--------|
| Single junction analysis | < 10s | TBD | 🔄 Pending |
| Multi-point analysis (3 points) | < 30s | TBD | 🔄 Pending |
| PDF report generation | < 5s | TBD | 🔄 Pending |
| SUMO simulation (basic) | < 60s | TBD | 🔄 Pending |
| Demo endpoints | < 2s | TBD | 🔄 Pending |

---

## How to Measure

Run the benchmark script:

```bash
python scripts/benchmark.py
python scripts/benchmark.py --output results.json
```

---

## Baseline Measurements

### To be recorded after first full deployment

1. **Health Check**: ___ms
2. **Demo Physics**: ___ms  
3. **Demo Optimization**: ___ms
4. **Single Analysis (POST)**: ___ms
5. **PDF Generation**: ___ms

---

## Environment

- **Platform**: Docker containers
- **CPU**: [Record specs]
- **RAM**: [Record specs]
- **Database**: PostgreSQL 17 + PostGIS 3.5
- **Cache**: Redis 8

---

## Notes

- Measurements exclude network latency from client to server
- Cold start times measured separately
- SUMO simulation time depends on network complexity

---

## Changelog

| Date | Version | Notes |
|------|---------|-------|
| 2026-02-01 | 1.0 | Initial baseline document created |
