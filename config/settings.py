# config/settings.py
# Central configuration for the AI Executive Decision System

import os
from pathlib import Path

try:
    from dotenv import load_dotenv
except ImportError:  # pragma: no cover - optional dependency at import time
    load_dotenv = None

if load_dotenv is not None:
    load_dotenv()


def _env_flag(name: str, default: bool = False) -> bool:
    raw_value = os.getenv(name)
    if raw_value is None:
        return default
    return raw_value.strip().lower() in {"1", "true", "yes", "on"}


def _env_int(name: str, default: int) -> int:
    raw_value = os.getenv(name)
    if not raw_value:
        return default
    try:
        return int(raw_value)
    except ValueError:
        return default


def _env_float(name: str, default: float) -> float:
    raw_value = os.getenv(name)
    if not raw_value:
        return default
    try:
        return float(raw_value)
    except ValueError:
        return default


def _env_csv(name: str, default: str) -> tuple[str, ...]:
    raw_value = os.getenv(name, default)
    values = [item.strip() for item in raw_value.split(",") if item.strip()]
    return tuple(values)


# --- LLM Configuration ---
LLM_PROVIDER = "openai"
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "").strip()
OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-5.4-mini").strip()
OPENAI_REASONING_EFFORT = os.getenv("OPENAI_REASONING_EFFORT", "low").strip()
OPENAI_TEMPERATURE = _env_float("OPENAI_TEMPERATURE", 0.2)
OPENAI_MAX_OUTPUT_TOKENS = _env_int("OPENAI_MAX_OUTPUT_TOKENS", 500)
STRICT_LLM_FAILURES = _env_flag("STRICT_LLM_FAILURES", default=False)
FALLBACK_TO_MOCK_ON_LLM_ERROR = _env_flag("FALLBACK_TO_MOCK_ON_LLM_ERROR", default=True)

# Use mock mode if no API key is set or if explicitly requested.
MOCK_MODE = _env_flag("MOCK_MODE", default=False) or not bool(OPENAI_API_KEY)

# --- Thresholds for metric analysis ---
CPU_THRESHOLD = 80.0
ERROR_RATE_THRESHOLD = 5.0
LATENCY_THRESHOLD = 300
DROP_OFF_INCREASE_THRESHOLD = 10.0
USAGE_DROP_THRESHOLD = 200

# --- Data paths ---
SYSTEM_METRICS_PATH = os.getenv("SYSTEM_METRICS_PATH", "data/system_metrics.csv")
PRODUCT_METRICS_PATH = os.getenv("PRODUCT_METRICS_PATH", "data/product_metrics.csv")
RUN_OUTPUT_DIR = os.getenv("RUN_OUTPUT_DIR", "output/runs")
UPLOAD_DIR = os.getenv("UPLOAD_DIR", "data/uploads")

# --- API / persistence configuration ---
DATABASE_URL = os.getenv("DATABASE_URL", f"sqlite:///{Path('data') / 'app.db'}")
API_TITLE = os.getenv("API_TITLE", "AI Executive Decision System API")
API_HOST = os.getenv("API_HOST", "127.0.0.1")
API_PORT = _env_int("API_PORT", 8000)

# --- Security / productization configuration ---
APP_API_KEY = os.getenv("APP_API_KEY", "").strip()
AUTH_ENABLED = _env_flag("AUTH_ENABLED", default=True)
ALLOW_INSECURE_DEV_AUTH = _env_flag("ALLOW_INSECURE_DEV_AUTH", default=False)
DEFAULT_ACTOR_ROLE = os.getenv("DEFAULT_ACTOR_ROLE", "ANALYST").strip().upper()
WRITE_ALLOWED_ROLES = tuple(role.upper() for role in _env_csv("WRITE_ALLOWED_ROLES", "CEO,ADMIN"))
CORS_ALLOWED_ORIGINS = _env_csv(
    "CORS_ALLOWED_ORIGINS",
    "http://127.0.0.1:8000,http://localhost:8000,http://127.0.0.1:5173,http://localhost:5173",
)
MAX_UPLOAD_SIZE_BYTES = _env_int("MAX_UPLOAD_SIZE_BYTES", 5 * 1024 * 1024)
ALLOWED_UPLOAD_CONTENT_TYPES = tuple(
    item.strip().lower()
    for item in _env_csv("ALLOWED_UPLOAD_CONTENT_TYPES", "text/csv,application/vnd.ms-excel,application/csv")
)
KNOWLEDGE_SEARCH_LIMIT = _env_int("KNOWLEDGE_SEARCH_LIMIT", 10)
FRONTEND_APP_DIR = os.getenv("FRONTEND_APP_DIR", "frontend")

