import { useEffect, useState } from 'react'
import {
  getCtoDashboard,
  getCtoInfra,
  getCtoIncidents,
  getCtoInitiatives,
  getCtoKpis,
  getCtoTasks,
} from './api'

function toneFor(value) {
  const normalized = String(value || '').toUpperCase()
  if (['CRITICAL', 'P0', 'BLOCKED'].includes(normalized)) return '#c2410c'
  if (['HIGH', 'P1', 'AT_RISK', 'WARNING'].includes(normalized)) return '#d97706'
  if (['OPEN', 'P2', 'MEDIUM', 'INVESTIGATING'].includes(normalized)) return '#1d4ed8'
  if (['HEALTHY', 'COMPLETED', 'LOW', 'GOOD', 'ACTIVE'].includes(normalized)) return '#15803d'
  return '#475569'
}

function labelize(value) {
  return String(value || '').replace(/_/g, ' ')
}

function Badge({ value }) {
  return <span className="badge" style={{ background: toneFor(value) }}>{labelize(value)}</span>
}

function MetricTile({ label, value, hint }) {
  return (
    <div className="metric-tile">
      <span>{label}</span>
      <strong>{value ?? '—'}</strong>
      {hint ? <small>{hint}</small> : null}
    </div>
  )
}

function formatTime(value) {
  if (!value) return '—'
  try {
    return new Date(value).toLocaleString()
  } catch {
    return String(value)
  }
}

function progressPercent(currentValue, targetValue) {
  const current = Number(currentValue)
  const target = Number(targetValue)
  if (!Number.isFinite(current) || !Number.isFinite(target) || target === 0) return 0
  return Math.max(0, Math.min(100, Math.round((current / target) * 100)))
}

