export default function Loading() {
  return (
    <main id="main-content" className="site-main">
      <div className="site-container site-section">
        <div className="animate-pulse">
          <div className="h-3 w-40 bg-gain/20" />
          <div className="mt-6 h-14 max-w-2xl bg-rule" />
          <div className="mt-4 h-5 max-w-xl bg-rule" />
          <div className="mt-12 grid gap-4 md:grid-cols-4">{Array.from({ length: 4 }).map((_, index) => <div key={index} className="h-32 border border-rule bg-ink/[0.03]" />)}</div>
        </div>
      </div>
    </main>
  );
}
