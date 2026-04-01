# agents/cpo_agent.py
from __future__ import annotations

import logging
from collections import Counter
from typing import Any

from config.settings import FALLBACK_TO_MOCK_ON_LLM_ERROR, MOCK_MODE, STRICT_LLM_FAILURES
from llm.openai_client import generate_text

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = """You are the Chief Product Officer (CPO) of a fast-growing tech company.
Assess feature performance, user engagement, churn drivers, pain point clusters, market signals, and product health.
You are user-centric, strategic, and outcome-focused. You balance short-term fixes with long-term product vision.

When responding, structure your output as:
1. PAIN CLUSTERS: Top 2-3 repeated user pain points or friction themes with affected segments
2. CHURN/DROP-OFF SIGNALS: Any retention risk, funnel drop-off, or disengagement patterns with severity
3. FEATURE ADOPTION INSIGHTS: Which features are gaining/losing adoption and why
4. MARKET & COMPETITOR SIGNALS: Any competitive threats, positioning gaps, or market opportunities
5. ROADMAP PRIORITIZATION: Ranked build/improve/test/defer with rationale
6. KPI IMPACT: Which KPIs are at risk or have upside (activation, retention, conversion, expansion)
7. DECISION: Your recommended product action in one sentence"""


# ---------------------------------------------------------------------------
# Signal analysis helpers
# ---------------------------------------------------------------------------

def analyze_feature_adoption(
    product_insights: dict[str, Any],
    ingested_signals: list[dict[str, Any]],
) -> dict[str, Any]:
    """
    Score feature adoption health from metrics + product signals.
    Returns: declining_features, growing_features, at_risk_features, adoption_score (0-1).
    """
    features = product_insights.get("features", [])
    declining: list[dict] = []
    growing: list[dict] = []
    at_risk: list[dict] = []

    for f in features:
        usage_delta = float(f.get("usage_delta", 0))
        drop_off_delta = float(f.get("drop_off_delta", 0))
        name = f.get("feature", "unknown")

        if usage_delta < -100 or drop_off_delta > 8:
            at_risk.append({"feature": name, "usage_delta": usage_delta, "drop_off_delta": drop_off_delta})
        elif usage_delta < 0 or drop_off_delta > 3:
            declining.append({"feature": name, "usage_delta": usage_delta, "drop_off_delta": drop_off_delta})
        elif usage_delta > 50:
            growing.append({"feature": name, "usage_delta": usage_delta, "drop_off_delta": drop_off_delta})

    # Supplement with product trend signals
    trend_signals = [s for s in ingested_signals if s.get("signal_type") == "product_trend"]
    declining_trends = [s for s in trend_signals if s.get("severity") == "high"]

    total = len(features) or 1
    healthy = len(growing)
    adoption_score = round(healthy / total, 2)

    return {
        "at_risk_features": at_risk,
        "declining_features": declining,
        "growing_features": growing,
        "declining_trend_signals": [s.get("summary", "")[:200] for s in declining_trends[:3]],
        "adoption_score": adoption_score,
        "total_features_tracked": len(features),
    }


