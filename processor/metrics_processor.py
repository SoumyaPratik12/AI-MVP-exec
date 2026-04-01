# processor/metrics_processor.py
# Reads CSV data and extracts structured insights for both agents.

import pandas as pd
from config.settings import (
    CPU_THRESHOLD, ERROR_RATE_THRESHOLD, LATENCY_THRESHOLD,
    DROP_OFF_INCREASE_THRESHOLD, USAGE_DROP_THRESHOLD,
    SYSTEM_METRICS_PATH, PRODUCT_METRICS_PATH
)

SYSTEM_REQUIRED_COLUMNS = {"timestamp", "cpu_usage", "error_rate", "latency_ms"}
PRODUCT_REQUIRED_COLUMNS = {"timestamp", "feature_name", "usage_count", "drop_off_rate"}


def _validate_columns(df: pd.DataFrame, required_columns: set[str], dataset_name: str) -> None:
    missing_columns = sorted(required_columns - set(df.columns))
    if missing_columns:
        raise ValueError(f"{dataset_name} is missing required columns: {', '.join(missing_columns)}")

    if df.empty:
        raise ValueError(f"{dataset_name} is empty.")


def load_system_metrics(path: str | None = None) -> pd.DataFrame:
    """Load system metrics CSV and parse timestamps."""
    source_path = path or SYSTEM_METRICS_PATH
    df = pd.read_csv(source_path, parse_dates=["timestamp"])
    _validate_columns(df, SYSTEM_REQUIRED_COLUMNS, "System metrics dataset")
    df.sort_values("timestamp", inplace=True)
    df.reset_index(drop=True, inplace=True)
    return df


def load_product_metrics(path: str | None = None) -> pd.DataFrame:
    """Load product metrics CSV and parse timestamps."""
    source_path = path or PRODUCT_METRICS_PATH
    df = pd.read_csv(source_path, parse_dates=["timestamp"])
    _validate_columns(df, PRODUCT_REQUIRED_COLUMNS, "Product metrics dataset")
    df.sort_values(["feature_name", "timestamp"], inplace=True)
    df.reset_index(drop=True, inplace=True)
    return df


def analyze_system_metrics(df: pd.DataFrame) -> dict:
    """
    Compare latest vs previous system snapshot.
    Returns structured insights with flagged conditions.
    """
    latest = df.iloc[-1]
    previous = df.iloc[-2] if len(df) > 1 else df.iloc[0]

    alerts = []

    if latest["cpu_usage"] > CPU_THRESHOLD:
        alerts.append(f"High CPU usage: {latest['cpu_usage']:.1f}% (threshold: {CPU_THRESHOLD}%)")

    if latest["error_rate"] > ERROR_RATE_THRESHOLD:
        alerts.append(f"High error rate: {latest['error_rate']:.1f}% (threshold: {ERROR_RATE_THRESHOLD}%)")

    if latest["latency_ms"] > LATENCY_THRESHOLD:
        alerts.append(f"High latency: {latest['latency_ms']:.0f}ms (threshold: {LATENCY_THRESHOLD}ms)")

    return {
        "latest": {
            "timestamp": str(latest["timestamp"]),
            "cpu_usage": latest["cpu_usage"],
            "error_rate": latest["error_rate"],
            "latency_ms": latest["latency_ms"],
        },
        "previous": {
            "timestamp": str(previous["timestamp"]),
            "cpu_usage": previous["cpu_usage"],
            "error_rate": previous["error_rate"],
            "latency_ms": previous["latency_ms"],
        },
        "alerts": alerts,
        "system_unstable": len(alerts) > 0,
    }


def analyze_product_metrics(df: pd.DataFrame) -> dict:
    """
    Compare latest vs previous snapshot per feature.
    Returns structured insights with flagged conditions.
    """
    alerts = []
    feature_summaries = []

    for feature, group in df.groupby("feature_name"):
        group = group.sort_values("timestamp")
        if len(group) < 2:
            continue

        latest = group.iloc[-1]
        previous = group.iloc[-2]

        usage_delta = latest["usage_count"] - previous["usage_count"]
        drop_off_delta = latest["drop_off_rate"] - previous["drop_off_rate"]

        feature_summaries.append({
            "feature": feature,
            "latest_usage": latest["usage_count"],
            "previous_usage": previous["usage_count"],
            "usage_delta": usage_delta,
            "latest_drop_off_rate": latest["drop_off_rate"],
            "previous_drop_off_rate": previous["drop_off_rate"],
            "drop_off_delta": drop_off_delta,
        })

        if drop_off_delta > DROP_OFF_INCREASE_THRESHOLD:
            alerts.append(
                f"'{feature}' drop-off rate increased by {drop_off_delta:.1f}pp "
                f"({previous['drop_off_rate']:.1f}% → {latest['drop_off_rate']:.1f}%)"
            )

        if abs(usage_delta) > USAGE_DROP_THRESHOLD and usage_delta < 0:
            alerts.append(
                f"'{feature}' usage dropped by {abs(usage_delta):.0f} "
                f"({previous['usage_count']} → {latest['usage_count']})"
            )

    return {
        "features": feature_summaries,
        "alerts": alerts,
        "product_at_risk": len(alerts) > 0,
    }
