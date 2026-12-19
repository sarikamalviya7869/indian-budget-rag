import { useEffect, useState } from "react";
import {
  fetchHealth,
  fetchSources,
  fetchThreadHistory,
  streamBudgetChat,
} from "./api/budgetApi";
import Sidebar from "./components/Sidebar";
import ChatWindow from "./components/ChatWindow";
import CitationDrawer from "./components/CitationDrawer";

const THREADS_STORAGE_KEY = "india_budget_rag_threads_v1";

function makeThreadId() {
  return `web-${Math.random().toString(36).slice(2, 10)}`;
}

function loadInitialThreads() {
  try {
    const raw = localStorage.getItem(THREADS_STORAGE_KEY);
    if (raw) {
      const parsed = JSON.parse(raw);
      if (Array.isArray(parsed) && parsed.length > 0) return parsed;
    }
  } catch {
    // Ignore storage errors
  }
  return [{ id: makeThreadId(), title: "New Inquiry" }];
}

export default function App() {
  const [threads, setThreads] = useState(loadInitialThreads);
  const [activeThreadId, setActiveThreadId] = useState(threads[0].id);
  const [messagesByThread, setMessagesByThread] = useState({});
  const [docFilter, setDocFilter] = useState("all");
  const [health, setHealth] = useState(null);
  const [sources, setSources] = useState([]);
  const [isStreaming, setIsStreaming] = useState(false);
  const [statusText, setStatusText] = useState("");
  const [errorText, setErrorText] = useState("");
  const [selectedCitation, setSelectedCitation] = useState(null);
  const [sidebarOpen, setSidebarOpen] = useState(() =>
    typeof window !== "undefined" ? window.innerWidth >= 768 : true
  );

  useEffect(() => {
    try {
      localStorage.setItem(THREADS_STORAGE_KEY, JSON.stringify(threads.slice(0, 25)));
    } catch {
      // Ignore storage errors
    }
  }, [threads]);

  useEffect(() => {
    fetchHealth().then(setHealth).catch(() => setHealth(null));
    fetchSources().then(setSources).catch(() => setSources([]));
  }, []);

  const currentMessages = messagesByThread[activeThreadId] || [];

  function handleNewThread() {
    const id = makeThreadId();
    setThreads((prev) => [{ id, title: "New Inquiry" }, ...prev]);
    setActiveThreadId(id);
    setSelectedCitation(null);
    setErrorText("");
    if (typeof window !== "undefined" && window.innerWidth < 768) {
      setSidebarOpen(false);
    }
  }

  async function handleSelectThread(threadId) {
    setActiveThreadId(threadId);
    setSelectedCitation(null);
    setErrorText("");
    if (typeof window !== "undefined" && window.innerWidth < 768) {
      setSidebarOpen(false);
    }
    if (!messagesByThread[threadId]) {
      try {
        const data = await fetchThreadHistory(threadId);
        const mapped = (data.messages || []).map((m, idx) => ({
          id: `${threadId}-${idx}`,
          role: m.role,
          content: m.content,
          citations: [],
        }));
        setMessagesByThread((prev) => ({ ...prev, [threadId]: mapped }));
      } catch {
        // Thread has no server messages yet
      }
    }
  }

  async function handleSend(text) {
    const threadId = activeThreadId;
    setErrorText("");
    setIsStreaming(true);
    setStatusText("Starting workflow...");

    const userMsg = { id: `${Date.now()}-u`, role: "user", content: text };
    const draftId = `${Date.now()}-a`;
    const draftMsg = {
      id: draftId,
      role: "assistant",
      content: "",
      originalQuery: text,
      standaloneQuery: text,
      citations: [],
    };

    setMessagesByThread((prev) => ({
      ...prev,
      [threadId]: [...(prev[threadId] || []), userMsg, draftMsg],
    }));

    setThreads((prev) =>
      prev.map((t) =>
        t.id === threadId && t.title === "New Inquiry"
          ? { ...t, title: text.slice(0, 36) }
          : t
      )
    );

    let streamedCitations = [];

    try {
      await streamBudgetChat(
        { message: text, threadId, docFilter },
        {
          onStatus: (ev) => setStatusText(ev.message || "Processing..."),
          onCitations: (cites) => {
            streamedCitations = cites;
            setMessagesByThread((prev) => ({
              ...prev,
              [threadId]: (prev[threadId] || []).map((m) =>
                m.id === draftId ? { ...m, citations: cites } : m
              ),
            }));
          },
          onToken: (tok) => {
            setMessagesByThread((prev) => ({
              ...prev,
              [threadId]: (prev[threadId] || []).map((m) =>
                m.id === draftId ? { ...m, content: m.content + tok } : m
              ),
            }));
          },
          onDone: (payload) => {
            setMessagesByThread((prev) => ({
              ...prev,
              [threadId]: (prev[threadId] || []).map((m) =>
                m.id === draftId
                  ? {
                      ...m,
                      content: payload.answer || m.content,
                      standaloneQuery: payload.standalone_query,
                      citations: payload.citations || streamedCitations,
                    }
                  : m
              ),
            }));
          },
          onError: (err) => setErrorText(err.message),
        }
      );
    } catch (err) {
      setErrorText(err.message || "Failed to reach FastAPI backend.");
    } finally {
      setIsStreaming(false);
      setStatusText("");
    }
  }

  return (
    <div className="flex h-full w-full overflow-hidden relative">
      <Sidebar
        threads={threads}
        activeThreadId={activeThreadId}
        onSelectThread={handleSelectThread}
        onNewThread={handleNewThread}
        docFilter={docFilter}
        onChangeFilter={setDocFilter}
        sources={sources}
        health={health}
        isOpen={sidebarOpen}
        onClose={() => setSidebarOpen(false)}
      />
      <ChatWindow
        messages={currentMessages}
        isStreaming={isStreaming}
        statusText={statusText}
        errorText={errorText}
        onSend={handleSend}
        onSelectCitation={setSelectedCitation}
        isSidebarOpen={sidebarOpen}
        onOpenSidebar={() => setSidebarOpen(true)}
      />
      <CitationDrawer
        citation={selectedCitation}
        onClose={() => setSelectedCitation(null)}
      />
    </div>
  );
}
