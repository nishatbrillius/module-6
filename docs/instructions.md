# Module 6: Advanced AIOps Patterns & Scale — Lab Guide

## SmartDine Global Launch Event

**Duration:** 30-45 minutes
**Mode:** Mock (no API keys or cloud accounts needed)
**Ports:** Gateway 7000 | Prometheus 9090 | Grafana 3000

---

## The Scenario

SmartDine is scaling from a regional food-tech platform to a global operation launching across 20+ cities. Their infrastructure runs across three clouds:

- **AWS** — Ordering API, menu service, user service
- **Azure** — Payment gateway, payment database, invoice service
- **GCP** — Analytics engine, recommendation ML, data pipeline

**The problem:** During a recent dinner rush, a GCP analytics deployment overloaded the Azure payment database, which cascaded into AWS ordering API failures. Three separate cloud teams took 60 minutes to find the root cause. Costs are spiraling with 47% waste. Nobody has tested what happens when services fail. International users see 300ms+ latency. And the upcoming Global Launch Event (10x traffic) has zero capacity plan.

**Your mission:** Build the six advanced AIOps capabilities that will make SmartDine's Global Launch Event a success.

---

## Getting Started

### Step 1 — Launch the Lab

```bash
cd module-6-advanced-aiops-lab
docker compose up -d --build
```

Wait 30 seconds, then verify:

```bash
curl http://localhost:7000/health
```

**Expected output:**
```json
{
  "status": "healthy",
  "service": "SmartDine Advanced AIOps Gateway",
  "module": 6
}
```

### Step 2 — See the Big Picture

```bash
curl -s http://localhost:7000/overview | python3 -m json.tool
```

This shows all six lessons covered, current system stats, and configuration. Note the `healing`, `cost`, `chaos`, `global`, and `performance` configs — you'll be modifying some of these.

### Step 3 — Open Grafana

Open http://localhost:3000 (login: admin/admin, skip password change).

The **Module 6: Advanced AIOps — SmartDine Global Launch** dashboard shows 16 panels covering all six lessons. It will populate as you work through the lab.

---

## Part 1 — Autonomous Healing (Lesson 28)

**Goal:** Build a self-healing system that detects, diagnoses, and fixes incidents without human intervention.

### Why This Matters

Manual incident response takes 75 minutes on average. SmartDine can't afford that during the Global Launch — they need incidents resolved in under 3 minutes automatically.

### 1.1 — Trigger a Healing Event

Simulate a database connection pool exhaustion on AWS:

```bash
curl -s -X POST http://localhost:7000/heal \
  -H "Content-Type: application/json" \
  -d '{"incident_type": "connection_pool_exhaustion", "severity": "critical", "cloud": "aws"}' \
  | python3 -m json.tool
```

**What to observe:**
- `diagnosis.confidence` — How certain the AI is about the root cause
- `action_taken` — Was it auto-executed, suggested, or escalated?
- `canary_result` — Did the fix pass canary testing?
- `mttr_seconds` — How fast was it resolved?

The system uses four confidence tiers:
- **>90%** → Auto-execute (with canary test first)
- **85-90%** → Auto-execute with alert
- **70-85%** → Suggest to human
- **<70%** → Escalate to human

### 1.2 — Trigger Multiple Incidents

Run five different incident types to build up the knowledge base:

```bash
for type in connection_pool_exhaustion memory_leak cross_cloud_cascade cpu_saturation disk_pressure; do
  echo "--- $type ---"
  curl -s -X POST http://localhost:7000/heal \
    -H "Content-Type: application/json" \
    -d "{\"incident_type\": \"$type\", \"severity\": \"high\"}" \
    | python3 -m json.tool | grep -E '"confidence|action_taken|auto_resolved|mttr_seconds"'
  echo ""
done
```

### 1.3 — Check Healing History

```bash
curl -s http://localhost:7000/healing/history | python3 -m json.tool
```

**What to observe:**
- How many were auto-resolved vs escalated
- Average MTTR (should be well under 5 minutes for auto-resolved)
- Knowledge base growing with each successful resolution

### 1.4 — Manual Edit: Lower the Confidence Threshold

Currently, the system only auto-executes when confidence is >=90%. For the Global Launch, SmartDine wants faster response — lowering to 85%.

**Open:** `app/services/advanced-aiops-gateway/src/main.py`

**Find (around line 31):**
```python
    "auto_execute_threshold": 0.90,
```

**Change to:**
```python
    "auto_execute_threshold": 0.85,
```

Also lower the canary percentage for faster rollout:

**Find (around line 34):**
```python
    "canary_percentage": 5,
```

**Change to:**
```python
    "canary_percentage": 1,
```

Rebuild and test:

```bash
docker compose up -d --build
sleep 10
curl -s -X POST http://localhost:7000/heal \
  -H "Content-Type: application/json" \
  -d '{"incident_type": "certificate_expiry", "severity": "critical"}' \
  | python3 -m json.tool
```

