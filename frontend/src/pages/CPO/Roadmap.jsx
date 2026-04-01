import { useEffect, useState } from 'react'
import { getCpoRoadmap, listInnovations } from '../../api'
import { AuthNotice, Badge, EmptyState, PageHeader, SectionCard, StatCard, getAuthNotice, requiresApiKey } from '../../components/executiveUi'

function RoadmapGroup({ title, items, authNotice }) {
  return (
    <div className="mini-column">
      <div className="section-title-row compact-row-heading">
        <h3>{title}</h3>
        <span>{authNotice ? '—' : items.length}</span>
      </div>
      {authNotice ? <AuthNotice {...authNotice} compact /> : (
        items.length ? (
          <div className="stack-sm">
            {items.slice(0, 4).map((item) => (
              <article key={item.id} className="compact-row-card">
                <div>
                  <strong>{item.title}</strong>
                  <p className="muted">{item.status || 'Planned'}</p>
                </div>
                <Badge value={item.priority} />
              </article>
            ))}
          </div>
        ) : <EmptyState title="Nothing here" body="No initiatives are in this bucket." />
      )}
    </div>
  )
}

export default function Roadmap({ apiKey, actorName, actorRole, authConfig, refreshToken }) {
  const [roadmap, setRoadmap] = useState(null)
  const [innovations, setInnovations] = useState([])
  const [authError, setAuthError] = useState(null)
  const apiKeyMissing = authConfig && requiresApiKey(authConfig) && !String(apiKey || '').trim()

  useEffect(() => {
    let ignore = false

    if (!authConfig) {
      return () => {
        ignore = true
      }
    }

    async function load() {
      const innovationPromise = listInnovations().catch(() => [])

      if (apiKeyMissing) {
        const innovationList = await innovationPromise
        if (ignore) return
        setRoadmap(null)
        setInnovations(innovationList)
        setAuthError(null)
        return
      }

      try {
        const [roadmapData, innovationList] = await Promise.all([
          getCpoRoadmap(apiKey, actorName, actorRole),
          innovationPromise,
        ])
        if (ignore) return
        setRoadmap(roadmapData)
        setInnovations(innovationList)
        setAuthError(null)
      } catch (error) {
        const innovationList = await innovationPromise
        if (ignore) return
        setRoadmap(null)
        setInnovations(innovationList)
        setAuthError(error)
      }
    }
    load()
    return () => { ignore = true }
  }, [apiKey, actorName, actorRole, authConfig, refreshToken, apiKeyMissing])

  const authNotice = getAuthNotice(authConfig, apiKey, authError, 'roadmap data')

  return (
    <div className="page-stack">
      <PageHeader eyebrow="CPO" title="Roadmap" summary="Product sequencing plus innovation signals that may deserve roadmap entry." />

      {authNotice ? <AuthNotice {...authNotice} /> : null}

      <section className="stats-grid overview-stats">
        <StatCard label="Total Items" value={authNotice ? 'Locked' : roadmap?.total ?? 0} />
        <StatCard label="Now" value={authNotice ? 'Locked' : roadmap?.now?.length ?? 0} />
        <StatCard label="Next" value={authNotice ? 'Locked' : roadmap?.next?.length ?? 0} />
        <StatCard label="Innovation Signals" value={innovations.length} />
      </section>

      <div className="four-column-layout">
        <RoadmapGroup title="Now" items={roadmap?.now || []} authNotice={authNotice} />
        <RoadmapGroup title="Next" items={roadmap?.next || []} authNotice={authNotice} />
        <RoadmapGroup title="Later" items={roadmap?.later || []} authNotice={authNotice} />
        <RoadmapGroup title="Backlog" items={roadmap?.backlog || []} authNotice={authNotice} />
      </div>

      <SectionCard title="Innovation candidates" meta="Moved from standalone innovation page into product roadmap context">
        {innovations.length ? (
          <div className="stack-sm">
            {innovations.slice(0, 5).map((innovation) => (
              <article key={innovation.id} className="compact-row-card">
                <div>
                  <strong>{innovation.title}</strong>
                  <p className="muted">{innovation.summary}</p>
                </div>
                <div className="inline-badges"><Badge value={innovation.priority} /><Badge value={innovation.status} /></div>
              </article>
            ))}
          </div>
        ) : <EmptyState title="No innovation candidates" body="No product innovation signal is currently active." />}
      </SectionCard>
    </div>
  )
}
