const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:8000'
const HEADER_API_KEY = 'X-API-Key'
const HEADER_ACTOR_NAME = 'X-Actor-Name'
const HEADER_ACTOR_ROLE = 'X-Actor-Role'

function buildHeaders(apiKey, actorName = 'CEO', actorRole = 'CEO') {
  const headers = {
    'Content-Type': 'application/json',
    [HEADER_ACTOR_NAME]: actorName,
    [HEADER_ACTOR_ROLE]: actorRole,
  }
  if (apiKey) {
    headers[HEADER_API_KEY] = apiKey
  }
  return headers
}

async function request(path, options = {}) {
  const response = await fetch(`${API_BASE_URL}${path}`, options)
  const contentType = response.headers.get('content-type') || ''
  const isJson = contentType.includes('application/json')

  if (!response.ok) {
    const payload = isJson ? await response.json().catch(() => null) : null
    const text = payload?.detail || payload?.message || (!isJson ? await response.text().catch(() => '') : '')
    const error = new Error(text || `Request failed: ${response.status}`)
    error.status = response.status
    error.data = payload
    throw error
  }

  return isJson ? response.json() : response.text()
}

export function getApiBaseUrl() {
  return API_BASE_URL
}

export function getHealth() {
  return request('/health')
}

export function getAuthConfig() {
  return request('/auth/config')
}

export function listRuns() {
  return request('/runs')
}

export function getRun(runId) {
  return request(`/runs/${runId}`)
}

export function getReports(runId) {
  return request(`/runs/${runId}/reports`)
}

export function createMockRun(apiKey, actorName, actorRole) {
  return request('/runs/execute', {
    method: 'POST',
    headers: buildHeaders(apiKey, actorName, actorRole),
    body: JSON.stringify({ mock_mode: true, save_artifact: false }),
  })
}

export function approveRun(runId, apiKey, actorName, actorRole, notes) {
  return request(`/runs/${runId}/approve`, {
    method: 'POST',
    headers: buildHeaders(apiKey, actorName, actorRole),
    body: JSON.stringify({ approved_by: actorName, notes }),
  })
}

export function rejectRun(runId, apiKey, actorName, actorRole, notes) {
  return request(`/runs/${runId}/reject`, {
    method: 'POST',
    headers: buildHeaders(apiKey, actorName, actorRole),
    body: JSON.stringify({ approved_by: actorName, notes }),
  })
}

export function executeRun(runId, apiKey, actorName, actorRole, notes) {
  return request(`/runs/${runId}/execute`, {
    method: 'POST',
    headers: buildHeaders(apiKey, actorName, actorRole),
    body: JSON.stringify({ executed_by: actorName, notes }),
  })
}

export function overrideRun(runId, apiKey, actorName, actorRole, finalDecision, finalPriority, notes) {
  return request(`/runs/${runId}/override`, {
    method: 'POST',
    headers: buildHeaders(apiKey, actorName, actorRole),
    body: JSON.stringify({ approved_by: actorName, final_decision: finalDecision, final_priority: finalPriority, notes }),
  })
}

export function listAuditLogs(apiKey, actorName, actorRole) {
  return request('/audit-logs', {
    headers: buildHeaders(apiKey, actorName, actorRole),
  })
}

export function listKnowledgeDocuments(query = '') {
  const suffix = query ? `?q=${encodeURIComponent(query)}` : ''
  return request(`/knowledge/documents${suffix}`)
}

export function createKnowledgeDocument(apiKey, actorName, actorRole, payload) {
  return request('/knowledge/documents', {
    method: 'POST',
    headers: buildHeaders(apiKey, actorName, actorRole),
    body: JSON.stringify(payload),
  })
}

export function listRecommendations(runId) {
  const suffix = runId ? `?run_id=${runId}` : ''
  return request(`/recommendations${suffix}`)
}

export function getRecommendation(id) {
  return request(`/recommendations/${id}`)
}

