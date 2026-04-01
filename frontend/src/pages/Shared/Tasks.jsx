import { useEffect, useState } from 'react'
import { listTasks } from '../../api'
import { Badge, EmptyState, PageHeader, SectionCard, StatCard } from '../../components/executiveUi'

export default function Tasks({ refreshToken }) {
  const [tasks, setTasks] = useState([])

  useEffect(() => {
    let ignore = false
    async function load() {
      const taskList = await listTasks().catch(() => [])
      if (!ignore) setTasks(taskList)
    }
    load()
    return () => { ignore = true }
  }, [refreshToken])

  return (
    <div className="page-stack">
      <PageHeader eyebrow="Shared" title="Tasks" summary="Shared execution queue across CTO, CPO, and system-generated work." />

      <section className="stats-grid overview-stats">
        <StatCard label="Total Tasks" value={tasks.length} />
        <StatCard label="Blocked" value={tasks.filter((item) => item.blocked).length} />
        <StatCard label="In Progress" value={tasks.filter((item) => String(item.status || '').toUpperCase() === 'IN_PROGRESS').length} />
        <StatCard label="High Priority" value={tasks.filter((item) => ['P0', 'P1', 'HIGH', 'CRITICAL'].includes(String(item.priority || '').toUpperCase())).length} />
      </section>

      <SectionCard title="Task queue" meta="Shared execution work across all domains">
        {tasks.length ? (
          <div className="stack-sm">
            {tasks.map((task) => (
              <article key={task.id} className="compact-row-card">
                <div>
                  <strong>{task.title}</strong>
                  <p className="muted">{task.domain || 'SHARED'} · {task.assigned_owner || 'Unassigned'} · {task.description || 'No description provided.'}</p>
                </div>
                <div className="inline-badges"><Badge value={task.priority} /><Badge value={task.status} /></div>
              </article>
            ))}
          </div>
        ) : <EmptyState title="No tasks available" body="The shared task queue is currently empty." />}
      </SectionCard>
    </div>
  )
}
