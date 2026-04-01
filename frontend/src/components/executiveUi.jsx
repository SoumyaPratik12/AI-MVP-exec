export function labelize(value) {
  return String(value || '').replace(/_/g, ' ').replace(/\b\w/g, (char) => char.toUpperCase())
}

export function formatDateTime(value) {
  if (!value) return '—'
  try {
    return new Date(value).toLocaleString()
  } catch {
    return String(value)
  }
}

export function formatPercent(value, decimals = 0) {
  if (value === null || value === undefined || Number.isNaN(Number(value))) return '—'
  return `${(Number(value) * 100).toFixed(decimals)}%`
}

export function extractErrorMessage(error) {
  if (!error) return ''
  if (typeof error === 'string') return error
  if (typeof error?.data?.detail === 'string') return error.data.detail
  if (typeof error?.message === 'string') return error.message
  return String(error)
}

export function isAuthError(error) {
  const message = extractErrorMessage(error).toLowerCase()
  return error?.status === 401
    || error?.status === 403
    || message.includes('api key')
    || message.includes('unauthorized')
    || message.includes('forbidden')
    || message.includes('not authenticated')
    || message.includes('credentials')
}

export function requiresApiKey(authConfig) {
  return Boolean(authConfig?.auth_enabled)
}

export function getAuthNotice(authConfig, apiKey, error, scope = 'this view') {
  if (requiresApiKey(authConfig) && !String(apiKey || '').trim()) {
    return {
      title: 'API key required',
      body: `Enter the API key in the sidebar to load ${scope} and use protected actions.`,
    }
  }
  if (isAuthError(error)) {
    return {
      title: 'API key rejected',
      body: 'The current credentials were rejected by the backend. Update the API key in the sidebar, then refresh or retry the action.',
    }
  }
  return null
}

export function toneForValue(value) {
  const normalized = String(value || '').toUpperCase()
  if (['P0', 'CRITICAL', 'REJECTED', 'BLOCKED', 'HIGH_RISK'].includes(normalized)) return 'var(--tone-red)'
  if (['P1', 'HIGH', 'WARNING', 'AT_RISK', 'INVESTIGATING'].includes(normalized)) return 'var(--tone-amber)'
  if (['P2', 'MEDIUM', 'OPEN', 'TRACKING', 'PENDING_CEO_APPROVAL'].includes(normalized)) return 'var(--tone-blue)'
  if (['APPROVED', 'EXECUTED', 'HEALTHY', 'COMPLETED', 'GOOD', 'ACTIVE', 'LOW'].includes(normalized)) return 'var(--tone-green)'
  return 'var(--tone-slate)'
}

export function Badge({ value }) {
  return <span className="badge" style={{ background: toneForValue(value) }}>{labelize(value)}</span>
}

export function StatCard({ label, value, hint }) {
  return (
    <div className="stat-card">
      <span>{label}</span>
      <strong>{value}</strong>
      {hint ? <small>{hint}</small> : null}
    </div>
  )
}

export function EmptyState({ title, body }) {
  return (
    <div className="empty-state">
      <strong>{title}</strong>
      <p>{body}</p>
    </div>
  )
}

export function AuthNotice({ title, body, compact = false }) {
  return (
    <div className={`auth-notice ${compact ? 'compact' : ''}`}>
      <strong>{title}</strong>
      <p>{body}</p>
    </div>
  )
}

export function PageHeader({ eyebrow, title, summary, actions = null }) {
  return (
    <section className="page-header-card">
      <div>
        {eyebrow ? <p className="eyebrow">{eyebrow}</p> : null}
        <h1>{title}</h1>
        {summary ? <p className="muted page-summary">{summary}</p> : null}
      </div>
      {actions ? <div className="page-header-actions">{actions}</div> : null}
    </section>
  )
}

export function SectionCard({ title, meta = null, children, actions = null }) {
  return (
    <section className="panel section-card">
      <div className="section-title-row">
        <div>
          <h2>{title}</h2>
          {meta ? <p className="muted section-meta">{meta}</p> : null}
        </div>
        {actions}
      </div>
      {children}
    </section>
  )
}

export function KeyActionCard({ issue, impact, action, tone = 'default' }) {
  return (
    <article className={`panel action-brief ${tone}`}>
      <span className="field-label">Issue</span>
      <p>{issue}</p>
      <span className="field-label">Impact</span>
      <p>{impact}</p>
      <span className="field-label">Action</span>
      <p>{action}</p>
    </article>
  )
}
