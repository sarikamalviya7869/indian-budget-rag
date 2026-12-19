const API_BASE =
  import.meta.env.VITE_API_BASE_URL?.replace(/\/+$/, "") ||
  "http://127.0.0.1:8000";

export async function fetchHealth() {
  const res = await fetch(`${API_BASE}/api/health`);
  if (!res.ok) throw new Error(`Health check failed (${res.status})`);
  return res.json();
}

export async function fetchSources() {
  const res = await fetch(`${API_BASE}/api/sources`);
  if (!res.ok) throw new Error(`Sources fetch failed (${res.status})`);
  return res.json();
}

export async function fetchThreadHistory(threadId) {
  const res = await fetch(`${API_BASE}/api/threads/${encodeURIComponent(threadId)}`);
  if (!res.ok) throw new Error(`History fetch failed (${res.status})`);
  return res.json();
}

/**
 * Send recorded browser audio to FastAPI -> Groq Whisper (`POST /api/transcribe`).
 */
export async function transcribeAudio(audioBlob, filename = "recording.webm") {
  const form = new FormData();
  form.append("file", audioBlob, filename);

  const res = await fetch(`${API_BASE}/api/transcribe`, {
    method: "POST",
    body: form,
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || `Transcription failed (${res.status})`);
  }
  return res.json();
}

/**
 * Stream a Budget RAG chat turn over SSE (`POST /api/chat/stream`).
 * Calls onStatus, onCitations, onDone, and onError callbacks.
 */
export async function streamBudgetChat(
  { message, threadId, docFilter },
  { onStatus, onCitations, onToken, onDone, onError }
) {
  const res = await fetch(`${API_BASE}/api/chat/stream`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      message,
      thread_id: threadId,
      doc_filter: docFilter && docFilter !== "all" ? docFilter : null,
    }),
  });

  if (!res.ok || !res.body) {
    const errBody = await res.text().catch(() => "");
    throw new Error(errBody || `Request failed (${res.status})`);
  }

  const reader = res.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";

  while (true) {
    const { value, done } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });

    const frames = buffer.split("\n\n");
    buffer = frames.pop() || "";

    for (const frame of frames) {
      if (!frame.trim()) continue;
      let eventName = "message";
      let dataLine = "";
      for (const line of frame.split("\n")) {
        if (line.startsWith("event:")) {
          eventName = line.slice(6).trim();
        } else if (line.startsWith("data:")) {
          dataLine += line.slice(5).trim();
        }
      }
      if (!dataLine) continue;
      const payload = JSON.parse(dataLine);
      if (eventName === "status") onStatus?.(payload);
      else if (eventName === "citations") onCitations?.(payload.citations || []);
      else if (eventName === "token") onToken?.(payload.token || "");
      else if (eventName === "done") onDone?.(payload);
      else if (eventName === "error") onError?.(new Error(payload.detail || "Stream error"));
    }
  }
}
