import { useEffect, useState } from 'react'
import { listOutcomes } from '../../api'
import { EmptyState, PageHeader, SectionCard, StatCard, formatDateTime } from '../../components/executiveUi'

export default function Outcomes({ refreshToken }) {
  const [outcomes, setOutcomes] = useState([])

  useEffect(() => {
    let ignore = false
    async function load() {
      const outcomeList = await listOutcomes().catch(() => [])
      if (!ignore) setOutcomes(outcomeList)
    }
    load()
    return () => { ignore = true }
  }, [refreshToken])

  return (
    <div className="page-stack">
      <PageHeader eyebrow="Shared" title="Outcomes" summary="Outcome tracking across initiatives so decisions are judged by results, not just approval status." />

      <section className="stats-grid overview-stats">
        <StatCard label="Outcome Records" value={outcomes.length} />
        <StatCard label="Improving" value={outcomes.filter((item) => String(item.status || '').toUpperCase() === 'IMPROVING').length} />
        <StatCard label="Tracking" value={outcomes.filter((item) => String(item.status || '').toUpperCase() === 'TRACKING').length} />
        <StatCard label="At Risk" value={outcomes.filter((item) => String(item.status || '').toUpperCase() === 'AT_RISK').length} />
      </section>

      <SectionCard title="Outcome ledger" meta="Most recent initiative impact signals">
        {outcomes.length ? (
          <div className="stack-sm">
            {outcomes.map((outcome) => (
              <article key={outcome.id} className="outcome-panel">
                <div className="section-title-row">
                  <div>
                    <strong>{outcome.metric_name}</strong>
                    <p className="muted">Initiative #{outcome.initiative_id} · Recorded {formatDateTime(outcome.recorded_at)}</p>
                  </div>
                </div>
                <div className="initiative-detail-grid">
                  <div><span className="field-label">Baseline</span><p>{outcome.baseline_value ?? '—'} {outcome.unit || ''}</p></div>
                  <div><span className="field-label">Current</span><p>{outcome.current_value ?? '—'} {outcome.unit || ''}</p></div>
                  <div><span className="field-label">Target</span><p>{outcome.target_value ?? '—'} {outcome.unit || ''}</p></div>
                  <div><span className="field-label">Status</span><p>{outcome.status || 'tracking'}</p></div>
                </div>
              </article>
            ))}
          </div>
        ) : <EmptyState title="No outcomes yet" body="Attach an outcome to an initiative to start the learning loop." />}
      </SectionCard>
    </div>
  )
}

