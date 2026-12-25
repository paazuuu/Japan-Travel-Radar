// Shown at once on navigation while the server fetches the page's data.
export default function Loading() {
  return (
    <main aria-busy="true">
      <p className="muted small" role="status">読み込み中…</p>
      <div className="grid">
        {Array.from({ length: 6 }, (_, i) => <div key={i} className="card skeleton" />)}
      </div>
    </main>
  );
}
