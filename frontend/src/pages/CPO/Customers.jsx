import { useEffect, useState } from 'react'
import { createMarketSignal, getCpoCustomerInsights, listMarketSignals } from '../../api'
import { AuthNotice, Badge, EmptyState, PageHeader, SectionCard, StatCard, formatDateTime, getAuthNotice, requiresApiKey } from '../../components/executiveUi'

const emptySignal = { source_type: 'competitor', title: '', summary: '', impact_level: 'medium' }

export default function Customers({ apiKey, actorName, actorRole, authConfig, refreshToken }) {
  const [insights, setInsights] = useState(null)
  const [marketSignals, setMarketSignals] = useState([])
  const [form, setForm] = useState(emptySignal)
  const [busy, setBusy] = useState(false)
  const [authError, setAuthError] = useState(null)
  const [actionError, setActionError] = useState(null)
  const apiKeyMissing = authConfig && requiresApiKey(authConfig) && !String(apiKey || '').trim()

  async function load() {
    const signalPromise = listMarketSignals().catch(() => [])

    if (!authConfig) return

    if (apiKeyMissing) {
      const signalList = await signalPromise
      setInsights(null)
      setMarketSignals(signalList)
      setAuthError(null)
      return
    }

    try {
      const [insightData, signalList] = await Promise.all([
        getCpoCustomerInsights(apiKey, actorName, actorRole),
        signalPromise,
      ])
      setInsights(insightData)
      setMarketSignals(signalList)
      setAuthError(null)
    } catch (error) {
      const signalList = await signalPromise
      setInsights(null)
      setMarketSignals(signalList)
      setAuthError(error)
    }
  }

  useEffect(() => {
    load()
  }, [apiKey, actorName, actorRole, authConfig, refreshToken, apiKeyMissing])

  useEffect(() => {
    setActionError(null)
  }, [apiKey, actorName, actorRole])

  async function handleSubmit(event) {
    event.preventDefault()
    setBusy(true)
    try {
      await createMarketSignal(apiKey, actorName, actorRole, form)
      setForm(emptySignal)
      setActionError(null)
      await load()
    } catch (error) {
      setActionError(error)
    } finally {
      setBusy(false)
    }
  }

  const insightsNotice = getAuthNotice(authConfig, apiKey, authError, 'customer insight data')
  const formNotice = getAuthNotice(authConfig, apiKey, actionError || authError, 'customer signal capture')

  return (
    <div className="page-stack">
      <PageHeader eyebrow="CPO" title="Customers" summary="Customer friction, churn risk, expansion signals, and market/customer notes in one page." />

      {insightsNotice ? <AuthNotice {...insightsNotice} /> : null}

      <section className="stats-grid overview-stats">
        <StatCard label="Friction Signals" value={insightsNotice ? 'Locked' : insights?.friction_signal_count ?? 0} />
        <StatCard label="Churn Risk" value={insightsNotice ? 'Locked' : insights?.churn_risk_count ?? 0} />
        <StatCard label="Expansion" value={insightsNotice ? 'Locked' : insights?.expansion_signal_count ?? 0} />
        <StatCard label="Market Signals" value={marketSignals.length} />
      </section>

      <div className="two-column-layout">
        <SectionCard title="Customer pressure" meta="Signals directly affecting product direction">
          {insightsNotice ? <AuthNotice {...insightsNotice} compact /> : (
            insights?.churn_risk_signals?.length || insights?.expansion_signals?.length ? (
              <div className="stack-sm">
                {(insights.churn_risk_signals || []).slice(0, 3).map((item) => (
                  <article key={item.id} className="compact-row-card">
                    <div>
                      <strong>{item.entity_ref || 'Churn risk'}</strong>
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
            ) : <EmptyState title="No customer pressure" body="No active customer signals are available right now." />
          )}
        </SectionCard>

        <SectionCard title="Market and customer notes" meta="Merged from the old market-signals page">
          {marketSignals.length ? (
            <div className="stack-sm">
              {marketSignals.slice(0, 5).map((signal) => (
                <article key={signal.id} className="compact-row-card">
                  <div>
                    <strong>{signal.title}</strong>
                    <p className="muted">{signal.summary} · {formatDateTime(signal.created_at)}</p>
                  </div>
                  <Badge value={signal.impact_level} />
                </article>
              ))}
            </div>
          ) : <EmptyState title="No market signals" body="Add one below when a customer or market event matters." />}
        </SectionCard>
      </div>

      <SectionCard title="Add customer or market signal" meta="Capture a new external or customer-facing signal">
        {formNotice ? <AuthNotice {...formNotice} compact /> : (
          <form onSubmit={handleSubmit} className="form-grid compact-form">
            <input value={form.source_type} onChange={(event) => setForm((value) => ({ ...value, source_type: event.target.value }))} placeholder="Source type" />
            <input value={form.title} onChange={(event) => setForm((value) => ({ ...value, title: event.target.value }))} placeholder="Title" required />
            <textarea rows="3" value={form.summary} onChange={(event) => setForm((value) => ({ ...value, summary: event.target.value }))} placeholder="Summary" required />
            <select value={form.impact_level} onChange={(event) => setForm((value) => ({ ...value, impact_level: event.target.value }))}>
              {['low', 'medium', 'high', 'critical'].map((level) => <option key={level}>{level}</option>)}
            </select>
            <button type="submit" disabled={busy || !form.title || !form.summary}>Save signal</button>
          </form>
        )}
      </SectionCard>
    </div>
  )
}