export default function CtoDashboard({ apiKey, actorName, actorRole }) {
  const [dashboard, setDashboard] = useState(null)
  const [infra, setInfra] = useState(null)
  const [incidents, setIncidents] = useState([])
  const [tasks, setTasks] = useState([])
  const [kpis, setKpis] = useState([])
  const [initiatives, setInitiatives] = useState([])
  const [tab, setTab] = useState('overview')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  useEffect(() => {
    load()
  }, [apiKey, actorName, actorRole])

  async function load() {
    setBusy(true)
    setError('')
    try {
      const [dash, infraData, incidentList, taskList, kpiList, initiativeList] = await Promise.all([
        getCtoDashboard(apiKey, actorName, actorRole).catch(() => null),
        getCtoInfra(apiKey, actorName, actorRole).catch(() => null),
        getCtoIncidents(apiKey, actorName, actorRole, 48).catch(() => []),
        getCtoTasks(apiKey, actorName, actorRole).catch(() => []),
        getCtoKpis(apiKey, actorName, actorRole).catch(() => []),
        getCtoInitiatives(apiKey, actorName, actorRole).catch(() => []),
      ])
      setDashboard(dash)
      setInfra(infraData)
      setIncidents(incidentList)
      setTasks(taskList)
      setKpis(kpiList)
      setInitiatives(initiativeList)
    } catch (err) {
      setError(String(err.message || err))
    } finally {
      setBusy(false)
    }
  }

  const tabs = ['overview', 'infra', 'incidents', 'tasks', 'kpis', 'initiatives']
  const blockedTasks = tasks.filter((task) => task.blocked || String(task.status || '').toUpperCase() === 'BLOCKED').length
  const connectorHealth = dashboard?.connector_health || []
  const signalSummary = Object.entries(dashboard?.signal_summary || {})

  return (
    <div className="domain-page">
      <div className="domain-header cto-header">
        <div>
          <p className="eyebrow">CTO Operating Layer</p>
          <h2>Engineering Control Room</h2>
          <p className="muted">Infrastructure posture, incident pressure, execution bottlenecks, and technical KPI drift in one operating workbench.</p>
        </div>
        <div className="domain-header-actions">
          <div className="pill-row">
            <Badge value={dashboard?.infra_risk_level || 'monitoring'} />
            <Badge value={`${incidents.length} incidents`} />
            <Badge value={`${blockedTasks} blocked`} />
          </div>
          <button className="secondary" onClick={load} disabled={busy}>Refresh</button>
        </div>
      </div>

      {error ? <div className="error-banner">{error}</div> : null}

      {dashboard ? (
        <div className="metric-banner">
          <MetricTile label="Infra Risk" value={labelize(dashboard.infra_risk_level || 'monitoring')} hint="24h posture" />
          <MetricTile label="Open Incidents" value={dashboard.open_incidents} hint="last 48h" />
          <MetricTile label="Pipeline Failures" value={dashboard.pipeline_failures} hint="delivery system" />
          <MetricTile label="Cost Anomalies" value={dashboard.cost_anomalies} hint="cloud drift" />
          <MetricTile label="Open Tasks" value={dashboard.open_tasks} hint="CTO + shared" />
          <MetricTile label="Blocked Tasks" value={dashboard.blocked_tasks} hint="needs unblock" />
          <MetricTile label="Active Initiatives" value={dashboard.active_initiatives} hint="in execution" />
          <MetricTile label="KPIs Tracked" value={dashboard.kpi_count} hint="tech health" />
        </div>
      ) : null}

      <div className="tab-nav">
        {tabs.map((item) => (
          <button key={item} className={`tab-btn ${tab === item ? 'active' : ''}`} onClick={() => setTab(item)}>
            {item.charAt(0).toUpperCase() + item.slice(1)}
          </button>
        ))}
      </div>

      {tab === 'overview' ? (
        <div className="domain-overview-grid">
          <section className="panel domain-panel">
            <div className="section-title-row">
              <h3>Signal Summary</h3>
              <span>Last 24 hours</span>
            </div>
            {signalSummary.length ? (
              <div className="domain-card-grid compact-grid">
                {signalSummary.map(([key, value]) => (
                  <MetricTile key={key} label={labelize(key)} value={value} />
                ))}
              </div>
            ) : (
              <div className="empty-state"><strong>No signal summary</strong><p>Connector ingestion will populate this panel.</p></div>
            )}
          </section>

          <section className="panel domain-panel">
            <div className="section-title-row">
              <h3>Control Notes</h3>
              <Badge value={infra?.risk_level || dashboard?.infra_risk_level || 'monitoring'} />
            </div>
            <div className="domain-note-stack">
              <div className="domain-note-card emphasis">
                <span className="field-label">Engineering posture</span>
                <p>{infra?.recommendations?.[0] || 'No high-priority engineering recommendation is active right now.'}</p>
              </div>
              <div className="domain-note-card">
                <span className="field-label">Immediate pressure</span>
                <p>{incidents[0]?.summary || 'No major incident pressure has been detected in the current window.'}</p>
              </div>
              <div className="domain-note-card">
                <span className="field-label">Execution friction</span>
                <p>{blockedTasks ? `${blockedTasks} engineering tasks are blocked and need routing support.` : 'No blocked engineering work is currently flagged.'}</p>
              </div>
            </div>
          </section>

          <section className="panel wide-panel domain-panel">
            <div className="section-title-row">
              <h3>Connector Health</h3>
              <span>{connectorHealth.length}</span>
            </div>
            <div className="domain-card-grid two-column">
              {connectorHealth.map((connector) => (
                <article key={connector.name} className="sub-card domain-signal-card">
                  <div className="list-card-top">
                    <strong>{connector.display_name || connector.name}</strong>
                    <Badge value={connector.status} />
                  </div>
                  <div className="metric-inline-row">
                    <span>Reliability</span>
                    <strong>{Math.round(Number(connector.reliability_score || 0) * 100)}%</strong>
                  </div>
                  <div className="progress-rail"><span style={{ width: `${Math.round(Number(connector.reliability_score || 0) * 100)}%` }} /></div>
                  <p className="muted">Last sync {formatTime(connector.last_synced_at)}</p>
                  {connector.last_error ? <p className="status-text danger-text">{connector.last_error}</p> : <p className="status-text">No recent connector error.</p>}
                </article>
              ))}
            </div>
          </section>
        </div>
      ) : null}

      {tab === 'infra' ? (
        <section className="panel wide-panel domain-panel">
          <div className="section-title-row">
            <h3>Infrastructure Brief</h3>
            <Badge value={infra?.risk_level || 'monitoring'} />
          </div>
          <div className="metric-banner compact-metric-banner">
            <MetricTile label="Pipeline Failures 24h" value={infra?.pipeline_failures_24h ?? '—'} />
            <MetricTile label="Cost Anomalies 24h" value={infra?.cost_anomalies_24h ?? '—'} />
          </div>
          <div className="domain-note-stack">
            {(infra?.recommendations || []).map((recommendation, index) => (
              <div key={`${recommendation}-${index}`} className="domain-note-card emphasis">
                <span className="field-label">Recommendation {index + 1}</span>
                <p>{recommendation}</p>
              </div>
            ))}
            {!infra?.recommendations?.length ? <div className="empty-state"><strong>No infra recommendations</strong><p>Connector and incident activity will surface targeted engineering guidance here.</p></div> : null}
          </div>
        </section>
      ) : null}

      {tab === 'incidents' ? (
        <section className="panel wide-panel domain-panel">
          <div className="section-title-row">
            <h3>Incident Board</h3>
            <span>{incidents.length} in the last 48h</span>
          </div>
          {incidents.length ? (
            <div className="ops-table-wrap">
              <table className="ops-table">
                <thead>
                  <tr>
                    <th>Signal</th>
                    <th>Severity</th>
                    <th>Connector</th>
                    <th>Summary</th>
                    <th>Recorded</th>
                  </tr>
                </thead>
                <tbody>
                  {incidents.map((incident) => (
                    <tr key={incident.id}>
                      <td>{incident.entity_ref || incident.signal_type || `Signal ${incident.id}`}</td>
                      <td><Badge value={incident.severity} /></td>
                      <td>{incident.connector_name || incident.connector || '—'}</td>
                      <td>{incident.summary}</td>
                      <td>{formatTime(incident.created_at)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : (
            <div className="empty-state"><strong>No active incidents</strong><p>The engineering domain is clear for the current time window.</p></div>
          )}
        </section>
      ) : null}

      {tab === 'tasks' ? (
        <section className="panel wide-panel domain-panel">
          <div className="section-title-row">
            <h3>Engineering Execution Queue</h3>
            <span>{tasks.length}</span>
          </div>
          {tasks.length ? (
            <div className="ops-table-wrap">
              <table className="ops-table">
                <thead>
                  <tr>
                    <th>Task</th>
                    <th>Priority</th>
                    <th>Status</th>
                    <th>Domain</th>
                    <th>Owner</th>
                    <th>Blocker</th>
                  </tr>
                </thead>
                <tbody>
                  {tasks.map((task) => (
                    <tr key={task.id}>
                      <td>
                        <strong>{task.title}</strong>
                        <div className="table-subtext">{task.description || 'No description provided.'}</div>
                      </td>
                      <td><Badge value={task.priority} /></td>
                      <td><Badge value={task.status} /></td>
                      <td>{task.domain || 'SHARED'}</td>
                      <td>{task.assigned_owner || 'Unassigned'}</td>
                      <td>{task.blocked ? task.blocked_reason || 'Blocked' : 'Clear'}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : (
            <div className="empty-state"><strong>No engineering tasks</strong><p>Workflow rules or approved recommendations will populate this queue.</p></div>
          )}
        </section>
      ) : null}

      {tab === 'kpis' ? (
        <section className="panel wide-panel domain-panel">
          <div className="section-title-row">
            <h3>Technical KPI Ladder</h3>
            <span>{kpis.length}</span>
          </div>
          <div className="domain-card-grid two-column">
            {kpis.map((kpi) => {
              const progress = progressPercent(kpi.current_value, kpi.target_value)
              return (
                <article key={kpi.id} className="sub-card kpi-card">
                  <div className="list-card-top">
                    <strong>{labelize(kpi.kpi_name)}</strong>
                    <Badge value={kpi.status} />
                  </div>
                  <div className="metric-inline-row">
                    <span>Current</span>
                    <strong>{kpi.current_value ?? '—'} {kpi.unit || ''}</strong>
                  </div>
                  <div className="metric-inline-row">
                    <span>Target</span>
                    <strong>{kpi.target_value ?? '—'} {kpi.unit || ''}</strong>
                  </div>
                  <div className="progress-rail"><span style={{ width: `${progress}%` }} /></div>
                  <p className="muted">Owner {kpi.owner_role || 'CTO'}</p>
                </article>
              )
            })}
            {!kpis.length ? <div className="empty-state"><strong>No technical KPIs</strong><p>Add KPI mappings to make domain health measurable.</p></div> : null}
          </div>
        </section>
      ) : null}

      {tab === 'initiatives' ? (
        <section className="panel wide-panel domain-panel">
          <div className="section-title-row">
            <h3>Engineering Initiative Portfolio</h3>
            <span>{initiatives.length}</span>
          </div>
          <div className="domain-card-grid two-column">
            {initiatives.map((initiative) => (
              <article key={initiative.id} className="sub-card initiative-card">
                <div className="list-card-top">
                  <strong>{initiative.title}</strong>
                  <div className="pill-row">
                    <Badge value={initiative.priority} />
                    <Badge value={initiative.status} />
                    <Badge value={initiative.domain} />
                  </div>
                </div>
                <p>{initiative.summary || 'No initiative summary provided.'}</p>
                <div className="initiative-meta-grid">
                  <div>
                    <span className="field-label">Owner</span>
                    <p>{initiative.owner_role || 'CTO'}</p>
                  </div>
                  <div>
                    <span className="field-label">Approved By</span>
                    <p>{initiative.approved_by || '—'}</p>
                  </div>
                </div>
              </article>
            ))}
            {!initiatives.length ? <div className="empty-state"><strong>No engineering initiatives</strong><p>Approved CTO recommendations will surface here.</p></div> : null}
          </div>
        </section>
      ) : null}
    </div>
  )
}
