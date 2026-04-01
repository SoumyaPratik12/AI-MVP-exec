import { useEffect, useState } from 'react'
import { getCtoDashboard, getCtoIncidents, getCtoInfra, getCtoKpis, getCtoTasks } from '../../api'
import { AuthNotice, Badge, EmptyState, KeyActionCard, PageHeader, SectionCard, StatCard, getAuthNotice, requiresApiKey } from '../../components/executiveUi'

export default function CTOHome({ apiKey, actorName, actorRole, authConfig, refreshToken }) {
  const [dashboard, setDashboard] = useState(null)
  const [infra, setInfra] = useState(null)
  const [incidents, setIncidents] = useState([])
  const [tasks, setTasks] = useState([])
  const [kpis, setKpis] = useState([])
  const [authError, setAuthError] = useState(null)
  const apiKeyMissing = authConfig && requiresApiKey(authConfig) && !String(apiKey || '').trim()

  useEffect(() => {
    let ignore = false

    if (!authConfig) {
      return () => {
        ignore = true
      }
    }

    if (apiKeyMissing) {
      setDashboard(null)
      setInfra(null)
      setIncidents([])
      setTasks([])
      setKpis([])
      setAuthError(null)
      return () => {
        ignore = true
      }
    }

    async function load() {
      try {
        const [dash, infraData, incidentList, taskList, kpiList] = await Promise.all([
          getCtoDashboard(apiKey, actorName, actorRole),
          getCtoInfra(apiKey, actorName, actorRole),
          getCtoIncidents(apiKey, actorName, actorRole),
          getCtoTasks(apiKey, actorName, actorRole),
          getCtoKpis(apiKey, actorName, actorRole),
        ])
        if (ignore) return
        setDashboard(dash)
        setInfra(infraData)
        setIncidents(incidentList)
        setTasks(taskList)
        setKpis(kpiList)
        setAuthError(null)
      } catch (error) {
        if (ignore) return
        setDashboard(null)
        setInfra(null)
        setIncidents([])
        setTasks([])
        setKpis([])
        setAuthError(error)
      }
    }
    load()
    return () => { ignore = true }
  }, [apiKey, actorName, actorRole, authConfig, refreshToken, apiKeyMissing])

  const authNotice = getAuthNotice(authConfig, apiKey, authError, 'CTO dashboard data')
  const blockedTasks = tasks.filter((task) => task.blocked || String(task.status || '').toUpperCase() === 'BLOCKED').length

  return (
    <div className="page-stack">
      <PageHeader
        eyebrow="CTO"
        title="CTO dashboard"
        summary="Engineering health, incident pressure, task execution, and technical KPI drift in a compact operating view."
      />

      {authNotice ? <AuthNotice {...authNotice} /> : (
        <>
          <section className="stats-grid overview-stats">
            <StatCard label="Infra Risk" value={dashboard?.infra_risk_level ? String(dashboard.infra_risk_level).toUpperCase() : '—'} />
            <StatCard label="Open Incidents" value={dashboard?.open_incidents ?? incidents.length} />
            <StatCard label="Blocked Tasks" value={dashboard?.blocked_tasks ?? blockedTasks} />
            <StatCard label="KPIs Tracked" value={dashboard?.kpi_count ?? kpis.length} />
          </section>

          <section className="action-brief-grid">
            <KeyActionCard
              issue={incidents[0]?.summary || 'No active engineering incident is dominating the queue.'}
              impact={incidents.length ? `${incidents.length} incident signal(s) are competing for engineering attention.` : 'No recent incident load is impacting delivery.'}
              action={incidents.length ? 'Open Incidents and confirm severity, owner, and next response.' : 'Stay focused on execution and reliability improvements.'}
              tone="warning"
            />
            <KeyActionCard
              issue={infra?.recommendations?.[0] || 'Infrastructure posture is stable enough for normal execution.'}
              impact={blockedTasks ? `${blockedTasks} task(s) remain blocked and may slow technical delivery.` : 'No major engineering blockers are currently flagged.'}
              action={blockedTasks ? 'Open Engineering and clear blocked tasks first.' : 'Use Infrastructure to review preventive reliability actions.'}
              tone="system"
            />
          </section>

          <div className="two-column-layout">
            <SectionCard title="Active incidents" meta="Most recent engineering risk signals">
              {incidents.length ? (
                <div className="stack-sm">
                  {incidents.slice(0, 4).map((incident) => (
                    <article key={incident.id} className="compact-row-card">
                      <div>
                        <strong>{incident.entity_ref || incident.signal_type || `Signal ${incident.id}`}</strong>
                        <p className="muted">{incident.summary}</p>
                      </div>
                      <Badge value={incident.severity} />
                    </article>
                  ))}
                </div>
              ) : <EmptyState title="No incidents" body="No critical CTO incident signals were returned." />}
            </SectionCard>

            <SectionCard title="Engineering queue" meta="Tasks requiring delivery attention">
              {tasks.length ? (
                <div className="stack-sm">
                  {tasks.slice(0, 4).map((task) => (
                    <article key={task.id} className="compact-row-card">
                      <div>
                        <strong>{task.title}</strong>
                        <p className="muted">{task.assigned_owner || 'Unassigned'} · {task.domain || 'SHARED'}</p>
                      </div>
                      <div className="inline-badges"><Badge value={task.priority} /><Badge value={task.status} /></div>
                    </article>
                  ))}
                </div>
              ) : <EmptyState title="No tasks" body="No engineering tasks are active right now." />}
            </SectionCard>
          </div>

          <div className="two-column-layout">
            <SectionCard title="Infrastructure brief" meta="Recommended operational moves">
              {infra?.recommendations?.length ? (
                <div className="stack-sm">
                  {infra.recommendations.slice(0, 4).map((item, index) => (
                    <article key={`${item}-${index}`} className="mini-note-card">
                      <strong>Recommendation {index + 1}</strong>
                      <p>{item}</p>
                    </article>
                  ))}
                </div>
              ) : <EmptyState title="No infra brief" body="Infrastructure recommendations will appear when signals indicate risk." />}
            </SectionCard>

            <SectionCard title="Tech KPIs" meta="Current technical performance signals">
              {kpis.length ? (
                <div className="stack-sm">
                  {kpis.slice(0, 4).map((kpi) => (
                    <article key={kpi.id} className="compact-row-card">
                      <div>
                        <strong>{kpi.kpi_name}</strong>
                        <p className="muted">Current {kpi.current_value ?? '—'} · Target {kpi.target_value ?? '—'} {kpi.unit || ''}</p>
                      </div>
                      <Badge value={kpi.status} />
                    </article>
                  ))}
                </div>
              ) : <EmptyState title="No KPI data" body="Configure CTO KPIs to populate this view." />}
            </SectionCard>
          </div>
        </>
      )}
    </div>
  )
}
