import { useState } from 'react'
import { addTeamMember, archiveTeam, createTeam, removeTeamMember, updateTeam } from './api'
import { Badge, ConfirmDialog, EmptyState, ErrorBanner, FieldLabel, labelize } from './adminShared'

const EMPTY_FORM = { name: '', function: 'engineering', manager_name: '' }
const EMPTY_MEMBER = { actor_name: '', role: 'ANALYST', capacity_pct: 100 }
const FUNCTIONS = ['engineering', 'product', 'design', 'data', 'security', 'operations', 'marketing', 'sales']

export default function TeamsPage({ teams, onRefresh, apiKey, actorName, actorRole }) {
  const [form, setForm] = useState(EMPTY_FORM)
  const [editId, setEditId] = useState(null)
  const [editForm, setEditForm] = useState({})
  const [memberForm, setMemberForm] = useState(EMPTY_MEMBER)
  const [expandedId, setExpandedId] = useState(null)
  const [confirmArchive, setConfirmArchive] = useState(null)
  const [confirmRemoveMember, setConfirmRemoveMember] = useState(null)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const [fieldErrors, setFieldErrors] = useState({})

  function validate(f) {
    const errs = {}
    if (!f.name?.trim()) errs.name = 'Name is required.'
    return errs
  }

  async function handleCreate(e) {
    e.preventDefault()
    const errs = validate(form)
    if (Object.keys(errs).length) { setFieldErrors(errs); return }
    setFieldErrors({})
    setBusy(true); setError('')
    try {
      await createTeam(apiKey, actorName, actorRole, { ...form, manager_name: form.manager_name || null })
      setForm(EMPTY_FORM)
      await onRefresh()
    } catch (err) { setError(String(err.message || err)) }
    finally { setBusy(false) }
  }

  async function handleUpdate(e) {
    e.preventDefault()
    setBusy(true); setError('')
    try {
      await updateTeam(editId, apiKey, actorName, actorRole, editForm)
      setEditId(null)
      await onRefresh()
    } catch (err) { setError(String(err.message || err)) }
    finally { setBusy(false) }
  }

  async function handleArchive() {
    setBusy(true); setError('')
    try {
      await archiveTeam(confirmArchive, apiKey, actorName, actorRole)
      setConfirmArchive(null)
      await onRefresh()
    } catch (err) { setError(String(err.message || err)) }
    finally { setBusy(false) }
  }

  async function handleAddMember(teamId) {
    if (!memberForm.actor_name.trim()) return
    setBusy(true); setError('')
    try {
      await addTeamMember(teamId, apiKey, actorName, actorRole, memberForm)
      setMemberForm(EMPTY_MEMBER)
      await onRefresh()
    } catch (err) { setError(String(err.message || err)) }
    finally { setBusy(false) }
  }

  async function handleRemoveMember() {
    setBusy(true); setError('')
    try {
      await removeTeamMember(confirmRemoveMember.teamId, confirmRemoveMember.memberId, apiKey, actorName, actorRole)
      setConfirmRemoveMember(null)
      await onRefresh()
    } catch (err) { setError(String(err.message || err)) }
    finally { setBusy(false) }
  }

  return (
    <section className="panel wide-panel">
      <div className="section-title-row">
        <h2>Teams</h2>
        <span>{teams.length} teams</span>
      </div>
      <ErrorBanner error={error} />

      <form onSubmit={handleCreate} className="admin-form bordered-form">
        <h3>New Team</h3>
        <div className="admin-form-grid">
          <div>
            <FieldLabel>Name *</FieldLabel>
            <input value={form.name} onChange={e => setForm(f => ({ ...f, name: e.target.value }))} placeholder="Team name" className={fieldErrors.name ? 'input-error' : ''} />
            {fieldErrors.name && <span className="field-error">{fieldErrors.name}</span>}
          </div>
          <div>
            <FieldLabel>Function</FieldLabel>
            <select value={form.function} onChange={e => setForm(f => ({ ...f, function: e.target.value }))}>
              {FUNCTIONS.map(fn => <option key={fn}>{fn}</option>)}
            </select>
          </div>
          <div>
            <FieldLabel>Manager</FieldLabel>
            <input value={form.manager_name} onChange={e => setForm(f => ({ ...f, manager_name: e.target.value }))} placeholder="Manager name (optional)" />
          </div>
        </div>
        <button type="submit" disabled={busy || !form.name.trim()}>Create Team</button>
      </form>

      {teams.length === 0 && <EmptyState title="No teams yet" body="Create a team to assign ownership and capacity." />}

      <div className="admin-card-list">
        {teams.map(team => (
          <article key={team.id} className={`admin-card ${!team.is_active ? 'admin-card-archived' : ''}`}>
            <div className="admin-card-header">
              <div>
                <strong>{team.name}</strong>
                <span className="admin-meta">{labelize(team.function)}{team.manager_name ? ` · ${team.manager_name}` : ''}</span>
              </div>
              <div className="pill-row">
                <Badge value={team.is_active ? 'active' : 'archived'} />
                <button className="secondary btn-sm" onClick={() => { setEditId(team.id); setEditForm({ name: team.name, function: team.function, manager_name: team.manager_name || '' }) }}>Edit</button>
                {team.is_active && <button className="danger btn-sm" onClick={() => setConfirmArchive(team.id)}>Archive</button>}
                <button className="secondary btn-sm" onClick={() => setExpandedId(expandedId === team.id ? null : team.id)}>
                  {expandedId === team.id ? 'Hide Members' : `Members (${team.members.length})`}
                </button>
              </div>
            </div>

            {editId === team.id && (
              <form onSubmit={handleUpdate} className="admin-inline-form">
                <input value={editForm.name || ''} onChange={e => setEditForm(f => ({ ...f, name: e.target.value }))} placeholder="Name" />
                <select value={editForm.function || 'engineering'} onChange={e => setEditForm(f => ({ ...f, function: e.target.value }))}>
                  {FUNCTIONS.map(fn => <option key={fn}>{fn}</option>)}
                </select>
                <input value={editForm.manager_name || ''} onChange={e => setEditForm(f => ({ ...f, manager_name: e.target.value }))} placeholder="Manager" />
                <div className="pill-row">
                  <button type="submit" disabled={busy}>Save</button>
                  <button type="button" className="secondary" onClick={() => setEditId(null)}>Cancel</button>
                </div>
              </form>
            )}

            {expandedId === team.id && (
              <div className="admin-members">
                {team.members.length === 0 && <p className="muted">No members yet.</p>}
                {team.members.map(m => (
                  <div key={m.id} className="admin-member-row">
                    <span>{m.actor_name}</span>
                    <Badge value={m.role} />
                    <span className="muted">{m.capacity_pct}%</span>
                    <button className="danger btn-sm" onClick={() => setConfirmRemoveMember({ teamId: team.id, memberId: m.id, name: m.actor_name })}>Remove</button>
                  </div>
                ))}
                <div className="admin-inline-form">
                  <input value={memberForm.actor_name} onChange={e => setMemberForm(f => ({ ...f, actor_name: e.target.value }))} placeholder="Member name" />
                  <input value={memberForm.role} onChange={e => setMemberForm(f => ({ ...f, role: e.target.value }))} placeholder="Role" />
                  <input type="number" value={memberForm.capacity_pct} onChange={e => setMemberForm(f => ({ ...f, capacity_pct: Number(e.target.value) }))} placeholder="Capacity %" min={0} max={100} />
                  <button type="button" disabled={busy || !memberForm.actor_name.trim()} onClick={() => handleAddMember(team.id)}>Add Member</button>
                </div>
              </div>
            )}
          </article>
        ))}
      </div>

      {confirmArchive && <ConfirmDialog message="Archive this team? It will be marked inactive." onConfirm={handleArchive} onCancel={() => setConfirmArchive(null)} busy={busy} />}
      {confirmRemoveMember && <ConfirmDialog message={`Remove ${confirmRemoveMember.name} from this team?`} onConfirm={handleRemoveMember} onCancel={() => setConfirmRemoveMember(null)} busy={busy} />}
    </section>
  )
}