export function listRequirements(runId) {
  const suffix = runId ? `?run_id=${runId}` : ''
  return request(`/requirements${suffix}`)
}

export function listInitiatives(runId) {
  const suffix = runId ? `?run_id=${runId}` : ''
  return request(`/initiatives${suffix}`)
}

export function updateInitiativeStatus(id, apiKey, actorName, actorRole, status, notes) {
  return request(`/initiatives/${id}/status`, {
    method: 'POST',
    headers: buildHeaders(apiKey, actorName, actorRole),
    body: JSON.stringify({ status, notes }),
  })
}

export function createOutcome(initiativeId, apiKey, actorName, actorRole, payload) {
  return request(`/initiatives/${initiativeId}/outcomes`, {
    method: 'POST',
    headers: buildHeaders(apiKey, actorName, actorRole),
    body: JSON.stringify(payload),
  })
}

export function listOutcomes(initiativeId) {
  const suffix = initiativeId ? `?initiative_id=${initiativeId}` : ''
  return request(`/outcomes${suffix}`)
}

export function listInnovations(runId) {
  const suffix = runId ? `?run_id=${runId}` : ''
  return request(`/innovations${suffix}`)
}

export function listConnectors(apiKey, actorName, actorRole) {
  return request('/connectors', { headers: buildHeaders(apiKey, actorName, actorRole) })
}

export function syncConnector(name, apiKey, actorName, actorRole) {
  return request(`/connectors/${name}/sync`, {
    method: 'POST',
    headers: buildHeaders(apiKey, actorName, actorRole),
  })
}

export function listIngestedSignals(apiKey, actorName, actorRole, { connectorName, domain, severity } = {}) {
  const params = new URLSearchParams()
  if (connectorName) params.set('connector_name', connectorName)
  if (domain) params.set('domain', domain)
  if (severity) params.set('severity', severity)
  const suffix = params.toString() ? `?${params}` : ''
  return request(`/ingested-signals${suffix}`, { headers: buildHeaders(apiKey, actorName, actorRole) })
}

export function listMarketSignals() {
  return request('/market-signals')
}

export function createMarketSignal(apiKey, actorName, actorRole, payload) {
  return request('/market-signals', {
    method: 'POST',
    headers: buildHeaders(apiKey, actorName, actorRole),
    body: JSON.stringify(payload),
  })
}

export function getDashboardOverview() {
  return request('/dashboard/overview')
}

export function submitFeedback(recommendationId, apiKey, actorName, actorRole, payload) {
  return request(`/feedback/recommendations/${recommendationId}`, {
    method: 'POST',
    headers: buildHeaders(apiKey, actorName, actorRole),
    body: JSON.stringify(payload),
  })
}

export function getFeedbackSummary(recommendationId, apiKey, actorName, actorRole) {
  return request(`/feedback/recommendations/${recommendationId}/summary`, {
    headers: buildHeaders(apiKey, actorName, actorRole),
  })
}

export function getLearningWeights(apiKey, actorName, actorRole) {
  return request('/learning/weights', { headers: buildHeaders(apiKey, actorName, actorRole) })
}

export function searchMemory(q, apiKey, actorName, actorRole, domain) {
  const params = new URLSearchParams({ q })
  if (domain) params.set('domain', domain)
  return request(`/memory/search?${params}`, { headers: buildHeaders(apiKey, actorName, actorRole) })
}

