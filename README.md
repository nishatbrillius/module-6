# Module 6: Advanced AIOps Patterns & Scale

## SmartDine Global Launch Event — Mega-Lab

One unified lab covering all six lessons of Module 6, driven by a single SmartDine operational challenge: preparing for a global launch across 20+ cities.

### Lessons Covered

| Lesson | Topic | Capability |
|--------|-------|-----------|
| 28 | Autonomous Healing | Self-healing loop: detect, diagnose, remediate, canary, learn |
| 29 | Multi-Cloud Orchestration | Unified AWS/Azure/GCP visibility and cross-cloud correlation |
| 30 | Cost Optimization & FinOps | AI-driven waste detection, rightsizing, budget enforcement |
| 31 | Chaos Engineering | Controlled failure injection, blast radius, resilience scoring |
| 32 | Global Scale & Edge | Multi-region routing, CDN, failover, data residency |
| 33 | Performance Engineering | Baselines, load testing, bottleneck analysis, capacity forecast |

### Quick Start

```bash
cd module-6-advanced-aiops-lab
docker compose up -d --build
```

Wait 30 seconds, then verify:

```bash
curl http://localhost:7000/health
```

### Ports

| Service | Port | URL |
|---------|------|-----|
| Advanced AIOps Gateway | 7000 | http://localhost:7000 |
| Prometheus | 9090 | http://localhost:9090 |
| Grafana | 3000 | http://localhost:3000 |

**Grafana login:** admin / admin

### Lab Guide

See [docs/instructions.md](docs/instructions.md) for the full step-by-step walkthrough.

### Duration

30-45 minutes

### Mode

Mock only — no API keys, cloud accounts, or GPUs needed.

### Manual Edits

Learners make two code edits during the lab:

1. **Lower auto-execute threshold** from 0.90 to 0.85 (line ~31 of main.py)
2. **Lower canary percentage** from 5 to 1 (line ~34 of main.py)

### Key Endpoints

| Endpoint | Method | Lesson | Description |
|----------|--------|--------|-------------|
| `/health` | GET | — | Health check |
| `/overview` | GET | All | Module overview and stats |
| `/heal` | POST | 28 | Trigger autonomous healing |
| `/healing/history` | GET | 28 | View healing history |
| `/multicloud/status` | GET | 29 | Unified cloud status |
| `/multicloud/correlate` | POST | 29 | Cross-cloud incident correlation |
| `/finops/analyze` | GET | 30 | Cost analysis and waste detection |
| `/finops/optimize` | POST | 30 | Execute cost optimization |
| `/chaos/experiment` | POST | 31 | Run chaos experiment |
| `/chaos/history` | GET | 31 | Chaos experiment history |
| `/global/routing` | GET | 32 | Global traffic routing |
| `/global/failover` | POST | 32 | Simulate region failover |
| `/performance/baseline` | GET | 33 | Performance baselines |
| `/performance/loadtest` | POST | 33 | Run load test |
| `/performance/forecast` | GET | 33 | Capacity forecast |
| `/roi` | GET | All | Module ROI summary |
| `/metrics` | GET | — | Prometheus metrics |

### Cleanup

```bash
docker compose down
```
