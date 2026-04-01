"""agents/innovation_agent.py — Signal clustering, confidence calibration, and dedup for innovation opportunities."""
from __future__ import annotations

import hashlib
import logging
from collections import Counter, defaultdict
from typing import Any

logger = logging.getLogger(__name__)

# Signal type → innovation cluster mapping
_CLUSTER_MAP: dict[str, str] = {
    "churn_risk": "retention",
    "churn_signal": "retention",
    "user_friction": "ux_friction",
    "bug_cluster": "reliability",
    "tech_debt": "platform_health",
    "delivery_blocker": "delivery_velocity",
    "pipeline_failure": "delivery_velocity",
    "pipeline_instability": "delivery_velocity",
    "cost_anomaly": "cost_efficiency",
    "cloud_alarm": "reliability",
    "expansion_signal": "growth",
    "support_ticket": "ux_friction",
    "pain_point": "ux_friction",
    "market": "market_opportunity",
    "competitor": "market_opportunity",
}

_CLUSTER_LABELS: dict[str, str] = {
    "retention": "Retention & Churn Risk",
    "ux_friction": "UX Friction & Onboarding",
    "reliability": "Platform Reliability",
    "platform_health": "Technical Debt & Platform Health",
    "delivery_velocity": "Delivery Velocity",
    "cost_efficiency": "Cloud Cost Efficiency",
    "growth": "Expansion & Growth Signals",
    "market_opportunity": "Market & Competitive Opportunity",
}

_CLUSTER_PRIORITY: dict[str, str] = {
    "reliability": "VALIDATE",
    "delivery_velocity": "VALIDATE",
    "retention": "VALIDATE",
    "ux_friction": "EXPLORE",
    "platform_health": "EXPLORE",
    "cost_efficiency": "PILOT",
    "growth": "PILOT",
    "market_opportunity": "EXPLORE",
}


def _opportunity_hash(title: str) -> str:
    return hashlib.md5(title.lower().strip().encode()).hexdigest()[:12]


def _cluster_signals(
    ingested_signals: list[dict[str, Any]],
    product_tag_summary: dict[str, int],
    technical_tag_summary: dict[str, int],
) -> dict[str, list[dict[str, Any]]]:
    """Group signals into themed clusters."""
    clusters: dict[str, list[dict[str, Any]]] = defaultdict(list)

    for sig in ingested_signals:
        cluster = _CLUSTER_MAP.get(sig.get("signal_type", ""), "")
        if cluster:
            clusters[cluster].append(sig)

    # Also fold in tag-based signals from CPO/CTO inputs
    for tag, count in product_tag_summary.items():
        cluster = _CLUSTER_MAP.get(tag, "")
        if cluster and count > 0:
            clusters[cluster].append({"signal_type": tag, "summary": f"{tag} pattern detected ({count} occurrences)", "severity": "medium", "source": "product_inputs"})

    for tag, count in technical_tag_summary.items():
        cluster = _CLUSTER_MAP.get(tag, "")
        if cluster and count > 0:
            clusters[cluster].append({"signal_type": tag, "summary": f"{tag} pattern detected ({count} occurrences)", "severity": "high" if tag in {"bug_cluster", "pipeline_failure"} else "medium", "source": "technical_inputs"})

    return dict(clusters)


def _confidence_score(
    signals: list[dict[str, Any]],
    connector_reliability: dict[str, float],
) -> float:
    """
    Confidence = weighted average of:
    - signal count (more signals → higher confidence, capped)
    - connector reliability scores
    - severity weights
    """
    if not signals:
        return 0.1
    severity_weights = {"critical": 1.0, "high": 0.8, "medium": 0.5, "low": 0.3, "info": 0.2}
    weighted_sum = 0.0
    for sig in signals:
        sev_w = severity_weights.get(sig.get("severity", "medium"), 0.5)
        connector = sig.get("connector_name", sig.get("source", ""))
        rel = connector_reliability.get(connector, 0.8)
        weighted_sum += sev_w * rel
    raw = weighted_sum / len(signals)
    # Scale by signal count (log-ish saturation)
    count_boost = min(1.0, 0.4 + 0.6 * min(len(signals), 10) / 10)
    return round(min(0.97, raw * count_boost), 3)


