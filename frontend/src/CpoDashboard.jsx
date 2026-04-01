import { useEffect, useState } from 'react'
import {
  getCpoCustomerInsights,
  getCpoDashboard,
  getCpoFeatures,
  getCpoInitiatives,
  getCpoKpis,
  getCpoRoadmap,
  getCpoTasks,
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

function RoadmapBucket({ title, items, tone }) {
  return (
    <div className="roadmap-column" style={{ '--accent-tone': tone }}>
      <div className="roadmap-column-header">
        <h4>{title}</h4>
        <span>{items.length}</span>
      </div>
      <div className="stack-sm">
        {items.map((item) => (
          <article key={item.id} className="sub-card roadmap-ticket">
            <div className="list-card-top">
              <strong>{item.title}</strong>
              <Badge value={item.priority} />
            </div>
            <p className="muted">{labelize(item.status)}</p>
          </article>
        ))}
        {!items.length ? <div className="empty-state"><strong>Nothing queued</strong><p>No initiatives are in this roadmap bucket.</p></div> : null}
      </div>
    </div>
  )
}

export default function CpoDashboard({ apiKey, actorName, actorRole }) {
  const [dashboard, setDashboard] = useState(null)
  const [roadmap, setRoadmap] = useState(null)
  const [features, setFeatures] = useState([])
  const [insights, setInsights] = useState(null)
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
      const [dash, roadmapData, featureList, insightData, taskList, kpiList, initiativeList] = await Promise.all([
        getCpoDashboard(apiKey, actorName, actorRole).catch(() => null),
        getCpoRoadmap(apiKey, actorName, actorRole).catch(() => null),
        getCpoFeatures(apiKey, actorName, actorRole).catch(() => []),
        getCpoCustomerInsights(apiKey, actorName, actorRole).catch(() => null),
        getCpoTasks(apiKey, actorName, actorRole).catch(() => []),
        getCpoKpis(apiKey, actorName, actorRole).catch(() => []),
        getCpoInitiatives(apiKey, actorName, actorRole).catch(() => []),
      ])
      setDashboard(dash)
      setRoadmap(roadmapData)
      setFeatures(featureList)
      setInsights(insightData)
      setTasks(taskList)
      setKpis(kpiList)
      setInitiatives(initiativeList)
    } catch (err) {
      setError(String(err.message || err))
    } finally {
      setBusy(false)
    }
  }

  const tabs = ['overview', 'roadmap', 'features', 'customer', 'tasks', 'kpis', 'initiatives']
  const signalSummary = Object.entries(dashboard?.signal_summary || {})
  const frictionThemes = insights?.top_friction_themes || []

  return (
    <div className="domain-page">
      <div className="domain-header cpo-header">
        <div>
          <p className="eyebrow">CPO Operating Layer</p>
          <h2>Product Decision Studio</h2>
          <p className="muted">Customer friction, expansion signals, roadmap pressure, and product KPI movement arranged for actual operating decisions.</p>
        </div>
        <div className="domain-header-actions">
          <div className="pill-row">
            <Badge value={dashboard?.product_health || 'monitoring'} />
            <Badge value={`${features.length} features`} />
            <Badge value={`${tasks.length} tasks`} />
          </div>
          <button className="secondary" onClick={load} disabled={busy}>Refresh</button>
        </div>
      </div>

      {error ? <div className="error-banner">{error}</div> : null}

      {dashboard ? (
        <div className="metric-banner">
          <MetricTile label="Product Health" value={labelize(dashboard.product_health || 'monitoring')} hint="current posture" />
          <MetricTile label="Churn Signals" value={dashboard.churn_signals_48h} hint="last 48h" />
          <MetricTile label="Friction Signals" value={dashboard.friction_signals_48h} hint="last 48h" />
          <MetricTile label="Expansion Signals" value={dashboard.expansion_signals_48h} hint="last 48h" />
          <MetricTile label="Open Tasks" value={dashboard.open_tasks} hint="CPO + shared" />
          <MetricTile label="Blocked Tasks" value={dashboard.blocked_tasks} hint="execution friction" />
          <MetricTile label="Active Initiatives" value={dashboard.active_initiatives} hint="roadmap in motion" />
          <MetricTile label="KPIs Tracked" value={dashboard.kpi_count} hint="product system" />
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
              <div className="empty-state"><strong>No signal summary</strong><p>Connector ingestion will populate the current product pulse.</p></div>
            )}
          </section>

          <section className="panel domain-panel">
            <div className="section-title-row">
              <h3>Customer Pressure</h3>
              <Badge value={dashboard?.product_health || 'monitoring'} />
            </div>
            <div className="domain-note-stack">
              <div className="domain-note-card emphasis">
                <span className="field-label">Top friction theme</span>
                <p>{frictionThemes[0] || 'No dominant friction theme detected yet.'}</p>
              </div>
              <div className="domain-note-card">
                <span className="field-label">Highest pressure signal</span>
                <p>{insights?.churn_risk_signals?.[0]?.summary || 'No churn-risk signal is currently elevated.'}</p>
              </div>
              <div className="domain-note-card">
                <span className="field-label">Expansion opportunity</span>
                <p>{insights?.expansion_signals?.[0]?.summary || 'No current expansion opportunity is highlighted.'}</p>
              </div>
            </div>
          </section>

          <section className="panel wide-panel domain-panel">
            <div className="section-title-row">
              <h3>Roadmap Snapshot</h3>
              <span>{roadmap?.total || 0} initiatives</span>
            </div>
            <div className="roadmap-grid">
              <RoadmapBucket title="Now" items={roadmap?.now || []} tone="#b91c1c" />
              <RoadmapBucket title="Next" items={roadmap?.next || []} tone="#d97706" />
              <RoadmapBucket title="Later" items={roadmap?.later || []} tone="#2563eb" />
              <RoadmapBucket title="Backlog" items={roadmap?.backlog || []} tone="#475569" />
            </div>
          </section>
        </div>
      ) : null}

      {tab === 'roadmap' ? (
        <section className="panel wide-panel domain-panel">
          <div className="section-title-row">
            <h3>Roadmap Board</h3>
            <span>{roadmap?.total || 0} initiatives</span>
          </div>
          <div className="roadmap-grid">
            <RoadmapBucket title="Now" items={roadmap?.now || []} tone="#b91c1c" />
            <RoadmapBucket title="Next" items={roadmap?.next || []} tone="#d97706" />
            <RoadmapBucket title="Later" items={roadmap?.later || []} tone="#2563eb" />
            <RoadmapBucket title="Backlog" items={roadmap?.backlog || []} tone="#475569" />
          </div>
        </section>
      ) : null}

      {tab === 'features' ? (
        <section className="panel wide-panel domain-panel">
          <div className="section-title-row">
            <h3>Feature KPI Board</h3>
            <span>{features.length}</span>
          </div>
          <div className="domain-card-grid two-column">
            {features.map((feature) => {
              const progress = progressPercent(feature.current_value, feature.target_value)
              return (
                <article key={feature.id} className="sub-card kpi-card">
                  <div className="list-card-top">
                    <strong>{labelize(feature.kpi_name)}</strong>
                    <Badge value={feature.status} />
                  </div>
                  <div className="metric-inline-row">
                    <span>Current</span>
                    <strong>{feature.current_value ?? '—'} {feature.unit || ''}</strong>
                  </div>
                  <div className="metric-inline-row">
                    <span>Target</span>
                    <strong>{feature.target_value ?? '—'} {feature.unit || ''}</strong>
                  </div>
                  <div className="progress-rail"><span style={{ width: `${progress}%` }} /></div>
                </article>
              )
            })}
            {!features.length ? <div className="empty-state"><strong>No feature KPIs</strong><p>Configure feature KPIs in admin mappings to populate this board.</p></div> : null}
          </div>
        </section>
      ) : null}

      {tab === 'customer' ? (
        <section className="panel wide-panel domain-panel">
          <div className="section-title-row">
            <h3>Customer Insight Ledger</h3>
            <span>{frictionThemes.length} top themes</span>
          </div>
          <div className="metric-banner compact-metric-banner">
            <MetricTile label="Churn Risk" value={insights?.churn_risk_count ?? '—'} />
            <MetricTile label="Expansion" value={insights?.expansion_signal_count ?? '—'} />
            <MetricTile label="Friction" value={insights?.friction_signal_count ?? '—'} />
          </div>
          {frictionThemes.length ? <div className="pill-row domain-pill-cloud">{frictionThemes.map((theme) => <Badge key={theme} value={theme} />)}</div> : null}
          <div className="domain-card-grid two-column">
            <div className="sub-card">
              <div className="section-title-row"><h4>Churn Risk Signals</h4><span>{insights?.churn_risk_signals?.length || 0}</span></div>
              <div className="stack-sm">
                {(insights?.churn_risk_signals || []).map((signal) => (
                  <div key={signal.id} className="domain-note-card">
                    <div className="list-card-top">
                      <strong>{signal.entity_ref || 'Signal'}</strong>
                      <Badge value={signal.severity} />
                    </div>
                    <p>{signal.summary}</p>
                    <p className="muted">{formatTime(signal.created_at)}</p>
                  </div>
                ))}
                {!insights?.churn_risk_signals?.length ? <div className="empty-state"><strong>No churn alerts</strong><p>No churn-risk items are active right now.</p></div> : null}
              </div>
            </div>
            <div className="sub-card">
              <div className="section-title-row"><h4>Expansion Signals</h4><span>{insights?.expansion_signals?.length || 0}</span></div>
              <div className="stack-sm">
                {(insights?.expansion_signals || []).map((signal, index) => (
                  <div key={signal.id || index} className="domain-note-card">
                    <strong>{signal.entity_ref || 'Opportunity'}</strong>
                    <p>{signal.summary}</p>
                  </div>
                ))}
                {!insights?.expansion_signals?.length ? <div className="empty-state"><strong>No expansion signals</strong><p>No current product expansion signal is highlighted.</p></div> : null}
              </div>
            </div>
          </div>
        </section>
      ) : null}

      {tab === 'tasks' ? (
        <section className="panel wide-panel domain-panel">
          <div className="section-title-row">
            <h3>Product Execution Queue</h3>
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
            <div className="empty-state"><strong>No product tasks</strong><p>Workflow rules or approved product recommendations will populate this queue.</p></div>
          )}
        </section>
      ) : null}

      {tab === 'kpis' ? (
        <section className="panel wide-panel domain-panel">
          <div className="section-title-row">
            <h3>Product KPI Ladder</h3>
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
                  <p className="muted">Owner {kpi.owner_role || 'CPO'}</p>
                </article>
              )
            })}
            {!kpis.length ? <div className="empty-state"><strong>No product KPIs</strong><p>Add KPI mappings to make product outcomes measurable.</p></div> : null}
          </div>
        </section>
      ) : null}

      {tab === 'initiatives' ? (
        <section className="panel wide-panel domain-panel">
          <div className="section-title-row">
            <h3>Product Initiative Portfolio</h3>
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
                    <p>{initiative.owner_role || 'CPO'}</p>
                  </div>
                  <div>
                    <span className="field-label">Approved By</span>
                    <p>{initiative.approved_by || '—'}</p>
                  </div>
                </div>
              </article>
            ))}
            {!initiatives.length ? <div className="empty-state"><strong>No product initiatives</strong><p>Approved product recommendations will surface here.</p></div> : null}
          </div>
        </section>
      ) : null}
    </div>
  )
}