// --- Admin: Teams ---
export function listTeams() { return request('/admin/teams') }
export function createTeam(apiKey, actorName, actorRole, payload) {
  return request('/admin/teams', { method: 'POST', headers: buildHeaders(apiKey, actorName, actorRole), body: JSON.stringify(payload) })
}
export function updateTeam(id, apiKey, actorName, actorRole, payload) {
  return request(`/admin/teams/${id}`, { method: 'PATCH', headers: buildHeaders(apiKey, actorName, actorRole), body: JSON.stringify(payload) })
}
export function archiveTeam(id, apiKey, actorName, actorRole) {
  return request(`/admin/teams/${id}`, { method: 'DELETE', headers: buildHeaders(apiKey, actorName, actorRole) })
}
export function addTeamMember(teamId, apiKey, actorName, actorRole, payload) {
  return request(`/admin/teams/${teamId}/members`, { method: 'POST', headers: buildHeaders(apiKey, actorName, actorRole), body: JSON.stringify(payload) })
}
export function removeTeamMember(teamId, memberId, apiKey, actorName, actorRole) {
  return request(`/admin/teams/${teamId}/members/${memberId}`, { method: 'DELETE', headers: buildHeaders(apiKey, actorName, actorRole) })
}

// --- Admin: Ownership ---
export function listOwnership() { return request('/admin/ownership') }
export function createOwnership(apiKey, actorName, actorRole, payload) {
  return request('/admin/ownership', { method: 'POST', headers: buildHeaders(apiKey, actorName, actorRole), body: JSON.stringify(payload) })
}
export function updateOwnership(id, apiKey, actorName, actorRole, payload) {
  return request(`/admin/ownership/${id}`, { method: 'PATCH', headers: buildHeaders(apiKey, actorName, actorRole), body: JSON.stringify(payload) })
}
export function deleteOwnership(id, apiKey, actorName, actorRole) {
  return request(`/admin/ownership/${id}`, { method: 'DELETE', headers: buildHeaders(apiKey, actorName, actorRole) })
}

// --- Admin: Workflow Rules ---
export function listWorkflowRules() { return request('/admin/workflow-rules') }
export function createWorkflowRule(apiKey, actorName, actorRole, payload) {
  return request('/admin/workflow-rules', { method: 'POST', headers: buildHeaders(apiKey, actorName, actorRole), body: JSON.stringify(payload) })
}
export function updateWorkflowRule(id, apiKey, actorName, actorRole, payload) {
  return request(`/admin/workflow-rules/${id}`, { method: 'PATCH', headers: buildHeaders(apiKey, actorName, actorRole), body: JSON.stringify(payload) })
}
export function disableWorkflowRule(id, apiKey, actorName, actorRole) {
  return request(`/admin/workflow-rules/${id}`, { method: 'DELETE', headers: buildHeaders(apiKey, actorName, actorRole) })
}

// --- Admin: KPI Mappings ---
export function listKpiMappings() { return request('/admin/kpi-mappings') }
export function createKpiMapping(apiKey, actorName, actorRole, payload) {
  return request('/admin/kpi-mappings', { method: 'POST', headers: buildHeaders(apiKey, actorName, actorRole), body: JSON.stringify(payload) })
}
export function updateKpiMapping(id, apiKey, actorName, actorRole, payload) {
  return request(`/admin/kpi-mappings/${id}`, { method: 'PATCH', headers: buildHeaders(apiKey, actorName, actorRole), body: JSON.stringify(payload) })
}
export function deleteKpiMapping(id, apiKey, actorName, actorRole) {
  return request(`/admin/kpi-mappings/${id}`, { method: 'DELETE', headers: buildHeaders(apiKey, actorName, actorRole) })
}

// --- Admin: Integrations ---
export function listIntegrations() { return request('/admin/integrations') }
export function updateIntegration(name, apiKey, actorName, actorRole, payload) {
  return request(`/admin/integrations/${name}`, { method: 'PATCH', headers: buildHeaders(apiKey, actorName, actorRole), body: JSON.stringify(payload) })
}
export function disableIntegration(name, apiKey, actorName, actorRole) {
  return request(`/admin/integrations/${name}`, { method: 'DELETE', headers: buildHeaders(apiKey, actorName, actorRole) })
}

