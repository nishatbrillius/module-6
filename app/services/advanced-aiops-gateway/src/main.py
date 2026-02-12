import os
import time
import random
import json
import math
import hashlib
from datetime import datetime, timedelta
from collections import defaultdict
from flask import Flask, jsonify, request
from prometheus_client import (
    Counter, Histogram, Gauge, Summary,
    generate_latest, CONTENT_TYPE_LATEST,
)

app = Flask(__name__)

SMARTDINE_CONFIG = {
    "scenario": "SmartDine Global Launch Event",
    "regions": ["us-west", "us-east", "eu-west", "eu-central", "ap-south", "ap-northeast"],
    "clouds": ["aws", "azure", "gcp"],
    "services": {
        "aws": ["ordering-api", "menu-service", "user-service"],
        "azure": ["payment-gateway", "payment-db", "invoice-service"],
        "gcp": ["analytics-engine", "recommendation-ml", "data-pipeline"],
    },
}

HEALING_CONFIG = {
    "auto_execute_threshold": 0.90,
    "alert_threshold": 0.85,
    "suggest_threshold": 0.70,
    "canary_percentage": 5,
    "max_auto_actions_per_hour": 20,
    "learning_enabled": True,
}

COST_CONFIG = {
    "monthly_budget": 150000,
    "alert_threshold_percent": 80,
    "waste_detection_enabled": True,
    "rightsizing_confidence": 0.85,
    "auto_shutdown_idle_hours": 8,
}

CHAOS_CONFIG = {
    "blast_radius_percent": 5,
    "max_experiment_duration_seconds": 300,
    "auto_rollback_enabled": True,
    "steady_state_check_interval": 10,
}

GLOBAL_CONFIG = {
    "edge_cache_ttl_seconds": 300,
    "failover_threshold_ms": 500,
    "data_residency_enabled": True,
    "cdn_enabled": True,
}

PERFORMANCE_CONFIG = {
    "load_test_max_multiplier": 10,
    "baseline_collection_days": 30,
    "capacity_headroom_percent": 30,
    "bottleneck_threshold_percent": 80,
}

INCIDENTS_TOTAL = Counter("m6_incidents_detected_total", "Incidents detected", ["severity", "cloud", "lesson"])
AUTO_RESOLVED = Counter("m6_incidents_auto_resolved_total", "Auto-resolved incidents", ["action_type"])
ESCALATED = Counter("m6_incidents_escalated_total", "Escalated to human")
HEALING_MTTR = Histogram("m6_healing_mttr_seconds", "Mean time to resolve", buckets=[30, 60, 120, 180, 300, 600])
DIAGNOSIS_CONFIDENCE = Histogram("m6_diagnosis_confidence", "Diagnosis confidence scores", buckets=[0.5, 0.6, 0.7, 0.8, 0.85, 0.9, 0.95, 1.0])
SYSTEM_HEALTH = Gauge("m6_system_health_score", "Overall system health")
AUTO_RESOLUTION_RATE = Gauge("m6_auto_resolution_rate", "Auto resolution rate")
LEARNING_EVENTS = Counter("m6_learning_events_total", "Learning events recorded")
CANARY_RESULTS = Counter("m6_canary_results_total", "Canary test results", ["result"])
CLOUD_METRICS = Gauge("m6_cloud_metrics", "Cross-cloud metrics", ["cloud", "service", "metric"])
CLOUD_INCIDENTS = Counter("m6_cross_cloud_incidents_total", "Cross-cloud correlated incidents", ["root_cloud"])
COST_TOTAL = Gauge("m6_cloud_cost_hourly", "Hourly cloud cost", ["cloud", "service", "environment"])
COST_ANOMALIES = Counter("m6_cost_anomalies_total", "Cost anomalies detected", ["severity"])
WASTE_DETECTED = Gauge("m6_waste_detected_monthly", "Monthly waste detected in dollars", ["waste_type"])
SAVINGS_ACHIEVED = Counter("m6_savings_achieved_total", "Savings achieved in dollars", ["action"])
CHAOS_EXPERIMENTS = Counter("m6_chaos_experiments_total", "Chaos experiments run", ["type", "result"])
RESILIENCE_SCORE = Gauge("m6_resilience_score", "System resilience score")
STEADY_STATE_CHECKS = Counter("m6_steady_state_checks_total", "Steady state checks", ["result"])
REGION_LATENCY = Gauge("m6_region_latency_ms", "Latency per region", ["region"])
EDGE_CACHE_HIT = Gauge("m6_edge_cache_hit_rate", "Edge cache hit rate", ["region"])
GLOBAL_AVAILABILITY = Gauge("m6_global_availability", "Global availability percentage")
TRAFFIC_DISTRIBUTION = Gauge("m6_traffic_distribution_percent", "Traffic distribution", ["region"])
LOAD_TEST_RPS = Gauge("m6_load_test_rps", "Load test requests per second")
CAPACITY_UTILIZATION = Gauge("m6_capacity_utilization_percent", "Capacity utilization", ["resource"])
BOTTLENECK_SCORE = Gauge("m6_bottleneck_score", "Bottleneck severity score", ["component"])
FORECAST_HEADROOM = Gauge("m6_forecast_headroom_percent", "Forecast capacity headroom")
API_REQUESTS = Counter("m6_api_requests_total", "API requests", ["endpoint"])

