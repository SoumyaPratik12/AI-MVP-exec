import { useEffect, useState } from 'react'
import { listConnectors, listIngestedSignals, syncConnector } from '../../api'
import { AuthNotice, Badge, EmptyState, PageHeader, SectionCard, StatCard, formatDateTime, formatPercent, getAuthNotice, requiresApiKey } from '../../components/executiveUi'

export default function Connectors({ apiKey, actorName, actorRole, authConfig, refreshToken, onDataChanged }) {
  const [connectors, setConnectors] = useState([])
  const [signals, setSignals] = useState([])
  const [busyConnector, setBusyConnector] = useState('')
  const [authError, setAuthError] = useState(null)
  const apiKeyMissing = authConfig && requiresApiKey(authConfig) && !String(apiKey || '').trim()

  async function load(connectorName = null) {
    if (!authConfig) return

    if (apiKeyMissing) {
      setConnectors([])
      setSignals([])
      setAuthError(null)
      return
    }

    try {
      const [connectorList, signalList] = await Promise.all([
        listConnectors(apiKey, actorName, actorRole),
        listIngestedSignals(apiKey, actorName, actorRole, connectorName ? { connectorName } : {}),
      ])
      setConnectors(connectorList)
      setSignals(signalList)
      setAuthError(null)
    } catch (error) {
      setConnectors([])
      setSignals([])
      setAuthError(error)
    }
  }

  useEffect(() => {
    load()
  }, [apiKey, actorName, actorRole, authConfig, refreshToken, apiKeyMissing])

  async function handleSync(name) {
    setBusyConnector(name)
    try {
      await syncConnector(name, apiKey, actorName, actorRole)
      await load(name)
      onDataChanged?.()
    } catch (error) {
      setAuthError(error)
    } finally {
      setBusyConnector('')
    }
  }

  const authNotice = getAuthNotice(authConfig, apiKey, authError, 'connector health and signal data')

  return (
    <div className="page-stack">
      <PageHeader eyebrow="System" title="Connectors" summary="System source health plus the latest ingested signals that feed executive decisions." />

      {authNotice ? <AuthNotice {...authNotice} /> : (
        <>
          <section className="stats-grid overview-stats">
            <StatCard label="Connectors" value={connectors.length} />
            <StatCard label="At Risk" value={connectors.filter((item) => Number(item.reliability_score || 0) < 0.8 || item.last_error).length} />
            <StatCard label="Configured" value={connectors.filter((item) => String(item.status || '').toUpperCase() === 'CONFIGURED').length} />
            <StatCard label="Signals Loaded" value={signals.length} />
          </section>

          <SectionCard title="Connector health" meta="Sync status and reliability">
            {connectors.length ? (
              <div className="stack-sm">
                {connectors.map((connector) => (
                  <article key={connector.id} className="compact-row-card">
                    <div>
                      <strong>{connector.display_name}</strong>
                      <p className="muted">Reliability {formatPercent(connector.reliability_score)} · Last sync {formatDateTime(connector.last_synced_at)}</p>
                    </div>
                    <div className="inline-badges">
                      <Badge value={connector.status} />
                      <button className="secondary btn-sm" onClick={() => handleSync(connector.name)} disabled={busyConnector === connector.name}>
                        {busyConnector === connector.name ? 'Syncing' : 'Sync'}
                      </button>
                    </div>
                  </article>
                ))}
              </div>
            ) : <EmptyState title="No connectors available" body="Connector health will appear here once sources are configured." />}
          </SectionCard>

          <SectionCard title="Recent ingested signals" meta="Signals captured from connector sources">
            {signals.length ? (
              <div className="stack-sm">
                {signals.slice(0, 8).map((signal) => (
                  <article key={signal.id} className="compact-row-card">
                    <div>
                      <strong>{signal.entity_ref || signal.signal_type || `Signal ${signal.id}`}</strong>
                      <p className="muted">{signal.connector_name || 'Connector'} · {signal.summary}</p>
                    </div>
                    <Badge value={signal.severity || signal.domain} />
                  </article>
                ))}
              </div>
            ) : <EmptyState title="No signals loaded" body="Run a connector sync to load recent telemetry signals." />}
          </SectionCard>
        </>
      )}
    </div>
  )
}
