import { useState } from 'react'
import { createWorkflowRule, disableWorkflowRule, updateWorkflowRule } from './api'
import { Badge, ConfirmDialog, EmptyState, ErrorBanner, FieldLabel, labelize } from './adminShared'

const TRIGGER_TYPES = ['kpi_breach', 'incident', 'ticket_spike', 'deployment_failure', 'cost_anomaly', 'security_alert', 'manual']
const EMPTY_FORM = { name: '', trigger_type: 'kpi_breach', condition: '{}', action: '{}', schedule_interval_minutes: 60 }

function JsonField({ label, value, onChange, error }) {
  return (
    <div>
      <FieldLabel>{label}</FieldLabel>
      <textarea rows={3} value={value} onChange={e => onChange(e.target.value)} placeholder='{"key": "value"}' className={error ? 'input-error' : ''} />
      {error && <span className="field-error">{error}</span>}
    </div>
  )
}

function parseJson(str) {
  try { return { value: JSON.parse(str), error: null } }
  catch { return { value: null, error: 'Invalid JSON.' } }
}

export default function WorkflowRulesPage({ rules, onRefresh, apiKey, actorName, actorRole }) {
  const [form, setForm] = useState(EMPTY_FORM)
  const [editId, setEditId] = useState(null)
  const [editForm, setEditForm] = useState({})
  const [confirmDisable, setConfirmDisable] = useState(null)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const [fieldErrors, setFieldErrors] = useState({})

  function validate(f) {
    const errs = {}
    if (!f.name?.trim()) errs.name = 'Name is required.'
    const cond = parseJson(f.condition ?? '{}')
    const act = parseJson(f.action ?? '{}')
    if (cond.error) errs.condition = cond.error
    if (act.error) errs.action = act.error
    return errs
  }

  async function handleCreate(e) {
    e.preventDefault()
    const errs = validate(form)
    if (Object.keys(errs).length) { setFieldErrors(errs); return }
    setFieldErrors({})
    setBusy(true); setError('')
    try {
      await createWorkflowRule(apiKey, actorName, actorRole, {
        name: form.name,
        trigger_type: form.trigger_type,
        condition: JSON.parse(form.condition || '{}'),
        action: JSON.parse(form.action || '{}'),
        schedule_interval_minutes: Number(form.schedule_interval_minutes),
      })
      setForm(EMPTY_FORM)
      await onRefresh()
    } catch (err) { setError(String(err.message || err)) }
    finally { setBusy(false) }
  }

  async function handleUpdate(e) {
    e.preventDefault()
    const errs = {}
    const cond = parseJson(editForm.condition ?? '{}')
    const act = parseJson(editForm.action ?? '{}')
    if (cond.error) errs.condition = cond.error
    if (act.error) errs.action = act.error
    if (Object.keys(errs).length) { setFieldErrors(errs); return }
    setFieldErrors({})
    setBusy(true); setError('')
    try {
      await updateWorkflowRule(editId, apiKey, actorName, actorRole, {
        name: editForm.name,
        trigger_type: editForm.trigger_type,
        condition: JSON.parse(editForm.condition || '{}'),
        action: JSON.parse(editForm.action || '{}'),
        enabled: editForm.enabled,
        schedule_interval_minutes: Number(editForm.schedule_interval_minutes),
      })
      setEditId(null)
      await onRefresh()
    } catch (err) { setError(String(err.message || err)) }
    finally { setBusy(false) }
  }

  async function handleDisable() {
    setBusy(true); setError('')
    try {
      await disableWorkflowRule(confirmDisable, apiKey, actorName, actorRole)
      setConfirmDisable(null)
      await onRefresh()
    } catch (err) { setError(String(err.message || err)) }
    finally { setBusy(false) }
  }

  function startEdit(rule) {
    setEditId(rule.id)
    setEditForm({
      name: rule.name,
      trigger_type: rule.trigger_type,
      condition: JSON.stringify(rule.condition, null, 2),
      action: JSON.stringify(rule.action, null, 2),
      enabled: rule.enabled,
      schedule_interval_minutes: rule.schedule_interval_minutes,
    })
    setFieldErrors({})
  }

  return (
    <section className="panel wide-panel">
      <div className="section-title-row">
        <h2>Workflow Rules</h2>
        <span>{rules.length} rules · {rules.filter(r => r.enabled).length} enabled</span>
      </div>
      <ErrorBanner error={error} />

      <form onSubmit={handleCreate} className="admin-form bordered-form">
        <h3>New Rule</h3>
        <div className="admin-form-grid">
          <div>
            <FieldLabel>Name *</FieldLabel>
            <input value={form.name} onChange={e => setForm(f => ({ ...f, name: e.target.value }))} placeholder="Rule name" className={fieldErrors.name ? 'input-error' : ''} />
            {fieldErrors.name && <span className="field-error">{fieldErrors.name}</span>}
          </div>
          <div>
            <FieldLabel>Trigger Type</FieldLabel>
            <select value={form.trigger_type} onChange={e => setForm(f => ({ ...f, trigger_type: e.target.value }))}>
              {TRIGGER_TYPES.map(t => <option key={t}>{t}</option>)}
            </select>
          </div>
          <div>
            <FieldLabel>Schedule (minutes)</FieldLabel>
            <input type="number" min={1} value={form.schedule_interval_minutes} onChange={e => setForm(f => ({ ...f, schedule_interval_minutes: e.target.value }))} />
          </div>
        </div>
        <div className="admin-form-grid two-col">
          <JsonField label="Condition JSON" value={form.condition} onChange={v => setForm(f => ({ ...f, condition: v }))} error={fieldErrors.condition} />
          <JsonField label="Action JSON" value={form.action} onChange={v => setForm(f => ({ ...f, action: v }))} error={fieldErrors.action} />
        </div>
        <button type="submit" disabled={busy || !form.name.trim()}>Create Rule</button>
      </form>

      {rules.length === 0 && <EmptyState title="No workflow rules" body="Define trigger-based automation rules to route actions and alerts." />}

      <div className="admin-card-list">
        {rules.map(rule => (
          <article key={rule.id} className={`admin-card ${!rule.enabled ? 'admin-card-archived' : ''}`}>
            <div className="admin-card-header">
              <div>
                <strong>{rule.name}</strong>
                <span className="admin-meta">{labelize(rule.trigger_type)} · every {rule.schedule_interval_minutes}m</span>
              </div>
              <div className="pill-row">
                <Badge value={rule.enabled ? 'enabled' : 'disabled'} />
                <button className="secondary btn-sm" onClick={() => startEdit(rule)}>Edit</button>
                {rule.enabled && <button className="danger btn-sm" onClick={() => setConfirmDisable(rule.id)}>Disable</button>}
              </div>
            </div>

            <div className="admin-json-preview">
              <span className="field-label">Condition</span>
              <pre>{JSON.stringify(rule.condition, null, 2)}</pre>
              <span className="field-label">Action</span>
              <pre>{JSON.stringify(rule.action, null, 2)}</pre>
            </div>

            {editId === rule.id && (
              <form onSubmit={handleUpdate} className="admin-inline-form stack-md">
                <div className="admin-form-grid">
                  <div>
                    <FieldLabel>Name</FieldLabel>
                    <input value={editForm.name || ''} onChange={e => setEditForm(f => ({ ...f, name: e.target.value }))} />
                  </div>
                  <div>
                    <FieldLabel>Trigger Type</FieldLabel>
                    <select value={editForm.trigger_type || 'kpi_breach'} onChange={e => setEditForm(f => ({ ...f, trigger_type: e.target.value }))}>
                      {TRIGGER_TYPES.map(t => <option key={t}>{t}</option>)}
                    </select>
                  </div>
                  <div>
                    <FieldLabel>Schedule (minutes)</FieldLabel>
                    <input type="number" min={1} value={editForm.schedule_interval_minutes || 60} onChange={e => setEditForm(f => ({ ...f, schedule_interval_minutes: e.target.value }))} />
                  </div>
                  <div className="toggle-row">
                    <FieldLabel>Enabled</FieldLabel>
                    <input type="checkbox" checked={!!editForm.enabled} onChange={e => setEditForm(f => ({ ...f, enabled: e.target.checked }))} />
                  </div>
                </div>
                <div className="admin-form-grid two-col">
                  <JsonField label="Condition JSON" value={editForm.condition || '{}'} onChange={v => setEditForm(f => ({ ...f, condition: v }))} error={fieldErrors.condition} />
                  <JsonField label="Action JSON" value={editForm.action || '{}'} onChange={v => setEditForm(f => ({ ...f, action: v }))} error={fieldErrors.action} />
                </div>
                <div className="pill-row">
                  <button type="submit" disabled={busy}>Save</button>
                  <button type="button" className="secondary" onClick={() => setEditId(null)}>Cancel</button>
                </div>
              </form>
            )}
          </article>
        ))}
      </div>

      {confirmDisable && <ConfirmDialog message="Disable this rule? It will stop triggering until re-enabled." onConfirm={handleDisable} onCancel={() => setConfirmDisable(null)} busy={busy} />}
    </section>
  )
}