incident_history = []
healing_log = []
knowledge_base = []
cross_cloud_events = []
cost_history = []
chaos_log = []
load_test_results = []

KNOWN_PATTERNS = {
    "connection_pool_exhaustion": {
        "symptoms": ["high_latency", "connection_errors", "timeout_spikes"],
        "root_cause": "Database connection pool exhausted due to traffic spike",
        "remediation": "increase_connection_pool",
        "confidence": 0.92,
        "typical_mttr_seconds": 120,
    },
    "memory_leak": {
        "symptoms": ["memory_growing", "gc_pauses", "oom_kills"],
        "root_cause": "Memory leak in payment service causing OOM",
        "remediation": "rolling_restart",
        "confidence": 0.88,
        "typical_mttr_seconds": 180,
    },
    "cross_cloud_cascade": {
        "symptoms": ["gcp_query_spike", "azure_db_overload", "aws_api_timeout"],
        "root_cause": "GCP analytics deployment increased queries to Azure DB, cascading to AWS",
        "remediation": "scale_azure_db_and_throttle_gcp",
        "confidence": 0.89,
        "typical_mttr_seconds": 90,
    },
    "cpu_saturation": {
        "symptoms": ["high_cpu", "slow_responses", "queue_buildup"],
        "root_cause": "CPU saturated due to unoptimized ML inference",
        "remediation": "horizontal_scale",
        "confidence": 0.94,
        "typical_mttr_seconds": 60,
    },
    "disk_pressure": {
        "symptoms": ["disk_usage_high", "write_errors", "log_rotation_failed"],
        "root_cause": "Log volume filling disk, blocking writes",
        "remediation": "cleanup_logs_and_rotate",
        "confidence": 0.96,
        "typical_mttr_seconds": 45,
    },
    "certificate_expiry": {
        "symptoms": ["tls_errors", "handshake_failures", "503_errors"],
        "root_cause": "TLS certificate expired on payment gateway",
        "remediation": "renew_certificate",
        "confidence": 0.98,
        "typical_mttr_seconds": 30,
    },
}

CLOUD_SERVICES_STATUS = {}

def init_cloud_status():
    for cloud, services in SMARTDINE_CONFIG["services"].items():
        for svc in services:
            CLOUD_SERVICES_STATUS[f"{cloud}/{svc}"] = {
                "status": "healthy",
                "cpu": random.uniform(20, 50),
                "memory": random.uniform(30, 60),
                "latency_ms": random.uniform(10, 80),
                "error_rate": random.uniform(0, 0.005),
                "cost_per_hour": random.uniform(5, 50),
            }

init_cloud_status()

def update_cloud_metrics():
    for key, status in CLOUD_SERVICES_STATUS.items():
        cloud, service = key.split("/")
        status["cpu"] = max(5, min(99, status["cpu"] + random.uniform(-5, 5)))
        status["memory"] = max(10, min(95, status["memory"] + random.uniform(-3, 3)))
        status["latency_ms"] = max(5, status["latency_ms"] + random.uniform(-10, 10))
        status["error_rate"] = max(0, min(0.1, status["error_rate"] + random.uniform(-0.002, 0.002)))
        CLOUD_METRICS.labels(cloud=cloud, service=service, metric="cpu").set(status["cpu"])
        CLOUD_METRICS.labels(cloud=cloud, service=service, metric="memory").set(status["memory"])
        CLOUD_METRICS.labels(cloud=cloud, service=service, metric="latency_ms").set(status["latency_ms"])
        CLOUD_METRICS.labels(cloud=cloud, service=service, metric="error_rate").set(status["error_rate"])
        env = random.choice(["production", "staging", "development"])
        COST_TOTAL.labels(cloud=cloud, service=service, environment=env).set(status["cost_per_hour"])

def update_global_metrics():
    for region in SMARTDINE_CONFIG["regions"]:
        base_latency = {"us-west": 25, "us-east": 35, "eu-west": 45, "eu-central": 50, "ap-south": 60, "ap-northeast": 55}
        lat = base_latency.get(region, 50) + random.uniform(-10, 15)
        REGION_LATENCY.labels(region=region).set(lat)
        hit_rate = random.uniform(0.82, 0.98)
        EDGE_CACHE_HIT.labels(region=region).set(hit_rate)
        traffic = random.uniform(10, 25)
        TRAFFIC_DISTRIBUTION.labels(region=region).set(traffic)
    GLOBAL_AVAILABILITY.set(random.uniform(99.95, 99.999))
    CAPACITY_UTILIZATION.labels(resource="cpu").set(random.uniform(30, 65))
    CAPACITY_UTILIZATION.labels(resource="memory").set(random.uniform(40, 70))
    CAPACITY_UTILIZATION.labels(resource="database").set(random.uniform(35, 75))
    CAPACITY_UTILIZATION.labels(resource="network").set(random.uniform(20, 50))
    BOTTLENECK_SCORE.labels(component="database").set(random.uniform(0.3, 0.8))
    BOTTLENECK_SCORE.labels(component="api_gateway").set(random.uniform(0.1, 0.5))
    BOTTLENECK_SCORE.labels(component="cache").set(random.uniform(0.1, 0.3))
    BOTTLENECK_SCORE.labels(component="network").set(random.uniform(0.1, 0.4))
    FORECAST_HEADROOM.set(random.uniform(20, 45))

