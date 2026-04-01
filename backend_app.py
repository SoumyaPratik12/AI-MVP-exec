"""backend_app.py — AI Executive Operating Platform v1.0.0"""
from __future__ import annotations

from html import escape
from pathlib import Path

from fastapi import Depends, FastAPI, Response
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import desc, select

from auth.jwt_auth import ActorContext, require_write, resolve_actor
from config.settings import (
    API_HOST, API_PORT, API_TITLE, APP_API_KEY, AUTH_ENABLED,
    CORS_ALLOWED_ORIGINS, JWT_ENABLED, JWT_SECRET_KEY, UPLOAD_DIR,
)
from db.database import SessionLocal, dispose_engine

# Route modules
from api.routes.auth import router as auth_router
from api.routes.feedback import router as feedback_router
from api.routes.memory import router as memory_router
from api.routes.knowledge import router as knowledge_router
from api.routes.connectors import router as connectors_router
from api.routes.initiatives import router as initiatives_router
from api.routes.dashboard import router as dashboard_router
from api.routes.recommendations import router as recommendations_router
from api.routes.admin import router as admin_router
from api.routes.graph import router as graph_router
from api.routes.webhooks import router as webhooks_router
from api.routes.cto import router as cto_router
from api.routes.cpo import router as cpo_router
from db.models import EntityLink  # noqa: F401

# Shared helpers (backward compat re-exports)
from api.routes._run_helpers import (  # noqa: F401
    _build_contextual_decision, _persist_run, _persist_run_artifacts,
    _serialize_run, _update_record_decision, _ensure_ceo_review,
    _ensure_execution, _build_final_decision, _create_primary_initiative_for_run,
    _load_json, _json_default,
    RunExecutionRequest, ContextualRunRequest, RunExecutionResponse,
    RunDetailResponse, RunSummaryResponse, RunUpdateResponse,
    ApprovalRequest, OverrideRequest, ExecuteRequest,
    CPOInputBundle, CTOInputBundle,
)
from scripts.run_migrations import main as run_migrations

app = FastAPI(title=API_TITLE, version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=list(CORS_ALLOWED_ORIGINS),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Rate limiting
try:
    from slowapi import Limiter, _rate_limit_exceeded_handler
    from slowapi.errors import RateLimitExceeded
    from slowapi.util import get_remote_address
    from config.settings import RATE_LIMIT_DEFAULT
    limiter = Limiter(key_func=get_remote_address, default_limits=[RATE_LIMIT_DEFAULT])
    app.state.limiter = limiter
    app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)  # type: ignore[arg-type]
except ImportError:
    pass

# Prometheus metrics
from observability.metrics import instrument_app
instrument_app(app)

# Request-ID middleware for log correlation
@app.middleware("http")
async def request_id_middleware(request, call_next):
    import uuid
    from observability.logging import bind_request_context, clear_request_context
    request_id = request.headers.get("X-Request-ID") or str(uuid.uuid4())[:8]
    bind_request_context()
    try:
        response = await call_next(request)
        response.headers["X-Request-ID"] = request_id
        return response
    finally:
        clear_request_context()

# Mount all routers
app.include_router(auth_router)
app.include_router(feedback_router)
app.include_router(memory_router)
app.include_router(knowledge_router)
app.include_router(connectors_router)
app.include_router(initiatives_router)
app.include_router(dashboard_router)
app.include_router(recommendations_router)
app.include_router(admin_router)
app.include_router(graph_router)
app.include_router(webhooks_router)
app.include_router(cto_router)
app.include_router(cpo_router)

# Runs router (inline — keeps /runs/execute etc. working)
from api.routes.runs import router as runs_router  # noqa: E402
app.include_router(runs_router)


