import logging
from collections import Counter
from typing import Any

logger = logging.getLogger(__name__)

PRODUCT_TAXONOMY = {
    "pain_point": ["pain", "friction", "confusing", "difficult", "complaint", "drop", "issue", "stuck"],
    "adoption": ["onboarding", "activation", "signup", "adoption", "trial", "usage"],
    "retention": ["retention", "churn", "renewal", "return", "drop-off", "engagement"],
    "revenue": ["revenue", "pricing", "upsell", "conversion", "plan", "expansion"],
    "market": ["competitor", "market", "trend", "segment", "differentiation"],
    "stakeholder": ["stakeholder", "sales", "success", "leadership", "partner"],
}

TECHNICAL_TAXONOMY = {
    "reliability": ["incident", "outage", "error", "latency", "timeout", "availability", "uptime", "sla"],
    "scalability": ["scale", "capacity", "throughput", "load", "queue", "bottleneck", "traffic", "concurrency"],
    "delivery": ["deploy", "pipeline", "ci", "cd", "rollback", "blocked", "release", "build", "merge", "branch"],
    "security": ["security", "vulnerability", "cve", "exposure", "auth", "permission", "breach", "compliance", "secret", "token"],
    "cost": ["cost", "waste", "spend", "billing", "oversized", "efficiency", "budget", "cloud", "rightsizing"],
    "data": ["database", "db", "query", "replica", "storage", "cache", "migration", "schema", "index"],
    "api": ["api", "endpoint", "rate limit", "webhook", "integration", "contract", "versioning"],
    "architecture": ["architecture", "service", "microservice", "monolith", "dependency", "coupling", "boundary", "refactor", "technical debt", "modernize"],
    "innovation": ["ai", "automation", "ml", "llm", "platform", "tooling", "experiment", "prototype", "r&d", "emerging"],
    "strategy": ["roadmap", "investment", "prioritization", "business goal", "alignment", "tradeoff", "defer", "build vs buy"],
    "execution": ["velocity", "throughput", "sprint", "capacity", "team", "ownership", "planning", "sequencing", "feasibility"],
}

STRATEGY_PROFILES = {
    "balanced": {
        "business_value": 0.22,
        "user_impact": 0.18,
        "technical_feasibility": 0.13,
        "urgency": 0.10,
        "cost_efficiency": 0.09,
        "risk_reduction": 0.18,
        "strategic_alignment": 0.10,
        "effort_penalty": 0.10,
        "delivery_risk": 0.10,
    },
    "growth": {
        "business_value": 0.28,
        "user_impact": 0.22,
        "technical_feasibility": 0.11,
        "urgency": 0.09,
        "cost_efficiency": 0.05,
        "risk_reduction": 0.12,
        "strategic_alignment": 0.13,
        "effort_penalty": 0.08,
        "delivery_risk": 0.08,
    },
    "stability": {
        "business_value": 0.14,
        "user_impact": 0.12,
        "technical_feasibility": 0.14,
        "urgency": 0.17,
        "cost_efficiency": 0.09,
        "risk_reduction": 0.28,
        "strategic_alignment": 0.06,
        "effort_penalty": 0.08,
        "delivery_risk": 0.12,
    },
    "efficiency": {
        "business_value": 0.18,
        "user_impact": 0.10,
        "technical_feasibility": 0.14,
        "urgency": 0.09,
        "cost_efficiency": 0.24,
        "risk_reduction": 0.16,
        "strategic_alignment": 0.09,
        "effort_penalty": 0.12,
        "delivery_risk": 0.10,
    },
}


def _iter_entries(section: dict[str, list[str]] | None) -> list[dict[str, str]]:
    if not section:
        return []
    items: list[dict[str, str]] = []
    for source_name, values in section.items():
        for raw_value in values or []:
            text = str(raw_value).strip()
            if text:
                items.append({"source": source_name, "text": text})
    return items


def _tag_entries(entries: list[dict[str, str]], taxonomy: dict[str, list[str]]) -> list[dict[str, Any]]:
    tagged: list[dict[str, Any]] = []
    for entry in entries:
        lowered = entry["text"].lower()
        tags = [label for label, keywords in taxonomy.items() if any(keyword in lowered for keyword in keywords)]
        tagged.append({**entry, "tags": tags or ["general"]})
    return tagged


def _tag_summary(entries: list[dict[str, Any]]) -> dict[str, int]:
    counter: Counter[str] = Counter()
    for entry in entries:
        counter.update(entry["tags"])
    return dict(counter.most_common())


def _score_action(*, weights: dict[str, float], business_value: float, user_impact: float, technical_feasibility: float, urgency: float, cost_efficiency: float, risk_reduction: float, strategic_alignment: float = 3.0, effort_penalty: float, delivery_risk: float) -> float:
    return round(
        (
            weights["business_value"] * business_value
            + weights["user_impact"] * user_impact
            + weights["technical_feasibility"] * technical_feasibility
            + weights["urgency"] * urgency
            + weights["cost_efficiency"] * cost_efficiency
            + weights["risk_reduction"] * risk_reduction
            + weights.get("strategic_alignment", 0.0) * strategic_alignment
            - weights["effort_penalty"] * effort_penalty
            - weights["delivery_risk"] * delivery_risk
        ),
        2,
    )


