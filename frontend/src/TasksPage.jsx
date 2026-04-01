import { useState } from 'react'
import { archiveTask, createTask, updateTask } from './api'
import { Badge, ConfirmDialog, EmptyState, ErrorBanner, FieldLabel, labelize } from './adminShared'

const PRIORITIES = ['LOW', 'MEDIUM', 'HIGH', 'CRITICAL']
const STATUSES = ['OPEN', 'IN_PROGRESS', 'BLOCKED', 'COMPLETED', 'ARCHIVED']
const EMPTY_FORM = { title: '', description: '', priority: 'MEDIUM', assigned_team_id: '', assigned_owner: '', initiative_id: '', due_at: '' }

export default function TasksPage({ tasks, teams, initiatives, onRefresh, apiKey, actorName, actorRole }) {
  const [form, setForm] = useState(EMPTY_FORM)
  const [editId, setEditId] = useState(null)
  const [editForm, setEditForm] = useState({})
  const [confirmArchive, setConfirmArchive] = useState(null)
  const [statusFilter, setStatusFilter] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const [fieldErrors, setFieldErrors] = useState({})

  function validate(f) {
    const errs = {}
    if (!f.title?.trim()) errs.title = 'Title is required.'
    return errs
  }

  async function handleCreate(e) {
    e.preventDefault()
    const errs = validate(form)
    if (Object.keys(errs).length) { setFieldErrors(errs); return }
    setFieldErrors({})
    setBusy(true); setError('')
    try {
      await createTask(apiKey, actorName, actorRole, {
        title: form.title,
        description: form.description,
        priority: form.priority,
        assigned_team_id: form.assigned_team_id ? Number(form.assigned_team_id) : null,
        assigned_owner: form.assigned_owner || null,
        initiative_id: form.initiative_id ? Number(form.initiative_id) : null,
        due_at: form.due_at || null,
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
      await updateTask(editId, apiKey, actorName, actorRole, {
        title: editForm.title,
        description: editForm.description,
        status: editForm.status,
        priority: editForm.priority,
        assigned_team_id: editForm.assigned_team_id ? Number(editForm.assigned_team_id) : null,
        assigned_owner: editForm.assigned_owner || null,
        blocked: editForm.blocked,
        blocked_reason: editForm.blocked_reason || null,
        due_at: editForm.due_at || null,
      })
      setEditId(null)
      await onRefresh()
    } catch (err) { setError(String(err.message || err)) }
    finally { setBusy(false) }
  }

  async function handleArchive() {
    setBusy(true); setError('')
    try {
      await archiveTask(confirmArchive, apiKey, actorName, actorRole)
      setConfirmArchive(null)
      await onRefresh()
    } catch (err) { setError(String(err.message || err)) }
    finally { setBusy(false) }
  }

  function startEdit(task) {
    setEditId(task.id)
    setEditForm({
      title: task.title,
      description: task.description,
      status: task.status,
      priority: task.priority,
      assigned_team_id: task.assigned_team_id || '',
      assigned_owner: task.assigned_owner || '',
      blocked: task.blocked,
      blocked_reason: task.blocked_reason || '',
      due_at: task.due_at ? task.due_at.slice(0, 16) : '',
    })
  }

  function teamName(id) {
    return teams.find(t => t.id === id)?.name || `Team #${id}`
  }

  function initiativeLabel(id) {
    const found = initiatives.find(i => i.id === id)
    return found ? `#${found.id} ${found.title}` : `#${id}`
  }

  const filtered = statusFilter ? tasks.filter(t => t.status === statusFilter) : tasks

  return (
    <section className="panel wide-panel">
      <div className="section-title-row">
        <h2>Tasks</h2>
        <span>{filtered.length} of {tasks.length}</span>
      </div>
      <ErrorBanner error={error} />

      <form onSubmit={handleCreate} className="admin-form bordered-form">
        <h3>New Task</h3>
        <div className="admin-form-grid">
          <div>
            <FieldLabel>Title *</FieldLabel>
            <input value={form.title} onChange={e => setForm(f => ({ ...f, title: e.target.value }))} placeholder="Task title" className={fieldErrors.title ? 'input-error' : ''} />
            {fieldErrors.title && <span className="field-error">{fieldErrors.title}</span>}
          </div>
          <div>
            <FieldLabel>Priority</FieldLabel>
            <select value={form.priority} onChange={e => setForm(f => ({ ...f, priority: e.target.value }))}>
              {PRIORITIES.map(p => <option key={p}>{p}</option>)}
            </select>
          </div>
          <div>
            <FieldLabel>Assigned Owner</FieldLabel>
            <input value={form.assigned_owner} onChange={e => setForm(f => ({ ...f, assigned_owner: e.target.value }))} placeholder="Owner name (optional)" />
          </div>
          <div>
            <FieldLabel>Assigned Team</FieldLabel>
            <select value={form.assigned_team_id} onChange={e => setForm(f => ({ ...f, assigned_team_id: e.target.value }))}>
              <option value="">— None —</option>
              {teams.filter(t => t.is_active).map(t => <option key={t.id} value={t.id}>{t.name}</option>)}
            </select>
          </div>
          <div>
            <FieldLabel>Linked Initiative</FieldLabel>
            <select value={form.initiative_id} onChange={e => setForm(f => ({ ...f, initiative_id: e.target.value }))}>
              <option value="">— None —</option>
              {initiatives.map(i => <option key={i.id} value={i.id}>#{i.id} {i.title}</option>)}
            </select>
          </div>
          <div>
            <FieldLabel>Due Date</FieldLabel>
            <input type="datetime-local" value={form.due_at} onChange={e => setForm(f => ({ ...f, due_at: e.target.value }))} />
          </div>
        </div>
        <div>
          <FieldLabel>Description</FieldLabel>
          <textarea rows={2} value={form.description} onChange={e => setForm(f => ({ ...f, description: e.target.value }))} placeholder="Optional description" />
        </div>
        <button type="submit" disabled={busy || !form.title.trim()}>Create Task</button>
      </form>

      <div className="admin-filter-row">
        <FieldLabel>Filter by status</FieldLabel>
        <div className="pill-row">
          <button className={`btn-sm ${statusFilter === '' ? '' : 'secondary'}`} onClick={() => setStatusFilter('')}>All</button>
          {STATUSES.map(s => (
            <button key={s} className={`btn-sm ${statusFilter === s ? '' : 'secondary'}`} onClick={() => setStatusFilter(s)}>{labelize(s)}</button>
          ))}
        </div>
      </div>

      {filtered.length === 0 && <EmptyState title="No tasks" body={statusFilter ? `No tasks with status ${labelize(statusFilter)}.` : 'Create a task to track work items.'} />}

      <div className="admin-card-list">
        {filtered.map(task => (
          <article key={task.id} className={`admin-card ${task.status === 'ARCHIVED' ? 'admin-card-archived' : ''} ${task.blocked ? 'admin-card-blocked' : ''}`}>
            <div className="admin-card-header">
              <div>
                <strong>{task.title}</strong>
                <span className="admin-meta">
                  {task.assigned_owner ? `${task.assigned_owner}` : ''}
                  {task.assigned_team_id ? ` · ${teamName(task.assigned_team_id)}` : ''}
                  {task.initiative_id ? ` · Initiative ${initiativeLabel(task.initiative_id)}` : ''}
                  {task.due_at ? ` · Due ${new Date(task.due_at).toLocaleDateString()}` : ''}
                </span>
                {task.blocked && <span className="admin-error-hint">Blocked{task.blocked_reason ? `: ${task.blocked_reason}` : ''}</span>}
                {task.description && <p className="muted" style={{ margin: '4px 0 0' }}>{task.description}</p>}
              </div>
              <div className="pill-row">
                <Badge value={task.priority} />
                <Badge value={task.status} />
                {task.status !== 'ARCHIVED' && (
                  <>
                    <button className="secondary btn-sm" onClick={() => startEdit(task)}>Edit</button>
                    <button className="danger btn-sm" onClick={() => setConfirmArchive(task.id)}>Archive</button>
                  </>
                )}
              </div>
            </div>

            {editId === task.id && (
              <form onSubmit={handleUpdate} className="admin-inline-form stack-md">
                <div className="admin-form-grid">
                  <div>
                    <FieldLabel>Title</FieldLabel>
                    <input value={editForm.title || ''} onChange={e => setEditForm(f => ({ ...f, title: e.target.value }))} />
                  </div>
                  <div>
                    <FieldLabel>Status</FieldLabel>
                    <select value={editForm.status || 'OPEN'} onChange={e => setEditForm(f => ({ ...f, status: e.target.value }))}>
                      {STATUSES.map(s => <option key={s}>{s}</option>)}
                    </select>
                  </div>
                  <div>
                    <FieldLabel>Priority</FieldLabel>
                    <select value={editForm.priority || 'MEDIUM'} onChange={e => setEditForm(f => ({ ...f, priority: e.target.value }))}>
                      {PRIORITIES.map(p => <option key={p}>{p}</option>)}
                    </select>
                  </div>
                  <div>
                    <FieldLabel>Assigned Owner</FieldLabel>
                    <input value={editForm.assigned_owner || ''} onChange={e => setEditForm(f => ({ ...f, assigned_owner: e.target.value }))} />
                  </div>
                  <div>
                    <FieldLabel>Assigned Team</FieldLabel>
                    <select value={editForm.assigned_team_id || ''} onChange={e => setEditForm(f => ({ ...f, assigned_team_id: e.target.value }))}>
                      <option value="">— None —</option>
                      {teams.filter(t => t.is_active).map(t => <option key={t.id} value={t.id}>{t.name}</option>)}
                    </select>
                  </div>
                  <div>
                    <FieldLabel>Due Date</FieldLabel>
                    <input type="datetime-local" value={editForm.due_at || ''} onChange={e => setEditForm(f => ({ ...f, due_at: e.target.value }))} />
                  </div>
                </div>
                <div>
                  <FieldLabel>Description</FieldLabel>
                  <textarea rows={2} value={editForm.description || ''} onChange={e => setEditForm(f => ({ ...f, description: e.target.value }))} />
                </div>
                <div className="toggle-row">
                  <FieldLabel>Blocked</FieldLabel>
                  <input type="checkbox" checked={!!editForm.blocked} onChange={e => setEditForm(f => ({ ...f, blocked: e.target.checked }))} />
                </div>
                {editForm.blocked && (
                  <div>
                    <FieldLabel>Blocked Reason</FieldLabel>
                    <input value={editForm.blocked_reason || ''} onChange={e => setEditForm(f => ({ ...f, blocked_reason: e.target.value }))} placeholder="Reason for block" />
                  </div>
                )}
                <div className="pill-row">
                  <button type="submit" disabled={busy}>Save</button>
                  <button type="button" className="secondary" onClick={() => setEditId(null)}>Cancel</button>
                </div>
              </form>
            )}
          </article>
        ))}
      </div>

      {confirmArchive && <ConfirmDialog message="Archive this task? It will be hidden from active views." onConfirm={handleArchive} onCancel={() => setConfirmArchive(null)} busy={busy} />}
    </section>
  )
}
