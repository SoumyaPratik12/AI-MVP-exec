import { useEffect, useState } from 'react'
import { getCtoKpis, getCtoTasks } from '../../api'
import { AuthNotice, Badge, EmptyState, PageHeader, SectionCard, StatCard, getAuthNotice, requiresApiKey } from '../../components/executiveUi'

export default function Engineering({ apiKey, actorName, actorRole, authConfig, refreshToken }) {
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
      setTasks([])
      setKpis([])
      setAuthError(null)
      return () => {
        ignore = true
      }
    }

    async function load() {
      try {
        const [taskList, kpiList] = await Promise.all([
          getCtoTasks(apiKey, actorName, actorRole),
          getCtoKpis(apiKey, actorName, actorRole),
        ])
        if (ignore) return
        setTasks(taskList)
        setKpis(kpiList)
        setAuthError(null)
      } catch (error) {
        if (ignore) return
        setTasks([])
        setKpis([])
        setAuthError(error)
      }
    }
    load()
    return () => { ignore = true }
  }, [apiKey, actorName, actorRole, authConfig, refreshToken, apiKeyMissing])

  const authNotice = getAuthNotice(authConfig, apiKey, authError, 'engineering data')
  const blockedTasks = tasks.filter((task) => task.blocked).length

  return (
    <div className="page-stack">
      <PageHeader eyebrow="CTO" title="Engineering" summary="Execution-focused engineering view for active work, blockers, and KPI movement." />

      {authNotice ? <AuthNotice {...authNotice} /> : (
        <>
          <section className="stats-grid overview-stats">
            <StatCard label="Open Tasks" value={tasks.length} />
            <StatCard label="Blocked Tasks" value={blockedTasks} />
            <StatCard label="KPIs" value={kpis.length} />
            <StatCard label="High Priority" value={tasks.filter((task) => ['P0', 'P1', 'HIGH'].includes(String(task.priority || '').toUpperCase())).length} />
          </section>

          <SectionCard title="Engineering tasks" meta="Issue, owner, and execution status">
            {tasks.length ? (
              <div className="stack-sm">
                {tasks.slice(0, 8).map((task) => (
                  <article key={task.id} className="compact-row-card">
                    <div>
                      <strong>{task.title}</strong>
                      <p className="muted">{task.assigned_owner || 'Unassigned'} · {task.description || 'No description provided.'}</p>
                    </div>
                    <div className="inline-badges"><Badge value={task.priority} /><Badge value={task.status} /></div>
                  </article>
                ))}
              </div>
            ) : <EmptyState title="No engineering work" body="The CTO task queue is currently empty." />}
          </SectionCard>

          <SectionCard title="Technical KPI watchlist" meta="Most important technical measures">
            {kpis.length ? (
              <div className="stack-sm">
                {kpis.slice(0, 5).map((kpi) => (
                  <article key={kpi.id} className="compact-row-card">
                    <div>
                      <strong>{kpi.kpi_name}</strong>
                      <p className="muted">Current {kpi.current_value ?? '—'} · Target {kpi.target_value ?? '—'} {kpi.unit || ''}</p>
                    </div>
                    <Badge value={kpi.status} />
                  </article>
                ))}
              </div>
            ) : <EmptyState title="No KPI watchlist" body="No CTO KPI mappings are available yet." />}
          </SectionCard>
        </>
      )}
    </div>
  )
}