def _priority_from_score(score: float) -> str:
    if score >= 4.0:
        return "P0"
    if score >= 3.2:
        return "P1"
    if score >= 2.5:
        return "P2"
    return "P3"


def _effort_band(score: float) -> str:
    if score >= 4.0:
        return "L"
    if score >= 3.0:
        return "M"
    return "S"


def _format_feature_evidence(feature: dict[str, Any]) -> list[str]:
    return [
        f"Usage moved from {int(feature['previous_usage'])} to {int(feature['latest_usage'])} ({int(feature['usage_delta']):+d}).",
        (
            f"Drop-off moved from {float(feature['previous_drop_off_rate']):.1f}% "
            f"to {float(feature['latest_drop_off_rate']):.1f}% "
            f"({float(feature['drop_off_delta']):+.1f}pp)."
        ),
    ]


def _recommendation_type_for_owner(owner: str) -> str:
    return "OPTIMIZE" if owner == "CTO" else "IMPROVE"


def _build_score_breakdown(*, business_value: float, user_impact: float, technical_feasibility: float, urgency: float, cost_efficiency: float, risk_reduction: float, strategic_alignment: float = 3.0, effort_penalty: float, delivery_risk: float) -> dict[str, float]:
    return {
        "business_value": business_value,
        "user_impact": user_impact,
        "technical_feasibility": technical_feasibility,
        "urgency": urgency,
        "cost_efficiency": cost_efficiency,
        "risk_reduction": risk_reduction,
        "strategic_alignment": strategic_alignment,
        "effort_penalty": effort_penalty,
        "delivery_risk": delivery_risk,
    }


def _derive_product_opportunities(product_insights: dict[str, Any], cpo_recommendation: str, *, weights: dict[str, float], supporting_context: list[str], citations: list[dict[str, Any]]) -> list[dict[str, Any]]:
    opportunities: list[dict[str, Any]] = []
    features = sorted(
        product_insights.get("features", []),
        key=lambda item: abs(float(item["usage_delta"])) + abs(float(item["drop_off_delta"])) * 10,
        reverse=True,
    )
    for feature in features[:3]:
        user_impact = 4.5 if float(feature["drop_off_delta"]) > 5 else 3.6
        business_value = 4.2 if float(feature["usage_delta"]) < 0 else 3.4
        technical_feasibility = 3.8
        urgency = 4.4 if float(feature["usage_delta"]) < -150 else 3.2
        cost_efficiency = 3.0
        risk_reduction = 3.3
        effort_penalty = 2.8 if abs(float(feature["drop_off_delta"])) > 8 else 2.2
        delivery_risk = 2.0
        score_breakdown = _build_score_breakdown(
            business_value=business_value,
            user_impact=user_impact,
            technical_feasibility=technical_feasibility,
            urgency=urgency,
            cost_efficiency=cost_efficiency,
            risk_reduction=risk_reduction,
            strategic_alignment=3.5,
            effort_penalty=effort_penalty,
            delivery_risk=delivery_risk,
        )
        total_score = _score_action(weights=weights, **score_breakdown)
        evidence = _format_feature_evidence(feature)
        opportunities.append(
            {
                "title": f"Improve {feature['feature']}",
                "feature": feature["feature"],
                "problem": f"{feature['feature']} is showing declining usage or increased abandonment, which signals friction in the user journey.",
                "evidence": evidence,
                "impact": "Improving this flow should recover adoption, reduce abandonment, and protect retention.",
                "business_impact": "Improves activation, retention, and revenue conversion in a high-friction product area.",
                "technical_impact": "Requires targeted product and frontend changes, plus small analytics instrumentation updates.",
                "recommendation": f"Run a focused discovery and UX improvement sprint on {feature['feature']}. CPO perspective: {cpo_recommendation}",
                "priority": _priority_from_score(total_score),
                "effort": _effort_band(effort_penalty),
                "kpi_success_measure": f"Reduce {feature['feature']} drop-off by 3-5pp and improve usage by at least 10% over baseline.",
                "business_value": business_value,
                "user_impact": user_impact,
                "technical_feasibility": technical_feasibility,
                "urgency": urgency,
                "cost_efficiency": cost_efficiency,
                "risk_reduction": risk_reduction,
                "effort_penalty": effort_penalty,
                "delivery_risk": delivery_risk,
                "score_breakdown": score_breakdown,
                "feasibility": round(technical_feasibility / 5.0, 2),
                "citations": citations,
                "supporting_context": supporting_context,
                "total_score": total_score,
                "owner": "CPO",
                "type": "product_improvement",
                "decision_category": "IMPROVE",
            }
        )
    if not opportunities:
        score_breakdown = _build_score_breakdown(
            business_value=3.6,
            user_impact=3.5,
            technical_feasibility=4.0,
            urgency=2.2,
            cost_efficiency=3.5,
            risk_reduction=2.0,
            strategic_alignment=3.0,
            effort_penalty=2.6,
            delivery_risk=1.8,
        )
        opportunities.append(
            {
                "title": "Expand high-performing product workflows",
                "feature": None,
                "problem": "No immediate product risk is visible, so the focus shifts to compounding adoption momentum.",
                "evidence": ["Product metrics are stable with no critical alerts."],
                "impact": "Can improve retention and monetization by extending proven user value.",
                "business_impact": "Supports expansion and retention gains with controlled product investment.",
                "technical_impact": "Low implementation risk with moderate product delivery effort.",
                "recommendation": f"Use the next roadmap slot for growth-oriented product experiments. CPO perspective: {cpo_recommendation}",
                "priority": "P2",
                "effort": "M",
                "kpi_success_measure": "Increase weekly active usage by 5% and improve conversion by 2pp.",
                "business_value": 3.6,
                "user_impact": 3.5,
                "technical_feasibility": 4.0,
                "urgency": 2.2,
                "cost_efficiency": 3.5,
                "risk_reduction": 2.0,
                "effort_penalty": 2.6,
                "delivery_risk": 1.8,
                "score_breakdown": score_breakdown,
                "feasibility": 0.8,
                "citations": citations,
                "supporting_context": supporting_context,
                "total_score": _score_action(weights=weights, **score_breakdown),
                "owner": "CPO",
                "type": "product_growth",
                "decision_category": "BUILD",
            }
        )
    return opportunities