**What changed:** More incidents will now auto-execute (threshold lowered from 90% to 85%), and canary testing uses 1% of pods instead of 5% for faster rollout.

---

## Part 2 — Multi-Cloud Orchestration (Lesson 29)

**Goal:** See all three clouds (AWS, Azure, GCP) in a single unified view and correlate incidents across cloud boundaries.

### Why This Matters

SmartDine's three cloud teams couldn't see each other's data. When GCP caused an Azure problem that affected AWS, it took 60 minutes and three separate investigations. Unified AIOps solves this in minutes.

### 2.1 — View Unified Cloud Status

```bash
curl -s http://localhost:7000/multicloud/status | python3 -m json.tool
```

**What to observe:**
- All 9 services across AWS/Azure/GCP in one view
- CPU, memory, latency, error rate per service
- Overall health per cloud provider

### 2.2 — Cross-Cloud Incident Correlation

Trigger an AI-powered cross-cloud correlation:

```bash
curl -s -X POST http://localhost:7000/multicloud/correlate | python3 -m json.tool
```

**What to observe:**
- `impact_chain` — Shows the cascade path across clouds (e.g., GCP → Azure → AWS)
- `correlation_time_seconds` — AI found the root cause in seconds
- `siloed_mttr_minutes` vs `unified_mttr_minutes` — Compare the old siloed approach to unified AIOps

Run it three times to see different cross-cloud scenarios:

```bash
for i in 1 2 3; do
  echo "=== Correlation $i ==="
  curl -s -X POST http://localhost:7000/multicloud/correlate \
    | python3 -m json.tool | grep -E '"trigger|root_cause|siloed_mttr|unified_mttr"'
  echo ""
done
```

---

## Part 3 — Cost Optimization & FinOps (Lesson 30)

**Goal:** Find and eliminate cloud waste before the Global Launch doubles the bill.

### Why This Matters

SmartDine is wasting 47% of their cloud spend — $70K/month on resources nobody uses. The Global Launch will 10x their traffic, and waste scales with it.

### 3.1 — Analyze Cloud Costs

```bash
curl -s http://localhost:7000/finops/analyze | python3 -m json.tool
```

**What to observe:**
- Cost breakdown by cloud provider and service
- `waste_percentage` — How much is wasted
- `waste_breakdown` — Four types of waste (over-provisioned, zombie, idle, unattached)
- Rightsizing recommendations per service

### 3.2 — Execute Optimizations

Run different optimization actions:

```bash
for action in rightsize terminate_zombie schedule_idle spot_instances; do
  echo "=== $action ==="
  curl -s -X POST http://localhost:7000/finops/optimize \
    -H "Content-Type: application/json" \
    -d "{\"action\": \"$action\"}" \
    | python3 -m json.tool | grep -E '"action|monthly_savings|annual_savings|risk"'
  echo ""
done
```

**What to observe:**
- Each action has different savings and risk levels
- Spot instances save the most but carry medium risk
- Scheduling idle environments is zero-risk savings

---

## Part 4 — Chaos Engineering (Lesson 31)

**Goal:** Break things on purpose to find weaknesses before the Global Launch breaks them for you.

### Why This Matters

SmartDine has never tested what happens when their database fails, a region goes down, or a payment provider disconnects. Chaos engineering finds these weaknesses before customers do.

### 4.1 — Run a Pod Failure Experiment

```bash
curl -s -X POST http://localhost:7000/chaos/experiment \
  -H "Content-Type: application/json" \
  -d '{"type": "pod_failure"}' \
  | python3 -m json.tool
```

**What to observe:**
- `hypothesis` — What we predicted would happen
- `steady_state_before` vs `steady_state_after` — Did metrics change?
- `verdict` — PASS means the system handled it; FAIL means a weakness was found
- `weaknesses_found` — Specific issues to fix
- `confidence_after` — Our confidence in the system increased (or decreased)

### 4.2 — Run Multiple Experiment Types

```bash
for type in pod_failure network_latency database_failover region_outage dependency_failure; do
  echo "=== $type ==="
  curl -s -X POST http://localhost:7000/chaos/experiment \
    -H "Content-Type: application/json" \
    -d "{\"type\": \"$type\"}" \
    | python3 -m json.tool | grep -E '"verdict|weaknesses|confidence_after"'
  echo ""
done
```

### 4.3 — Check Chaos History

```bash
curl -s http://localhost:7000/chaos/history | python3 -m json.tool
```

**What to observe:**
- Pass/fail rate across experiments
- Total weaknesses discovered
- Resilience score — increasing means the system is getting stronger

---

## Part 5 — Global Scale & Edge Computing (Lesson 32)

**Goal:** Ensure SmartDine delivers <50ms latency to users in all 20+ cities.

### Why This Matters

SmartDine's users in Asia see 300ms+ latency from the US datacenter. The Global Launch targets 6 regions across 3 continents. Every 100ms of latency reduces conversions by 7%.

### 5.1 — View Global Traffic Routing

