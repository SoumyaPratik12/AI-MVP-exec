import { useEffect, useState } from 'react'
import { createOutcome, listInitiatives, listOutcomes, listRequirements, updateInitiativeStatus } from '../../api'
import { AuthNotice, Badge, EmptyState, PageHeader, SectionCard, StatCard, getAuthNotice, requiresApiKey } from '../../components/executiveUi'

const emptyOutcome = { metric_name: '', baseline_value: '', current_value: '', target_value: '', unit: '', status: 'tracking', notes: '' }

export default function Initiatives({ apiKey, actorName, actorRole, authConfig, refreshToken }) {
  const [initiatives, setInitiatives] = useState([])
  const [requirements, setRequirements] = useState([])
  const [outcomes, setOutcomes] = useState([])
  const [selectedInitiativeId, setSelectedInitiativeId] = useState(null)
  const [form, setForm] = useState(emptyOutcome)
  const [busy, setBusy] = useState(false)
  const [actionError, setActionError] = useState(null)

  async function load() {
    const [initiativeList, requirementList, outcomeList] = await Promise.all([
      listInitiatives().catch(() => []),
      listRequirements().catch(() => []),
      listOutcomes().catch(() => []),
    ])
    setInitiatives(initiativeList)
    setRequirements(requirementList)
    setOutcomes(outcomeList)
  }

  useEffect(() => {
    load()
  }, [refreshToken])

  useEffect(() => {
    setActionError(null)
  }, [apiKey, actorName, actorRole])

  async function handleStatus(id, status) {
    setBusy(true)
    try {
      await updateInitiativeStatus(id, apiKey, actorName, actorRole, status, '')
      setActionError(null)
      await load()
    } catch (error) {
      setActionError(error)
    } finally {
      setBusy(false)
    }
  }

  async function handleOutcomeSubmit(event) {
    event.preventDefault()
    if (!selectedInitiativeId) return
    setBusy(true)
    try {
      await createOutcome(selectedInitiativeId, apiKey, actorName, actorRole, {
        ...form,
        baseline_value: form.baseline_value === '' ? null : Number(form.baseline_value),
        current_value: form.current_value === '' ? null : Number(form.current_value),
        target_value: form.target_value === '' ? null : Number(form.target_value),
      })
      setForm(emptyOutcome)
      setSelectedInitiativeId(null)
      setActionError(null)
      await load()
    } catch (error) {
      setActionError(error)
    } finally {
      setBusy(false)
    }
  }

  const actionNotice = getAuthNotice(authConfig, apiKey, actionError, 'initiative updates and outcome tracking')
  const actionBlocked = requiresApiKey(authConfig) && !String(apiKey || '').trim()

  return (
    <div className="page-stack">
      <PageHeader eyebrow="Shared" title="Initiatives" summary="Merged delivery view for approved work plus the requirements that justify each initiative." />

      {actionNotice ? <AuthNotice {...actionNotice} /> : null}

      <section className="stats-grid overview-stats">
        <StatCard label="Initiatives" value={initiatives.length} />
        <StatCard label="Requirements" value={requirements.length} />
        <StatCard label="Outcomes" value={outcomes.length} />
        <StatCard label="Blocked" value={initiatives.filter((item) => String(item.status || '').toUpperCase() === 'BLOCKED').length} />
      </section>

      <SectionCard title="Initiative tracker" meta="Requirements have been merged into the execution view">
        {initiatives.length ? (
          <div className="stack-md">
            {initiatives.slice(0, 6).map((initiative) => {
              const linkedRequirements = requirements.filter((item) => item.recommendation_id === initiative.recommendation_id)
              const linkedOutcome = outcomes.find((item) => item.initiative_id === initiative.id)
              return (
                <article key={initiative.id} className="initiative-panel">
                  <div className="section-title-row">
                    <div>
                      <strong>{initiative.title}</strong>
                      <p className="muted">{initiative.summary}</p>
                    </div>
                    <div className="inline-badges"><Badge value={initiative.priority} /><Badge value={initiative.status} /></div>
                  </div>
                  <div className="initiative-detail-grid">
                    <div>
                      <span className="field-label">Owner</span>
                      <p>{initiative.owner_role || 'Shared'}</p>
                    </div>
                    <div>
                      <span className="field-label">Requirements</span>
                      <p>{linkedRequirements.length ? linkedRequirements.map((item) => item.title).join(', ') : 'No linked requirement'}</p>
                    </div>
                    <div>
                      <span className="field-label">Latest Outcome</span>
                      <p>{linkedOutcome ? `${linkedOutcome.metric_name}: ${linkedOutcome.current_value ?? '—'} / ${linkedOutcome.target_value ?? '—'}` : 'No outcome yet'}</p>
                    </div>
                  </div>
                  <div className="action-row compact">
                    {['IN_PROGRESS', 'COMPLETED', 'BLOCKED'].map((status) => (
                      <button key={status} className="secondary" onClick={() => handleStatus(initiative.id, status)} disabled={busy || actionBlocked}>{status.replace('_', ' ')}</button>
                    ))}
                    <button onClick={() => setSelectedInitiativeId(initiative.id)} disabled={busy || actionBlocked}>Add Outcome</button>
                  </div>
                  {selectedInitiativeId === initiative.id ? (
                    actionNotice ? <AuthNotice {...actionNotice} compact /> : (
                      <form onSubmit={handleOutcomeSubmit} className="form-grid compact-form">
                        <input placeholder="Metric name" value={form.metric_name} onChange={(event) => setForm((value) => ({ ...value, metric_name: event.target.value }))} required />
                        <input placeholder="Baseline" type="number" value={form.baseline_value} onChange={(event) => setForm((value) => ({ ...value, baseline_value: event.target.value }))} />
                        <input placeholder="Current" type="number" value={form.current_value} onChange={(event) => setForm((value) => ({ ...value, current_value: event.target.value }))} />
                        <input placeholder="Target" type="number" value={form.target_value} onChange={(event) => setForm((value) => ({ ...value, target_value: event.target.value }))} />
                        <input placeholder="Unit" value={form.unit} onChange={(event) => setForm((value) => ({ ...value, unit: event.target.value }))} />
                        <button type="submit" disabled={busy || !form.metric_name}>Save Outcome</button>
                      </form>
                    )
                  ) : null}
                </article>
              )
            })}
          </div>
        ) : <EmptyState title="No initiatives in motion" body="Approved recommendations will surface here with linked requirements." />}
      </SectionCard>
    </div>
  )
}
