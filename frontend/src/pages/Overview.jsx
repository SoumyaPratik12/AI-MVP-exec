import { useEffect, useState } from 'react'
import { getDashboardOverview, listConnectors, listInitiatives, listRecommendations, listRuns } from '../api'
import { Badge, EmptyState, KeyActionCard, PageHeader, SectionCard, StatCard, formatDateTime, formatPercent, requiresApiKey } from '../components/executiveUi'

export default function Overview({ apiKey, actorName, actorRole, authConfig, refreshToken }) {
  const [overview, setOverview] = useState(null)
  const [runs, setRuns] = useState([])
  const [recommendations, setRecommendations] = useState([])
  const [initiatives, setInitiatives] = useState([])
  const [connectors, setConnectors] = useState([])
  const [error, setError] = useState('')
  const apiKeyMissing = authConfig && requiresApiKey(authConfig) && !String(apiKey || '').trim()

  useEffect(() => {
    let ignore = false

    async function load() {
      setError('')
      try {
        const connectorPromise = apiKeyMissing || !authConfig
          ? Promise.resolve([])
          : listConnectors(apiKey, actorName, actorRole).catch(() => [])

        const [overviewData, runList, recommendationList, initiativeList, connectorList] = await Promise.all([
          getDashboardOverview().catch(() => null),
          listRuns().catch(() => []),
          listRecommendations().catch(() => []),
          listInitiatives().catch(() => []),
          connectorPromise,
        ])
        if (ignore) return
        setOverview(overviewData)
        setRuns(runList)
        setRecommendations(recommendationList)
        setInitiatives(initiativeList)
        setConnectors(connectorList)
      } catch (err) {
        if (!ignore) setError(String(err.message || err))
      }
    }
    load()
    return () => { ignore = true }
  }, [apiKey, actorName, actorRole, authConfig, refreshToken, apiKeyMissing])

  const openRuns = runs.filter((run) => String(run.status || '').toUpperCase() === 'PENDING_CEO_APPROVAL')
  const executedRuns = runs.filter((run) => String(run.status || '').toUpperCase() === 'EXECUTED')
  const connectorRiskCount = connectors.filter((item) => Number(item.reliability_score || 0) < 0.8 || item.last_error).length
  const topRecommendations = recommendations.slice(0, 4)
  const activeInitiatives = initiatives.slice(0, 4)

  return (
    <div className="page-stack">
      <PageHeader
        eyebrow="Overview"
        title="Executive operating overview"
        summary="One place to see decision load, execution pressure, and system reliability before diving into CTO or CPO workflows."
      />

      {error ? <div className="error-banner">{error}</div> : null}

      <section className="stats-grid overview-stats">
        <StatCard label="Total Runs" value={overview?.total_runs ?? runs.length} />
        <StatCard label="Pending CEO Review" value={overview?.pending_runs ?? openRuns.length} />
        <StatCard label="Executed Runs" value={overview?.executed_runs ?? executedRuns.length} />
        <StatCard label="Active Initiatives" value={overview?.initiatives ?? initiatives.length} />
      </section>

      <section className="action-brief-grid">
        <KeyActionCard
          issue={openRuns[0] ? `Run #${openRuns[0].id} is awaiting CEO review.` : 'No run is currently waiting for CEO approval.'}
          impact={openRuns.length ? `${openRuns.length} run(s) are blocked from execution until an executive decision is made.` : 'The decision queue is clear and execution can continue.'}
          action={openRuns.length ? 'Open Runs and approve, reject, or override the next package.' : 'Monitor CTO and CPO dashboards for the next decision package.'}
          tone="warning"
        />
        <KeyActionCard
          issue={connectorRiskCount ? `${connectorRiskCount} connector(s) are degraded.` : 'Connector reliability is within expected range.'}
          impact={connectorRiskCount ? 'Poor ingestion quality can distort both executive and domain-level recommendations.' : 'Telemetry quality is strong enough for confident review.'}
          action={connectorRiskCount ? 'Open Connectors and resync or investigate failed sources.' : 'Keep connector checks on routine cadence.'}
          tone="system"
        />
      </section>

      <div className="two-column-layout">
        <SectionCard title="Decision queue" meta="Most recent runs needing attention">
          {runs.length ? (
            <div className="stack-sm">
              {runs.slice(0, 5).map((run) => (
                <article key={run.id} className="compact-row-card">
                  <div>
                    <strong>Run #{run.id}</strong>
                    <p className="muted">{run.source_type || 'default'} · {run.strategy_profile || 'balanced'}</p>
                  </div>
                  <Badge value={run.status} />
                </article>
              ))}
            </div>
          ) : <EmptyState title="No runs yet" body="Generate a mock run to seed the executive workflow." />}
        </SectionCard>

        <SectionCard title="Recommendation pressure" meta="Highest-priority items across the system">
          {topRecommendations.length ? (
            <div className="stack-sm">
              {topRecommendations.map((item) => (
                <article key={item.id} className="compact-row-card">
                  <div>
                    <strong>{item.title}</strong>
                    <p className="muted">{item.owner} · score {Number(item.total_score || 0).toFixed(2)}</p>
                  </div>
                  <Badge value={item.priority} />
                </article>
              ))}
            </div>
          ) : <EmptyState title="No recommendations" body="Generate a run to populate recommendation pressure." />}
        </SectionCard>
      </div>

      <div className="two-column-layout">
        <SectionCard title="Execution layer" meta="Initiatives already in motion">
          {activeInitiatives.length ? (
            <div className="stack-sm">
              {activeInitiatives.map((initiative) => (
                <article key={initiative.id} className="compact-row-card">
                  <div>
                    <strong>{initiative.title}</strong>
                    <p className="muted">{initiative.owner_role || 'Shared'} · approved by {initiative.approved_by || '—'}</p>
                  </div>
                  <Badge value={initiative.status} />
                </article>
              ))}
            </div>
          ) : <EmptyState title="No initiatives" body="Approved recommendations will surface in the shared execution layer." />}
        </SectionCard>

        <SectionCard title="System reliability" meta="Connector health across telemetry sources">
          {connectors.length ? (
            <div className="stack-sm">
              {connectors.slice(0, 4).map((connector) => (
                <article key={connector.id} className="compact-row-card">
                  <div>
                    <strong>{connector.display_name}</strong>
                    <p className="muted">Reliability {formatPercent(connector.reliability_score)} · Last sync {formatDateTime(connector.last_synced_at)}</p>
                  </div>
                  <Badge value={connector.status} />
                </article>
              ))}
            </div>
          ) : <EmptyState title="No connectors" body="Connector health will appear once backend sources are configured." />}
        </SectionCard>
      </div>
    </div>
  )
}
