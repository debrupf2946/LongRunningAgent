import React, { useEffect, useRef, useState } from "react";
import {
  Send,
  Sparkles,
  FileDown,
  Loader2,
  MessageSquare,
} from "lucide-react";
import ReactMarkdown from "react-markdown";
import { ClientsAPI, API_BASE } from "../lib/api";
import { toast } from "sonner";

const SUGGESTIONS = [
  "Generate SOW",
  "What did we decide about pricing?",
  "Summarize what's changed since kickoff",
  "What are the open questions?",
];

export default function ChatPanel({ clientName, onSowGenerated }) {
  const [messages, setMessages] = useState([
    {
      role: "assistant",
      text: `Hi — I'm your SOW assistant for **${clientName.toUpperCase()}**. I've read every meeting, transcript, and document in this workspace. Try _"Generate SOW"_, or ask anything about the engagement.`,
    },
  ]);
  const [input, setInput] = useState("");
  const [sending, setSending] = useState(false);
  const [sessionId, setSessionId] = useState(null);
  const [sows, setSows] = useState([]);
  const scrollRef = useRef(null);

  useEffect(() => {
    ClientsAPI.sows(clientName).then(setSows).catch(() => {});
  }, [clientName]);

  useEffect(() => {
    scrollRef.current?.scrollTo({
      top: scrollRef.current.scrollHeight,
      behavior: "smooth",
    });
  }, [messages, sending]);

  const send = async (text) => {
    const msg = (text ?? input).trim();
    if (!msg || sending) return;
    setInput("");
    setMessages((m) => [...m, { role: "user", text: msg }]);
    setSending(true);
    try {
      const r = await ClientsAPI.chat(clientName, msg, sessionId);
      setSessionId(r.session_id);
      setMessages((m) => [
        ...m,
        {
          role: "assistant",
          text: r.reply,
          citations: r.citations || [],
          sow: r.sow,
        },
      ]);
      if (r.sow_generated && r.sow) {
        const updated = await ClientsAPI.sows(clientName);
        setSows(updated);
        toast.success(`SOW ${r.sow.version} ready`);
        onSowGenerated && onSowGenerated();
      }
    } catch (e) {
      toast.error("Chat failed");
      setMessages((m) => [
        ...m,
        { role: "assistant", text: "Sorry — something went wrong." },
      ]);
    } finally {
      setSending(false);
    }
  };

  const latestSow = sows[0];

  return (
    <aside
      className="w-[380px] xl:w-[420px] bg-surface border-l border-border flex flex-col h-full shadow-chat"
      data-testid="chat-panel"
    >
      {/* Header */}
      <div className="px-6 py-5 border-b border-border">
        <div className="flex items-center gap-2 mb-1">
          <MessageSquare className="w-4 h-4 text-accent" />
          <span className="text-[10px] uppercase tracking-widest text-text-tertiary font-semibold">
            Agent
          </span>
        </div>
        <div className="font-display text-lg tracking-tight text-text-primary">
          SOW Copilot
        </div>
      </div>

      {/* SOW pill */}
      {latestSow && (
        <div className="px-6 pt-4">
          <a
            href={`${API_BASE}/clients/${clientName}/sow/${latestSow.filename}`}
            target="_blank"
            rel="noreferrer"
            data-testid="download-sow-btn"
            className="block w-full bg-accent hover:bg-accent-hover text-white rounded-xl px-4 py-3 transition-all hover:shadow-hover"
          >
            <div className="flex items-center gap-3">
              <FileDown className="w-5 h-5" />
              <div className="flex-1 min-w-0">
                <div className="text-[10px] uppercase tracking-widest font-semibold opacity-80">
                  Latest draft
                </div>
                <div className="text-sm font-medium truncate">
                  SOW {latestSow.version} · {(latestSow.size / 1024).toFixed(0)} KB
                </div>
              </div>
            </div>
          </a>
        </div>
      )}

      {/* Messages */}
      <div ref={scrollRef} className="flex-1 overflow-y-auto px-5 py-5 space-y-4">
        {messages.map((m, i) => (
          <Message key={i} m={m} clientName={clientName} />
        ))}
        {sending && (
          <div className="flex items-center gap-2 text-xs text-text-tertiary pl-3">
            <Loader2 className="w-3 h-3 animate-spin" />
            Thinking…
          </div>
        )}
      </div>

      {/* Suggestions */}
      {messages.length <= 1 && (
        <div className="px-5 pb-3 flex flex-wrap gap-2">
          {SUGGESTIONS.map((s) => (
            <button
              key={s}
              data-testid={`suggestion-${s.replace(/\s+/g, "-").toLowerCase()}`}
              onClick={() => send(s)}
              className="text-xs px-3 py-1.5 rounded-full bg-surface-subtle border border-border text-text-secondary hover:text-text-primary hover:border-border-focus transition-colors"
            >
              {s}
            </button>
          ))}
        </div>
      )}

      {/* Input */}
      <div className="border-t border-border p-4">
        <form
          onSubmit={(e) => {
            e.preventDefault();
            send();
          }}
          className="flex items-center gap-2 bg-surface-subtle border border-border rounded-2xl pl-4 pr-2 py-2 focus-within:border-border-focus transition-colors"
        >
          <input
            data-testid="chat-input"
            value={input}
            onChange={(e) => setInput(e.target.value)}
            placeholder="Ask anything, or 'Generate SOW'…"
            disabled={sending}
            className="flex-1 bg-transparent text-sm text-text-primary placeholder:text-text-tertiary focus:outline-none"
          />
          <button
            type="submit"
            data-testid="chat-send"
            disabled={!input.trim() || sending}
            className="w-8 h-8 grid place-items-center rounded-full bg-text-primary hover:bg-black text-white disabled:opacity-30 transition-all"
          >
            <Send className="w-3.5 h-3.5" />
          </button>
        </form>
        <div className="text-[10px] text-text-tertiary mt-2 pl-1">
          Powered by Claude · Reads the entire client folder
        </div>
      </div>
    </aside>
  );
}