SYSTEM_HEALTH.set(0.95)
AUTO_RESOLUTION_RATE.set(0.0)
RESILIENCE_SCORE.set(0.72)
update_cloud_metrics()
update_global_metrics()


@app.route("/health")
def health():
    return jsonify({"status": "healthy", "service": "SmartDine Advanced AIOps Gateway", "module": 6, "timestamp": datetime.utcnow().isoformat()})


@app.route("/overview")
def overview():
    API_REQUESTS.labels(endpoint="/overview").inc()
    update_cloud_metrics()
    update_global_metrics()
    total_incidents = len(incident_history)
    auto_resolved = sum(1 for i in incident_history if i.get("auto_resolved"))
    return jsonify({
        "module": "Module 6: Advanced AIOps Patterns & Scale",
        "scenario": "SmartDine Global Launch Event",
        "description": "SmartDine is scaling globally across 20+ cities. This lab progressively builds self-healing, multi-cloud visibility, cost optimization, chaos testing, global edge delivery, and capacity planning.",
        "lessons_covered": {
            "lesson_28": "Autonomous Healing & Self-Optimizing Systems",
            "lesson_29": "Multi-Cloud & Hybrid AIOps Orchestration",
            "lesson_30": "AI-Driven Cost Optimization & FinOps",
            "lesson_31": "Chaos Engineering & Resilience Testing",
            "lesson_32": "Global Scale Operations & Edge Computing",
            "lesson_33": "Performance Engineering & Capacity Planning",
        },
        "stats": {
            "total_incidents": total_incidents,
            "auto_resolved": auto_resolved,
            "resolution_rate": round(auto_resolved / max(total_incidents, 1), 3),
            "system_health": round(SYSTEM_HEALTH._value._value, 3),
            "resilience_score": round(RESILIENCE_SCORE._value._value, 3),
            "regions_active": len(SMARTDINE_CONFIG["regions"]),
            "clouds_monitored": len(SMARTDINE_CONFIG["clouds"]),
        },
        "configs": {
            "healing": HEALING_CONFIG,
            "cost": COST_CONFIG,
            "chaos": CHAOS_CONFIG,
            "global": GLOBAL_CONFIG,
            "performance": PERFORMANCE_CONFIG,
        },
    })


# ── LESSON 28: Autonomous Healing ──

@app.route("/heal", methods=["POST"])
def trigger_healing():
    API_REQUESTS.labels(endpoint="/heal").inc()
    update_cloud_metrics()
    data = request.json or {}
    incident_type = data.get("incident_type", random.choice(list(KNOWN_PATTERNS.keys())))
    severity = data.get("severity", random.choice(["critical", "high", "medium", "low"]))
    cloud = data.get("cloud", random.choice(SMARTDINE_CONFIG["clouds"]))

    pattern = KNOWN_PATTERNS.get(incident_type)
    if not pattern:
        return jsonify({"error": f"Unknown incident type: {incident_type}", "known_types": list(KNOWN_PATTERNS.keys())}), 400

    start_time = time.time()
    confidence = pattern["confidence"] + random.uniform(-0.08, 0.05)
    confidence = max(0.5, min(1.0, confidence))
    DIAGNOSIS_CONFIDENCE.observe(confidence)

    diagnosis = {
        "incident_type": incident_type,
        "root_cause": pattern["root_cause"],
        "confidence": round(confidence, 3),
        "severity": severity,
        "cloud": cloud,
        "symptoms_matched": pattern["symptoms"],
        "diagnosed_at": datetime.utcnow().isoformat(),
    }

    threshold = HEALING_CONFIG["auto_execute_threshold"]
    auto_resolved = False
    action_taken = "none"
    canary_result = None

    if confidence >= threshold:
        action_taken = "auto_executed"
        canary_pct = HEALING_CONFIG["canary_percentage"]
        canary_success = random.random() < 0.92
        canary_result = {"percentage": canary_pct, "success": canary_success, "tested_on": f"{canary_pct}% of pods"}
        CANARY_RESULTS.labels(result="passed" if canary_success else "failed").inc()

        if canary_success:
            auto_resolved = True
            AUTO_RESOLVED.labels(action_type=pattern["remediation"]).inc()
            LEARNING_EVENTS.inc()
            knowledge_base.append({
                "pattern": incident_type,
                "confidence": confidence,
                "outcome": "success",
                "timestamp": datetime.utcnow().isoformat(),
            })
    elif confidence >= HEALING_CONFIG["alert_threshold"]:
        action_taken = "auto_with_alert"
        auto_resolved = random.random() < 0.80
        if auto_resolved:
            AUTO_RESOLVED.labels(action_type=pattern["remediation"]).inc()
    elif confidence >= HEALING_CONFIG["suggest_threshold"]:
        action_taken = "suggested_to_human"
    else:
        action_taken = "escalated_to_human"
        ESCALATED.inc()

    mttr = random.uniform(30, 300) if auto_resolved else random.uniform(300, 2700)
    HEALING_MTTR.observe(mttr)
    INCIDENTS_TOTAL.labels(severity=severity, cloud=cloud, lesson="28").inc()

    total = len(incident_history) + 1
    resolved = sum(1 for i in incident_history if i.get("auto_resolved")) + (1 if auto_resolved else 0)
    AUTO_RESOLUTION_RATE.set(resolved / total)
    health = 0.95 - (0.05 * sum(1 for i in incident_history[-10:] if not i.get("auto_resolved")))
    SYSTEM_HEALTH.set(max(0.5, min(1.0, health)))

    incident = {
        "id": f"INC-{len(incident_history)+1:04d}",
        "incident_type": incident_type,
        "severity": severity,
        "cloud": cloud,
        "diagnosis": diagnosis,
        "action_taken": action_taken,
        "auto_resolved": auto_resolved,
        "canary_result": canary_result,
        "mttr_seconds": round(mttr, 1),
        "remediation": pattern["remediation"],
        "timestamp": datetime.utcnow().isoformat(),
    }
    incident_history.append(incident)

    return jsonify({
        "healing_result": incident,
        "thresholds": {
            "auto_execute": threshold,
            "alert": HEALING_CONFIG["alert_threshold"],
            "suggest": HEALING_CONFIG["suggest_threshold"],
        },
        "confidence_tier": action_taken,
        "lesson": "28 - Autonomous Healing",
    })


