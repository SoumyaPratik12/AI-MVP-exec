import { useEffect, useMemo, useState } from 'react'
import { getCpoCustomerInsights, getCpoFeatures, getCpoKpis } from '../../api'
import { AuthNotice, Badge, EmptyState, PageHeader, SectionCard, StatCard, getAuthNotice, requiresApiKey } from '../../components/executiveUi'

export default function Revenue({ apiKey, actorName, actorRole, authConfig, refreshToken }) {
  const [kpis, setKpis] = useState([])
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
      setKpis([])
      setFeatures([])
      setInsights(null)
      setAuthError(null)
      return () => {
        ignore = true
      }
    }

    async function load() {
      try {
        const [kpiList, featureList, insightData] = await Promise.all([
          getCpoKpis(apiKey, actorName, actorRole),
          getCpoFeatures(apiKey, actorName, actorRole),
          getCpoCustomerInsights(apiKey, actorName, actorRole),
        ])
        if (ignore) return
        setKpis(kpiList)
        setFeatures(featureList)
        setInsights(insightData)
        setAuthError(null)
      } catch (error) {
        if (ignore) return
        setKpis([])
        setFeatures([])
        setInsights(null)
        setAuthError(error)
      }
    }
    load()
    return () => { ignore = true }
  }, [apiKey, actorName, actorRole, authConfig, refreshToken, apiKeyMissing])

  const revenueSignals = useMemo(() => {
    const pattern = /(revenue|arr|mrr|growth|retention|churn|expansion|conversion)/i
    return [...kpis, ...features].filter((item) => pattern.test(String(item.kpi_name || '')))
  }, [kpis, features])

  const authNotice = getAuthNotice(authConfig, apiKey, authError, 'revenue data')

  return (
    <div className="page-stack">
      <PageHeader eyebrow="CPO" title="Revenue" summary="Revenue-oriented product signals derived from KPI movement, retention pressure, and expansion indicators." />

      {authNotice ? <AuthNotice {...authNotice} /> : (
        <>
          <section className="stats-grid overview-stats">
            <StatCard label="Revenue KPIs" value={revenueSignals.length} />
            <StatCard label="Expansion Signals" value={insights?.expansion_signal_count ?? 0} />
            <StatCard label="Churn Risk" value={insights?.churn_risk_count ?? 0} />
            <StatCard label="Revenue Posture" value={revenueSignals.length ? 'Tracked' : 'Sparse'} />
          </section>

          <SectionCard title="Revenue KPI watchlist" meta="Derived from product KPIs and feature metrics">
            {revenueSignals.length ? (
              <div className="stack-sm">
                {revenueSignals.slice(0, 6).map((item, index) => (
                  <article key={`${item.id || item.kpi_name}-${index}`} className="compact-row-card">
                    <div>
                      <strong>{item.kpi_name}</strong>
                      <p className="muted">Current {item.current_value ?? '—'} · Target {item.target_value ?? '—'} {item.unit || ''}</p>
                    </div>
                    <Badge value={item.status} />
                  </article>
                ))}
              </div>
            ) : <EmptyState title="No revenue KPI mapping" body="No KPI currently looks revenue-oriented. Add revenue, retention, or expansion metrics to make this page useful." />}
          </SectionCard>

          <SectionCard title="Commercial pressure" meta="Customer-side signals affecting growth and retention">
            {insights?.churn_risk_signals?.length || insights?.expansion_signals?.length ? (
              <div className="stack-sm">
                {(insights.churn_risk_signals || []).slice(0, 3).map((item) => (
                  <article key={item.id} className="compact-row-card">
                    <div>
                      <strong>{item.entity_ref || 'Retention risk'}</strong>
                      <p className="muted">{item.summary}</p>
                    </div>
                    <Badge value={item.severity} />
                  </article>
                ))}
                {(insights.expansion_signals || []).slice(0, 3).map((item, index) => (
                  <article key={item.id || index} className="compact-row-card">
                    <div>
                      <strong>{item.entity_ref || 'Expansion signal'}</strong>
                      <p className="muted">{item.summary}</p>
                    </div>
                    <Badge value="opportunity" />
                  </article>
                ))}
              </div>
            ) : <EmptyState title="No commercial pressure" body="No growth or retention signal is active right now." />}
          </SectionCard>
        </>
      )}
    </div>
  )
}
