# agents/cto_agent.py
from __future__ import annotations

import logging
from collections import Counter
from typing import Any

from config.settings import FALLBACK_TO_MOCK_ON_LLM_ERROR, MOCK_MODE, STRICT_LLM_FAILURES
from llm.openai_client import generate_text

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = """You are the Chief Technology Officer (CTO) of a fast-growing tech company.
Assess system health, infrastructure risks, delivery bottlenecks, cloud cost anomalies, security posture, and engineering priorities.
You are data-driven, direct, and decisive. You focus on reliability, performance, scalability, cost efficiency, and delivery velocity.

When responding, structure your output as:
1. RISK ASSESSMENT: Top 2-3 technical risks with severity (critical/high/medium/low)
2. DELIVERY BOTTLENECKS: Any CI/CD failures, blocked work, rollback patterns, or deployment instability
3. COST ANOMALIES: Any cloud cost spikes, underutilized resources, or efficiency opportunities
4. INFRA RISKS: Capacity, dependency, or architecture risks that could cause future incidents
5. ENGINEERING BOTTLENECKS: Team capacity, tech debt, or process friction reducing velocity
6. SECURITY POSTURE: Any vulnerability patterns, repeated CVEs, or auth/permission risks
7. ARCHITECTURE RECOMMENDATION: 2-3 concrete options with effort/risk tradeoff
8. DECISION: Your recommended action in one sentence
9. SEQUENCING: now / next / later initiative grouping"""


# ---------------------------------------------------------------------------
# Signal analysis helpers
# ---------------------------------------------------------------------------

def analyze_cost_anomalies(ingested_signals: list[dict[str, Any]]) -> dict[str, Any]:
    """
    Detect cost anomalies from ingested signals.
    Returns structured findings: spike_detected, affected_services, severity, evidence.
    """
    cost_signals = [
        s for s in ingested_signals
        if s.get("signal_type") in ("cost_anomaly", "cloud_alarm")
        or "cost" in s.get("summary", "").lower()
        or "billing" in s.get("summary", "").lower()
        or "spend" in s.get("summary", "").lower()
    ]
    if not cost_signals:
        return {"spike_detected": False, "severity": "none", "affected_services": [], "evidence": []}

    severities = [s.get("severity", "info") for s in cost_signals]
    sev_rank = {"critical": 4, "high": 3, "medium": 2, "low": 1, "info": 0}
    max_sev = max(severities, key=lambda s: sev_rank.get(s, 0))
    affected = list({s.get("entity_ref") for s in cost_signals if s.get("entity_ref")})[:5]
    evidence = [s.get("summary", "")[:200] for s in cost_signals[:4]]

    return {
        "spike_detected": True,
        "signal_count": len(cost_signals),
        "severity": max_sev,
        "affected_services": affected,
        "evidence": evidence,
    }


def analyze_infra_risks(
    system_insights: dict[str, Any],
    ingested_signals: list[dict[str, Any]],
) -> dict[str, Any]:
    """
    Score infrastructure risk from metric thresholds + signal patterns.
    Returns risk_level (critical/high/medium/low), risk_factors, and recommendations.
    """
    risk_factors: list[str] = []
    score = 0

    latest = system_insights.get("latest", {})
    cpu = float(latest.get("cpu_usage") or 0)
    error_rate = float(latest.get("error_rate") or 0)
    latency = float(latest.get("latency_ms") or 0)

    if cpu > 90:
        risk_factors.append(f"CPU critical: {cpu:.1f}%")
        score += 3
    elif cpu > 75:
        risk_factors.append(f"CPU elevated: {cpu:.1f}%")
        score += 1

    if error_rate > 5:
        risk_factors.append(f"Error rate critical: {error_rate:.1f}%")
        score += 3
    elif error_rate > 2:
        risk_factors.append(f"Error rate elevated: {error_rate:.1f}%")
        score += 1

    if latency > 500:
        risk_factors.append(f"Latency critical: {latency:.0f}ms")
        score += 3
    elif latency > 300:
        risk_factors.append(f"Latency elevated: {latency:.0f}ms")
        score += 1

    # Signal-based infra risks
    alarm_signals = [s for s in ingested_signals if s.get("signal_type") in ("cloud_alarm", "monitor_alert", "incident")]
    critical_alarms = [s for s in alarm_signals if s.get("severity") in ("critical", "high")]
    if critical_alarms:
        risk_factors.append(f"{len(critical_alarms)} critical infrastructure alarm(s) active")
        score += len(critical_alarms)

    pipeline_failures = [s for s in ingested_signals if s.get("signal_type") in ("pipeline_failure", "pipeline_instability")]
    if pipeline_failures:
        risk_factors.append(f"{len(pipeline_failures)} CI/CD pipeline failure(s) detected")
        score += len(pipeline_failures)

    if score >= 6:
        risk_level = "critical"
    elif score >= 3:
        risk_level = "high"
    elif score >= 1:
        risk_level = "medium"
    else:
        risk_level = "low"

    recommendations = []
    if cpu > 75:
        recommendations.append("Scale compute horizontally or add queue backpressure")
    if error_rate > 2:
        recommendations.append("Investigate error root cause; consider rollback of recent deployments")
    if latency > 300:
        recommendations.append("Add caching layer or read replicas for hot query paths")
    if critical_alarms:
        recommendations.append("Triage active alarms; escalate to on-call if SLA at risk")
    if pipeline_failures:
        recommendations.append("Stabilize CI/CD pipeline; add deployment safety gates")

    return {
        "risk_level": risk_level,
        "risk_score": score,
        "risk_factors": risk_factors,
        "recommendations": recommendations,
    }


