import { requiresApiKey } from './executiveUi'

const NAV_GROUPS = [
  {
    title: '',
    items: [{ label: 'Overview', path: '/' }],
  },
  {
    title: 'CTO',
    items: [
      { label: 'CTO Dashboard', path: '/cto' },
      { label: 'Engineering', path: '/cto/engineering' },
      { label: 'Infrastructure', path: '/cto/infrastructure' },
      { label: 'Incidents', path: '/cto/incidents' },
    ],
  },
  {
    title: 'CPO',
    items: [
      { label: 'CPO Dashboard', path: '/cpo' },
      { label: 'Roadmap', path: '/cpo/roadmap' },
      { label: 'Customers', path: '/cpo/customers' },
      { label: 'Revenue', path: '/cpo/revenue' },
    ],
  },
  {
    title: 'Shared',
    items: [
      { label: 'Initiatives', path: '/initiatives' },
      { label: 'Tasks', path: '/tasks' },
      { label: 'Outcomes', path: '/outcomes' },
    ],
  },
  {
    title: 'System',
    items: [
      { label: 'Runs', path: '/runs' },
      { label: 'Connectors', path: '/connectors' },
    ],
  },
]

export default function AppSidebar({
  currentPath,
  onNavigate,
  apiKey,
  actorName,
  actorRole,
  authConfig,
  autoRefresh,
  busy,
  onApiKeyChange,
  onActorNameChange,
  onActorRoleChange,
  onAutoRefreshChange,
  onCreateRun,
  onRefresh,
}) {
  const apiKeyRequired = requiresApiKey(authConfig)
  const writeRoles = authConfig?.write_allowed_roles?.join(', ')

  return (
    <aside className="sidebar minimal-sidebar">
      <div className="brand-block compact-brand">
        <div className="brand-mark">AX</div>
        <div>
          <p className="eyebrow">AI Executive OS</p>
          <h2>Executive Intelligence Console</h2>
          <p className="muted">Minimal operating layer for executive, CTO, and CPO decisions.</p>
        </div>
      </div>

      <div className="sidebar-section form-stack sidebar-config-card">
        <p className="eyebrow">Actor Configuration</p>
        <label>API Key</label>
        <input
          value={apiKey}
          onChange={(event) => onApiKeyChange(event.target.value)}
          placeholder={apiKeyRequired ? 'Enter API key for protected pages' : 'API key if your environment requires one'}
        />
        {apiKeyRequired ? (
          <small className="sidebar-hint">Protected pages and write actions use this key. Allowed write roles: {writeRoles || 'configured on the backend'}.</small>
        ) : (
          <small className="sidebar-hint">This environment can operate without an API key when backend auth is disabled.</small>
        )}
        <label>Actor Name</label>
        <input value={actorName} onChange={(event) => onActorNameChange(event.target.value)} />
        <label>Actor Role</label>
        <input value={actorRole} onChange={(event) => onActorRoleChange(event.target.value)} />
        <div className="toggle-row compact-toggle">
          <label htmlFor="autoRefreshToggle">Auto refresh</label>
          <input id="autoRefreshToggle" type="checkbox" checked={autoRefresh} onChange={() => onAutoRefreshChange(!autoRefresh)} />
        </div>
        <div className="action-row compact sidebar-actions">
          <button onClick={onCreateRun} disabled={busy}>Generate Mock Run</button>
          <button className="secondary" onClick={onRefresh} disabled={busy}>Refresh</button>
        </div>
      </div>

      <nav className="nav-stack nav-rail">
        {NAV_GROUPS.map((group) => (
          <div key={group.title || 'overview'} className="nav-group">
            {group.title ? <div className="nav-section-label">{group.title}</div> : null}
            <div className="nav-stack nav-group-items">
              {group.items.map((item) => (
                <button
                  key={item.path}
                  className={`nav-item ${currentPath === item.path ? 'active' : ''}`}
                  onClick={() => onNavigate(item.path)}
                >
                  {item.label}
                </button>
              ))}
            </div>
          </div>
        ))}
      </nav>
    </aside>
  )
}
