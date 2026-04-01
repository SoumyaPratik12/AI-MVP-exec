import { useEffect, useState } from 'react'
import { approveRun, createMockRun, executeRun, getReports, getRun, listRuns, overrideRun, rejectRun } from '../../api'
import { AuthNotice, Badge, EmptyState, PageHeader, SectionCard, StatCard, getAuthNotice, requiresApiKey } from '../../components/executiveUi'

export default function Runs({ apiKey, actorName, actorRole, authConfig, refreshToken, onDataChanged }) {
  const [runs, setRuns] = useState([])
  const [selectedRun, setSelectedRun] = useState(null)
  const [reports, setReports] = useState(null)
  const [notes, setNotes] = useState('')
  const [overrideDecision, setOverrideDecision] = useState('')
  const [overridePriority, setOverridePriority] = useState('CTO')
  const [busy, setBusy] = useState(false)
  const [actionError, setActionError] = useState(null)

  async function load(targetRunId = null) {
    const runList = await listRuns().catch(() => [])
    setRuns(runList)
    const nextId = targetRunId || selectedRun?.id || runList[0]?.id
    if (nextId) {
      const detail = await getRun(nextId).catch(() => null)
      setSelectedRun(detail)
      if (detail?.id) {
        setReports(await getReports(detail.id).catch(() => null))
      }
    } else {
      setSelectedRun(null)
      setReports(null)
    }
  }

  useEffect(() => {
    load()
  }, [refreshToken])

  useEffect(() => {
    setActionError(null)
  }, [apiKey, actorName, actorRole])

  async function handleCreateRun() {
    setBusy(true)
    try {
      const result = await createMockRun(apiKey, actorName, actorRole)
      setActionError(null)
      await load(result?.run?.id)
      onDataChanged?.()
    } catch (error) {
      setActionError(error)
    } finally {
      setBusy(false)
    }
  }

  async function handleRunAction(action) {
    if (!selectedRun?.id) return
    setBusy(true)
    try {
      if (action === 'approve') await approveRun(selectedRun.id, apiKey, actorName, actorRole, notes)
      if (action === 'reject') await rejectRun(selectedRun.id, apiKey, actorName, actorRole, notes)
      if (action === 'execute') await executeRun(selectedRun.id, apiKey, actorName, actorRole, notes)
      if (action === 'override') await overrideRun(selectedRun.id, apiKey, actorName, actorRole, overrideDecision, overridePriority, notes)
      setActionError(null)
      await load(selectedRun.id)
      onDataChanged?.()
    } catch (error) {
      setActionError(error)
    } finally {
      setBusy(false)
    }
  }

  const actionNotice = getAuthNotice(authConfig, apiKey, actionError, 'run generation and approval actions')
  const actionBlocked = requiresApiKey(authConfig) && !String(apiKey || '').trim()

  return (
    <div className="page-stack">
      <PageHeader
        eyebrow="System"
        title="Runs"
        summary="System-level run management for generation, approval, override, execution, and report inspection."
        actions={<button onClick={handleCreateRun} disabled={busy || actionBlocked}>Generate Mock Run</button>}
      />

      {actionNotice ? <AuthNotice {...actionNotice} /> : null}

      <section className="stats-grid overview-stats">
        <StatCard label="Total Runs" value={runs.length} />
        <StatCard label="Pending CEO Review" value={runs.filter((item) => String(item.status || '').toUpperCase() === 'PENDING_CEO_APPROVAL').length} />
        <StatCard label="Executed" value={runs.filter((item) => String(item.status || '').toUpperCase() === 'EXECUTED').length} />
        <StatCard label="Selected Run" value={selectedRun?.id ? `#${selectedRun.id}` : '—'} />
      </section>

      <div className="two-column-layout">
        <SectionCard title="Run queue" meta="Most recent decision packages">
          {runs.length ? (
            <div className="stack-sm">
              {runs.map((run) => (
                <button key={run.id} className={`list-card ${selectedRun?.id === run.id ? 'selected' : ''}`} onClick={() => load(run.id)}>
                  <div className="list-card-top">
                    <strong>Run #{run.id}</strong>
                    <Badge value={run.status} />
                  </div>
                  <div className="list-card-meta">
                    <span>{run.source_type || 'default'}</span>
                    <span>{run.strategy_profile || 'balanced'}</span>
                  </div>
                </button>
              ))}
            </div>
          ) : <EmptyState title="No runs available" body="Generate a mock run to start the decision workflow." />}
        </SectionCard>

        <SectionCard title="Selected run" meta="Review and action the chosen package">
          {selectedRun ? (
            <div className="stack-md">
              <div className="panel inset-panel compact-panel">
                <div className="list-card-top">
                  <strong>Run #{selectedRun.id}</strong>
                  <Badge value={selectedRun.status} />
                </div>
                <p>{selectedRun.decision?.recommended_decision || 'Decision package loaded.'}</p>
              </div>
              {actionNotice ? <AuthNotice {...actionNotice} compact /> : null}
              <textarea rows="2" value={notes} onChange={(event) => setNotes(event.target.value)} placeholder="Approval or execution notes" />
              <textarea rows="3" value={overrideDecision} onChange={(event) => setOverrideDecision(event.target.value)} placeholder="Override decision" />
              <input value={overridePriority} onChange={(event) => setOverridePriority(event.target.value)} placeholder="CTO / CPO / BALANCED" />
              <div className="action-row compact">
                <button onClick={() => handleRunAction('approve')} disabled={busy || actionBlocked}>Approve</button>
                <button className="danger" onClick={() => handleRunAction('reject')} disabled={busy || actionBlocked}>Reject</button>
                <button className="warn" onClick={() => handleRunAction('override')} disabled={busy || actionBlocked || !overrideDecision}>Override</button>
                <button className="secondary" onClick={() => handleRunAction('execute')} disabled={busy || actionBlocked}>Execute</button>
              </div>
            </div>
          ) : <EmptyState title="No run selected" body="Choose a run from the queue to inspect and action it." />}
        </SectionCard>
      </div>

      <SectionCard title="Executive summary" meta="Current reports for the selected run">
        <pre>{reports ? JSON.stringify(reports.executive_summary || {}, null, 2) : 'No report selected yet.'}</pre>
      </SectionCard>
    </div>
  )
}
