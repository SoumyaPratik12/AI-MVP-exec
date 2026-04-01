#!/usr/bin/env python3
# main.py
# Entry point for the AI Executive Decision System.

import argparse
import json
import logging
import os
import sys

# Ensure project root is on the path when running from any directory
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from config.settings import MOCK_MODE, PRODUCT_METRICS_PATH, SYSTEM_METRICS_PATH
from output.notifier import _json_default, print_decision
from services.decision_runner import execute_decision_run

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s — %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger("main")


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="AI Executive Decision System")
    parser.add_argument("--mock", action="store_true", help="Force deterministic mock mode even if OPENAI_API_KEY is available.")
    parser.add_argument("--json-only", action="store_true", help="Print only the final JSON payload to stdout.")
    parser.add_argument("--output-file", help="Optional JSON output path. Relative paths are created inside the run output directory.")
    parser.add_argument("--no-save", action="store_true", help="Skip writing the JSON artifact to disk.")
    parser.add_argument("--strategy-profile", default="balanced", help="Scoring profile to use: balanced, growth, stability, or efficiency.")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    active_mock_mode = args.mock or MOCK_MODE

    logger.info("Starting AI Executive Decision System")

    if active_mock_mode:
        logger.warning("MOCK MODE active. Using deterministic mock responses.")
    run_result = execute_decision_run(
        system_metrics_path=SYSTEM_METRICS_PATH,
        product_metrics_path=PRODUCT_METRICS_PATH,
        mock_mode=active_mock_mode,
        save_artifact=not args.no_save,
        output_file=args.output_file,
        strategy_profile=args.strategy_profile,
    )
    final_decision = run_result.decision

    if args.json_only:
        print(json.dumps(final_decision, indent=2, default=_json_default))
    else:
        print_decision(final_decision)

    logger.info("Done.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
