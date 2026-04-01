import { useEffect, useState } from 'react'
import { getCpoCustomerInsights, getCpoDashboard, getCpoFeatures, getCpoRoadmap } from '../../api'
import { AuthNotice, Badge, EmptyState, KeyActionCard, PageHeader, SectionCard, StatCard, getAuthNotice, requiresApiKey } from '../../components/executiveUi'

export default function CPOHome({ apiKey, actorName, actorRole, authConfig, refreshToken }) {
  const [dashboard, setDashboard] = useState(null)
  const [roadmap, setRoadmap] = useState(null)
  const [features, setFeatures] = useState([])
  const [insights, setInsights] = useState(null)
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
      setRoadmap(null)
      setFeatures([])
      setInsights(null)
      setAuthError(null)
      return () => {
        ignore = true
      }
    }

    async function load() {
      try {
        const [dash, roadmapData, featureList, insightData] = await Promise.all([
          getCpoDashboard(apiKey, actorName, actorRole),
          getCpoRoadmap(apiKey, actorName, actorRole),
          getCpoFeatures(apiKey, actorName, actorRole),
          getCpoCustomerInsights(apiKey, actorName, actorRole),
        ])
        if (ignore) return
        setDashboard(dash)
        setRoadmap(roadmapData)
        setFeatures(featureList)
        setInsights(insightData)
        setAuthError(null)
      } catch (error) {
        if (ignore) return
        setDashboard(null)
        setRoadmap(null)
        setFeatures([])
        setInsights(null)
        setAuthError(error)
      }
    }
    load()
    return () => { ignore = true }
  }, [apiKey, actorName, actorRole, authConfig, refreshToken, apiKeyMissing])

  const authNotice = getAuthNotice(authConfig, apiKey, authError, 'CPO dashboard data')

  return (
    <div className="page-stack">
      <PageHeader
        eyebrow="CPO"
        title="CPO dashboard"
        summary="Product performance, customer signals, roadmap pressure, and adoption metrics in a minimal operating view."
      />

      {authNotice ? <AuthNotice {...authNotice} /> : (
        <>
          <section className="stats-grid overview-stats">
            <StatCard label="Product Health" value={dashboard?.product_health ? String(dashboard.product_health).toUpperCase() : '—'} />
            <StatCard label="Customer Friction" value={dashboard?.friction_signals_48h ?? insights?.friction_signal_count ?? 0} />
            <StatCard label="Expansion Signals" value={dashboard?.expansion_signals_48h ?? insights?.expansion_signal_count ?? 0} />
            <StatCard label="Feature KPIs" value={features.length} />
          </section>

          <section className="action-brief-grid">
            <KeyActionCard
              issue={insights?.top_friction_themes?.[0] || 'No dominant customer friction theme is currently elevated.'}
              impact={insights?.friction_signal_count ? `${insights.friction_signal_count} friction signal(s) are shaping product risk.` : 'Customer friction is not currently elevated.'}
              action={insights?.friction_signal_count ? 'Open Customers and review the top friction signals and themes.' : 'Keep roadmap priority focused on planned outcomes.'}
              tone="warning"
            />
            <KeyActionCard
              issue={roadmap?.now?.[0]?.title || 'No urgent roadmap item is currently highlighted.'}
              impact={roadmap?.total ? `${roadmap.total} initiative(s) are distributed across now, next, later, and backlog.` : 'No roadmap pressure is currently visible.'}
              action={roadmap?.total ? 'Open Roadmap and confirm sequencing against customer and revenue pressure.' : 'Seed the roadmap from approved recommendations.'}
              tone="system"
            />
          </section>

          <div className="two-column-layout">
            <SectionCard title="Customer signals" meta="Highest product pressure right now">
              {insights?.churn_risk_signals?.length || insights?.expansion_signals?.length ? (
                <div className="stack-sm">
                  {(insights.churn_risk_signals || []).slice(0, 2).map((item) => (
                    <article key={item.id} className="compact-row-card">
                      <div>
                        <strong>{item.entity_ref || 'Churn signal'}</strong>
                        <p className="muted">{item.summary}</p>
                      </div>
                      <Badge value={item.severity} />
                    </article>
                  ))}
                  {(insights.expansion_signals || []).slice(0, 2).map((item, index) => (
                    <article key={item.id || index} className="compact-row-card">
                      <div>
                        <strong>{item.entity_ref || 'Expansion signal'}</strong>
                        <p className="muted">{item.summary}</p>
                      </div>
                      <Badge value="opportunity" />
                    </article>
                  ))}
                </div>
              ) : <EmptyState title="No customer pressure" body="No product signal is currently elevated." />}
            </SectionCard>

            <SectionCard title="Feature adoption" meta="Key product measures">
              {features.length ? (
                <div className="stack-sm">
                  {features.slice(0, 4).map((feature) => (
                    <article key={feature.id} className="compact-row-card">
                      <div>
                        <strong>{feature.kpi_name}</strong>
                        <p className="muted">Current {feature.current_value ?? '—'} · Target {feature.target_value ?? '—'} {feature.unit || ''}</p>
                      </div>
                      <Badge value={feature.status} />
                    </article>
                  ))}
                </div>
              ) : <EmptyState title="No feature KPI data" body="Configure product KPI mappings to populate this view." />}
            </SectionCard>
          </div>

          <SectionCard title="Roadmap now" meta="Highest-priority product sequencing">
            {roadmap?.now?.length ? (
              <div className="stack-sm">
                {roadmap.now.slice(0, 4).map((item) => (
                  <article key={item.id} className="compact-row-card">
                    <div>
                      <strong>{item.title}</strong>
                      <p className="muted">{item.status || 'Planned'}</p>
                    </div>
                    <Badge value={item.priority} />
                  </article>
                ))}
              </div>
            ) : <EmptyState title="No roadmap items" body="The current roadmap queue is empty." />}
          </SectionCard>
        </>
      )}
    </div>
  )
}
