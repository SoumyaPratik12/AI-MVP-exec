import os
import time
import unittest

os.environ.setdefault("AUTH_ENABLED", "false")
os.environ.setdefault("ALLOW_INSECURE_DEV_AUTH", "true")
os.environ.setdefault("DEFAULT_ACTOR_ROLE", "CEO")
os.environ.setdefault("WRITE_ALLOWED_ROLES", "CEO,ADMIN")

from fastapi.testclient import TestClient

from backend_app import app


HEADERS = {"X-Actor-Name": "CEO", "X-Actor-Role": "CEO"}
HEADERS_ADMIN = {"X-Actor-Name": "admin", "X-Actor-Role": "ADMIN"}
HEADERS_ANALYST = {"X-Actor-Name": "analyst", "X-Actor-Role": "ANALYST"}


class BackendAppTests(unittest.TestCase):
    def test_health_and_auth_config(self):
        with TestClient(app) as client:
            health = client.get('/health')
            self.assertEqual(health.status_code, 200)
            auth = client.get('/auth/config')
            self.assertEqual(auth.status_code, 200)
            self.assertIn('balanced', auth.json()['supported_strategy_profiles'])
            self.assertIn('database', health.json())
            self.assertNotIn('database_url', health.json())

    def test_contextual_run_persists_recommendations_requirements_and_innovations(self):
        with TestClient(app) as client:
            response = client.post(
                '/runs/contextual',
                headers=HEADERS,
                json={
                    'mock_mode': True,
                    'save_artifact': False,
                    'strategy_profile': 'growth',
                    'cpo_inputs': {
                        'support_tickets': ['Users report onboarding confusion.'],
                        'competitor_observations': ['Competitor launched AI summaries.'],
                    },
                    'cto_inputs': {
                        'incident_reports': ['Latency spikes affected API reliability.'],
                        'cloud_cost_reports': ['Cloud spend increased 18 percent month-over-month.'],
                    },
                },
            )
            self.assertEqual(response.status_code, 200)
            run_id = response.json()['run']['id']

            recommendations = client.get(f'/recommendations?run_id={run_id}')
            self.assertEqual(recommendations.status_code, 200)
            self.assertGreaterEqual(len(recommendations.json()), 1)

            requirements = client.get(f'/requirements?run_id={run_id}')
            self.assertEqual(requirements.status_code, 200)
            self.assertGreaterEqual(len(requirements.json()), 1)
            self.assertIn('problem_statement', requirements.json()[0])

            innovations = client.get(f'/innovations?run_id={run_id}')
            self.assertEqual(innovations.status_code, 200)

    def test_approval_execution_and_outcome_flow(self):
        with TestClient(app) as client:
            created = client.post('/runs/execute', headers=HEADERS, json={'mock_mode': True, 'save_artifact': False, 'strategy_profile': 'stability'})
            self.assertEqual(created.status_code, 200)
            run_id = created.json()['run']['id']

            approved = client.post(f'/runs/{run_id}/approve', headers=HEADERS, json={'approved_by': 'CEO', 'notes': 'Approve the recommended plan.'})
            self.assertEqual(approved.status_code, 200)
            self.assertEqual(approved.json()['run']['status'], 'APPROVED')

            initiatives = client.get(f'/initiatives?run_id={run_id}')
            self.assertEqual(initiatives.status_code, 200)
            self.assertGreaterEqual(len(initiatives.json()), 1)
            initiative_id = initiatives.json()[0]['id']

            outcome = client.post(
                f'/initiatives/{initiative_id}/outcomes',
                headers=HEADERS,
                json={'metric_name': 'error_rate', 'baseline_value': 6.8, 'current_value': 3.1, 'target_value': 2.0, 'unit': '%', 'status': 'improving'},
            )
            self.assertEqual(outcome.status_code, 200)
            self.assertEqual(outcome.json()['metric_name'], 'error_rate')

            executed = client.post(f'/runs/{run_id}/execute', headers=HEADERS, json={'executed_by': 'CEO', 'notes': 'Execution started.'})
            self.assertEqual(executed.status_code, 200)
            self.assertEqual(executed.json()['run']['status'], 'EXECUTED')

    def test_knowledge_market_signal_connector_and_audit_endpoints(self):
        with TestClient(app) as client:
            created = client.post(
                '/knowledge/documents',
                headers=HEADERS,
                json={
                    'domain': 'product',
                    'source_type': 'support_ticket',
                    'title': 'Onboarding friction',
                    'content': 'Multiple enterprise users say onboarding is confusing and too slow.',
                    'tags': ['onboarding', 'support'],
                },
            )
            self.assertEqual(created.status_code, 200)

            search = client.get('/knowledge/search?q=onboarding')
            self.assertEqual(search.status_code, 200)
            self.assertGreaterEqual(len(search.json()['results']), 1)

            connector = client.post('/connectors/datadog/sync', headers=HEADERS)
            self.assertEqual(connector.status_code, 200)
            self.assertEqual(connector.json()['connector']['name'], 'datadog')

            market = client.post('/market-signals', headers=HEADERS, json={'source_type': 'competitor_watch', 'title': 'Competitor AI release', 'summary': 'Competitor shipped AI onboarding summaries.', 'impact_level': 'high'})
            self.assertEqual(market.status_code, 200)

            audit = client.get('/audit-logs', headers=HEADERS)
            self.assertEqual(audit.status_code, 200)
            self.assertGreaterEqual(len(audit.json()), 1)

            overview = client.get('/dashboard/overview')
            self.assertEqual(overview.status_code, 200)
            self.assertIn('recommendations', overview.json())


    def test_workflow_rules_crud_and_execution(self):
        with TestClient(app) as client:
            # Create rule
            rule_payload = {
                "name": "test_rule_" + str(int(time.time())),
                "trigger_type": "kpi_breach",
                "condition": {"threshold": 1, "window_hours": 1},
                "action": [{"type": "create_task", "title": "Test task"}],
                "enabled": True
            }
            created = client.post('/admin/workflow-rules', headers=HEADERS, json=rule_payload)
            self.assertEqual(created.status_code, 200)
            rule_id = created.json()['id']

            # Manual evaluate
            eval_result = client.post(f'/admin/workflow-rules/{rule_id}/evaluate', headers=HEADERS)
            self.assertEqual(eval_result.status_code, 200)
            self.assertIn('results', eval_result.json())

            # List executions
            executions = client.get('/admin/workflow-rule-executions', headers=HEADERS)
            self.assertEqual(executions.status_code, 200)
            self.assertGreater(len(executions.json()), 0)

            # Verify task created (happy path)
            tasks = client.get('/admin/tasks', headers=HEADERS)
            self.assertGreater(len(tasks.json()), 0)


    def test_admin_rbac(self):
        with TestClient(app) as client:
            # Admin ok
            team = client.post('/admin/teams', headers=HEADERS_ADMIN, json={"name": "test_team_" + str(int(time.time())), "function": "test"})
            self.assertEqual(team.status_code, 200)

            # Analyst fail
            team_fail = client.post('/admin/teams', headers=HEADERS_ANALYST, json={"name": "test_team_fail", "function": "test"})
            self.assertEqual(team_fail.status_code, 403)
            self.assertIn('cannot perform', team_fail.json()['detail'])


if __name__ == '__main__':
    unittest.main()
