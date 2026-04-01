import { useState } from 'react'
import { createKpiMapping, deleteKpiMapping, updateKpiMapping } from './api'
import { Badge, ConfirmDialog, EmptyState, ErrorBanner, FieldLabel, labelize } from './adminShared'

const DOMAINS = ['product', 'engineering', 'revenue', 'operations', 'security', 'growth']
const OWNER_ROLES = ['CPO', 'CTO', 'CEO', 'LEAD', 'MANAGER', 'ANALYST']
const EMPTY_FORM = { kpi_name: '', domain: 'product', initiative_id: '', owner_role: 'CPO', target_value: '', unit: '' }

export default function KpiMappingsPage({ kpiMappings, initiatives, onRefresh, apiKey, actorName, actorRole }) {
  const [form, setForm] = useState(EMPTY_FORM)
  const [editId, setEditId] = useState(null)
  const [editForm, setEditForm] = useState({})
  const [confirmDelete, setConfirmDelete] = useState(null)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const [fieldErrors, setFieldErrors] = useState({})

  function validate(f) {
    const errs = {}
    if (!f.kpi_name?.trim()) errs.kpi_name = 'KPI name is required.'
    if (f.target_value !== '' && f.target_value !== null && isNaN(Number(f.target_value))) errs.target_value = 'Must be a number.'
    return errs
  }

  async function handleCreate(e) {
    e.preventDefault()
    const errs = validate(form)
    if (Object.keys(errs).length) { setFieldErrors(errs); return }
    setFieldErrors({})
    setBusy(true); setError('')
    try {
      await createKpiMapping(apiKey, actorName, actorRole, {
        kpi_name: form.kpi_name,
        domain: form.domain,
        initiative_id: form.initiative_id ? Number(form.initiative_id) : null,
        owner_role: form.owner_role,
        target_value: form.target_value !== '' ? Number(form.target_value) : null,
        unit: form.unit || null,
      })
      setForm(EMPTY_FORM)
      await onRefresh()
    } catch (err) { setError(String(err.message || err)) }
    finally { setBusy(false) }
  }

  async function handleUpdate(e) {
    e.preventDefault()
    const errs = validate(editForm)
    if (Object.keys(errs).length) { setFieldErrors(errs); return }
    setFieldErrors({})
    setBusy(true); setError('')
    try {
      await updateKpiMapping(editId, apiKey, actorName, actorRole, {
        kpi_name: editForm.kpi_name,
        domain: editForm.domain,
        initiative_id: editForm.initiative_id ? Number(editForm.initiative_id) : null,
        owner_role: editForm.owner_role,
        target_value: editForm.target_value !== '' ? Number(editForm.target_value) : null,
        unit: editForm.unit || null,
      })
      setEditId(null)
      await onRefresh()
    } catch (err) { setError(String(err.message || err)) }
    finally { setBusy(false) }
  }

  async function handleDelete() {
    setBusy(true); setError('')
    try {
      await deleteKpiMapping(confirmDelete, apiKey, actorName, actorRole)
      setConfirmDelete(null)
      await onRefresh()
    } catch (err) { setError(String(err.message || err)) }
    finally { setBusy(false) }
  }

  function startEdit(item) {
    setEditId(item.id)
    setEditForm({
      kpi_name: item.kpi_name,
      domain: item.domain,
      initiative_id: item.initiative_id || '',
      owner_role: item.owner_role,
      target_value: item.target_value ?? '',
      unit: item.unit || '',
    })
    setFieldErrors({})
  }

  function initiativeLabel(id) {
    const found = initiatives.find(i => i.id === id)
    return found ? `#${found.id} ${found.title}` : `Initiative #${id}`
  }

  return (
    <section className="panel wide-panel">
      <div className="section-title-row">
        <h2>KPI Mappings</h2>
        <span>{kpiMappings.length} mappings</span>
      </div>
      <ErrorBanner error={error} />

      <form onSubmit={handleCreate} className="admin-form bordered-form">
        <h3>New KPI Mapping</h3>
        <div className="admin-form-grid">
          <div>
            <FieldLabel>KPI Name *</FieldLabel>
            <input value={form.kpi_name} onChange={e => setForm(f => ({ ...f, kpi_name: e.target.value }))} placeholder="e.g. Monthly Active Users" className={fieldErrors.kpi_name ? 'input-error' : ''} />
            {fieldErrors.kpi_name && <span className="field-error">{fieldErrors.kpi_name}</span>}
          </div>
          <div>
            <FieldLabel>Domain</FieldLabel>
            <select value={form.domain} onChange={e => setForm(f => ({ ...f, domain: e.target.value }))}>
              {DOMAINS.map(d => <option key={d}>{d}</option>)}
            </select>
          </div>
          <div>
            <FieldLabel>Owner Role</FieldLabel>
            <select value={form.owner_role} onChange={e => setForm(f => ({ ...f, owner_role: e.target.value }))}>
              {OWNER_ROLES.map(r => <option key={r}>{r}</option>)}
            </select>
          </div>
          <div>
            <FieldLabel>Target Value</FieldLabel>
            <input type="number" value={form.target_value} onChange={e => setForm(f => ({ ...f, target_value: e.target.value }))} placeholder="Optional" className={fieldErrors.target_value ? 'input-error' : ''} />
            {fieldErrors.target_value && <span className="field-error">{fieldErrors.target_value}</span>}
          </div>
          <div>
            <FieldLabel>Unit</FieldLabel>
            <input value={form.unit} onChange={e => setForm(f => ({ ...f, unit: e.target.value }))} placeholder="e.g. %, users, ms" />
          </div>
          <div>
            <FieldLabel>Linked Initiative</FieldLabel>
            <select value={form.initiative_id} onChange={e => setForm(f => ({ ...f, initiative_id: e.target.value }))}>
              <option value="">— None —</option>
              {initiatives.map(i => <option key={i.id} value={i.id}>#{i.id} {i.title}</option>)}
            </select>
          </div>
        </div>
        <button type="submit" disabled={busy || !form.kpi_name.trim()}>Create Mapping</button>
      </form>

      {kpiMappings.length === 0 && <EmptyState title="No KPI mappings" body="Map KPIs to initiatives and owners to track success metrics." />}

      <div className="admin-card-list">
        {kpiMappings.map(item => (
          <article key={item.id} className="admin-card">
            <div className="admin-card-header">
              <div>
                <strong>{item.kpi_name}</strong>
                <span className="admin-meta">
                  {labelize(item.domain)}
                  {item.target_value != null ? ` · Target: ${item.target_value}${item.unit ? ' ' + item.unit : ''}` : ''}
                  {item.initiative_id ? ` · ${initiativeLabel(item.initiative_id)}` : ''}
                </span>
              </div>
              <div className="pill-row">
                <Badge value={item.owner_role} />
                <Badge value={item.domain} />
                <button className="secondary btn-sm" onClick={() => startEdit(item)}>Edit</button>
                <button className="danger btn-sm" onClick={() => setConfirmDelete(item.id)}>Delete</button>
              </div>
            </div>

            {editId === item.id && (
              <form onSubmit={handleUpdate} className="admin-inline-form">
                <div className="admin-form-grid">
                  <div>
                    <FieldLabel>KPI Name</FieldLabel>
                    <input value={editForm.kpi_name || ''} onChange={e => setEditForm(f => ({ ...f, kpi_name: e.target.value }))} className={fieldErrors.kpi_name ? 'input-error' : ''} />
                    {fieldErrors.kpi_name && <span className="field-error">{fieldErrors.kpi_name}</span>}
                  </div>
                  <div>
                    <FieldLabel>Domain</FieldLabel>
                    <select value={editForm.domain || 'product'} onChange={e => setEditForm(f => ({ ...f, domain: e.target.value }))}>
                      {DOMAINS.map(d => <option key={d}>{d}</option>)}
                    </select>
                  </div>
                  <div>
                    <FieldLabel>Owner Role</FieldLabel>
                    <select value={editForm.owner_role || 'CPO'} onChange={e => setEditForm(f => ({ ...f, owner_role: e.target.value }))}>
                      {OWNER_ROLES.map(r => <option key={r}>{r}</option>)}
                    </select>
                  </div>
                  <div>
                    <FieldLabel>Target Value</FieldLabel>
                    <input type="number" value={editForm.target_value ?? ''} onChange={e => setEditForm(f => ({ ...f, target_value: e.target.value }))} className={fieldErrors.target_value ? 'input-error' : ''} />
                    {fieldErrors.target_value && <span className="field-error">{fieldErrors.target_value}</span>}
                  </div>
                  <div>
                    <FieldLabel>Unit</FieldLabel>
                    <input value={editForm.unit || ''} onChange={e => setEditForm(f => ({ ...f, unit: e.target.value }))} />
                  </div>
                  <div>
                    <FieldLabel>Linked Initiative</FieldLabel>
                    <select value={editForm.initiative_id || ''} onChange={e => setEditForm(f => ({ ...f, initiative_id: e.target.value }))}>
                      <option value="">— None —</option>
                      {initiatives.map(i => <option key={i.id} value={i.id}>#{i.id} {i.title}</option>)}
                    </select>
                  </div>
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

      {confirmDelete && <ConfirmDialog message="Delete this KPI mapping? This cannot be undone." onConfirm={handleDelete} onCancel={() => setConfirmDelete(null)} busy={busy} />}
    </section>
  )
}