def _build_opportunity(
    cluster_id: str,
    signals: list[dict[str, Any]],
    confidence: float,
    prior_hashes: set[str],
) -> dict[str, Any] | None:
    label = _CLUSTER_LABELS.get(cluster_id, cluster_id.replace("_", " ").title())
    title = f"Address {label} signals"
    h = _opportunity_hash(title)
    if h in prior_hashes:
        return None  # deduplicate

    signal_ids = [sig.get("id") for sig in signals if sig.get("id")]
    evidence = list({sig.get("summary", "")[:200] for sig in signals if sig.get("summary")})[:5]
    severity_counts = Counter(sig.get("severity", "medium") for sig in signals)
    dominant_severity = severity_counts.most_common(1)[0][0] if severity_counts else "medium"

    validation_steps = {
        "retention": "Analyze cohort retention curves, interview churned users, A/B test re-engagement flows.",
        "ux_friction": "Run 5 user interviews, map friction points in funnel, prototype simplified flow.",
        "reliability": "Review incident timeline, identify root cause, implement circuit breaker or rollback.",
        "platform_health": "Audit tech debt backlog, estimate toil hours, prioritize highest-leverage items.",
        "delivery_velocity": "Review CI/CD failure logs, identify flaky tests or blocked PRs, unblock pipeline.",
        "cost_efficiency": "Pull cloud cost breakdown, identify top 3 cost drivers, model optimization options.",
        "growth": "Identify expansion-ready accounts, design upsell trigger, validate with 3 customer calls.",
        "market_opportunity": "Map competitor feature gaps, validate with 5 prospect interviews, estimate TAM impact.",
    }

    return {
        "title": title,
        "cluster_id": cluster_id,
        "signal_ids_json": signal_ids,
        "signal_detection": f"{len(signals)} signal(s) detected in cluster '{label}' (dominant severity: {dominant_severity}).",
        "pattern_recognition": {cluster_id: len(signals)},
        "opportunity_framing": f"Repeated {label.lower()} signals suggest a systemic issue or opportunity worth structured investigation.",
        "validation": validation_steps.get(cluster_id, "Gather more data, interview stakeholders, and validate before committing resources."),
        "solution_suggestion": f"Run a focused discovery sprint on {label.lower()} to identify root cause and prototype a solution.",
        "prioritization": _CLUSTER_PRIORITY.get(cluster_id, "EXPLORE"),
        "outcome_tracking": f"Track resolution rate, signal recurrence, and downstream KPI impact after intervention.",
        "confidence_score": confidence,
        "evidence": evidence,
        "_hash": h,
    }


def generate_innovation_opportunities(
    ingested_signals: list[dict[str, Any]],
    product_tag_summary: dict[str, int],
    technical_tag_summary: dict[str, int],
    connector_reliability: dict[str, float] | None = None,
    prior_opportunity_titles: list[str] | None = None,
) -> list[dict[str, Any]]:
    """
    Main entry point. Returns deduplicated, confidence-scored innovation opportunities
    grouped by signal cluster.
    """
    reliability = connector_reliability or {}
    prior_hashes = {_opportunity_hash(t) for t in (prior_opportunity_titles or [])}

    clusters = _cluster_signals(ingested_signals, product_tag_summary, technical_tag_summary)
    opportunities: list[dict[str, Any]] = []

    for cluster_id, signals in sorted(clusters.items(), key=lambda x: -len(x[1])):
        confidence = _confidence_score(signals, reliability)
        opp = _build_opportunity(cluster_id, signals, confidence, prior_hashes)
        if opp:
            prior_hashes.add(opp.pop("_hash"))
            opportunities.append(opp)

    # Sort by confidence descending
    opportunities.sort(key=lambda o: o["confidence_score"], reverse=True)
    return opportunities[:8]