def analyze_engineering_bottlenecks(
    ingested_signals: list[dict[str, Any]],
    cto_inputs: dict[str, Any],
) -> dict[str, Any]:
    """
    Detect engineering bottlenecks from signals + CTO inputs.
    Returns bottleneck_types, severity, and evidence.
    """
    bottlenecks: list[str] = []
    evidence: list[str] = []

    # Signal-based bottlenecks
    delivery_signals = [
        s for s in ingested_signals
        if s.get("signal_type") in ("delivery_blocker", "pipeline_failure", "pipeline_instability")
    ]
    tech_debt_signals = [s for s in ingested_signals if s.get("signal_type") == "tech_debt"]
    bug_signals = [s for s in ingested_signals if s.get("signal_type") == "bug_cluster"]

    if delivery_signals:
        bottlenecks.append("delivery_pipeline")
        evidence.extend(s.get("summary", "")[:150] for s in delivery_signals[:2])
    if tech_debt_signals:
        bottlenecks.append("tech_debt")
        evidence.extend(s.get("summary", "")[:150] for s in tech_debt_signals[:2])
    if bug_signals:
        bottlenecks.append("bug_backlog")
        evidence.extend(s.get("summary", "")[:150] for s in bug_signals[:2])

    # Input-based bottlenecks
    incident_reports = cto_inputs.get("incident_reports") or []
    cicd_data = cto_inputs.get("cicd_data") or []
    constraints = cto_inputs.get("engineering_constraints") or []

    if incident_reports:
        bottlenecks.append("incident_load")
        evidence.extend(str(r)[:150] for r in incident_reports[:2])
    if cicd_data:
        bottlenecks.append("cicd_instability")
        evidence.extend(str(r)[:150] for r in cicd_data[:2])
    if constraints:
        bottlenecks.append("capacity_constraint")
        evidence.extend(str(r)[:150] for r in constraints[:2])

    severity = "high" if len(bottlenecks) >= 3 else ("medium" if bottlenecks else "low")

    return {
        "bottleneck_types": list(set(bottlenecks)),
        "severity": severity,
        "evidence": evidence[:6],
        "count": len(set(bottlenecks)),
    }


# ---------------------------------------------------------------------------
# Structured analysis bundle (passed to decision engine)
# ---------------------------------------------------------------------------

def build_cto_analysis(
    system_insights: dict[str, Any],
    ingested_signals: list[dict[str, Any]],
    cto_inputs: dict[str, Any],
) -> dict[str, Any]:
    """
    Run all CTO sub-analyses and return a structured bundle.
    This is consumed by the decision engine for cross-agent reasoning.
    """
    return {
        "cost_anomalies": analyze_cost_anomalies(ingested_signals),
        "infra_risks": analyze_infra_risks(system_insights, ingested_signals),
        "engineering_bottlenecks": analyze_engineering_bottlenecks(ingested_signals, cto_inputs),
        "system_alerts": system_insights.get("alerts", []),
        "system_unstable": system_insights.get("system_unstable", False),
    }