# --- JWT Auth ---
JWT_SECRET_KEY = os.getenv("JWT_SECRET_KEY", "").strip()
JWT_ALGORITHM = os.getenv("JWT_ALGORITHM", "HS256")
JWT_ACCESS_TOKEN_EXPIRE_MINUTES = _env_int("JWT_ACCESS_TOKEN_EXPIRE_MINUTES", 480)
JWT_REFRESH_TOKEN_EXPIRE_MINUTES = _env_int("JWT_REFRESH_TOKEN_EXPIRE_MINUTES", 10080)  # 7 days
JWT_ENABLED = _env_flag("JWT_ENABLED", default=False)

# --- Embeddings / RAG ---
EMBEDDING_ENABLED = _env_flag("EMBEDDING_ENABLED", default=False)
EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "text-embedding-3-small")
EMBEDDING_DIMENSIONS = _env_int("EMBEDDING_DIMENSIONS", 1536)

# --- Rate limiting ---
RATE_LIMIT_DEFAULT = os.getenv("RATE_LIMIT_DEFAULT", "60/minute")
RATE_LIMIT_WRITE = os.getenv("RATE_LIMIT_WRITE", "20/minute")

# --- Scheduler ---
SCHEDULER_ENABLED = _env_flag("SCHEDULER_ENABLED", default=False)
SCHEDULER_DAILY_RUN_HOUR = _env_int("SCHEDULER_DAILY_RUN_HOUR", 6)
SCHEDULER_HOURLY_CTO_ENABLED = _env_flag("SCHEDULER_HOURLY_CTO_ENABLED", default=False)

# --- Alerts / Webhooks ---
SLACK_WEBHOOK_URL = os.getenv("SLACK_WEBHOOK_URL", "").strip()
ALERT_WEBHOOK_URL = os.getenv("ALERT_WEBHOOK_URL", "").strip()
ALERT_EMAIL_TO = os.getenv("ALERT_EMAIL_TO", "").strip()
ALERT_MIN_PRIORITY = os.getenv("ALERT_MIN_PRIORITY", "P1").strip()

# --- Connector credentials (env-based, never stored in DB plaintext) ---
DATADOG_API_KEY = os.getenv("DATADOG_API_KEY", "").strip()
DATADOG_APP_KEY = os.getenv("DATADOG_APP_KEY", "").strip()
DATADOG_SITE = os.getenv("DATADOG_SITE", "datadoghq.com").strip()
POSTHOG_API_KEY = os.getenv("POSTHOG_API_KEY", "").strip()
POSTHOG_PROJECT_ID = os.getenv("POSTHOG_PROJECT_ID", "").strip()
POSTHOG_HOST = os.getenv("POSTHOG_HOST", "https://app.posthog.com").strip()
JIRA_BASE_URL = os.getenv("JIRA_BASE_URL", "").strip()
JIRA_EMAIL = os.getenv("JIRA_EMAIL", "").strip()
JIRA_API_TOKEN = os.getenv("JIRA_API_TOKEN", "").strip()
ZENDESK_SUBDOMAIN = os.getenv("ZENDESK_SUBDOMAIN", "").strip()
ZENDESK_EMAIL = os.getenv("ZENDESK_EMAIL", "").strip()
ZENDESK_API_TOKEN = os.getenv("ZENDESK_API_TOKEN", "").strip()
CICDSYSTEM_URL = os.getenv("CICD_URL", "").strip()
CICDSYSTEM_TOKEN = os.getenv("CICD_TOKEN", "").strip()
CLOUDWATCH_REGION = os.getenv("CLOUDWATCH_REGION", "us-east-1").strip()
HUBSPOT_ACCESS_TOKEN = os.getenv("HUBSPOT_ACCESS_TOKEN", "").strip()