def analyze_churn_signals(
    product_insights: dict[str, Any],
    ingested_signals: list[dict[str, Any]],
    cpo_inputs: dict[str, Any],
) -> dict[str, Any]:
    """
    Aggregate churn risk from signals, metrics, and CPO inputs.
    Returns: churn_risk_level, risk_factors, affected_segments, evidence.
    """
    risk_factors: list[str] = []
    evidence: list[str] = []
    score = 0

    # Signal-based churn
    churn_signals = [s for s in ingested_signals if s.get("signal_type") in ("churn_signal", "churn_risk")]
    friction_signals = [s for s in ingested_signals if s.get("signal_type") == "user_friction"]

    if churn_signals:
        risk_factors.append(f"{len(churn_signals)} churn signal(s) from CRM/support")
        evidence.extend(s.get("summary", "")[:150] for s in churn_signals[:2])
        score += len(churn_signals) * 2

    if friction_signals:
        risk_factors.append(f"{len(friction_signals)} user friction signal(s) detected")
        evidence.extend(s.get("summary", "")[:150] for s in friction_signals[:2])
        score += len(friction_signals)

    # Metric-based churn
    alerts = product_insights.get("alerts", [])
    for alert in alerts:
        if "drop-off" in alert.lower() or "usage dropped" in alert.lower():
            risk_factors.append(alert[:150])
            score += 2

    # Input-based churn
    churn_metrics = cpo_inputs.get("retention_churn_metrics") or []
    support_tickets = cpo_inputs.get("support_tickets") or []
    churn_keywords = {"churn", "cancel", "leaving", "refund", "switching", "unsubscribe"}

    for item in churn_metrics[:3]:
        risk_factors.append(str(item)[:150])
        score += 2

    for ticket in support_tickets[:5]:
        if any(kw in str(ticket).lower() for kw in churn_keywords):
            evidence.append(str(ticket)[:150])
            score += 1

    if score >= 8:
        risk_level = "critical"
    elif score >= 4:
        risk_level = "high"
    elif score >= 2:
        risk_level = "medium"
    elif score >= 1:
        risk_level = "low"
    else:
        risk_level = "none"

    return {
        "churn_risk_level": risk_level,
        "risk_score": score,
        "risk_factors": risk_factors[:5],
        "evidence": evidence[:4],
        "churn_signal_count": len(churn_signals),
        "friction_signal_count": len(friction_signals),
    }


def build_roadmap_prioritization(
    product_insights: dict[str, Any],
    adoption_analysis: dict[str, Any],
    churn_analysis: dict[str, Any],
    cpo_inputs: dict[str, Any],
    ingested_signals: list[dict[str, Any]],
) -> dict[str, Any]:
    """
    Produce a ranked roadmap recommendation:
    build / improve / test / defer — with rationale for each bucket.
    """
    build: list[str] = []
    improve: list[str] = []
    test: list[str] = []
    defer: list[str] = []

    # At-risk features → improve
    for f in adoption_analysis.get("at_risk_features", [])[:2]:
        improve.append(f"Fix {f['feature']} (usage Δ{f['usage_delta']:+.0f}, drop-off Δ{f['drop_off_delta']:+.1f}pp)")

    # Churn risk → build retention
    if churn_analysis["churn_risk_level"] in ("critical", "high"):
        build.append("Retention intervention: re-engagement flow + churn-risk cohort targeting")
    elif churn_analysis["churn_risk_level"] == "medium":
        improve.append("Strengthen onboarding and activation nudges to reduce early churn")

    # Competitor signals → test
    competitors = cpo_inputs.get("competitor_observations") or []
    if competitors:
        test.append(f"Competitive response experiment: validate gap vs. {str(competitors[0])[:80]}")

    # Growing features → build on momentum
    for f in adoption_analysis.get("growing_features", [])[:1]:
        build.append(f"Expand {f['feature']} — capitalize on adoption momentum")

    # Expansion signals → build
    expansion_signals = [s for s in ingested_signals if s.get("signal_type") == "expansion_signal"]
    if expansion_signals:
        build.append("Upsell/expansion trigger for high-usage accounts")

    # Stable features with no signal → defer
    all_features = {f.get("feature") for f in product_insights.get("features", [])}
    active_features = (
        {f["feature"] for f in adoption_analysis.get("at_risk_features", [])}
        | {f["feature"] for f in adoption_analysis.get("declining_features", [])}
        | {f["feature"] for f in adoption_analysis.get("growing_features", [])}
    )
    stable = all_features - active_features
    for f in list(stable)[:2]:
        defer.append(f"New investment in {f} — stable, no urgent signal")

    return {
        "build": build[:3],
        "improve": improve[:3],
        "test": test[:2],
        "defer": defer[:2],
        "rationale": (
            f"Churn risk={churn_analysis['churn_risk_level']}, "
            f"adoption_score={adoption_analysis['adoption_score']:.0%}, "
            f"at_risk_features={len(adoption_analysis.get('at_risk_features', []))}"
        ),
    }


# ---------------------------------------------------------------------------
# Structured analysis bundle (passed to decision engine)
# ---------------------------------------------------------------------------