@app.route("/healing/history")
def healing_history():
    API_REQUESTS.labels(endpoint="/healing/history").inc()
    return jsonify({
        "total_incidents": len(incident_history),
        "auto_resolved": sum(1 for i in incident_history if i.get("auto_resolved")),
        "escalated": sum(1 for i in incident_history if i["action_taken"] == "escalated_to_human"),
        "avg_mttr_seconds": round(sum(i["mttr_seconds"] for i in incident_history) / max(len(incident_history), 1), 1),
        "knowledge_base_entries": len(knowledge_base),
        "recent_incidents": incident_history[-10:],
    })


# ── LESSON 29: Multi-Cloud Orchestration ──

@app.route("/multicloud/status")
def multicloud_status():
    API_REQUESTS.labels(endpoint="/multicloud/status").inc()
    update_cloud_metrics()
    cloud_status = {}
    for cloud in SMARTDINE_CONFIG["clouds"]:
        services = {}
        for svc in SMARTDINE_CONFIG["services"][cloud]:
            key = f"{cloud}/{svc}"
            status = CLOUD_SERVICES_STATUS[key]
            services[svc] = {
                "status": "healthy" if status["error_rate"] < 0.02 and status["cpu"] < 85 else "degraded",
                "cpu_percent": round(status["cpu"], 1),
                "memory_percent": round(status["memory"], 1),
                "latency_ms": round(status["latency_ms"], 1),
                "error_rate": round(status["error_rate"], 4),
                "cost_per_hour": round(status["cost_per_hour"], 2),
            }
        cloud_status[cloud] = {
            "services": services,
            "overall_health": "healthy" if all(s["status"] == "healthy" for s in services.values()) else "degraded",
        }
    return jsonify({
        "unified_view": cloud_status,
        "total_services": sum(len(s) for s in SMARTDINE_CONFIG["services"].values()),
        "lesson": "29 - Multi-Cloud Orchestration",
    })


@app.route("/multicloud/correlate", methods=["POST"])
def cross_cloud_correlate():
    API_REQUESTS.labels(endpoint="/multicloud/correlate").inc()
    update_cloud_metrics()

    scenario = random.choice([
        {
            "trigger": "GCP analytics deployment increased queries 10x",
            "impact_chain": ["gcp/analytics-engine", "azure/payment-db", "aws/ordering-api"],
            "root_cloud": "gcp",
            "root_cause": "GCP deployment caused Azure DB overload, cascading to AWS API failures",
            "correlation_time_seconds": random.uniform(1, 5),
            "confidence": random.uniform(0.85, 0.95),
            "recommended_fix": "Scale Azure DB and throttle GCP analytics queries",
        },
        {
            "trigger": "Azure payment gateway certificate expired",
            "impact_chain": ["azure/payment-gateway", "aws/ordering-api"],
            "root_cloud": "azure",
            "root_cause": "Expired TLS certificate blocked payment processing, orders failing",
            "correlation_time_seconds": random.uniform(0.5, 3),
            "confidence": random.uniform(0.90, 0.98),
            "recommended_fix": "Renew Azure payment gateway certificate",
        },
        {
            "trigger": "AWS us-east region network degradation",
            "impact_chain": ["aws/user-service", "aws/ordering-api", "gcp/data-pipeline"],
            "root_cloud": "aws",
            "root_cause": "AWS network issue affecting services that GCP data pipeline depends on",
            "correlation_time_seconds": random.uniform(2, 8),
            "confidence": random.uniform(0.80, 0.92),
            "recommended_fix": "Failover AWS traffic to us-west region",
        },
    ])

    CLOUD_INCIDENTS.labels(root_cloud=scenario["root_cloud"]).inc()
    INCIDENTS_TOTAL.labels(severity="high", cloud=scenario["root_cloud"], lesson="29").inc()

    event = {
        "id": f"XC-{len(cross_cloud_events)+1:04d}",
        "scenario": scenario,
        "siloed_mttr_minutes": random.randint(45, 90),
        "unified_mttr_minutes": random.randint(3, 10),
        "improvement": "91% faster with unified AIOps",
        "timestamp": datetime.utcnow().isoformat(),
    }
    cross_cloud_events.append(event)

    return jsonify({
        "cross_cloud_correlation": event,
        "comparison": {
            "siloed_approach": f"{event['siloed_mttr_minutes']} minutes (3 teams investigate separately)",
            "unified_aiops": f"{event['unified_mttr_minutes']} minutes (AI correlates across clouds automatically)",
        },
        "lesson": "29 - Multi-Cloud Orchestration",
    })


