import { X, BookOpen } from "lucide-react";

export default function CitationDrawer({ citation, onClose }) {
  if (!citation) return null;

  return (
    <aside
      className="fixed inset-y-0 right-0 z-40 md:static w-80 shrink-0 border-l h-full flex flex-col"
      style={{
        backgroundColor: "var(--bg-card)",
        borderColor: "var(--border-hairline)",
      }}
    >
      <div
        className="px-4 py-3 border-b flex items-center justify-between gap-2"
        style={{
          borderColor: "var(--border-hairline)",
          backgroundColor: "var(--bg-surface)",
        }}
      >
        <div className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wide" style={{ color: "var(--ink-primary)" }}>
          <BookOpen className="w-3.5 h-3.5" style={{ color: "var(--accent)" }} />
          Source Excerpt
        </div>
        <button
          type="button"
          onClick={onClose}
          className="p-1 rounded border cursor-pointer"
          style={{
            borderColor: "var(--border-hairline)",
            backgroundColor: "var(--bg-card)",
            color: "var(--ink-muted)",
          }}
          aria-label="Close citation drawer"
        >
          <X className="w-3.5 h-3.5" />
        </button>
      </div>

      <div className="p-4 space-y-4 overflow-y-auto text-sm">
        <div className="space-y-1">
          <p className="text-xs font-semibold" style={{ color: "var(--accent)" }}>
            {citation.title}
          </p>
          <div className="flex flex-wrap gap-2 text-xs font-mono tabular-nums" style={{ color: "var(--ink-muted)" }}>
            <span>{citation.source}</span>
            <span>·</span>
            <span>Page {citation.page}</span>
            <span>·</span>
            <span>Score {Number(citation.score).toFixed(3)}</span>
          </div>
        </div>

        {citation.section ? (
          <div
            className="px-3 py-2 rounded border text-xs"
            style={{
              backgroundColor: "var(--bg-surface)",
              borderColor: "var(--border-hairline)",
            }}
          >
            <span className="font-semibold" style={{ color: "var(--ink-muted)" }}>
              Section:{" "}
            </span>
            <span style={{ color: "var(--ink-primary)" }}>{citation.section}</span>
          </div>
        ) : null}

        <div className="space-y-1.5">
          <p className="text-xs font-semibold uppercase tracking-wide" style={{ color: "var(--ink-muted)" }}>
            Indexed Chunk Preview
          </p>
          <blockquote
            className="p-3 rounded border text-xs leading-relaxed"
            style={{
              backgroundColor: "var(--bg-page)",
              borderColor: "var(--border-hairline)",
              color: "var(--ink-primary)",
            }}
          >
            {citation.snippet}…
          </blockquote>
        </div>
      </div>
    </aside>
  );
}