def build_cpo_analysis(
    product_insights: dict[str, Any],
    ingested_signals: list[dict[str, Any]],
    cpo_inputs: dict[str, Any],
) -> dict[str, Any]:
    """
    Run all CPO sub-analyses and return a structured bundle.
    Consumed by the decision engine for cross-agent reasoning.
    """
    adoption = analyze_feature_adoption(product_insights, ingested_signals)
    churn = analyze_churn_signals(product_insights, ingested_signals, cpo_inputs)
    roadmap = build_roadmap_prioritization(product_insights, adoption, churn, cpo_inputs, ingested_signals)
    return {
        "feature_adoption": adoption,
        "churn_signals": churn,
        "roadmap_prioritization": roadmap,
        "product_alerts": product_insights.get("alerts", []),
        "product_at_risk": product_insights.get("product_at_risk", False),
    }


# ---------------------------------------------------------------------------
# Prompt builders
# ---------------------------------------------------------------------------

def _build_user_prompt(
    product_insights: dict,
    raw_metrics: dict,
    cpo_inputs: dict | None = None,
    ingested_signals: list[dict[str, Any]] | None = None,
) -> str:
    alerts = product_insights.get("alerts", [])
    features = product_insights.get("features", [])
    alert_block = "\n".join(f"  - {a}" for a in alerts) if alerts else "  - No critical product alerts"
    feature_lines = [
        f"  {f['feature']}: usage {f['previous_usage']} → {f['latest_usage']} "
        f"(Δ{f['usage_delta']:+.0f}), drop-off {f['previous_drop_off_rate']:.1f}% → "
        f"{f['latest_drop_off_rate']:.1f}% (Δ{f['drop_off_delta']:+.1f}pp)"
        for f in features
    ]
    feature_block = "\n".join(feature_lines) if feature_lines else "  No feature data."

    signals = ingested_signals or []
    adoption = analyze_feature_adoption(product_insights, signals)
    churn = analyze_churn_signals(product_insights, signals, cpo_inputs or {})
    roadmap = build_roadmap_prioritization(product_insights, adoption, churn, cpo_inputs or {}, signals)

    adoption_block = (
        f"\n\nFeature Adoption Analysis (score={adoption['adoption_score']:.0%}):\n"
        f"  At-risk: {[f['feature'] for f in adoption['at_risk_features']]}\n"
        f"  Declining: {[f['feature'] for f in adoption['declining_features']]}\n"
        f"  Growing: {[f['feature'] for f in adoption['growing_features']]}"
    )

    churn_block = (
        f"\n\nChurn Risk: {churn['churn_risk_level'].upper()} (score={churn['risk_score']})\n"
        + "\n".join(f"  - {f}" for f in churn["risk_factors"][:3])
    )

    roadmap_block = (
        f"\n\nRoadmap Signal:\n"
        f"  Build: {roadmap['build']}\n"
        f"  Improve: {roadmap['improve']}\n"
        f"  Test: {roadmap['test']}\n"
        f"  Defer: {roadmap['defer']}"
    )

    extra_blocks = []
    if cpo_inputs:
        for section, label in [
            ("support_tickets", "Support Tickets"),
            ("retention_churn_metrics", "Retention/Churn Metrics"),
            ("competitor_observations", "Competitor Observations"),
            ("user_feedback", "User Feedback"),
            ("funnels", "Funnel Data"),
            ("revenue_insights", "Revenue Insights"),
        ]:
            items = cpo_inputs.get(section) or []
            if items:
                lines = "\n".join(f"  - {item}" for item in items[:5])
                extra_blocks.append(f"{label}:\n{lines}")

    extra_section = ("\n\n" + "\n\n".join(extra_blocks)) if extra_blocks else ""

    return f"""Product Health Report:
Alerts:
{alert_block}

Feature Trends:
{feature_block}{adoption_block}{churn_block}{roadmap_block}{extra_section}

As CPO, provide your structured assessment and recommended action."""


# ---------------------------------------------------------------------------
# Mock decision (structured, signal-aware)
# ---------------------------------------------------------------------------