# ── LESSON 30: Cost Optimization & FinOps ──

@app.route("/finops/analyze")
def finops_analyze():
    API_REQUESTS.labels(endpoint="/finops/analyze").inc()
    update_cloud_metrics()

    cloud_costs = {}
    total_cost = 0
    total_waste = 0
    for cloud in SMARTDINE_CONFIG["clouds"]:
        cloud_cost = 0
        cloud_waste = 0
        service_costs = {}
        for svc in SMARTDINE_CONFIG["services"][cloud]:
            key = f"{cloud}/{svc}"
            hourly = CLOUD_SERVICES_STATUS[key]["cost_per_hour"]
            monthly = hourly * 720
            utilization = CLOUD_SERVICES_STATUS[key]["cpu"]
            waste = monthly * max(0, (100 - utilization * 1.5) / 100) if utilization < 40 else 0
            service_costs[svc] = {
                "hourly_cost": round(hourly, 2),
                "monthly_cost": round(monthly, 0),
                "cpu_utilization": round(utilization, 1),
                "waste_monthly": round(waste, 0),
                "rightsizing_recommendation": f"Downsize to save ${int(waste)}/month" if waste > 500 else "Appropriately sized",
            }
            cloud_cost += monthly
            cloud_waste += waste
        cloud_costs[cloud] = {"services": service_costs, "total_monthly": round(cloud_cost, 0), "waste_monthly": round(cloud_waste, 0)}
        total_cost += cloud_cost
        total_waste += cloud_waste

    waste_percent = round(total_waste / max(total_cost, 1) * 100, 1)
    WASTE_DETECTED.labels(waste_type="over_provisioned").set(total_waste * 0.45)
    WASTE_DETECTED.labels(waste_type="zombie_resources").set(total_waste * 0.28)
    WASTE_DETECTED.labels(waste_type="idle_instances").set(total_waste * 0.20)
    WASTE_DETECTED.labels(waste_type="unattached_volumes").set(total_waste * 0.07)

    return jsonify({
        "cost_analysis": {
            "by_cloud": cloud_costs,
            "total_monthly_cost": round(total_cost, 0),
            "total_monthly_waste": round(total_waste, 0),
            "waste_percentage": waste_percent,
            "budget": COST_CONFIG["monthly_budget"],
            "budget_utilization": round(total_cost / COST_CONFIG["monthly_budget"] * 100, 1),
        },
        "waste_breakdown": {
            "over_provisioned": f"${int(total_waste * 0.45)} (45%)",
            "zombie_resources": f"${int(total_waste * 0.28)} (28%)",
            "idle_instances": f"${int(total_waste * 0.20)} (20%)",
            "unattached_volumes": f"${int(total_waste * 0.07)} (7%)",
        },
        "recommendations": [
            f"Rightsize over-provisioned resources to save ${int(total_waste * 0.45)}/month",
            f"Terminate zombie resources to save ${int(total_waste * 0.28)}/month",
            f"Schedule idle instances to save ${int(total_waste * 0.20)}/month",
            f"Clean up unattached volumes to save ${int(total_waste * 0.07)}/month",
        ],
        "lesson": "30 - Cost Optimization & FinOps",
    })


@app.route("/finops/optimize", methods=["POST"])
def finops_optimize():
    API_REQUESTS.labels(endpoint="/finops/optimize").inc()
    data = request.json or {}
    action = data.get("action", "rightsize")

    actions = {
        "rightsize": {"savings": random.randint(2000, 8000), "description": "Downsized 5 over-provisioned instances", "risk": "low"},
        "terminate_zombie": {"savings": random.randint(1000, 5000), "description": "Terminated 3 zombie resources unused for 30+ days", "risk": "low"},
        "schedule_idle": {"savings": random.randint(500, 3000), "description": "Scheduled 4 dev environments to shut down after 6 PM", "risk": "none"},
        "spot_instances": {"savings": random.randint(3000, 12000), "description": "Moved ML training to spot instances (70% cheaper)", "risk": "medium"},
        "reserved_capacity": {"savings": random.randint(5000, 15000), "description": "Purchased 1-year reserved capacity for stable workloads", "risk": "low"},
    }

    result = actions.get(action, actions["rightsize"])
    SAVINGS_ACHIEVED.labels(action=action).inc(result["savings"])
    COST_ANOMALIES.labels(severity="info").inc()

    return jsonify({
        "optimization_result": {
            "action": action,
            "description": result["description"],
            "monthly_savings": f"${result['savings']}",
            "annual_savings": f"${result['savings'] * 12}",
            "risk_level": result["risk"],
            "confidence": round(random.uniform(0.85, 0.98), 2),
        },
        "lesson": "30 - Cost Optimization & FinOps",
    })


# ── LESSON 31: Chaos Engineering ──