_CTO_PILLAR_ITEMS: list[tuple[str, dict[str, Any]]] = [
    (
        "reliability",
        {
            "title": "Stabilize core platform performance",
            "problem": "Operational health is degraded, increasing the risk of customer-facing incidents and slower delivery.",
            "impact": "Improves reliability, protects revenue, and reduces engineering interruption cost.",
            "business_impact": "Protects revenue, trust, and delivery continuity during instability.",
            "technical_impact": "Requires engineering mitigation, capacity action, and reliability hardening.",
            "kpi_success_measure": "Return CPU under threshold, error rate below 2%, and latency under target for 7 consecutive days.",
            "effort": "L",
            "type": "technical_risk",
            "decision_category": "OPTIMIZE",
            "architecture_alternatives": [
                "Scale compute horizontally and add queue backpressure.",
                "Rollback the most recent deployment and isolate the bottlenecked service.",
                "Add targeted caching or read replicas for overloaded query paths.",
            ],
            "scores": dict(business_value=4.0, user_impact=4.2, technical_feasibility=3.5, urgency=4.8, cost_efficiency=3.4, risk_reduction=4.9, strategic_alignment=4.0, effort_penalty=3.4, delivery_risk=2.8),
            "feasibility": 0.70,
        },
    ),
    (
        "architecture",
        {
            "title": "Address architecture complexity and technical debt",
            "problem": "Architectural signals indicate growing coupling, boundary issues, or technical debt that will slow future delivery and increase operational risk.",
            "impact": "Reduces delivery friction, improves system maintainability, and lowers long-term engineering cost.",
            "business_impact": "Prevents compounding delivery slowdowns and protects the platform's ability to scale with business growth.",
            "technical_impact": "Requires targeted refactoring, service boundary clarification, or dependency reduction.",
            "kpi_success_measure": "Reduce deployment lead time by 20% and lower incident rate attributable to architectural coupling.",
            "effort": "L",
            "type": "architecture_risk",
            "decision_category": "REFACTOR",
            "architecture_alternatives": [
                "Decompose tightly coupled services into clearer bounded contexts.",
                "Introduce an internal platform layer to abstract shared infrastructure concerns.",
                "Prioritize a technical debt sprint to reduce the highest-risk coupling points.",
            ],
            "scores": dict(business_value=3.6, user_impact=2.8, technical_feasibility=3.4, urgency=3.2, cost_efficiency=3.0, risk_reduction=4.2, strategic_alignment=3.8, effort_penalty=3.6, delivery_risk=3.2),
            "feasibility": 0.68,
        },
    ),
    (
        "delivery",
        {
            "title": "Resolve engineering delivery bottlenecks",
            "problem": "CI/CD instability, rollback frequency, or blocked work is reducing delivery throughput and increasing release risk.",
            "impact": "Restores delivery velocity and reduces the cost of each release cycle.",
            "business_impact": "Faster, safer releases accelerate product iteration and reduce time-to-value for customers.",
            "technical_impact": "Requires pipeline hardening, deployment safety gates, and rollback automation improvements.",
            "kpi_success_measure": "Reduce deployment failure rate below 5% and restore release cadence to target.",
            "effort": "M",
            "type": "delivery_risk",
            "decision_category": "IMPROVE",
            "architecture_alternatives": [
                "Add automated regression guardrails and deployment safety gates to CI/CD.",
                "Introduce feature flags to decouple deployment from release.",
                "Reduce pipeline complexity by consolidating redundant build stages.",
            ],
            "scores": dict(business_value=3.8, user_impact=3.0, technical_feasibility=4.0, urgency=3.6, cost_efficiency=3.2, risk_reduction=3.8, strategic_alignment=3.4, effort_penalty=2.6, delivery_risk=2.4),
            "feasibility": 0.80,
        },
    ),
    (
        "security",
        {
            "title": "Remediate security and continuity risks",
            "problem": "Vulnerability patterns, dependency exposure, or access control gaps are creating security and compliance risk.",
            "impact": "Reduces breach risk, protects customer data, and supports compliance posture.",
            "business_impact": "Prevents security incidents that could damage customer trust, revenue, and regulatory standing.",
            "technical_impact": "Requires dependency patching, access control review, and security hardening.",
            "kpi_success_measure": "Resolve all critical CVEs within 14 days and reduce open high-severity findings by 50%.",
            "effort": "M",
            "type": "security_risk",
            "decision_category": "MITIGATE",
            "architecture_alternatives": [
                "Run a focused dependency audit and patch critical CVEs immediately.",
                "Implement automated secret scanning and access control audits in CI/CD.",
                "Introduce a security review gate for all production deployments.",
            ],
            "scores": dict(business_value=3.4, user_impact=3.2, technical_feasibility=3.8, urgency=4.0, cost_efficiency=2.8, risk_reduction=4.8, strategic_alignment=3.6, effort_penalty=2.8, delivery_risk=2.2),
            "feasibility": 0.76,
        },
    ),
    (
        "cost",
        {
            "title": "Optimize cloud infrastructure cost and efficiency",
            "problem": "Cloud cost anomalies, oversized resources, or inefficient spend patterns are reducing unit economics and operating margin.",
            "impact": "Improves infrastructure cost efficiency and frees budget for strategic investment.",
            "business_impact": "Directly improves operating margin and supports sustainable scaling economics.",
            "technical_impact": "Requires rightsizing, reserved capacity planning, and cost attribution improvements.",
            "kpi_success_measure": "Reduce infrastructure cost per active user by 15% within one quarter.",
            "effort": "M",
            "type": "cost_optimization",
            "decision_category": "OPTIMIZE",
            "architecture_alternatives": [
                "Rightsize oversized compute and storage resources.",
                "Introduce cost attribution tagging to identify waste by service.",
                "Evaluate reserved or spot capacity for predictable workloads.",
            ],
            "scores": dict(business_value=3.2, user_impact=2.0, technical_feasibility=4.2, urgency=2.8, cost_efficiency=4.8, risk_reduction=2.6, strategic_alignment=3.0, effort_penalty=2.2, delivery_risk=1.6),
            "feasibility": 0.84,
        },
    ),
    (
        "innovation",
        {
            "title": "Invest in automation and innovation opportunities",
            "problem": "Automation, AI, or platform modernization opportunities exist that could create future competitive advantage or reduce operational toil.",
            "impact": "Creates delivery leverage, reduces toil, and positions the platform for future scale.",
            "business_impact": "Builds long-term competitive advantage and reduces the cost of engineering operations.",
            "technical_impact": "Requires targeted R&D investment, experimentation, and platform tooling improvements.",
            "kpi_success_measure": "Deliver one validated automation or AI-assisted workflow improvement per quarter.",
            "effort": "M",
            "type": "innovation_opportunity",
            "decision_category": "AUTOMATE",
            "architecture_alternatives": [
                "Pilot an AI-assisted workflow or internal tooling improvement with clear ROI.",
                "Evaluate platform modernization options that reduce operational complexity.",
                "Run a time-boxed R&D experiment on the highest-signal innovation opportunity.",
            ],
            "scores": dict(business_value=3.4, user_impact=2.6, technical_feasibility=3.8, urgency=2.2, cost_efficiency=3.6, risk_reduction=2.8, strategic_alignment=4.2, effort_penalty=2.4, delivery_risk=2.0),
            "feasibility": 0.76,
        },
    ),
]

