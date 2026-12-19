import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";

export default function MessageBubble({ message, onSelectCitation }) {
  const isUser = message.role === "user";

  if (isUser) {
    return (
      <div className="flex justify-end">
        <div
          className="max-w-2xl px-4 py-2.5 rounded border text-sm leading-relaxed"
          style={{
            backgroundColor: "var(--bg-surface)",
            borderColor: "var(--border-hairline)",
            color: "var(--ink-primary)",
          }}
        >
          {message.content}
        </div>
      </div>
    );
  }

  return (
    <article
      className="rounded border p-4 space-y-3"
      style={{
        backgroundColor: "var(--bg-card)",
        borderColor: "var(--border-hairline)",
      }}
    >
      <div className="flex flex-wrap items-center justify-between gap-2 pb-2 border-b" style={{ borderColor: "var(--border-hairline)" }}>
        <span className="text-xs font-semibold uppercase tracking-wide" style={{ color: "var(--accent)" }}>
          Budget 2026–27 Assistant
        </span>
        {message.standaloneQuery && message.standaloneQuery !== message.originalQuery ? (
          <span className="text-[11px] truncate max-w-md" style={{ color: "var(--ink-muted)" }}>
            Searched: “{message.standaloneQuery}”
          </span>
        ) : null}
      </div>

      <div className="budget-prose overflow-x-auto">
        <ReactMarkdown remarkPlugins={[remarkGfm]}>{message.content}</ReactMarkdown>
      </div>

      {message.citations && message.citations.length > 0 ? (
        <div className="pt-2 border-t flex flex-wrap items-center gap-1.5" style={{ borderColor: "var(--border-hairline)" }}>
          <span className="text-[11px] font-medium mr-1" style={{ color: "var(--ink-muted)" }}>
            Sources:
          </span>
          {message.citations.map((cite) => (
            <button
              key={`${cite.source}-${cite.page}-${cite.index}`}
              type="button"
              onClick={() => onSelectCitation(cite)}
              className="px-2 py-0.5 text-xs rounded border font-mono tabular-nums cursor-pointer"
              style={{
                backgroundColor: "var(--cite-bg)",
                borderColor: "var(--cite-border)",
                color: "var(--accent)",
              }}
              title={cite.section}
            >
              [{cite.index}] {cite.source} · p. {cite.page}
            </button>
          ))}
        </div>
      ) : null}
    </article>
  );
}
