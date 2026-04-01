"""agents/cross_agent_reasoner.py — Links product issues to technical issues and produces joint recommendations."""
from __future__ import annotations

import logging
from typing import Any

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Linkage rules: (product_signal, tech_signal) → joint_theme
# ---------------------------------------------------------------------------
_CROSS_DOMAIN_RULES: list[dict[str, Any]] = [
    {
        "id": "onboarding_infra",
        "product_signals": {"user_friction", "churn_risk", "pain_point"},
        "tech_signals": {"pipeline_failure", "delivery_blocker", "monitor_alert"},
        "product_tags": {"adoption", "pain_point"},
        "tech_tags": {"delivery", "reliability"},
        "title": "Onboarding friction amplified by infrastructure instability",
        "hypothesis": "User-facing friction in onboarding/activation is being worsened by backend instability or slow deployments, preventing product fixes from reaching users.",
        "joint_recommendation": "Stabilize the deployment pipeline first, then ship the onboarding UX fix — both are blocking activation KPIs.",
        "owner": "CTO+CPO",
        "priority_boost": 0.8,
    },
    {
        "id": "churn_latency",
        "product_signals": {"churn_signal", "churn_risk", "user_friction"},
        "tech_signals": {"monitor_alert", "cloud_alarm"},
        "product_tags": {"retention", "pain_point"},
        "tech_tags": {"reliability", "scalability"},
        "title": "Churn risk driven by latency and reliability degradation",
        "hypothesis": "Elevated churn signals correlate with infrastructure latency or error rate spikes — users are leaving because the product is slow or unreliable, not just because of UX.",
        "joint_recommendation": "Address latency root cause (caching, DB optimization, or scaling) in parallel with retention UX improvements — fixing only one side will not stop churn.",
        "owner": "CTO+CPO",
        "priority_boost": 1.0,
    },
    {
        "id": "feature_cost",
        "product_signals": {"expansion_signal", "product_trend"},
        "tech_signals": {"cost_anomaly", "cloud_alarm"},
        "product_tags": {"revenue", "adoption"},
        "tech_tags": {"cost"},
        "title": "Feature growth driving unsustainable infrastructure cost",
        "hypothesis": "Growing feature adoption is causing cloud cost spikes — the product is scaling but unit economics are deteriorating.",
        "joint_recommendation": "Rightsize infrastructure for the growing workload before expanding the feature further — cost optimization now prevents a margin crisis at scale.",
        "owner": "CTO+CPO",
        "priority_boost": 0.6,
    },
    {
        "id": "competitor_tech_debt",
        "product_signals": set(),
        "tech_signals": {"tech_debt", "delivery_blocker"},
        "product_tags": {"market"},
        "tech_tags": {"architecture", "delivery"},
        "title": "Competitive response blocked by technical debt",
        "hypothesis": "The team cannot ship competitive features fast enough because technical debt and delivery bottlenecks are slowing the roadmap.",
        "joint_recommendation": "Allocate a focused tech debt sprint to unblock the delivery pipeline — this is a prerequisite for executing the competitive roadmap.",
        "owner": "CTO+CPO",
        "priority_boost": 0.7,
    },
    {
        "id": "support_spike_infra",
        "product_signals": {"support_ticket"},
        "tech_signals": {"monitor_alert", "pipeline_failure", "cloud_alarm"},
        "product_tags": {"pain_point"},
        "tech_tags": {"reliability"},
        "title": "Support ticket spike caused by infrastructure incident",
        "hypothesis": "The support volume spike is a downstream symptom of an infrastructure incident — resolving the technical root cause will deflect support load.",
        "joint_recommendation": "Resolve the infrastructure incident first; then add proactive status communication to reduce support volume during future incidents.",
        "owner": "CTO+CPO",
        "priority_boost": 0.9,
    },
    {
        "id": "security_trust",
        "product_signals": {"churn_risk", "churn_signal"},
        "tech_signals": set(),
        "product_tags": {"retention"},
        "tech_tags": {"security"},
        "title": "Security posture risk threatening customer trust and retention",
        "hypothesis": "Security vulnerabilities or compliance gaps are creating customer trust risk that will manifest as churn if not addressed.",
        "joint_recommendation": "Prioritize security remediation as a retention initiative — communicate proactively with at-risk accounts about security posture improvements.",
        "owner": "CTO+CPO",
        "priority_boost": 0.8,
    },
]