// --- Admin: Tasks ---
export function listTasks(status) {
  const suffix = status ? `?status=${encodeURIComponent(status)}` : ''
  return request(`/admin/tasks${suffix}`)
}
export function createTask(apiKey, actorName, actorRole, payload) {
  return request('/admin/tasks', { method: 'POST', headers: buildHeaders(apiKey, actorName, actorRole), body: JSON.stringify(payload) })
}
export function updateTask(id, apiKey, actorName, actorRole, payload) {
  return request(`/admin/tasks/${id}`, { method: 'PATCH', headers: buildHeaders(apiKey, actorName, actorRole), body: JSON.stringify(payload) })
}
export function archiveTask(id, apiKey, actorName, actorRole) {
  return request(`/admin/tasks/${id}`, { method: 'DELETE', headers: buildHeaders(apiKey, actorName, actorRole) })
}

// --- CTO Domain ---
export function getCtoDashboard(apiKey, actorName, actorRole) {
  return request('/cto/dashboard', { headers: buildHeaders(apiKey, actorName, actorRole) })
}
export function getCtoTasks(apiKey, actorName, actorRole, status) {
  const suffix = status ? `?status=${encodeURIComponent(status)}` : ''
  return request(`/cto/tasks${suffix}`, { headers: buildHeaders(apiKey, actorName, actorRole) })
}
export function getCtoKpis(apiKey, actorName, actorRole) {
  return request('/cto/kpis', { headers: buildHeaders(apiKey, actorName, actorRole) })
}
export function getCtoInitiatives(apiKey, actorName, actorRole, status) {
  const suffix = status ? `?status=${encodeURIComponent(status)}` : ''
  return request(`/cto/initiatives${suffix}`, { headers: buildHeaders(apiKey, actorName, actorRole) })
}
export function getCtoIncidents(apiKey, actorName, actorRole, hours = 48) {
  return request(`/cto/incidents?hours=${hours}`, { headers: buildHeaders(apiKey, actorName, actorRole) })
}
export function getCtoInfra(apiKey, actorName, actorRole) {
  return request('/cto/infra', { headers: buildHeaders(apiKey, actorName, actorRole) })
}
export function createCtoInitiative(apiKey, actorName, actorRole, payload) {
  return request('/cto/initiative', { method: 'POST', headers: buildHeaders(apiKey, actorName, actorRole), body: JSON.stringify(payload) })
}

// --- CPO Domain ---
export function getCpoDashboard(apiKey, actorName, actorRole) {
  return request('/cpo/dashboard', { headers: buildHeaders(apiKey, actorName, actorRole) })
}
export function getCpoTasks(apiKey, actorName, actorRole, status) {
  const suffix = status ? `?status=${encodeURIComponent(status)}` : ''
  return request(`/cpo/tasks${suffix}`, { headers: buildHeaders(apiKey, actorName, actorRole) })
}
export function getCpoKpis(apiKey, actorName, actorRole) {
  return request('/cpo/kpis', { headers: buildHeaders(apiKey, actorName, actorRole) })
}
export function getCpoInitiatives(apiKey, actorName, actorRole, status) {
  const suffix = status ? `?status=${encodeURIComponent(status)}` : ''
  return request(`/cpo/initiatives${suffix}`, { headers: buildHeaders(apiKey, actorName, actorRole) })
}
export function getCpoRoadmap(apiKey, actorName, actorRole) {
  return request('/cpo/roadmap', { headers: buildHeaders(apiKey, actorName, actorRole) })
}
export function getCpoFeatures(apiKey, actorName, actorRole) {
  return request('/cpo/features', { headers: buildHeaders(apiKey, actorName, actorRole) })
}
export function getCpoCustomerInsights(apiKey, actorName, actorRole) {
  return request('/cpo/customer-insights', { headers: buildHeaders(apiKey, actorName, actorRole) })
}
export function createCpoInitiative(apiKey, actorName, actorRole, payload) {
  return request('/cpo/initiative', { method: 'POST', headers: buildHeaders(apiKey, actorName, actorRole), body: JSON.stringify(payload) })
}
