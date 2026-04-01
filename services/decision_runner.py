import logging
from dataclasses import dataclass
from datetime import datetime, timezone

from agents import cpo_agent, cto_agent
from config.settings import (
    LLM_PROVIDER,
    MOCK_MODE,
    OPENAI_MODEL,
    PRODUCT_METRICS_PATH,
    RUN_OUTPUT_DIR,
    SYSTEM_METRICS_PATH,
)
from orchestrator.decision_engine import resolve
from output.notifier import save_decision
from processor.metrics_processor import (
    analyze_product_metrics,
    analyze_system_metrics,
    load_product_metrics,
    load_system_metrics,
)

logger = logging.getLogger(__name__)


@dataclass
class DecisionRunResult:
    decision: dict
    system_insights: dict
    product_insights: dict
    system_metrics_path: str
    product_metrics_path: str
    artifact_path: str | None
    mock_mode: bool


def execute_decision_run(
    system_metrics_path: str | None = None,
    product_metrics_path: str | None = None,
    mock_mode: bool | None = None,
    save_artifact: bool = True,
    output_file: str | None = None,
    strategy_profile: str = "balanced",
) -> DecisionRunResult:
    active_mock_mode = MOCK_MODE if mock_mode is None else mock_mode
    resolved_system_path = system_metrics_path or SYSTEM_METRICS_PATH
    resolved_product_path = product_metrics_path or PRODUCT_METRICS_PATH

    logger.info("Loading metrics data for execution run.")
    system_df = load_system_metrics(resolved_system_path)
    product_df = load_product_metrics(resolved_product_path)

    system_insights = analyze_system_metrics(system_df)
    product_insights = analyze_product_metrics(product_df)

    logger.info("Executing CTO and CPO agents.")
    cto_result = cto_agent.run(system_insights, system_df.to_dict(), mock_mode=active_mock_mode)
    cpo_result = cpo_agent.run(product_insights, product_df.to_dict(), mock_mode=active_mock_mode)

    decision = resolve(cto_result, cpo_result, system_insights, product_insights, strategy_profile=strategy_profile)
    decision["metadata"] = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "llm_provider": "mock" if active_mock_mode else LLM_PROVIDER,
        "model": None if active_mock_mode else OPENAI_MODEL,
        "system_metrics_path": resolved_system_path,
        "product_metrics_path": resolved_product_path,
        "strategy_profile": strategy_profile,
    }

    artifact_path = None
    if save_artifact:
        artifact_path = str(save_decision(decision, RUN_OUTPUT_DIR, output_file))
        logger.info("Saved decision artifact to %s", artifact_path)

    return DecisionRunResult(
        decision=decision,
        system_insights=system_insights,
        product_insights=product_insights,
        system_metrics_path=resolved_system_path,
        product_metrics_path=resolved_product_path,
        artifact_path=artifact_path,
        mock_mode=active_mock_mode,
    )
