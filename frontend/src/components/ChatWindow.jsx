import { useEffect, useRef, useState } from "react";
import { ArrowUp, Loader2, Mic, PanelLeftOpen, Square } from "lucide-react";
import { transcribeAudio } from "../api/budgetApi";
import MessageBubble from "./MessageBubble";

const MAX_RECORD_SECONDS = 60;

const STARTER_PROMPTS = [
  "What is the total expenditure, capex, and fiscal deficit in BE 2026–27?",
  "Summarize the STT rate changes and share buyback tax proposals.",
  "What did the 16th Finance Commission recommend on tax devolution?",
  "Explain the tax holiday for foreign cloud & data centre services till 2047.",
];

function pickAudioMimeType() {
  if (typeof MediaRecorder === "undefined") return "";
  for (const mime of ["audio/webm;codecs=opus", "audio/webm", "audio/mp4"]) {
    if (MediaRecorder.isTypeSupported(mime)) return mime;
  }
  return "";
}

export default function ChatWindow({
  messages,
  isStreaming,
  statusText,
  errorText,
  onSend,
  onSelectCitation,
  isSidebarOpen,
  onOpenSidebar,
}) {
  const [input, setInput] = useState("");
  const [isRecording, setIsRecording] = useState(false);
  const [isTranscribing, setIsTranscribing] = useState(false);
  const [recordSeconds, setRecordSeconds] = useState(0);
  const [voiceError, setVoiceError] = useState("");

  const endRef = useRef(null);
  const inputRef = useRef(null);
  const recorderRef = useRef(null);
  const chunksRef = useRef([]);
  const timerRef = useRef(null);

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, statusText]);

  useEffect(() => {
    return () => {
      if (timerRef.current) clearInterval(timerRef.current);
      if (recorderRef.current && recorderRef.current.state !== "inactive") {
        recorderRef.current.stop();
      }
    };
  }, []);

  async function startRecording() {
    setVoiceError("");
    if (!navigator.mediaDevices?.getUserMedia) {
      setVoiceError("Microphone recording is not supported in this browser.");
      return;
    }

    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      const mimeType = pickAudioMimeType();
      const recorder = mimeType
        ? new MediaRecorder(stream, { mimeType })
        : new MediaRecorder(stream);

      chunksRef.current = [];
      recorder.ondataavailable = (ev) => {
        if (ev.data && ev.data.size > 0) chunksRef.current.push(ev.data);
      };

      recorder.onstop = async () => {
        stream.getTracks().forEach((track) => track.stop());
        if (timerRef.current) {
          clearInterval(timerRef.current);
          timerRef.current = null;
        }
        setIsRecording(false);
        setRecordSeconds(0);

        const actualMime = recorder.mimeType || "audio/webm";
        const ext = actualMime.includes("mp4") ? "mp4" : "webm";
        const blob = new Blob(chunksRef.current, { type: actualMime });
        if (blob.size === 0) return;

        setIsTranscribing(true);
        try {
          const data = await transcribeAudio(blob, `voice.${ext}`);
          if (data.text) {
            setInput((prev) => (prev.trim() ? `${prev.trim()} ${data.text}` : data.text));
            setTimeout(() => inputRef.current?.focus(), 0);
          }
        } catch (err) {
          setVoiceError(err.message || "Groq Whisper transcription failed.");
        } finally {
          setIsTranscribing(false);
        }
      };

      recorderRef.current = recorder;
      recorder.start();
      setIsRecording(true);
      setRecordSeconds(0);
      timerRef.current = setInterval(() => {
        setRecordSeconds((s) => {
          const next = s + 1;
          if (next >= MAX_RECORD_SECONDS && recorderRef.current?.state !== "inactive") {
            recorderRef.current.stop();
          }
          return next;
        });
      }, 1000);
    } catch {
      setVoiceError("Microphone access denied or unavailable.");
    }
  }

  function stopRecording() {
    if (recorderRef.current && recorderRef.current.state !== "inactive") {
      recorderRef.current.stop();
    }
  }

  function handleSubmit(e) {
    e.preventDefault();
    const trimmed = input.trim();
    if (!trimmed || isStreaming || isRecording || isTranscribing) return;
    setInput("");
    setVoiceError("");
    onSend(trimmed);
  }

  const combinedError = voiceError || errorText;
  const formattedTime = `${Math.floor(recordSeconds / 60)}:${String(recordSeconds % 60).padStart(2, "0")}`;

  return (
    <main className="flex-1 flex flex-col min-w-0 h-full" style={{ backgroundColor: "var(--bg-page)" }}>
      {/* Top Bar */}
      <header
        className="px-6 py-3 border-b flex items-center justify-between gap-4"
        style={{
          borderColor: "var(--border-hairline)",
          backgroundColor: "var(--bg-card)",
        }}
      >
        <div className="flex items-center gap-2.5">
          {!isSidebarOpen ? (
            <button
              type="button"
              onClick={onOpenSidebar}
              className="p-1.5 rounded border cursor-pointer"
              style={{
                backgroundColor: "var(--bg-surface)",
                borderColor: "var(--border-hairline)",
                color: "var(--ink-primary)",
              }}
              title="Open sidebar"
              aria-label="Open sidebar"
            >
              <PanelLeftOpen className="w-4 h-4" />
            </button>
          ) : null}
          <div>
            <h2 className="text-sm font-semibold" style={{ color: "var(--ink-primary)" }}>
              India Union Budget 2026–2027 Q&amp;A
            </h2>
            <p className="text-xs hidden sm:block" style={{ color: "var(--ink-muted)" }}>
              Grounded in official Speech, Finance Bill Memo, Budget at a Glance &amp; FRBM statements
            </p>
          </div>
        </div>
      </header>

      {/* Message Feed */}
      <div className="flex-1 overflow-y-auto px-6 py-6">
        <div className="max-w-3xl mx-auto space-y-5">
          {messages.length === 0 ? (
            <div className="pt-8 space-y-6">
              <div className="space-y-2">
                <h3 className="text-xl font-semibold tracking-tight" style={{ color: "var(--ink-primary)" }}>
                  Ask anything about Union Budget 2026–2027
                </h3>
                <p className="text-sm" style={{ color: "var(--ink-muted)" }}>
                  Type or use the Groq Whisper mic button. Every answer includes verified source filenames and page numbers.
                </p>
              </div>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
                {STARTER_PROMPTS.map((prompt) => (
                  <button
                    key={prompt}
                    type="button"
                    onClick={() => onSend(prompt)}
                    className="text-left p-3 rounded border text-xs leading-relaxed cursor-pointer"
                    style={{
                      backgroundColor: "var(--bg-card)",
                      borderColor: "var(--border-hairline)",
                      color: "var(--ink-primary)",
                    }}
                  >
                    {prompt}
                  </button>
                ))}
              </div>
            </div>
          ) : null}

          {messages.map((msg) => (
            <MessageBubble
              key={msg.id}
              message={msg}
              onSelectCitation={onSelectCitation}
            />
          ))}

          {isStreaming ? (
            <div
              className="inline-flex items-center gap-2 px-3 py-2 rounded border text-xs"
              style={{
                backgroundColor: "var(--bg-surface)",
                borderColor: "var(--border-hairline)",
                color: "var(--ink-muted)",
              }}
            >
              <Loader2 className="w-3.5 h-3.5 animate-spin" style={{ color: "var(--accent)" }} />
              <span>{statusText || "Thinking..."}</span>
            </div>
          ) : null}

          {combinedError ? (
            <div
              className="px-4 py-3 rounded border text-xs"
              style={{
                backgroundColor: "#FEF2F2",
                borderColor: "#FECACA",
                color: "#991B1B",
              }}
            >
              {combinedError}
            </div>
          ) : null}

          <div ref={endRef} />
        </div>
      </div>

      {/* Input Composer */}
      <div
        className="px-6 py-4 border-t"
        style={{
          borderColor: "var(--border-hairline)",
          backgroundColor: "var(--bg-card)",
        }}
      >
        <form onSubmit={handleSubmit} className="max-w-3xl mx-auto flex items-center gap-2">
          <button
            type="button"
            onClick={isRecording ? stopRecording : startRecording}
            disabled={isStreaming || isTranscribing}
            title={isRecording ? "Stop recording" : "Record voice (Groq Whisper)"}
            className="inline-flex items-center gap-1.5 px-3 py-2.5 rounded border text-xs font-medium cursor-pointer disabled:opacity-50 shrink-0 tabular-nums"
            style={{
              backgroundColor: isRecording ? "#FEF2F2" : "var(--bg-surface)",
              borderColor: isRecording ? "#FECACA" : "var(--border-hairline)",
              color: isRecording ? "#991B1B" : "var(--ink-primary)",
            }}
          >
            {isTranscribing ? (
              <>
                <Loader2 className="w-4 h-4 animate-spin" style={{ color: "var(--accent)" }} />
                <span>Transcribing...</span>
              </>
            ) : isRecording ? (
              <>
                <Square className="w-3.5 h-3.5 fill-current" />
                <span>Stop · {formattedTime}</span>
              </>
            ) : (
              <Mic className="w-4 h-4" />
            )}
          </button>

          <input
            ref={inputRef}
            type="text"
            value={input}
            onChange={(e) => setInput(e.target.value)}
            placeholder={
              isTranscribing
                ? "Transcribing voice with Groq Whisper..."
                : "Ask about tax slabs, customs duty changes, capital outlay, or FRBM..."
            }
            disabled={isStreaming || isTranscribing}
            className="flex-1 px-3.5 py-2.5 rounded border text-sm outline-none min-w-0"
            style={{
              backgroundColor: "var(--bg-page)",
              borderColor: "var(--border-hairline)",
              color: "var(--ink-primary)",
            }}
          />

          <button
            type="submit"
            disabled={isStreaming || isRecording || isTranscribing || !input.trim()}
            className="inline-flex items-center gap-1.5 px-4 py-2.5 rounded text-sm font-medium cursor-pointer disabled:opacity-50 shrink-0"
            style={{
              backgroundColor: "var(--accent)",
              color: "#FFFFFF",
            }}
          >
            <span>Send</span>
            <ArrowUp className="w-4 h-4" />
          </button>
        </form>
      </div>
    </main>
  );
}