_CTO_STABLE_FALLBACK: dict[str, Any] = {
    "title": "Invest in proactive engineering leverage",
    "problem": "The platform is stable; engineering capacity should be directed toward resilience automation, strategic alignment, and efficiency gains.",
    "impact": "Creates delivery headroom, reduces future operational toil, and compounds business value.",
    "business_impact": "Improves delivery efficiency, lowers long-term operating cost, and supports strategic roadmap execution.",
    "technical_impact": "Enables platform automation and modernization with low operational risk.",
    "kpi_success_measure": "Reduce on-call toil by 20% and lower infrastructure cost per active user by 10%.",
    "effort": "M",
    "type": "engineering_optimization",
    "decision_category": "AUTOMATE",
    "architecture_alternatives": [
        "Automate regression guardrails and deployment safety gates in CI/CD.",
        "Build platform efficiency dashboards with anomaly alerting.",
        "Shift repeated operational tasks into internal tooling.",
    ],
    "scores": dict(business_value=3.0, user_impact=2.4, technical_feasibility=4.3, urgency=2.0, cost_efficiency=3.8, risk_reduction=3.1, strategic_alignment=3.2, effort_penalty=2.0, delivery_risk=1.5),
    "feasibility": 0.86,
}


def _derive_technical_risks(system_insights: dict[str, Any], cto_recommendation: str, *, weights: dict[str, float], supporting_context: list[str], citations: list[dict[str, Any]]) -> list[dict[str, Any]]:
    alerts = system_insights.get("alerts", [])
    latest = system_insights.get("latest", {})
    risks: list[dict[str, Any]] = []

    # Determine which CTO pillars are signalled by the current context
    active_tags: set[str] = set()
    if alerts:
        active_tags.add("reliability")
    for tag_key, keywords in TECHNICAL_TAXONOMY.items():
        context_text = " ".join(supporting_context).lower()
        if any(kw in context_text for kw in keywords):
            active_tags.add(tag_key)

    # Always include reliability when there are alerts; otherwise use signalled pillars
    pillar_order = ["reliability", "architecture", "delivery", "security", "cost", "innovation"]
    selected_pillars = [p for p in pillar_order if p in active_tags] if active_tags else []

    for pillar_key, pillar in _CTO_PILLAR_ITEMS:
        if pillar_key not in selected_pillars:
            continue
        evidence = alerts if pillar_key == "reliability" and alerts else [f"{pillar_key.capitalize()} signals detected in operational context."]
        score_breakdown = _build_score_breakdown(**pillar["scores"])
        score = _score_action(weights=weights, **score_breakdown)
        risks.append({
            "title": pillar["title"],
            "problem": pillar["problem"],
            "evidence": evidence,
            "impact": pillar["impact"],
            "business_impact": pillar["business_impact"],
            "technical_impact": pillar["technical_impact"],
            "recommendation": f"{pillar['title']}. CTO perspective: {cto_recommendation}",
            "priority": _priority_from_score(score),
            "effort": pillar["effort"],
            "kpi_success_measure": pillar["kpi_success_measure"],
            **{k: v for k, v in pillar["scores"].items()},
            "score_breakdown": score_breakdown,
            "feasibility": pillar["feasibility"],
            "citations": citations,
            "supporting_context": supporting_context,
            "total_score": score,
            "owner": "CTO",
            "type": pillar["type"],
            "decision_category": pillar["decision_category"],
            "latest_snapshot": latest,
            "architecture_alternatives": pillar["architecture_alternatives"],
        })

    if not risks:
        fb = _CTO_STABLE_FALLBACK
        score_breakdown = _build_score_breakdown(**fb["scores"])
        score = _score_action(weights=weights, **score_breakdown)
        risks.append({
            "title": fb["title"],
            "problem": fb["problem"],
            "evidence": ["No critical system alerts were detected in the latest snapshot."],
            "impact": fb["impact"],
            "business_impact": fb["business_impact"],
            "technical_impact": fb["technical_impact"],
            "recommendation": f"{fb['title']}. CTO perspective: {cto_recommendation}",
            "priority": _priority_from_score(score),
            "effort": fb["effort"],
            "kpi_success_measure": fb["kpi_success_measure"],
            **{k: v for k, v in fb["scores"].items()},
            "score_breakdown": score_breakdown,
            "feasibility": fb["feasibility"],
            "citations": citations,
            "supporting_context": supporting_context,
            "total_score": score,
            "owner": "CTO",
            "type": fb["type"],
            "decision_category": fb["decision_category"],
            "latest_snapshot": latest,
            "architecture_alternatives": fb["architecture_alternatives"],
        })

    return risks