@app.route("/chaos/experiment", methods=["POST"])
def run_chaos_experiment():
    API_REQUESTS.labels(endpoint="/chaos/experiment").inc()
    update_cloud_metrics()
    data = request.json or {}
    experiment_type = data.get("type", "pod_failure")

    experiments = {
        "pod_failure": {
            "description": "Kill random pods from ordering-api",
            "target": "aws/ordering-api",
            "blast_radius": f"{CHAOS_CONFIG['blast_radius_percent']}%",
        },
        "network_latency": {
            "description": "Inject 200ms latency between API and database",
            "target": "azure/payment-db",
            "blast_radius": f"{CHAOS_CONFIG['blast_radius_percent']}%",
        },
        "database_failover": {
            "description": "Simulate primary database failure and failover",
            "target": "azure/payment-db",
            "blast_radius": "1 instance",
        },
        "region_outage": {
            "description": "Simulate complete region failure (us-east)",
            "target": "us-east region",
            "blast_radius": "1 region",
        },
        "dependency_failure": {
            "description": "Kill external payment provider connection",
            "target": "azure/payment-gateway",
            "blast_radius": f"{CHAOS_CONFIG['blast_radius_percent']}%",
        },
    }

    exp = experiments.get(experiment_type, experiments["pod_failure"])

    steady_before = {
        "api_latency_ms": round(random.uniform(150, 250), 0),
        "error_rate": round(random.uniform(0.001, 0.005), 4),
        "availability": round(random.uniform(99.95, 99.999), 3),
        "throughput_rps": round(random.uniform(800, 1200), 0),
    }
    STEADY_STATE_CHECKS.labels(result="pass").inc()

    hypothesis = {
        "given": f"System is in steady state (latency={steady_before['api_latency_ms']}ms, error_rate={steady_before['error_rate']})",
        "when": exp["description"],
        "then": "System degrades gracefully without customer-visible impact",
        "confidence_before": round(random.uniform(0.55, 0.80), 2),
    }

    chaos_success = random.random() < 0.75
    if chaos_success:
        steady_after = {
            "api_latency_ms": round(steady_before["api_latency_ms"] + random.uniform(10, 80), 0),
            "error_rate": round(steady_before["error_rate"] + random.uniform(0, 0.003), 4),
            "availability": round(max(99.9, steady_before["availability"] - random.uniform(0, 0.05)), 3),
            "throughput_rps": round(steady_before["throughput_rps"] - random.uniform(0, 100), 0),
        }
        verdict = "PASS - System handled failure gracefully"
        weaknesses = []
    else:
        steady_after = {
            "api_latency_ms": round(steady_before["api_latency_ms"] + random.uniform(200, 2000), 0),
            "error_rate": round(steady_before["error_rate"] + random.uniform(0.01, 0.08), 4),
            "availability": round(max(98.0, steady_before["availability"] - random.uniform(0.5, 2.0)), 3),
            "throughput_rps": round(max(100, steady_before["throughput_rps"] - random.uniform(200, 600)), 0),
        }
        verdict = "FAIL - System did NOT handle failure gracefully"
        weaknesses = random.sample([
            "Connection pool not configured for failover",
            "No circuit breaker on payment service",
            "Timeout too long (30s instead of 5s)",
            "No retry logic on critical path",
            "Health check not detecting degraded state",
            "Auto-scaling too slow to react",
        ], k=random.randint(1, 3))

    CHAOS_EXPERIMENTS.labels(type=experiment_type, result="pass" if chaos_success else "fail").inc()
    new_resilience = RESILIENCE_SCORE._value._value + (0.03 if chaos_success else -0.02)
    RESILIENCE_SCORE.set(max(0.3, min(1.0, new_resilience)))

    result = {
        "id": f"CHAOS-{len(chaos_log)+1:04d}",
        "experiment": experiment_type,
        "description": exp["description"],
        "blast_radius": exp["blast_radius"],
        "hypothesis": hypothesis,
        "steady_state_before": steady_before,
        "steady_state_after": steady_after,
        "verdict": verdict,
        "weaknesses_found": weaknesses,
        "confidence_after": round(hypothesis["confidence_before"] + (0.15 if chaos_success else -0.05), 2),
        "timestamp": datetime.utcnow().isoformat(),
    }
    chaos_log.append(result)

    return jsonify({
        "chaos_result": result,
        "lesson": "31 - Chaos Engineering & Resilience Testing",
    })


@app.route("/chaos/history")
def chaos_history():
    API_REQUESTS.labels(endpoint="/chaos/history").inc()
    total = len(chaos_log)
    passed = sum(1 for c in chaos_log if "PASS" in c["verdict"])
    return jsonify({
        "total_experiments": total,
        "passed": passed,
        "failed": total - passed,
        "pass_rate": round(passed / max(total, 1), 3),
        "weaknesses_discovered": sum(len(c["weaknesses_found"]) for c in chaos_log),
        "resilience_score": round(RESILIENCE_SCORE._value._value, 3),
        "recent_experiments": chaos_log[-5:],
    })


# ── LESSON 32: Global Scale & Edge Computing ──

