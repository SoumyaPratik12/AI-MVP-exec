# output/notifier.py
# Formats and prints the final executive decision to the console.

import json
from datetime import datetime
from pathlib import Path


def _json_default(value):
    if hasattr(value, "item"):
        return value.item()
    if hasattr(value, "isoformat"):
        return value.isoformat()
    raise TypeError(f"Object of type {type(value).__name__} is not JSON serializable")


def save_decision(decision: dict, output_dir: str, output_file: str | None = None) -> Path:
    """Persist the final decision as a JSON artifact."""
    destination_dir = Path(output_dir)
    destination_dir.mkdir(parents=True, exist_ok=True)

    if output_file:
        destination = Path(output_file)
        if not destination.is_absolute():
            destination = destination_dir / destination
        destination.parent.mkdir(parents=True, exist_ok=True)
    else:
        timestamp = datetime.utcnow().strftime("%Y%m%dT%H%M%SZ")
        destination = destination_dir / f"decision_{timestamp}.json"

    destination.write_text(json.dumps(decision, indent=2, default=_json_default), encoding="utf-8")
    return destination


def print_decision(decision: dict) -> None:
    """Pretty-prints the structured recommendation or approved decision."""
    separator = "=" * 70

    print(f"\n{separator}")
    print("  AI EXECUTIVE DECISION SYSTEM — DECISION PACKAGE")
    print(separator)

    labels = {
        "cto_recommendation": "CTO Recommendation",
        "cpo_recommendation": "CPO Recommendation",
        "suggested_priority": "Suggested Priority",
        "status": "Approval Status",
        "rationale":    "Rationale",
        "recommended_decision": "Recommended Decision",
        "final_decision": "Final Decision",
    }

    for key, label in labels.items():
        value = decision.get(key, "N/A")
        print(f"\n[{label.upper()}]\n  {value}")

    print(f"\n{separator}")
    print("  RAW JSON OUTPUT")
    print(separator)
    print(json.dumps(decision, indent=2, default=_json_default))
    print(separator + "\n")
