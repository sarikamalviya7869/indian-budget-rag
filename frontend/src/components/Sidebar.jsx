import { FileText, Plus, MessageSquare, CheckCircle2, AlertCircle, PanelLeftClose } from "lucide-react";

const DOC_FILTERS = [
  { id: "all", label: "All Documents" },
  { id: "speech", label: "Budget Speech" },
  { id: "tax_memo", label: "Tax Memorandum" },
  { id: "budget_glance", label: "Budget at a Glance" },
  { id: "frbm", label: "FRBM Policy" },
];

export default function Sidebar({
  threads,
  activeThreadId,
  onSelectThread,
  onNewThread,
  docFilter,
  onChangeFilter,
  sources,
  health,
  isOpen,
  onClose,
}) {
  return (
    <aside
      className={`${
        isOpen ? "fixed inset-y-0 left-0 z-40 flex md:static" : "hidden"
      } w-72 shrink-0 border-r flex-col justify-between h-full`}
      style={{
        backgroundColor: "var(--bg-surface)",
        borderColor: "var(--border-hairline)",
      }}
    >
      <div className="p-4 space-y-5 overflow-y-auto">
        {/* Masthead */}
        <div className="flex items-start justify-between gap-2 pb-3 border-b" style={{ borderColor: "var(--border-hairline)" }}>
          <div>
            <p className="text-[11px] uppercase tracking-wider font-semibold" style={{ color: "var(--ink-muted)" }}>
              Union Budget 2026–27
            </p>
            <h1 className="text-base font-semibold tracking-tight" style={{ color: "var(--ink-primary)" }}>
              Fiscal Research Desk
            </h1>
          </div>
          <div className="flex items-center gap-1.5">
            <button
              type="button"
              onClick={onNewThread}
              className="inline-flex items-center gap-1 px-2.5 py-1.5 text-xs font-medium rounded border cursor-pointer"
              style={{
                backgroundColor: "var(--bg-card)",
                borderColor: "var(--border-hairline)",
                color: "var(--ink-primary)",
              }}
            >
              <Plus className="w-3.5 h-3.5" />
              New
            </button>
            <button
              type="button"
              onClick={onClose}
              className="p-1.5 rounded border cursor-pointer"
              style={{
                backgroundColor: "var(--bg-card)",
                borderColor: "var(--border-hairline)",
                color: "var(--ink-muted)",
              }}
              title="Close sidebar"
              aria-label="Close sidebar"
            >
              <PanelLeftClose className="w-3.5 h-3.5" />
            </button>
          </div>
        </div>

        {/* Document Scope Filter */}
        <div className="space-y-2">
          <p className="text-xs font-semibold uppercase tracking-wide" style={{ color: "var(--ink-muted)" }}>
            Source Scope
          </p>
          <div className="flex flex-wrap gap-1.5">
            {DOC_FILTERS.map((f) => {
              const active = docFilter === f.id;
              return (
                <button
                  key={f.id}
                  type="button"
                  onClick={() => onChangeFilter(f.id)}
                  className="px-2.5 py-1 text-xs rounded border cursor-pointer transition-colors"
                  style={{
                    backgroundColor: active ? "var(--accent)" : "var(--bg-card)",
                    color: active ? "#FFFFFF" : "var(--ink-muted)",
                    borderColor: active ? "var(--accent)" : "var(--border-hairline)",
                  }}
                >
                  {f.label}
                </button>
              );
            })}
          </div>
        </div>

        {/* Threads */}
        <div className="space-y-1.5">
          <p className="text-xs font-semibold uppercase tracking-wide" style={{ color: "var(--ink-muted)" }}>
            Conversations
          </p>
          <div className="space-y-1">
            {threads.map((t) => {
              const active = t.id === activeThreadId;
              return (
                <button
                  key={t.id}
                  type="button"
                  onClick={() => onSelectThread(t.id)}
                  className="w-full text-left px-2.5 py-2 rounded border text-xs flex items-center gap-2 cursor-pointer"
                  style={{
                    backgroundColor: active ? "var(--bg-card)" : "transparent",
                    borderColor: active ? "var(--border-hairline)" : "transparent",
                    color: active ? "var(--ink-primary)" : "var(--ink-muted)",
                    fontWeight: active ? 600 : 400,
                  }}
                >
                  <MessageSquare className="w-3.5 h-3.5 shrink-0" />
                  <span className="truncate">{t.title}</span>
                </button>
              );
            })}
          </div>
        </div>

        {/* Indexed PDFs */}
        <div className="space-y-2">
          <p className="text-xs font-semibold uppercase tracking-wide" style={{ color: "var(--ink-muted)" }}>
            Indexed Documents ({sources.length})
          </p>
          <ul className="space-y-1.5">
            {sources.map((doc) => (
              <li
                key={doc.filename}
                className="px-2.5 py-2 rounded border text-xs"
                style={{
                  backgroundColor: "var(--bg-card)",
                  borderColor: "var(--border-hairline)",
                }}
              >
                <div className="flex items-center gap-1.5 font-medium" style={{ color: "var(--ink-primary)" }}>
                  <FileText className="w-3.5 h-3.5 shrink-0" style={{ color: "var(--accent)" }} />
                  <span className="truncate">{doc.filename}</span>
                </div>
                <div className="mt-0.5 flex items-center justify-between text-[11px] tabular-nums" style={{ color: "var(--ink-muted)" }}>
                  <span>{doc.doc_type}</span>
                  {doc.pages ? <span>{doc.pages} pages</span> : null}
                </div>
              </li>
            ))}
          </ul>
        </div>
      </div>

      {/* Bottom Backend Status */}
      <div
        className="px-4 py-3 border-t text-xs space-y-1"
        style={{
          borderColor: "var(--border-hairline)",
          backgroundColor: "var(--bg-surface)",
        }}
      >
        {health ? (
          <div className="flex items-center gap-1.5" style={{ color: health.groq_configured ? "var(--accent)" : "#92400E" }}>
            {health.groq_configured ? (
              <CheckCircle2 className="w-3.5 h-3.5 shrink-0" />
            ) : (
              <AlertCircle className="w-3.5 h-3.5 shrink-0" />
            )}
            <span className="truncate font-medium">
              {health.groq_configured ? `${health.groq_model} ready` : "Set GROQ_API_KEY in .env"}
            </span>
          </div>
        ) : (
          <span style={{ color: "var(--ink-muted)" }}>Connecting to FastAPI...</span>
        )}
        {health ? (
          <p className="text-[11px] tabular-nums" style={{ color: "var(--ink-muted)" }}>
            {health.chroma_chunks} chunks · {health.embedding_model}
          </p>
        ) : null}
      </div>
    </aside>
  );
}