# ---------------------------------------------------------------------------
# Prompt builders
# ---------------------------------------------------------------------------

def _build_user_prompt(
    system_insights: dict,
    raw_metrics: dict,
    cto_inputs: dict | None = None,
    ingested_signals: list[dict[str, Any]] | None = None,
) -> str:
    alerts = system_insights.get("alerts", [])
    latest = system_insights.get("latest", {})
    previous = system_insights.get("previous", {})
    alert_block = "\n".join(f"  - {a}" for a in alerts) if alerts else "  - No critical alerts"

    # Structured signal analysis
    signals = ingested_signals or []
    cost_analysis = analyze_cost_anomalies(signals)
    infra_analysis = analyze_infra_risks(system_insights, signals)
    bottleneck_analysis = analyze_engineering_bottlenecks(signals, cto_inputs or {})

    signal_block = ""
    if signals:
        sig_types = Counter(s.get("signal_type", "unknown") for s in signals)
        top_sigs = ", ".join(f"{t}({c})" for t, c in sig_types.most_common(5))
        signal_block = f"\n\nIngested Signal Summary ({len(signals)} total): {top_sigs}"

    cost_block = ""
    if cost_analysis["spike_detected"]:
        cost_block = f"\n\nCost Anomaly Detected (severity={cost_analysis['severity']}, signals={cost_analysis['signal_count']}):\n"
        cost_block += "\n".join(f"  - {e}" for e in cost_analysis["evidence"][:3])

    infra_block = f"\n\nInfra Risk Level: {infra_analysis['risk_level'].upper()} (score={infra_analysis['risk_score']})"
    if infra_analysis["risk_factors"]:
        infra_block += "\n" + "\n".join(f"  - {f}" for f in infra_analysis["risk_factors"])

    bottleneck_block = ""
    if bottleneck_analysis["bottleneck_types"]:
        bottleneck_block = f"\n\nEngineering Bottlenecks ({bottleneck_analysis['severity']}): {', '.join(bottleneck_analysis['bottleneck_types'])}"
        if bottleneck_analysis["evidence"]:
            bottleneck_block += "\n" + "\n".join(f"  - {e}" for e in bottleneck_analysis["evidence"][:3])

    extra_blocks = []
    if cto_inputs:
        for section, label in [
            ("incident_reports", "Incident Reports"),
            ("cicd_data", "CI/CD Data"),
            ("cloud_cost_reports", "Cloud Cost Reports"),
            ("vulnerability_reports", "Vulnerability Reports"),
            ("latency_error_trends", "Latency/Error Trends"),
            ("engineering_constraints", "Engineering Constraints"),
        ]:
            items = cto_inputs.get(section) or []
            if items:
                lines = "\n".join(f"  - {item}" for item in items[:5])
                extra_blocks.append(f"{label}:\n{lines}")

    extra_section = ("\n\n" + "\n\n".join(extra_blocks)) if extra_blocks else ""

    return f"""System Health Report:
Alerts:
{alert_block}

Latest Snapshot:
  CPU: {latest.get('cpu_usage')}% | Error Rate: {latest.get('error_rate')}% | Latency: {latest.get('latency_ms')}ms

Previous Snapshot:
  CPU: {previous.get('cpu_usage')}% | Error Rate: {previous.get('error_rate')}% | Latency: {previous.get('latency_ms')}ms{signal_block}{cost_block}{infra_block}{bottleneck_block}{extra_section}

As CTO, provide your structured assessment and recommended action."""


# ---------------------------------------------------------------------------
# Mock decision (structured, signal-aware)
# ---------------------------------------------------------------------------