def _derive_innovation_opportunities(product_tags: dict[str, int], technical_tags: dict[str, int], product_context: list[str], technical_context: list[str]) -> list[dict[str, Any]]:
    opportunities: list[dict[str, Any]] = []
    if product_tags.get("market", 0) or product_tags.get("pain_point", 0):
        opportunities.append(
            {
                "title": "Explore unmet workflow demand from customer and market signals",
                "signal_detection": "Repeated product-side signals indicate friction or unmet expectations.",
                "pattern_recognition": product_tags,
                "opportunity_framing": "Package the repeated pain points into one testable product concept or workflow redesign.",
                "validation": "Interview 5 users, validate with funnel data, and compare against competitor gaps before build commitment.",
                "solution_suggestion": "Run a rapid concept validation sprint with one lightweight prototype.",
                "prioritization": "EXPLORE",
                "outcome_tracking": "Track validation confidence, beta activation, and conversion lift.",
                "confidence_score": min(0.95, round((sum(product_tags.values()) or 1) / 10, 2)),
                "evidence": product_context[:4],
            }
        )
    if technical_tags.get("cost", 0) or technical_tags.get("delivery", 0):
        opportunities.append(
            {
                "title": "Automate engineering leverage opportunities",
                "signal_detection": "Technical context indicates repeated delivery, cost, or operational friction.",
                "pattern_recognition": technical_tags,
                "opportunity_framing": "Bundle the repeated friction into automation or platform investment opportunities.",
                "validation": "Estimate toil hours, cost impact, and deployment risk before rollout.",
                "solution_suggestion": "Pilot a platform automation or internal tooling improvement.",
                "prioritization": "PILOT",
                "outcome_tracking": "Measure lead time, toil reduction, and platform cost per release.",
                "confidence_score": min(0.95, round((sum(technical_tags.values()) or 1) / 10, 2)),
                "evidence": technical_context[:4],
            }
        )
    return opportunities


def _top_context_quotes(entries: list[dict[str, Any]], limit: int = 4) -> list[str]:
    return [f"{entry['source']}: {entry['text']}" for entry in entries[:limit]]


def _build_dashboard_summary(actions: list[dict[str, Any]], opportunities: list[dict[str, Any]], risks: list[dict[str, Any]], innovations: list[dict[str, Any]]) -> dict[str, Any]:
    cross_domain = [a for a in actions if a.get("type") == "cross_domain"]
    return {
        "top_action_titles": [item["title"] for item in actions[:3]],
        "product_opportunity_count": len(opportunities),
        "technical_risk_count": len(risks),
        "innovation_count": len(innovations),
        "cross_domain_link_count": len(cross_domain),
        "highest_priority": actions[0]["priority"] if actions else None,
        "average_action_score": round(sum(item["total_score"] for item in actions) / len(actions), 2) if actions else 0.0,
    }