def find_cross_domain_links(
    cto_analysis: dict[str, Any],
    cpo_analysis: dict[str, Any],
    product_tag_summary: dict[str, int],
    technical_tag_summary: dict[str, int],
    ingested_signals: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """
    Match product and technical signals against cross-domain rules.
    Returns a list of linked findings with joint recommendations.
    """
    active_product_signal_types = {s.get("signal_type", "") for s in ingested_signals if s.get("domain") == "product"}
    active_tech_signal_types = {s.get("signal_type", "") for s in ingested_signals if s.get("domain") in ("technical", "observability")}

    # Also derive signal types from analysis bundles
    if cpo_analysis.get("churn_signals", {}).get("churn_risk_level") in ("critical", "high"):
        active_product_signal_types |= {"churn_risk", "churn_signal"}
    if cpo_analysis.get("feature_adoption", {}).get("at_risk_features"):
        active_product_signal_types |= {"user_friction"}
    if cto_analysis.get("cost_anomalies", {}).get("spike_detected"):
        active_tech_signal_types |= {"cost_anomaly"}
    if cto_analysis.get("infra_risks", {}).get("risk_level") in ("critical", "high"):
        active_tech_signal_types |= {"monitor_alert"}
    if cto_analysis.get("engineering_bottlenecks", {}).get("bottleneck_types"):
        active_tech_signal_types |= set(cto_analysis["engineering_bottlenecks"]["bottleneck_types"])

    links: list[dict[str, Any]] = []
    seen_ids: set[str] = set()

    for rule in _CROSS_DOMAIN_RULES:
        if rule["id"] in seen_ids:
            continue

        product_match = (
            bool(rule["product_signals"] & active_product_signal_types)
            or bool(rule["product_tags"] & set(product_tag_summary.keys()))
        )
        tech_match = (
            bool(rule["tech_signals"] & active_tech_signal_types)
            or bool(rule["tech_tags"] & set(technical_tag_summary.keys()))
        )

        # Both sides must match (or one side is empty in the rule = always matches)
        product_side = product_match or not rule["product_signals"] and not rule["product_tags"]
        tech_side = tech_match or not rule["tech_signals"] and not rule["tech_tags"]

        if not (product_side and tech_side):
            continue

        # Collect supporting evidence from both domains
        product_evidence = _collect_product_evidence(rule, cpo_analysis, ingested_signals)
        tech_evidence = _collect_tech_evidence(rule, cto_analysis, ingested_signals)

        if not product_evidence and not tech_evidence:
            continue

        # Compute confidence from signal overlap strength
        matched_product_sigs = rule["product_signals"] & active_product_signal_types
        matched_tech_sigs = rule["tech_signals"] & active_tech_signal_types
        matched_product_tags = rule["product_tags"] & set(product_tag_summary.keys())
        matched_tech_tags = rule["tech_tags"] & set(technical_tag_summary.keys())
        confidence = min(0.95, 0.4 + 0.15 * (
            len(matched_product_sigs) + len(matched_tech_sigs)
            + len(matched_product_tags) + len(matched_tech_tags)
        ))

        links.append({
            "link_id": rule["id"],
            "title": rule["title"],
            "hypothesis": rule["hypothesis"],
            "joint_recommendation": rule["joint_recommendation"],
            "owner": rule["owner"],
            "confidence": round(confidence, 2),
            "priority_boost": rule["priority_boost"],
            "product_evidence": product_evidence[:3],
            "tech_evidence": tech_evidence[:3],
            "matched_product_signals": list(matched_product_sigs),
            "matched_tech_signals": list(matched_tech_sigs),
        })
        seen_ids.add(rule["id"])

    # Sort by confidence × priority_boost descending
    links.sort(key=lambda x: x["confidence"] * x["priority_boost"], reverse=True)
    return links[:5]


def build_joint_recommendations(
    cross_links: list[dict[str, Any]],
    weights: dict[str, float],
) -> list[dict[str, Any]]:
    """
    Convert cross-domain links into scored joint recommendations
    that can be merged into the prioritization matrix.
    """
    from orchestrator.decision_engine import _score_action, _priority_from_score, _build_score_breakdown

    joint_recs: list[dict[str, Any]] = []
    for link in cross_links:
        boost = link["priority_boost"]
        score_breakdown = _build_score_breakdown(
            business_value=round(4.0 * boost, 2),
            user_impact=round(3.8 * boost, 2),
            technical_feasibility=3.5,
            urgency=round(3.5 * boost, 2),
            cost_efficiency=3.0,
            risk_reduction=round(4.2 * boost, 2),
            strategic_alignment=4.0,
            effort_penalty=3.0,
            delivery_risk=2.5,
        )
        total_score = _score_action(weights=weights, **score_breakdown)
        joint_recs.append({
            "title": link["title"],
            "problem": link["hypothesis"],
            "evidence": link["product_evidence"] + link["tech_evidence"],
            "impact": link["joint_recommendation"],
            "business_impact": f"Cross-domain issue affecting both product KPIs and technical stability. {link['joint_recommendation']}",
            "technical_impact": f"Requires coordinated CTO+CPO action. Tech signals: {link['matched_tech_signals']}.",
            "recommendation": link["joint_recommendation"],
            "priority": _priority_from_score(total_score),
            "effort": "M",
            "kpi_success_measure": "Resolve both product and technical signals within one sprint cycle.",
            "feasibility": 0.72,
            "citations": [],
            "supporting_context": link["product_evidence"] + link["tech_evidence"],
            "total_score": total_score,
            "score_breakdown": score_breakdown,
            "owner": link["owner"],
            "type": "cross_domain",
            "decision_category": "CROSS_DOMAIN",
            "cross_link_id": link["link_id"],
            "confidence": link["confidence"],
        })

    joint_recs.sort(key=lambda x: x["total_score"], reverse=True)
    return joint_recs


# ---------------------------------------------------------------------------
# Evidence collectors
# ---------------------------------------------------------------------------

def _collect_product_evidence(
    rule: dict[str, Any],
    cpo_analysis: dict[str, Any],
    ingested_signals: list[dict[str, Any]],
) -> list[str]:
    evidence: list[str] = []
    churn = cpo_analysis.get("churn_signals", {})
    adoption = cpo_analysis.get("feature_adoption", {})

    for f in adoption.get("at_risk_features", [])[:2]:
        evidence.append(f"Feature '{f['feature']}': usage Δ{f['usage_delta']:+.0f}, drop-off Δ{f['drop_off_delta']:+.1f}pp")
    evidence.extend(churn.get("evidence", [])[:2])

    for sig in ingested_signals:
        if sig.get("signal_type") in rule["product_signals"] and sig.get("summary"):
            evidence.append(sig["summary"][:150])
    return evidence[:4]


def _collect_tech_evidence(
    rule: dict[str, Any],
    cto_analysis: dict[str, Any],
    ingested_signals: list[dict[str, Any]],
) -> list[str]:
    evidence: list[str] = []
    infra = cto_analysis.get("infra_risks", {})
    cost = cto_analysis.get("cost_anomalies", {})
    bottlenecks = cto_analysis.get("engineering_bottlenecks", {})

    evidence.extend(infra.get("risk_factors", [])[:2])
    evidence.extend(cost.get("evidence", [])[:1])
    evidence.extend(bottlenecks.get("evidence", [])[:1])

    for sig in ingested_signals:
        if sig.get("signal_type") in rule["tech_signals"] and sig.get("summary"):
            evidence.append(sig["summary"][:150])
    return evidence[:4]