```bash
curl -s http://localhost:7000/global/routing | python3 -m json.tool
```

**What to observe:**
- Per-region latency (all should be <70ms with edge computing)
- `latency_improvement` — Percentage reduction from centralized to distributed
- `cache_hit_rate` — How effectively the CDN is caching content
- Traffic distribution across regions

### 5.2 — Simulate Region Failover

What happens if us-east goes down during the Global Launch?

```bash
curl -s -X POST http://localhost:7000/global/failover \
  -H "Content-Type: application/json" \
  -d '{"region": "us-east"}' \
  | python3 -m json.tool
```

**What to observe:**
- `failover_time_seconds` — How fast traffic was rerouted (should be <10 seconds)
- `comparison` — Active-passive (30 min manual) vs active-active (seconds automatic)
- `data_residency_maintained` — GDPR-compliant even during failover

---

## Part 6 — Performance Engineering & Capacity Planning (Lesson 33)

**Goal:** Know exactly how much traffic SmartDine can handle and plan for the 10x Global Launch.

### Why This Matters

SmartDine has never tested their system at 10x load. Without capacity planning, the Global Launch could crash like a Black Friday disaster — $2M revenue lost in 4 hours.

### 6.1 — Establish Performance Baseline

```bash
curl -s http://localhost:7000/performance/baseline | python3 -m json.tool
```

**What to observe:**
- Normal latency percentiles (p50, p95, p99)
- Current throughput and peak capacity
- Resource utilization and headroom
- Database performance metrics

### 6.2 — Run Progressive Load Tests

Test at increasing load levels to find the breaking point:

```bash
for mult in 2 5 8 10; do
  echo "=== ${mult}x Load Test ==="
  curl -s -X POST http://localhost:7000/performance/loadtest \
    -H "Content-Type: application/json" \
    -d "{\"multiplier\": $mult}" \
    | python3 -m json.tool | grep -E '"multiplier|result|latency|error_rate|breaking_point"'
  echo ""
done
```

**What to observe:**
- 2x: Should PASS easily
- 5x: May show degradation, first bottleneck appears
- 8x: Likely FAIL — database connection pool is the bottleneck
- 10x: CRASH — system can't handle this without improvements

### 6.3 — View Capacity Forecast

```bash
curl -s http://localhost:7000/performance/forecast | python3 -m json.tool
```

**What to observe:**
- 12-month capacity projection with growth rates
- When utilization hits WARNING and CRITICAL thresholds
- `peak_event_planning` — Specific guidance for the Global Launch
- ROI of capacity investment vs cost of downtime

---

## Part 7 — Module ROI Summary

See the combined business impact of all six capabilities:

```bash
curl -s http://localhost:7000/roi | python3 -m json.tool
```

**What to observe:**
- Per-lesson ROI ranging from 400% to 24,000%
- Combined annual benefit: $16M+
- Your lab stats: incidents processed, chaos experiments run, load tests completed

---

## Part 8 — Grafana Dashboard Review

Return to Grafana at http://localhost:3000 and review the dashboard. After running all the commands above, you should now see:

| Row | Panels | Lesson |
|-----|--------|--------|
| Top | System Health, Resilience Score, Auto-Resolution Rate, Incidents, Auto-Resolved, Availability, Learning Events | 28 |
| Middle | MTTR Percentiles, Cross-Cloud Health, Cloud Cost/Hour | 28, 29, 30 |
| Lower | Regional Latency, Edge Cache Hit Rate, Capacity Utilization | 32, 33 |
| Bottom | Waste Breakdown, Chaos Results, Bottleneck Scores | 30, 31, 33 |

---

## Cleanup

```bash
docker compose down
```

---

## Key Takeaways

| Lesson | Capability | Before | After | Improvement |
|--------|-----------|--------|-------|-------------|
| 28 | Autonomous Healing | 75 min MTTR | 2 min MTTR | 97% faster |
| 29 | Multi-Cloud | 60 min (3 teams) | 7 min (1 platform) | 88% faster |
| 30 | FinOps | 47% waste | 12% waste | $540K saved/year |
| 31 | Chaos Engineering | $264K per incident | $22K per incident | 92% reduction |
| 32 | Global Scale | 183ms latency | 33ms latency | 82% reduction |
| 33 | Performance | Unknown limits | 120K users tested | 90% outages prevented |

**Combined Module 6 ROI: 3,100% ($16M+ annual benefit on $500K investment)**

---

## What You Built

In this lab, you solved SmartDine's Global Launch challenge using all six Module 6 capabilities:

1. **Self-healing** that resolves incidents in 2 minutes without humans
2. **Unified multi-cloud** visibility across AWS, Azure, and GCP
3. **AI-driven cost optimization** eliminating 35% cloud waste
4. **Chaos testing** that found weaknesses before customers did
5. **Global edge delivery** with <50ms latency in all regions
6. **Capacity planning** proving the system can handle 10x load

SmartDine is ready for the Global Launch.
