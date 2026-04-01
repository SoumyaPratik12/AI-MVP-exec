import os
os.environ.update({"AUTH_ENABLED":"false","ALLOW_INSECURE_DEV_AUTH":"true","DEFAULT_ACTOR_ROLE":"CEO","WRITE_ALLOWED_ROLES":"CEO,ADMIN"})

from fastapi.testclient import TestClient
from backend_app import app

client = TestClient(app)
h = {"X-Actor-Name": "CEO", "X-Actor-Role": "CEO"}

TESTS = [
    ("GET", "/health", None),
    ("GET", "/auth/config", None),
    ("GET", "/dashboard/overview", None),
    ("GET", "/runs", None),
    ("GET", "/recommendations", None),
    ("GET", "/requirements", None),
    ("GET", "/initiatives", None),
    ("GET", "/outcomes", None),
    ("GET", "/innovations", None),
    ("GET", "/audit-logs", h),
    ("GET", "/connectors", h),
    ("GET", "/ingested-signals", h),
    ("GET", "/market-signals", None),
    ("GET", "/knowledge/documents", None),
    ("GET", "/learning/weights", h),
    ("GET", "/admin/teams", None),
    ("GET", "/admin/ownership", None),
    ("GET", "/admin/workflow-rules", None),
    ("GET", "/admin/kpi-mappings", None),
    ("GET", "/admin/tasks", None),
    ("GET", "/admin/integrations", None),
    ("GET", "/admin/workflow-rule-executions", h),
    ("GET", "/graph/links", h),
    ("GET", "/cto/dashboard", h),
    ("GET", "/cto/tasks", h),
    ("GET", "/cto/kpis", h),
    ("GET", "/cto/initiatives", h),
    ("GET", "/cto/incidents", h),
    ("GET", "/cto/infra", h),
    ("GET", "/cpo/dashboard", h),
    ("GET", "/cpo/tasks", h),
    ("GET", "/cpo/kpis", h),
    ("GET", "/cpo/initiatives", h),
    ("GET", "/cpo/roadmap", h),
    ("GET", "/cpo/features", h),
    ("GET", "/cpo/customer-insights", h),
]

ok = fail = 0
for method, path, headers in TESTS:
    r = client.get(path, headers=headers)
    if r.status_code >= 400:
        fail += 1
        print(f"FAIL {r.status_code:3d}  {path}  →  {r.text[:100]}")
    else:
        ok += 1
        print(f"OK   {r.status_code:3d}  {path}")

print(f"\n{'='*50}")
print(f"  {ok} PASSED   {fail} FAILED   {ok+fail} TOTAL")
print(f"{'='*50}")