def _build_requirement(item: dict[str, Any]) -> dict[str, Any]:
    feature = item.get("feature") or item["title"]
    affected = [feature]
    return {
        "title": item["title"],
        "type": item.get("type", "initiative"),
        "problem_statement": item["problem"],
        "evidence": item["evidence"],
        "affected_users_systems": affected,
        "impact": item["impact"],
        "business_impact": item["business_impact"],
        "technical_impact": item["technical_impact"],
        "proposed_requirement": item["recommendation"],
        "dependencies": ["approval", "delivery-planning"],
        "risks": ["delivery delay", "scope expansion"],
        "priority": item["priority"],
        "effort": item["effort"],
        "feasibility": item.get("feasibility", 0.0),
        "kpi_success_metric": item["kpi_success_measure"],
        "owner_suggestion": item["owner"],
        "implementation_notes": "Use evidence-linked delivery planning and track outcome metrics after execution.",
    }


def _load_learning_multipliers(db, profile_key: str) -> dict[str, float]:
    """Load per-category score multipliers from LearningWeight table."""
    try:
        from sqlalchemy import select
        from db.models import LearningWeight
        rows = db.scalars(select(LearningWeight).where(LearningWeight.strategy_profile == profile_key)).all()
        return {row.category: row.multiplier for row in rows}
    except Exception:
        return {}


def _augment_technical_risks_from_analysis(
    technical_risks: list[dict[str, Any]],
    cto_analysis: dict[str, Any],
    weights: dict[str, float],
    supporting_context: list[str],
    citations: list[dict[str, Any]],
) -> None:
    """
    Inject signal-driven cost/infra/bottleneck items into technical_risks
    when the structured CTO analysis detects them but the tag-based
    pillar selection missed them.
    """
    existing_types = {r.get("type") for r in technical_risks}

    cost = cto_analysis.get("cost_anomalies", {})
    if cost.get("spike_detected") and "cost_optimization" not in existing_types:
        pillar = next((p for k, p in _CTO_PILLAR_ITEMS if k == "cost"), None)
        if pillar:
            sb = _build_score_breakdown(**pillar["scores"])
            # Boost urgency for detected spikes
            sb["urgency"] = min(5.0, sb["urgency"] + cost.get("signal_count", 1) * 0.3)
            score = _score_action(weights=weights, **sb)
            technical_risks.append({
                "title": pillar["title"],
                "problem": f"Cost anomaly detected: {cost.get('signal_count', 0)} signal(s), severity={cost.get('severity')}. Affected: {cost.get('affected_services', [])}.",
                "evidence": cost.get("evidence", []),
                "impact": pillar["impact"],
                "business_impact": pillar["business_impact"],
                "technical_impact": pillar["technical_impact"],
                "recommendation": f"{pillar['title']} — cost spike detected from ingested signals.",
                "priority": _priority_from_score(score),
                "effort": pillar["effort"],
                "kpi_success_measure": pillar["kpi_success_measure"],
                **{k: v for k, v in pillar["scores"].items()},
                "score_breakdown": sb,
                "feasibility": pillar["feasibility"],
                "citations": citations,
                "supporting_context": supporting_context,
                "total_score": score,
                "owner": "CTO",
                "type": "cost_optimization",
                "decision_category": "OPTIMIZE",
                "architecture_alternatives": pillar["architecture_alternatives"],
            })

    bottlenecks = cto_analysis.get("engineering_bottlenecks", {})
    if bottlenecks.get("bottleneck_types") and "delivery_risk" not in existing_types:
        pillar = next((p for k, p in _CTO_PILLAR_ITEMS if k == "delivery"), None)
        if pillar:
            sb = _build_score_breakdown(**pillar["scores"])
            score = _score_action(weights=weights, **sb)
            technical_risks.append({
                "title": pillar["title"],
                "problem": f"Engineering bottlenecks detected: {', '.join(bottlenecks['bottleneck_types'])}.",
                "evidence": bottlenecks.get("evidence", []),
                "impact": pillar["impact"],
                "business_impact": pillar["business_impact"],
                "technical_impact": pillar["technical_impact"],
                "recommendation": f"{pillar['title']} — bottlenecks: {', '.join(bottlenecks['bottleneck_types'])}.",
                "priority": _priority_from_score(score),
                "effort": pillar["effort"],
                "kpi_success_measure": pillar["kpi_success_measure"],
                **{k: v for k, v in pillar["scores"].items()},
                "score_breakdown": sb,
                "feasibility": pillar["feasibility"],
                "citations": citations,
                "supporting_context": supporting_context,
                "total_score": score,
                "owner": "CTO",
                "type": "delivery_risk",
                "decision_category": "IMPROVE",
                "architecture_alternatives": pillar["architecture_alternatives"],
            })