@app.route("/global/routing")
def global_routing():
    API_REQUESTS.labels(endpoint="/global/routing").inc()
    update_global_metrics()

    regions = []
    for region in SMARTDINE_CONFIG["regions"]:
        base_latency = {"us-west": 25, "us-east": 35, "eu-west": 45, "eu-central": 50, "ap-south": 60, "ap-northeast": 55}
        latency = base_latency.get(region, 50) + random.uniform(-5, 10)
        cache_hit = random.uniform(0.82, 0.97)
        traffic_pct = random.uniform(10, 25)
        regions.append({
            "region": region,
            "latency_ms": round(latency, 1),
            "cache_hit_rate": round(cache_hit, 3),
            "traffic_percent": round(traffic_pct, 1),
            "status": "active",
            "replicas": random.randint(10, 50),
        })

    avg_latency = sum(r["latency_ms"] for r in regions) / len(regions)
    centralized_latency = 183

    return jsonify({
        "global_routing": {
            "regions": regions,
            "avg_latency_ms": round(avg_latency, 1),
            "centralized_avg_latency_ms": centralized_latency,
            "latency_improvement": f"{round((1 - avg_latency / centralized_latency) * 100, 0)}% reduction",
            "global_availability": round(random.uniform(99.95, 99.999), 3),
        },
        "edge_computing": {
            "edge_locations": 200,
            "cdn_enabled": GLOBAL_CONFIG["cdn_enabled"],
            "cache_ttl_seconds": GLOBAL_CONFIG["edge_cache_ttl_seconds"],
            "avg_cache_hit_rate": round(sum(r["cache_hit_rate"] for r in regions) / len(regions), 3),
        },
        "lesson": "32 - Global Scale & Edge Computing",
    })


@app.route("/global/failover", methods=["POST"])
def simulate_failover():
    API_REQUESTS.labels(endpoint="/global/failover").inc()
    data = request.json or {}
    failed_region = data.get("region", random.choice(SMARTDINE_CONFIG["regions"]))
    healthy_regions = [r for r in SMARTDINE_CONFIG["regions"] if r != failed_region]
    failover_target = random.choice(healthy_regions)

    failover_time = random.uniform(2, 8)

    return jsonify({
        "failover_result": {
            "failed_region": failed_region,
            "failover_target": failover_target,
            "failover_time_seconds": round(failover_time, 1),
            "traffic_rerouted": True,
            "user_impact": "minimal" if failover_time < 5 else "noticeable",
            "data_residency_maintained": GLOBAL_CONFIG["data_residency_enabled"],
        },
        "comparison": {
            "active_passive_failover": "30 minutes (manual)",
            "active_active_failover": f"{round(failover_time, 1)} seconds (automatic)",
        },
        "lesson": "32 - Global Scale & Edge Computing",
    })


# ── LESSON 33: Performance Engineering & Capacity Planning ──

@app.route("/performance/baseline")
def performance_baseline():
    API_REQUESTS.labels(endpoint="/performance/baseline").inc()

    baseline = {
        "collection_period": f"{PERFORMANCE_CONFIG['baseline_collection_days']} days",
        "latency": {
            "p50_ms": round(random.uniform(150, 200), 0),
            "p95_ms": round(random.uniform(280, 350), 0),
            "p99_ms": round(random.uniform(450, 600), 0),
        },
        "throughput": {
            "avg_rps": round(random.uniform(1000, 1400), 0),
            "peak_rps": round(random.uniform(1800, 2500), 0),
        },
        "resources": {
            "cpu_avg_percent": round(random.uniform(30, 45), 1),
            "cpu_peak_percent": round(random.uniform(55, 70), 1),
            "memory_avg_percent": round(random.uniform(40, 55), 1),
            "memory_peak_percent": round(random.uniform(60, 75), 1),
        },
        "database": {
            "queries_per_sec_avg": round(random.uniform(400, 700), 0),
            "query_latency_p95_ms": round(random.uniform(15, 40), 0),
            "connection_pool_usage_percent": round(random.uniform(30, 60), 0),
        },
        "concurrent_users": {
            "average": round(random.uniform(6000, 10000), 0),
            "peak": round(random.uniform(12000, 18000), 0),
        },
    }

    return jsonify({
        "performance_baseline": baseline,
        "status": "Baseline established - ready for load testing",
        "lesson": "33 - Performance Engineering & Capacity Planning",
    })


@app.route("/performance/loadtest", methods=["POST"])
def run_load_test():
    API_REQUESTS.labels(endpoint="/performance/loadtest").inc()
    data = request.json or {}
    multiplier = min(data.get("multiplier", 2), PERFORMANCE_CONFIG["load_test_max_multiplier"])
    baseline_rps = 1000
    target_rps = baseline_rps * multiplier
    LOAD_TEST_RPS.set(target_rps)

    if multiplier <= 2:
        result_status = "PASS"
        latency = round(random.uniform(200, 350), 0)
        error_rate = round(random.uniform(0.001, 0.005), 4)
        bottlenecks = []
    elif multiplier <= 5:
        result_status = "PASS (degraded)"
        latency = round(random.uniform(350, 800), 0)
        error_rate = round(random.uniform(0.005, 0.02), 4)
        bottlenecks = [{"component": "database", "issue": "Query latency increasing", "severity": "medium"}]
    elif multiplier <= 8:
        result_status = "FAIL"
        latency = round(random.uniform(1000, 5000), 0)
        error_rate = round(random.uniform(0.03, 0.08), 4)
        bottlenecks = [
            {"component": "database", "issue": "Connection pool exhausted at 75,000 users", "severity": "critical"},
            {"component": "cpu", "issue": "CPU at 98%, queries queuing", "severity": "high"},
        ]
    else:
        result_status = "CRASH"
        latency = 99999
        error_rate = 1.0
        bottlenecks = [
            {"component": "database", "issue": "Connection pool exhausted, refusing connections", "severity": "critical"},
            {"component": "memory", "issue": "Out of memory, OOM killer activated", "severity": "critical"},
            {"component": "cpu", "issue": "100% CPU, system unresponsive", "severity": "critical"},
        ]

    test_result = {
        "id": f"LT-{len(load_test_results)+1:04d}",
        "multiplier": f"{multiplier}x",
        "target_rps": target_rps,
        "actual_rps": round(target_rps * random.uniform(0.85, 1.0), 0) if result_status != "CRASH" else 0,
        "result": result_status,
        "latency_p95_ms": latency,
        "error_rate": error_rate,
        "bottlenecks": bottlenecks,
        "breaking_point": f"{baseline_rps * 7.5:.0f} rps (~75,000 concurrent users)" if multiplier >= 8 else "Not reached",
        "timestamp": datetime.utcnow().isoformat(),
    }
    load_test_results.append(test_result)

    return jsonify({
        "load_test_result": test_result,
        "recommendations": [
            "Increase database connection pool from 1,000 to 2,000" if multiplier >= 5 else "System handles this load well",
            "Upgrade database to 64 cores" if multiplier >= 8 else "",
            "Optimize N+1 queries (90% reduction possible)" if multiplier >= 5 else "",
            "Pre-warm caches before peak events" if multiplier >= 3 else "",
        ],
        "lesson": "33 - Performance Engineering & Capacity Planning",
    })


