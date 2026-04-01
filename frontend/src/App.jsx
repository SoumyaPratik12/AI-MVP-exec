import { useEffect, useMemo, useState } from 'react'
import { createMockRun, getAuthConfig } from './api'
import AppSidebar from './components/AppSidebar'
import Overview from './pages/Overview'
import CTOHome from './pages/CTO/CTOHome'
import Engineering from './pages/CTO/Engineering'
import Infrastructure from './pages/CTO/Infrastructure'
import Incidents from './pages/CTO/Incidents'
import CPOHome from './pages/CPO/CPOHome'
import Roadmap from './pages/CPO/Roadmap'
import Customers from './pages/CPO/Customers'
import Revenue from './pages/CPO/Revenue'
import Initiatives from './pages/Shared/Initiatives'
import Tasks from './pages/Shared/Tasks'
import Outcomes from './pages/Shared/Outcomes'
import Runs from './pages/System/Runs'
import Connectors from './pages/System/Connectors'
import NotFound from './pages/NotFound'

function normalizePath(pathname) {
  if (!pathname || pathname === '/') return '/'
  return pathname.endsWith('/') ? pathname.slice(0, -1) : pathname
}

export default function App() {
  const [currentPath, setCurrentPath] = useState(() => normalizePath(window.location.pathname))
  const [apiKey, setApiKey] = useState(localStorage.getItem('ai_exec_api_key') || '')
  const [actorName, setActorName] = useState(localStorage.getItem('ai_exec_actor_name') || 'CEO')
  const [actorRole, setActorRole] = useState(localStorage.getItem('ai_exec_actor_role') || 'CEO')
  const [authConfig, setAuthConfig] = useState(null)
  const [autoRefresh, setAutoRefresh] = useState(true)
  const [refreshToken, setRefreshToken] = useState(0)
  const [busy, setBusy] = useState(false)

  useEffect(() => {
    localStorage.setItem('ai_exec_api_key', apiKey)
    localStorage.setItem('ai_exec_actor_name', actorName)
    localStorage.setItem('ai_exec_actor_role', actorRole)
  }, [apiKey, actorName, actorRole])

  useEffect(() => {
    let ignore = false
    async function loadAuthConfig() {
      const config = await getAuthConfig().catch(() => null)
      if (!ignore) setAuthConfig(config)
    }
    loadAuthConfig()
    return () => {
      ignore = true
    }
  }, [])

  useEffect(() => {
    const handlePopState = () => setCurrentPath(normalizePath(window.location.pathname))
    window.addEventListener('popstate', handlePopState)
    return () => window.removeEventListener('popstate', handlePopState)
  }, [])

  useEffect(() => {
    if (!autoRefresh) return undefined
    const handle = window.setInterval(() => {
      setRefreshToken((value) => value + 1)
    }, 30000)
    return () => window.clearInterval(handle)
  }, [autoRefresh])

  function navigate(path) {
    const normalized = normalizePath(path)
    if (normalized === currentPath) return
    window.history.pushState({}, '', normalized)
    setCurrentPath(normalized)
  }

  async function handleCreateRun() {
    setBusy(true)
    try {
      await createMockRun(apiKey, actorName, actorRole)
      setRefreshToken((value) => value + 1)
      navigate('/runs')
    } finally {
      setBusy(false)
    }
  }

  const sharedProps = useMemo(() => ({
    apiKey,
    actorName,
    actorRole,
    authConfig,
    refreshToken,
  }), [apiKey, actorName, actorRole, authConfig, refreshToken])

  function renderPage() {
    switch (currentPath) {
      case '/':
        return <Overview {...sharedProps} />
      case '/cto':
        return <CTOHome {...sharedProps} />
      case '/cto/engineering':
        return <Engineering {...sharedProps} />
      case '/cto/infrastructure':
        return <Infrastructure {...sharedProps} />
      case '/cto/incidents':
        return <Incidents {...sharedProps} />
      case '/cpo':
        return <CPOHome {...sharedProps} />
      case '/cpo/roadmap':
        return <Roadmap {...sharedProps} />
      case '/cpo/customers':
        return <Customers {...sharedProps} />
      case '/cpo/revenue':
        return <Revenue {...sharedProps} />
      case '/initiatives':
        return <Initiatives {...sharedProps} />
      case '/tasks':
        return <Tasks {...sharedProps} />
      case '/outcomes':
        return <Outcomes {...sharedProps} />
      case '/runs':
        return <Runs {...sharedProps} onDataChanged={() => setRefreshToken((value) => value + 1)} />
      case '/connectors':
        return <Connectors {...sharedProps} onDataChanged={() => setRefreshToken((value) => value + 1)} />
      default:
        return <NotFound />
    }
  }

  return (
    <div className="app-shell routed-shell">
      <AppSidebar
        currentPath={currentPath}
        onNavigate={navigate}
        apiKey={apiKey}
        actorName={actorName}
        actorRole={actorRole}
        authConfig={authConfig}
        autoRefresh={autoRefresh}
        busy={busy}
        onApiKeyChange={setApiKey}
        onActorNameChange={setActorName}
        onActorRoleChange={setActorRole}
        onAutoRefreshChange={setAutoRefresh}
        onCreateRun={handleCreateRun}
        onRefresh={() => setRefreshToken((value) => value + 1)}
      />
      <main className="main-grid routed-main">
        {renderPage()}
      </main>
    </div>
  )
}