def _augment_product_opportunities_from_analysis(
    product_opportunities: list[dict[str, Any]],
    cpo_analysis: dict[str, Any],
    weights: dict[str, float],
    supporting_context: list[str],
    citations: list[dict[str, Any]],
) -> None:
    """
    Inject churn-risk and roadmap-driven items into product_opportunities
    when the structured CPO analysis detects them.
    """
    existing_titles = {r.get("title") for r in product_opportunities}

    churn = cpo_analysis.get("churn_signals", {})
    if churn.get("churn_risk_level") in ("critical", "high") and "Churn risk mitigation" not in existing_titles:
        sb = _build_score_breakdown(
            business_value=4.4, user_impact=4.6, technical_feasibility=3.8,
            urgency=4.5, cost_efficiency=3.2, risk_reduction=4.0,
            strategic_alignment=4.2, effort_penalty=2.8, delivery_risk=2.0,
        )
        score = _score_action(weights=weights, **sb)
        product_opportunities.insert(0, {
            "title": "Churn risk mitigation",
            "feature": None,
            "problem": f"Churn risk level: {churn['churn_risk_level']}. {'; '.join(churn.get('risk_factors', [])[:2])}.",
            "evidence": churn.get("evidence", []),
            "impact": "Reducing churn directly protects ARR and improves LTV.",
            "business_impact": "Each percentage point of churn reduction compounds into significant ARR retention.",
            "technical_impact": "Requires product changes to onboarding, activation, and retention flows.",
            "recommendation": "Launch a churn-risk cohort intervention: identify at-risk users, trigger re-engagement, and A/B test retention nudges.",
            "priority": _priority_from_score(score),
            "effort": "M",
            "kpi_success_measure": "Reduce churn rate by 2pp within 60 days.",
            "feasibility": 0.78,
            "citations": citations,
            "supporting_context": supporting_context,
            "total_score": score,
            "score_breakdown": sb,
            "owner": "CPO",
            "type": "churn_mitigation",
            "decision_category": "RETAIN",
        })

    roadmap = cpo_analysis.get("roadmap_prioritization", {})
    for build_item in roadmap.get("build", [])[:1]:
        title = f"Build: {build_item[:80]}"
        if title not in existing_titles:
            sb = _build_score_breakdown(
                business_value=3.8, user_impact=3.6, technical_feasibility=3.8,
                urgency=3.2, cost_efficiency=3.0, risk_reduction=2.8,
                strategic_alignment=4.0, effort_penalty=2.4, delivery_risk=2.0,
            )
            score = _score_action(weights=weights, **sb)
            product_opportunities.append({
                "title": title,
                "feature": None,
                "problem": f"Roadmap signal: {build_item}",
                "evidence": [f"CPO roadmap analysis: {roadmap.get('rationale', '')}"],
                "impact": "Addresses highest-signal product opportunity from adoption and churn analysis.",
                "business_impact": "Directly targets the product area with the strongest growth or retention signal.",
                "technical_impact": "Moderate product delivery effort with clear user-facing outcome.",
                "recommendation": f"Prioritize: {build_item}",
                "priority": _priority_from_score(score),
                "effort": "M",
                "kpi_success_measure": "Measure activation, retention, or expansion KPI improvement within one sprint.",
                "feasibility": 0.80,
                "citations": citations,
                "supporting_context": supporting_context,
                "total_score": score,
                "score_breakdown": sb,
                "owner": "CPO",
                "type": "product_growth",
                "decision_category": "BUILD",
            })


