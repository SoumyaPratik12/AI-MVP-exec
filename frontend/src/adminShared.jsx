// adminShared.jsx — shared primitives for admin pages

export function labelize(value) {
  return String(value || '').replace(/_/g, ' ').replace(/\b\w/g, c => c.toUpperCase())
}

function toneFor(value) {
  const v = String(value || '').toUpperCase()
  if (['ACTIVE', 'ENABLED', 'OPEN', 'COMPLETED', 'APPROVED'].includes(v)) return '#15803d'
  if (['ARCHIVED', 'DISABLED', 'INACTIVE'].includes(v)) return '#64748b'
  if (['BLOCKED', 'CRITICAL', 'HIGH'].includes(v)) return '#dc2626'
  if (['MEDIUM', 'WARNING'].includes(v)) return '#d97706'
  return '#2563eb'
}

export function Badge({ value }) {
  return <span className="badge" style={{ background: toneFor(value) }}>{labelize(value)}</span>
}

export function FieldLabel({ children }) {
  return <span className="field-label">{children}</span>
}

export function EmptyState({ title, body }) {
  return (
    <div className="empty-state">
      <strong>{title}</strong>
      <p>{body}</p>
    </div>
  )
}

export function ErrorBanner({ error }) {
  if (!error) return null
  return <div className="error-banner">{error}</div>
}

export function ConfirmDialog({ message, onConfirm, onCancel, busy }) {
  return (
    <div className="confirm-overlay">
      <div className="confirm-dialog">
        <p>{message}</p>
        <div className="pill-row">
          <button className="danger" onClick={onConfirm} disabled={busy}>Confirm</button>
          <button className="secondary" onClick={onCancel} disabled={busy}>Cancel</button>
        </div>
      </div>
    </div>
  )
}
