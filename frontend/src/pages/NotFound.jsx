import { PageHeader, SectionCard } from '../components/executiveUi'

export default function NotFound() {
  return (
    <div className="page-stack">
      <PageHeader eyebrow="System" title="Page not found" summary="The requested route does not exist in the minimal executive navigation." />
      <SectionCard title="Route error" meta="Use the sidebar to move to a supported page">
        <p>This page is not part of the current executive UI structure.</p>
      </SectionCard>
    </div>
  )
}