def resolve(cto_decision: str, cpo_decision: str, system_insights: dict, product_insights: dict, context: dict[str, Any] | None = None, strategy_profile: str = "balanced", db=None) -> dict:
    context = context or {}
    cpo_inputs = context.get("cpo_inputs") or {}
    cto_inputs = context.get("cto_inputs") or {}
    knowledge_documents = context.get("knowledge_documents") or []
    ingested_signals = context.get("ingested_signals") or []
    connector_reliability = context.get("connector_reliability") or {}
    prior_innovation_titles = context.get("prior_innovation_titles") or []
    # Pre-computed agent analysis bundles (from strengthened agents)
    cto_analysis = context.get("cto_analysis") or {}
    cpo_analysis = context.get("cpo_analysis") or {}

    tagged_product_entries = _tag_entries(_iter_entries(cpo_inputs), PRODUCT_TAXONOMY)
    tagged_technical_entries = _tag_entries(_iter_entries(cto_inputs), TECHNICAL_TAXONOMY)
    product_tag_summary = _tag_summary(tagged_product_entries)
    technical_tag_summary = _tag_summary(tagged_technical_entries)
    product_context = _top_context_quotes(tagged_product_entries)
    technical_context = _top_context_quotes(tagged_technical_entries)
    citations = [
        {
            "document_id": item.get("document_id"),
            "title": item.get("title"),
            "source_type": item.get("source_type"),
            "score": item.get("score"),
        }
        for item in knowledge_documents[:5]
    ]

    profile_key = strategy_profile if strategy_profile in STRATEGY_PROFILES else "balanced"
    weights = STRATEGY_PROFILES[profile_key]

    # Load outcome-learning multipliers
    learning_multipliers = _load_learning_multipliers(db, profile_key) if db is not None else {}

    product_opportunities = _derive_product_opportunities(product_insights, cpo_decision, weights=weights, supporting_context=product_context, citations=citations)
    technical_risks = _derive_technical_risks(system_insights, cto_decision, weights=weights, supporting_context=technical_context, citations=citations)

    # Augment technical risks with signal-driven cost/infra/bottleneck pillars
    if cto_analysis:
        _augment_technical_risks_from_analysis(technical_risks, cto_analysis, weights, technical_context, citations)

    # Augment product opportunities with adoption/churn/roadmap signals
    if cpo_analysis:
        _augment_product_opportunities_from_analysis(product_opportunities, cpo_analysis, weights, product_context, citations)

    # Apply learning multipliers to scores
    for item in product_opportunities + technical_risks:
        cat = item.get("decision_category") or item.get("type", "").upper()
        mult = learning_multipliers.get(cat, 1.0)
        if mult != 1.0:
            item["total_score"] = round(item["total_score"] * mult, 2)
            item["score_breakdown"] = {**item.get("score_breakdown", {}), "learning_multiplier": mult}

    # Cross-agent reasoning: link product ↔ tech issues
    from agents.cross_agent_reasoner import find_cross_domain_links, build_joint_recommendations
    cross_links = find_cross_domain_links(
        cto_analysis=cto_analysis,
        cpo_analysis=cpo_analysis,
        product_tag_summary=product_tag_summary,
        technical_tag_summary=technical_tag_summary,
        ingested_signals=ingested_signals,
    )
    joint_recommendations = build_joint_recommendations(cross_links, weights)

    # Use dedicated innovation agent
    from agents.innovation_agent import generate_innovation_opportunities
    innovation_opportunities = generate_innovation_opportunities(
        ingested_signals=ingested_signals,
        product_tag_summary=product_tag_summary,
        technical_tag_summary=technical_tag_summary,
        connector_reliability=connector_reliability,
        prior_opportunity_titles=prior_innovation_titles,
    )
    if not innovation_opportunities:
        innovation_opportunities = _derive_innovation_opportunities(product_tag_summary, technical_tag_summary, product_context, technical_context)

    # Merge all candidates: joint recs get priority insertion
    action_candidates = sorted(
        joint_recommendations + product_opportunities + technical_risks,
        key=lambda item: (item["total_score"], 5 - item.get("effort_penalty", 0)),
        reverse=True,
    )
    for index, item in enumerate(action_candidates, start=1):
        item["rank"] = index

    suggested_priority = action_candidates[0]["owner"] if action_candidates else "BALANCED"
    recommended_decision = action_candidates[0]["recommendation"] if action_candidates else "No immediate actions identified."
    rationale = f"Recommendations are ranked with the '{profile_key}' strategy profile using business value, user impact, technical feasibility, urgency, cost efficiency, risk reduction, strategic alignment, effort, and delivery risk."

    requirement_drafts = [_build_requirement(item) for item in action_candidates[:5]]

    roadmap_suggestions = {
        "now": [item["title"] for item in action_candidates if item["priority"] == "P0"][:3],
        "next": [item["title"] for item in action_candidates if item["priority"] == "P1"][:3],
        "later": [item["title"] for item in action_candidates if item["priority"] in {"P2", "P3"}][:5],
    }

    executive_summary = {
        "headline": f"Top recommendation: {action_candidates[0]['title']}" if action_candidates else "No urgent executive action detected",
        "what_to_build_next": [item["title"] for item in product_opportunities[:2]],
        "what_to_improve_next": [item["title"] for item in technical_risks[:2]],
        "what_to_optimize_next": [item["title"] for item in technical_risks[:2]],
        "what_to_investigate_next": [item["title"] for item in action_candidates if item.get("decision_category") == "INVESTIGATE"][:2],
        "cross_domain_findings": [link["title"] for link in cross_links[:3]],
        "executive_narrative": "The system reviewed product, technical, contextual, and knowledge-layer signals to produce a ranked action set. Cross-agent reasoning identified linked product-technical issues. The CEO should approve one operating focus and track the linked KPI targets through initiative execution.",
    }

    logger.info("Decision priority: %s", suggested_priority)

    return {
        "cto_recommendation": cto_decision,
        "cpo_recommendation": cpo_decision,
        "suggested_priority": suggested_priority,
        "rationale": rationale,
        "recommended_decision": recommended_decision,
        "strategy_profile": profile_key,
        "status": "PENDING_CEO_APPROVAL",
        "final_decision": None,
        "ceo_review": {"approved_by": None, "approved_at": None, "approval_notes": None, "selected_action": None},
        "execution": {"executed_by": None, "executed_at": None, "execution_notes": None},
        "available_actions": ["approve_recommendation", "reject_recommendation", "override_recommendation", "execute_approved_decision"],
        "reports": {
            "product_opportunity_report": {
                "summary": cpo_decision,
                "source_breakdown": {key: len(values or []) for key, values in cpo_inputs.items()},
                "signal_tags": product_tag_summary,
                "supporting_context": product_context,
                "opportunities": product_opportunities,
                "cpo_analysis": cpo_analysis,
            },
            "technical_risk_report": {
                "summary": cto_decision,
                "source_breakdown": {key: len(values or []) for key, values in cto_inputs.items()},
                "signal_tags": technical_tag_summary,
                "supporting_context": technical_context,
                "risks": technical_risks,
                "cto_analysis": cto_analysis,
            },
            "cross_domain_report": {
                "links": cross_links,
                "joint_recommendations": joint_recommendations,
                "status": "LINKED" if cross_links else "NO_CROSS_DOMAIN_SIGNALS",
            },
            "innovation_report": {
                "opportunities": innovation_opportunities,
                "status": "READY" if innovation_opportunities else "NO_HIGH_SIGNAL_PATTERNS",
            },
            "requirement_drafts": requirement_drafts,
            "prioritization_matrix": action_candidates,
            "roadmap_suggestions": roadmap_suggestions,
            "executive_summary": executive_summary,
            "dashboard_summary": _build_dashboard_summary(action_candidates, product_opportunities, technical_risks, innovation_opportunities),
        },
        "source_context": {"cpo_inputs": cpo_inputs, "cto_inputs": cto_inputs},
    }