function Message({ m, clientName }) {
  if (m.role === "user") {
    return (
      <div className="flex justify-end">
        <div
          data-testid="chat-user-msg"
          className="bg-surface-subtle border border-border text-text-primary rounded-2xl rounded-tr-sm px-4 py-2.5 text-sm max-w-[90%] leading-relaxed"
        >
          {m.text}
        </div>
      </div>
    );
  }
  return (
    <div className="flex flex-col gap-2 pr-2 animate-fade-in" data-testid="chat-ai-msg">
      <div className="flex items-center gap-2">
        <Sparkles className="w-3 h-3 text-accent" />
        <span className="text-[10px] uppercase tracking-widest text-text-tertiary font-semibold">
          Copilot
        </span>
      </div>
      <div className="prose-sow text-sm text-text-primary leading-relaxed">
        <ReactMarkdown>{m.text}</ReactMarkdown>
      </div>
      {m.citations?.length > 0 && (
        <div className="flex flex-wrap gap-1.5 mt-1">
          {m.citations.map((c, i) => (
            <span
              key={i}
              className="text-[10px] font-mono px-2 py-0.5 rounded bg-accent-subtle text-accent border border-accent/15"
            >
              [{c.meeting}, {c.ts}]
            </span>
          ))}
        </div>
      )}
      {m.sow && (
        <a
          href={`${API_BASE}/clients/${clientName}/sow/${m.sow.filename}`}
          target="_blank"
          rel="noreferrer"
          data-testid="inline-download-sow"
          className="inline-flex items-center gap-2 mt-2 self-start text-xs font-medium bg-text-primary hover:bg-black text-white px-3 py-1.5 rounded-full transition-all"
        >
          <FileDown className="w-3.5 h-3.5" /> Download SOW {m.sow.version}
        </a>
      )}
    </div>
  );
}
