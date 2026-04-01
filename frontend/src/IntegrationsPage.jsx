import { useState } from 'react'
import { disableIntegration, updateIntegration } from './api'
import { Badge, ConfirmDialog, EmptyState, ErrorBanner, FieldLabel } from './adminShared'

export default function IntegrationsPage({ integrations, onRefresh, apiKey, actorName, actorRole }) {
  const [editName, setEditName] = useState(null)
  const [editForm, setEditForm] = useState({})
  const [confirmDisable, setConfirmDisable] = useState(null)
  const [configStr, setConfigStr] = useState('{}')
  const [configError, setConfigError] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  function startEdit(item) {
    setEditName(item.name)
    setEditForm({
      display_name: item.display_name,
      schedule_interval_minutes: item.schedule_interval_minutes,
      status: item.status,
    })
    setConfigStr(JSON.stringify(item.config || {}, null, 2))
    setConfigError('')
  }

  async function handleUpdate(e) {
    e.preventDefault()
    let parsedConfig
    try { parsedConfig = JSON.parse(configStr) }
    catch { setConfigError('Invalid JSON in config.'); return }
    setConfigError('')
    setBusy(true); setError('')
    try {
      await updateIntegration(editName, apiKey, actorName, actorRole, {
        display_name: editForm.display_name,
        schedule_interval_minutes: Number(editForm.schedule_interval_minutes),
        status: editForm.status,
        config: parsedConfig,
      })
      setEditName(null)
      await onRefresh()
    } catch (err) { setError(String(err.message || err)) }
    finally { setBusy(false) }
  }

  async function handleDisable() {
    setBusy(true); setError('')
    try {
      await disableIntegration(confirmDisable, apiKey, actorName, actorRole)
      setConfirmDisable(null)
      await onRefresh()
    } catch (err) { setError(String(err.message || err)) }
    finally { setBusy(false) }
  }

  const STATUS_OPTIONS = ['configured', 'active', 'disabled', 'error']

  return (
    <section className="panel wide-panel">
      <div className="section-title-row">
        <h2>Integration Config</h2>
        <span>{integrations.length} integrations · {integrations.filter(i => i.status !== 'disabled').length} active</span>
      </div>
      <ErrorBanner error={error} />

      {integrations.length === 0 && <EmptyState title="No integrations found" body="Integrations are seeded on startup. Check backend configuration." />}

      <div className="admin-card-list">
        {integrations.map(item => (
          <article key={item.id} className={`admin-card ${item.status === 'disabled' ? 'admin-card-archived' : ''}`}>
            <div className="admin-card-header">
              <div>
                <strong>{item.display_name}</strong>
                <span className="admin-meta">
                  {item.source_type} · every {item.schedule_interval_minutes}m
                  {item.reliability_score != null ? ` · reliability ${Math.round(item.reliability_score * 100)}%` : ''}
                </span>
                {item.last_error && <span className="admin-error-hint">{item.last_error}</span>}
              </div>
              <div className="pill-row">
                <Badge value={item.status} />
                <button className="secondary btn-sm" onClick={() => startEdit(item)}>Edit</button>
                {item.status !== 'disabled' && (
                  <button className="danger btn-sm" onClick={() => setConfirmDisable(item.name)}>Disable</button>
                )}
              </div>
            </div>

            {item.last_synced_at && (
              <p className="muted admin-meta">Last synced: {new Date(item.last_synced_at).toLocaleString()}</p>
            )}

            {editName === item.name && (
              <form onSubmit={handleUpdate} className="admin-inline-form stack-md">
                <div className="admin-form-grid">
                  <div>
                    <FieldLabel>Display Name</FieldLabel>
                    <input value={editForm.display_name || ''} onChange={e => setEditForm(f => ({ ...f, display_name: e.target.value }))} />
                  </div>
                  <div>
                    <FieldLabel>Schedule (minutes)</FieldLabel>
                    <input type="number" min={1} value={editForm.schedule_interval_minutes || 60} onChange={e => setEditForm(f => ({ ...f, schedule_interval_minutes: e.target.value }))} />
                  </div>
                  <div>
                    <FieldLabel>Status</FieldLabel>
                    <select value={editForm.status || 'configured'} onChange={e => setEditForm(f => ({ ...f, status: e.target.value }))}>
                      {STATUS_OPTIONS.map(s => <option key={s}>{s}</option>)}
                    </select>
                  </div>
                </div>
                <div>
                  <FieldLabel>Config JSON</FieldLabel>
                  <textarea rows={5} value={configStr} onChange={e => setConfigStr(e.target.value)} className={configError ? 'input-error' : ''} />
                  {configError && <span className="field-error">{configError}</span>}
                </div>
                <div className="pill-row">
                  <button type="submit" disabled={busy}>Save</button>
                  <button type="button" className="secondary" onClick={() => setEditName(null)}>Cancel</button>
                </div>
              </form>
            )}
          </article>
        ))}
      </div>

      {confirmDisable && (
        <ConfirmDialog
          message={`Disable the "${confirmDisable}" integration? It will stop syncing until re-enabled.`}
          onConfirm={handleDisable}
          onCancel={() => setConfirmDisable(null)}
          busy={busy}
        />
      )}
    </section>
  )
}