def _mock_decision(
    system_insights: dict,
    cto_inputs: dict | None = None,
    ingested_signals: list[dict[str, Any]] | None = None,
) -> str:
    signals = ingested_signals or []
    alerts = system_insights.get("alerts", [])
    cost = analyze_cost_anomalies(signals)
    infra = analyze_infra_risks(system_insights, signals)
    bottlenecks = analyze_engineering_bottlenecks(signals, cto_inputs or {})

    has_incidents = bool((cto_inputs or {}).get("incident_reports"))
    has_vulns = bool((cto_inputs or {}).get("vulnerability_reports"))
    has_cicd = bool((cto_inputs or {}).get("cicd_data"))

    risk_section = f"RISK ASSESSMENT: {infra['risk_level'].capitalize()} — {', '.join(infra['risk_factors'][:2]) if infra['risk_factors'] else 'system metrics within acceptable ranges'}."

    bottleneck_section = (
        f"DELIVERY BOTTLENECKS: {', '.join(bottlenecks['bottleneck_types'])} detected — {bottlenecks['evidence'][0][:120] if bottlenecks['evidence'] else 'review pipeline and team capacity'}."
        if bottlenecks["bottleneck_types"]
        else "DELIVERY BOTTLENECKS: No critical delivery bottlenecks detected."
    )

    cost_section = (
        f"COST ANOMALIES: Cost spike detected (severity={cost['severity']}, {cost['signal_count']} signal(s)). "
        f"Affected: {', '.join(cost['affected_services'][:3]) or 'unknown services'}. "
        f"Recommend rightsizing and cost attribution review."
        if cost["spike_detected"]
        else "COST ANOMALIES: No cost anomalies detected."
    )

    infra_section = (
        f"INFRA RISKS: {infra['risk_level'].upper()} risk. "
        + (f"Recommendations: {'; '.join(infra['recommendations'][:2])}." if infra["recommendations"] else "Monitor capacity trends.")
    )

    eng_section = (
        f"ENGINEERING BOTTLENECKS: {bottlenecks['severity'].capitalize()} severity — "
        f"{len(bottlenecks['bottleneck_types'])} bottleneck type(s): {', '.join(bottlenecks['bottleneck_types'])}."
        if bottlenecks["bottleneck_types"]
        else "ENGINEERING BOTTLENECKS: Velocity appears healthy."
    )

    security_section = (
        "SECURITY POSTURE: Vulnerability patterns present — prioritize patching sprint."
        if has_vulns
        else "SECURITY POSTURE: No critical security findings."
    )

    if infra["risk_level"] in ("critical", "high") or alerts or has_incidents:
        arch = (
            "ARCHITECTURE RECOMMENDATION: (1) Scale compute horizontally + add queue backpressure [low risk, fast]. "
            "(2) Rollback last deployment and isolate bottlenecked service [medium effort]. "
            "(3) Add read replicas for overloaded query paths [medium effort, durable fix]."
        )
        decision = "DECISION: Initiate incident response — stabilize platform, rollback if needed, throttle background jobs."
        seq = "SEQUENCING: now=stabilize platform; next=add reliability guardrails; later=automate capacity planning."
    else:
        arch = (
            "ARCHITECTURE RECOMMENDATION: (1) Automate regression guardrails in CI/CD [low effort]. "
            "(2) Build platform efficiency dashboards [medium effort]. "
            "(3) Shift repeated ops toil into internal tooling [medium effort]."
        )
        decision = "DECISION: Use platform stability to invest in automation, cost efficiency, and delivery velocity improvements."
        seq = "SEQUENCING: now=automate reliability checks; next=cost optimization; later=platform modernization."

    return " ".join([risk_section, bottleneck_section, cost_section, infra_section, eng_section, security_section, arch, decision, seq])


# ---------------------------------------------------------------------------
# Public entry point
# ---------------------------------------------------------------------------

def run(
    system_insights: dict,
    raw_metrics: dict,
    mock_mode: bool | None = None,
    cto_inputs: dict | None = None,
    ingested_signals: list[dict[str, Any]] | None = None,
) -> str:
    effective_mock_mode = MOCK_MODE if mock_mode is None else mock_mode
    if effective_mock_mode:
        logger.info("CTO Agent running in MOCK mode.")
        return _mock_decision(system_insights, cto_inputs, ingested_signals)
    try:
        user_prompt = _build_user_prompt(system_insights, raw_metrics, cto_inputs, ingested_signals)
        return generate_text(SYSTEM_PROMPT, user_prompt)
    except Exception as exc:
        logger.error("CTO Agent LLM call failed: %s", exc)
        if STRICT_LLM_FAILURES:
            raise
        if FALLBACK_TO_MOCK_ON_LLM_ERROR:
            logger.warning("Falling back to mock CTO decision after OpenAI failure.")
            return _mock_decision(system_insights, cto_inputs, ingested_signals)
        return f"[CTO Agent Error] {str(exc)}"
