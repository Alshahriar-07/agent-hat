export function PlaceholderPage({ title, description }: { title: string; description: string }) {
  return (
    <div className="stack">
      <div className="page-header">
        <div>
          <h1>{title}</h1>
          <div className="desc">{description}</div>
        </div>
      </div>
      <div className="panel">
        <div className="panel-body muted">This workspace is being implemented.</div>
      </div>
    </div>
  );
}
