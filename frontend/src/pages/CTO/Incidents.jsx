import { useEffect, useState } from 'react'
import { getCtoIncidents } from '../../api'
import { AuthNotice, Badge, EmptyState, PageHeader, SectionCard, StatCard, formatDateTime, getAuthNotice, requiresApiKey } from '../../components/executiveUi'

export default function Incidents({ apiKey, actorName, actorRole, authConfig, refreshToken }) {
  const [incidents, setIncidents] = useState([])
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
      setIncidents([])
      setAuthError(null)
      return () => {
        ignore = true
      }
    }

    async function load() {
      try {
        const data = await getCtoIncidents(apiKey, actorName, actorRole)
        if (!ignore) {
          setIncidents(data)
          setAuthError(null)
        }
      } catch (error) {
        if (!ignore) {
          setIncidents([])
          setAuthError(error)
        }
      }
    }
    load()
    return () => { ignore = true }
  }, [apiKey, actorName, actorRole, authConfig, refreshToken, apiKeyMissing])

  const authNotice = getAuthNotice(authConfig, apiKey, authError, 'incident data')

  return (
    <div className="page-stack">
      <PageHeader eyebrow="CTO" title="Incidents" summary="Current engineering incident pressure and recent operational signals." />

      {authNotice ? <AuthNotice {...authNotice} /> : (
        <>
          <section className="stats-grid overview-stats">
            <StatCard label="Total Incidents" value={incidents.length} />
            <StatCard label="Critical" value={incidents.filter((item) => String(item.severity || '').toUpperCase() === 'CRITICAL').length} />
            <StatCard label="High" value={incidents.filter((item) => String(item.severity || '').toUpperCase() === 'HIGH').length} />
            <StatCard label="Open Window" value="48h" />
          </section>

          <SectionCard title="Incident stream" meta="Most recent signals affecting the CTO domain">
            {incidents.length ? (
              <div className="stack-sm">
                {incidents.map((incident) => (
                  <article key={incident.id} className="incident-card">
                    <div className="section-title-row">
                      <div>
                        <strong>{incident.entity_ref || incident.signal_type || `Signal ${incident.id}`}</strong>
                        <p className="muted">{incident.connector_name || incident.connector || 'Connector'} · {formatDateTime(incident.created_at)}</p>
                      </div>
                      <Badge value={incident.severity} />
                    </div>
                    <p>{incident.summary}</p>
                  </article>
                ))}
              </div>
            ) : <EmptyState title="No incidents detected" body="No CTO incident records were returned for the current window." />}
          </SectionCard>
        </>
      )}
    </div>
  )
}
