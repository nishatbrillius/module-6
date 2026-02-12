#!/usr/bin/env bash
set -euo pipefail

echo "=== Module 6 Smoke Test ==="

BASE="http://localhost:7000"

echo "[1/8] Health check..."
curl -sf "$BASE/health" | python3 -m json.tool

echo "[2/8] Overview..."
curl -sf "$BASE/overview" > /dev/null && echo "OK"

echo "[3/8] Healing..."
curl -sf -X POST "$BASE/heal" -H "Content-Type: application/json" \
  -d '{"incident_type":"connection_pool_exhaustion"}' > /dev/null && echo "OK"

echo "[4/8] Multi-cloud status..."
curl -sf "$BASE/multicloud/status" > /dev/null && echo "OK"

echo "[5/8] Cross-cloud correlate..."
curl -sf -X POST "$BASE/multicloud/correlate" > /dev/null && echo "OK"

echo "[6/8] FinOps analyze..."
curl -sf "$BASE/finops/analyze" > /dev/null && echo "OK"

echo "[7/8] Chaos experiment..."
curl -sf -X POST "$BASE/chaos/experiment" -H "Content-Type: application/json" \
  -d '{"type":"pod_failure"}' > /dev/null && echo "OK"

echo "[8/8] Metrics endpoint..."
curl -sf "$BASE/metrics" > /dev/null && echo "OK"

echo ""
echo "=== All smoke tests passed ==="