def _mock_decision(
    product_insights: dict,
    cpo_inputs: dict | None = None,
    ingested_signals: list[dict[str, Any]] | None = None,
) -> str:
    signals = ingested_signals or []
    inputs = cpo_inputs or {}
    adoption = analyze_feature_adoption(product_insights, signals)
    churn = analyze_churn_signals(product_insights, signals, inputs)
    roadmap = build_roadmap_prioritization(product_insights, adoption, churn, inputs, signals)

    has_competitors = bool(inputs.get("competitor_observations"))

    pain_section = (
        "PAIN CLUSTERS: (1) Onboarding friction — users report confusion in first-run flow. "
        "(2) Export/reporting workflow — repeated support tickets about data export failures."
        if churn["churn_risk_level"] in ("critical", "high") or adoption["at_risk_features"]
        else "PAIN CLUSTERS: No critical pain clusters detected — product metrics stable."
    )

    churn_section = (
        f"CHURN/DROP-OFF SIGNALS: {churn['churn_risk_level'].upper()} risk "
        f"({churn['churn_signal_count']} churn signal(s), {churn['friction_signal_count']} friction signal(s)). "
        + (f"Key factors: {'; '.join(churn['risk_factors'][:2])}." if churn["risk_factors"] else "")
        if churn["churn_risk_level"] != "none"
        else "CHURN/DROP-OFF SIGNALS: No significant retention risk observed."
    )

    adoption_section = (
        f"FEATURE ADOPTION INSIGHTS: Adoption score {adoption['adoption_score']:.0%}. "
        + (f"At-risk: {[f['feature'] for f in adoption['at_risk_features']]}. " if adoption["at_risk_features"] else "")
        + (f"Growing: {[f['feature'] for f in adoption['growing_features']]}." if adoption["growing_features"] else "No features in strong growth.")
    )

    market_section = (
        "MARKET & COMPETITOR SIGNALS: Competitor activity detected — review positioning gaps."
        if has_competitors
        else "MARKET & COMPETITOR SIGNALS: No immediate competitive threats identified."
    )

    roadmap_section = (
        f"ROADMAP PRIORITIZATION: "
        f"build={roadmap['build'][:2]}; "
        f"improve={roadmap['improve'][:2]}; "
        f"test={roadmap['test'][:1]}; "
        f"defer={roadmap['defer'][:1]}. "
        f"Rationale: {roadmap['rationale']}."
    )

    kpi_section = (
        "KPI IMPACT: Activation and trial conversion at risk — prioritize onboarding and retention KPIs."
        if churn["churn_risk_level"] in ("critical", "high")
        else "KPI IMPACT: Activation and retention stable — opportunity to improve expansion revenue."
    )

    decision = (
        "DECISION: Prioritize a UX audit on onboarding and export flows — fast-track user interviews and A/B test simplified copy."
        if churn["churn_risk_level"] in ("critical", "high") or adoption["at_risk_features"]
        else "DECISION: Proceed with planned roadmap — focus on dashboard personalization and expansion feature to compound retention gains."
    )

    return " ".join([pain_section, churn_section, adoption_section, market_section, roadmap_section, kpi_section, decision])


# ---------------------------------------------------------------------------
# Public entry point
# ---------------------------------------------------------------------------

def run(
    product_insights: dict,
    raw_metrics: dict,
    mock_mode: bool | None = None,
    cpo_inputs: dict | None = None,
    ingested_signals: list[dict[str, Any]] | None = None,
) -> str:
    effective_mock_mode = MOCK_MODE if mock_mode is None else mock_mode
    if effective_mock_mode:
        logger.info("CPO Agent running in MOCK mode.")
        return _mock_decision(product_insights, cpo_inputs, ingested_signals)
    try:
        user_prompt = _build_user_prompt(product_insights, raw_metrics, cpo_inputs, ingested_signals)
        return generate_text(SYSTEM_PROMPT, user_prompt)
    except Exception as exc:
        logger.error("CPO Agent LLM call failed: %s", exc)
        if STRICT_LLM_FAILURES:
            raise
        if FALLBACK_TO_MOCK_ON_LLM_ERROR:
            logger.warning("Falling back to mock CPO decision after OpenAI failure.")
            return _mock_decision(product_insights, cpo_inputs, ingested_signals)
        return f"[CPO Agent Error] {str(exc)}"