@app.route("/performance/forecast")
def capacity_forecast():
    API_REQUESTS.labels(endpoint="/performance/forecast").inc()

    current_users = random.randint(8000, 12000)
    growth_rate = 0.15
    months = []
    users = current_users
    for i in range(12):
        users = int(users * (1 + growth_rate / 12))
        capacity = 75000
        utilization = round(users / capacity * 100, 1)
        months.append({
            "month": (datetime.now() + timedelta(days=30 * (i + 1))).strftime("%B %Y"),
            "predicted_users": users,
            "capacity": capacity,
            "utilization_percent": utilization,
            "status": "OK" if utilization < 70 else "WARNING" if utilization < 85 else "CRITICAL",
        })

    peak_event = {
        "event": "SmartDine Global Launch (Black Friday equivalent)",
        "expected_multiplier": "10x",
        "expected_users": current_users * 10,
        "current_capacity": 75000,
        "capacity_gap": max(0, current_users * 10 - 75000),
        "recommendation": "Scale to 120,000 capacity before event" if current_users * 10 > 75000 else "Current capacity sufficient",
        "estimated_cost": f"${random.randint(40000, 60000)}",
        "roi_if_no_action": "Risk of $2M revenue loss during 4-hour outage",
    }

    return jsonify({
        "capacity_forecast": {
            "current_users": current_users,
            "growth_rate_monthly": f"{growth_rate / 12 * 100:.1f}%",
            "12_month_projection": months,
        },
        "peak_event_planning": peak_event,
        "headroom": f"{PERFORMANCE_CONFIG['capacity_headroom_percent']}% recommended",
        "lesson": "33 - Performance Engineering & Capacity Planning",
    })


# ── UNIFIED MODULE ROI ──

@app.route("/roi")
def module_roi():
    API_REQUESTS.labels(endpoint="/roi").inc()

    total_incidents = len(incident_history)
    auto_resolved = sum(1 for i in incident_history if i.get("auto_resolved"))

    return jsonify({
        "module_6_roi": {
            "lesson_28_healing": {
                "manual_mttr_minutes": 75,
                "autonomous_mttr_minutes": 2,
                "reduction": "97%",
                "annual_savings": "$1.2M (from reduced downtime)",
                "roi": "1,200%",
            },
            "lesson_29_multicloud": {
                "siloed_mttr_minutes": 60,
                "unified_mttr_minutes": 7,
                "reduction": "88%",
                "annual_savings": "$800K (from faster cross-cloud resolution)",
                "roi": "400%",
            },
            "lesson_30_finops": {
                "waste_before": "47% of cloud spend",
                "waste_after": "12% of cloud spend",
                "annual_savings": "$540K (35% cost reduction)",
                "roi": "600%",
            },
            "lesson_31_chaos": {
                "incident_impact_before": "$264K per incident",
                "incident_impact_after": "$22K per incident",
                "reduction": "92%",
                "annual_savings": "$1.5M (from prevented outages)",
                "roi": "800%",
            },
            "lesson_32_global": {
                "latency_before": "183ms average",
                "latency_after": "33ms average",
                "reduction": "82%",
                "revenue_increase": "$9M/month from improved global UX",
                "roi": "5,400%",
            },
            "lesson_33_performance": {
                "outages_prevented": "90% of capacity-related outages",
                "revenue_protected": "$12M (peak event revenue)",
                "roi": "24,000%",
            },
            "combined_annual_benefit": "$16M+",
            "combined_investment": "$500K",
            "combined_roi": "3,100%",
        },
        "lab_stats": {
            "incidents_processed": total_incidents,
            "auto_resolved": auto_resolved,
            "chaos_experiments": len(chaos_log),
            "load_tests_run": len(load_test_results),
            "cross_cloud_correlations": len(cross_cloud_events),
        },
    })


@app.route("/metrics")
def metrics():
    return generate_latest(), 200, {"Content-Type": CONTENT_TYPE_LATEST}


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 7000))
    app.run(host="0.0.0.0", port=port, debug=False)
