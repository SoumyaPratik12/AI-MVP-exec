import { useState } from 'react'
import { createOwnership, deleteOwnership, updateOwnership } from './api'
import { Badge, ConfirmDialog, EmptyState, ErrorBanner, FieldLabel, labelize } from './adminShared'

const EMPTY_FORM = { entity_type: 'initiative', entity_ref: '', team_id: '', owner_name: '', owner_role: 'MANAGER' }
const ENTITY_TYPES = ['initiative', 'service', 'product', 'kpi', 'domain']
const OWNER_ROLES = ['MANAGER', 'CTO', 'CPO', 'CEO', 'LEAD', 'ANALYST']

export default function OwnershipPage({ ownership, teams, onRefresh, apiKey, actorName, actorRole }) {
  const [form, setForm] = useState(EMPTY_FORM)
  const [editId, setEditId] = useState(null)
  const [editForm, setEditForm] = useState({})
  const [confirmDelete, setConfirmDelete] = useState(null)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const [fieldErrors, setFieldErrors] = useState({})

  function validate(f) {
    const errs = {}
    if (!f.entity_ref?.trim()) errs.entity_ref = 'Entity reference is required.'
    if (!f.owner_name?.trim()) errs.owner_name = 'Owner name is required.'
    return errs
  }

  async function handleCreate(e) {
    e.preventDefault()
    const errs = validate(form)
    if (Object.keys(errs).length) { setFieldErrors(errs); return }
    setFieldErrors({})
    setBusy(true); setError('')
    try {
      await createOwnership(apiKey, actorName, actorRole, {
        ...form,
        team_id: form.team_id ? Number(form.team_id) : null,
      })
      setForm(EMPTY_FORM)
      await onRefresh()
    } catch (err) { setError(String(err.message || err)) }
    finally { setBusy(false) }
  }

  async function handleUpdate(e) {
    e.preventDefault()
    setBusy(true); setError('')
    try {
      await updateOwnership(editId, apiKey, actorName, actorRole, {
        ...editForm,
        team_id: editForm.team_id ? Number(editForm.team_id) : null,
      })
      setEditId(null)
      await onRefresh()
    } catch (err) { setError(String(err.message || err)) }
    finally { setBusy(false) }
  }

  async function handleDelete() {
    setBusy(true); setError('')
    try {
      await deleteOwnership(confirmDelete, apiKey, actorName, actorRole)
      setConfirmDelete(null)
      await onRefresh()
    } catch (err) { setError(String(err.message || err)) }
    finally { setBusy(false) }
  }

  const teamOptions = teams.filter(t => t.is_active)

  return (
    <section className="panel wide-panel">
      <div className="section-title-row">
        <h2>Ownership</h2>
        <span>{ownership.length} records</span>
      </div>
      <ErrorBanner error={error} />

      <form onSubmit={handleCreate} className="admin-form bordered-form">
        <h3>New Ownership Record</h3>
        <div className="admin-form-grid">
          <div>
            <FieldLabel>Entity Type</FieldLabel>
            <select value={form.entity_type} onChange={e => setForm(f => ({ ...f, entity_type: e.target.value }))}>
              {ENTITY_TYPES.map(t => <option key={t}>{t}</option>)}
            </select>
          </div>
          <div>
            <FieldLabel>Entity Reference *</FieldLabel>
            <input value={form.entity_ref} onChange={e => setForm(f => ({ ...f, entity_ref: e.target.value }))} placeholder="e.g. onboarding-flow, payments-service" className={fieldErrors.entity_ref ? 'input-error' : ''} />
            {fieldErrors.entity_ref && <span className="field-error">{fieldErrors.entity_ref}</span>}
          </div>
          <div>
            <FieldLabel>Owner Name *</FieldLabel>
            <input value={form.owner_name} onChange={e => setForm(f => ({ ...f, owner_name: e.target.value }))} placeholder="Owner name" className={fieldErrors.owner_name ? 'input-error' : ''} />
            {fieldErrors.owner_name && <span className="field-error">{fieldErrors.owner_name}</span>}
          </div>
          <div>
            <FieldLabel>Owner Role</FieldLabel>
            <select value={form.owner_role} onChange={e => setForm(f => ({ ...f, owner_role: e.target.value }))}>
              {OWNER_ROLES.map(r => <option key={r}>{r}</option>)}
            </select>
          </div>
          <div>
            <FieldLabel>Team (optional)</FieldLabel>
            <select value={form.team_id} onChange={e => setForm(f => ({ ...f, team_id: e.target.value }))}>
              <option value="">— No team —</option>
              {teamOptions.map(t => <option key={t.id} value={t.id}>{t.name}</option>)}
            </select>
          </div>
        </div>
        <button type="submit" disabled={busy || !form.entity_ref.trim() || !form.owner_name.trim()}>Create Record</button>
      </form>

      {ownership.length === 0 && <EmptyState title="No ownership records" body="Map entities to owners and teams to enable governance routing." />}

      <div className="admin-card-list">
        {ownership.map(item => (
          <article key={item.id} className="admin-card">
            <div className="admin-card-header">
              <div>
                <strong>{item.entity_ref}</strong>
                <span className="admin-meta">{labelize(item.entity_type)} · {item.owner_name}</span>
              </div>
              <div className="pill-row">
                <Badge value={item.owner_role} />
                {item.team_id && <span className="badge" style={{ background: '#0f766e' }}>{teamOptions.find(t => t.id === item.team_id)?.name || `Team #${item.team_id}`}</span>}
                <button className="secondary btn-sm" onClick={() => { setEditId(item.id); setEditForm({ team_id: item.team_id || '', owner_name: item.owner_name, owner_role: item.owner_role }) }}>Edit</button>
                <button className="danger btn-sm" onClick={() => setConfirmDelete(item.id)}>Delete</button>
              </div>
            </div>

            {editId === item.id && (
              <form onSubmit={handleUpdate} className="admin-inline-form">
                <input value={editForm.owner_name || ''} onChange={e => setEditForm(f => ({ ...f, owner_name: e.target.value }))} placeholder="Owner name" />
                <select value={editForm.owner_role || 'MANAGER'} onChange={e => setEditForm(f => ({ ...f, owner_role: e.target.value }))}>
                  {OWNER_ROLES.map(r => <option key={r}>{r}</option>)}
                </select>
                <select value={editForm.team_id || ''} onChange={e => setEditForm(f => ({ ...f, team_id: e.target.value }))}>
                  <option value="">— No team —</option>
                  {teamOptions.map(t => <option key={t.id} value={t.id}>{t.name}</option>)}
                </select>
                <div className="pill-row">
                  <button type="submit" disabled={busy}>Save</button>
                  <button type="button" className="secondary" onClick={() => setEditId(null)}>Cancel</button>
                </div>
              </form>
            )}
          </article>
        ))}
      </div>

      {confirmDelete && <ConfirmDialog message="Delete this ownership record? This cannot be undone." onConfirm={handleDelete} onCancel={() => setConfirmDelete(null)} busy={busy} />}
    </section>
  )
}