DEFAULT_CONNECTORS = [
    {"name": "zendesk", "display_name": "Zendesk", "source_type": "support", "schedule_interval_minutes": 60},
    {"name": "jira", "display_name": "Jira", "source_type": "engineering", "schedule_interval_minutes": 30},
    {"name": "datadog", "display_name": "Datadog", "source_type": "observability", "schedule_interval_minutes": 15},
    {"name": "posthog", "display_name": "PostHog", "source_type": "product_analytics", "schedule_interval_minutes": 60},
    {"name": "cicd", "display_name": "CI/CD", "source_type": "delivery", "schedule_interval_minutes": 30},
    {"name": "cloudwatch", "display_name": "CloudWatch", "source_type": "cloud_metrics", "schedule_interval_minutes": 30},
    {"name": "hubspot", "display_name": "HubSpot", "source_type": "crm", "schedule_interval_minutes": 180},
]


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


@app.on_event("startup")
def on_startup() -> None:
    import logging
    from observability.logging import get_logger
    log = get_logger(__name__)

    if AUTH_ENABLED and not APP_API_KEY and not JWT_ENABLED:
        raise RuntimeError("AUTH_ENABLED=true but APP_API_KEY is missing and JWT_ENABLED is false.")
    if JWT_ENABLED and not JWT_SECRET_KEY:
        raise RuntimeError("JWT_ENABLED=true but JWT_SECRET_KEY is not set.")
    if "*" in CORS_ALLOWED_ORIGINS:
        raise RuntimeError("Wildcard CORS origin is not allowed.")

    run_migrations()
    Path(UPLOAD_DIR).mkdir(parents=True, exist_ok=True)

    from db.models import ConnectorState
    import json
    with SessionLocal() as db:
        existing = {item.name for item in db.scalars(select(ConnectorState)).all()}
        created = False
        for c in DEFAULT_CONNECTORS:
            if c["name"] not in existing:
                db.add(ConnectorState(name=c["name"], display_name=c["display_name"], source_type=c["source_type"], schedule_interval_minutes=c["schedule_interval_minutes"], status="configured", config_json=json.dumps({"enabled": False})))
                created = True
        if created:
            db.commit()

    from services.scheduler import start as start_scheduler
    start_scheduler(app)
    log.info("startup_complete", version="1.0.0")


@app.on_event("shutdown")
def on_shutdown() -> None:
    from services.scheduler import stop as stop_scheduler
    stop_scheduler()
    dispose_engine()


@app.get("/", response_class=Response)
def home(db=Depends(get_db)) -> Response:
    from db.models import AnalysisRun
    record = db.scalar(select(AnalysisRun).order_by(desc(AnalysisRun.created_at)).limit(1))
    if record is None:
        return Response(content="<html><body><h1>AI Executive Operating Platform</h1><p>No runs yet.</p></body></html>", media_type="text/html")
    detail = _serialize_run(record)
    reports = detail.decision.get("reports", {})
    summary = reports.get("executive_summary", {})
    return Response(content=f"""<html><body style='font-family:Segoe UI,sans-serif;margin:32px;background:#f8fafc'>
        <h1>{escape(API_TITLE)}</h1>
        <p><strong>Run #{detail.id}</strong> — <strong>{escape(detail.status)}</strong> — {escape(str(detail.strategy_profile))}</p>
        <p>{escape(str(summary.get('headline', '')))}</p>
        <p><a href='/docs'>API Docs</a> | <a href='/metrics'>Metrics</a></p>
    </body></html>""", media_type="text/html")


@app.get("/dashboard", response_class=Response)
def dashboard(db=Depends(get_db)) -> Response:
    return home(db)


@app.get("/frontend")
def frontend_summary():
    return {"frontend_path": "frontend", "setup_command": "cd frontend && npm install", "dev_command": "cd frontend && npm run dev", "api_base_url": f"http://{API_HOST}:{API_PORT}"}


def run() -> None:
    import uvicorn
    uvicorn.run("backend_app:app", host=API_HOST, port=API_PORT, reload=False)





