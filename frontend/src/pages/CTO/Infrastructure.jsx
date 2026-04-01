import { useEffect, useState } from 'react'
import { getCtoInfra, listConnectors } from '../../api'
import { AuthNotice, Badge, EmptyState, PageHeader, SectionCard, StatCard, formatDateTime, formatPercent, getAuthNotice, requiresApiKey } from '../../components/executiveUi'

export default function Infrastructure({ apiKey, actorName, actorRole, authConfig, refreshToken }) {
  const [infra, setInfra] = useState(null)
  const [connectors, setConnectors] = useState([])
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
      setInfra(null)
      setConnectors([])
      setAuthError(null)
      return () => {
        ignore = true
      }
    }

    async function load() {
      try {
        const [infraData, connectorList] = await Promise.all([
          getCtoInfra(apiKey, actorName, actorRole),
          listConnectors(apiKey, actorName, actorRole),
        ])
        if (ignore) return
        setInfra(infraData)
        setConnectors(connectorList)
        setAuthError(null)
      } catch (error) {
        if (ignore) return
        setInfra(null)
        setConnectors([])
        setAuthError(error)
      }
    }
    load()
    return () => { ignore = true }
  }, [apiKey, actorName, actorRole, authConfig, refreshToken, apiKeyMissing])

  const authNotice = getAuthNotice(authConfig, apiKey, authError, 'infrastructure data')

  return (
    <div className="page-stack">
      <PageHeader eyebrow="CTO" title="Infrastructure" summary="Reliability posture, connector health, and recommended infra actions." />

      {authNotice ? <AuthNotice {...authNotice} /> : (
        <>
          <section className="stats-grid overview-stats">
            <StatCard label="Risk Level" value={infra?.risk_level ? String(infra.risk_level).toUpperCase() : '—'} />
            <StatCard label="Pipeline Failures" value={infra?.pipeline_failures_24h ?? '—'} />
            <StatCard label="Cost Anomalies" value={infra?.cost_anomalies_24h ?? '—'} />
            <StatCard label="Connectors" value={connectors.length} />
          </section>

          <SectionCard title="Infrastructure recommendations" meta="Actions derived from current CTO system posture">
            {infra?.recommendations?.length ? (
              <div className="stack-sm">
                {infra.recommendations.slice(0, 5).map((item, index) => (
                  <article key={`${item}-${index}`} className="mini-note-card">
                    <strong>Action {index + 1}</strong>
                    <p>{item}</p>
                  </article>
                ))}
              </div>
            ) : <EmptyState title="No infrastructure recommendations" body="No infra-level action items are currently returned." />}
          </SectionCard>

          <SectionCard title="Connector health" meta="Source reliability that influences engineering visibility">
            {connectors.length ? (
              <div className="stack-sm">
                {connectors.slice(0, 6).map((connector) => (
                  <article key={connector.id} className="compact-row-card">
                    <div>
                      <strong>{connector.display_name}</strong>
                      <p className="muted">Reliability {formatPercent(connector.reliability_score)} · Last sync {formatDateTime(connector.last_synced_at)}</p>
                    </div>
                    <div className="inline-badges"><Badge value={connector.status} /></div>
                  </article>
                ))}
              </div>
            ) : <EmptyState title="No connectors configured" body="Connector reliability will appear here once sources are enabled." />}
          </SectionCard>
        </>
      )}
    </div>
  )
}
