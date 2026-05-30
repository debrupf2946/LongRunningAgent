import React, { useEffect, useRef, useState, useCallback } from "react";
import {
  Send,
  Sparkles,
  FileDown,
  Loader2,
  MessageSquare,
  Plus,
  ChevronDown,
  Trash2,
  History,
  FileText,
} from "lucide-react";
import ReactMarkdown from "react-markdown";
import { ClientsAPI, API_BASE } from "../lib/api";
import { formatRelative } from "../lib/utils";
import { toast } from "sonner";

const SUGGESTIONS = [
  "Generate SOW",
  "What did we decide about pricing?",
  "Summarize what's changed since kickoff",
  "What are the open questions?",
];

const WELCOME_MSG = (clientName) => ({
  role: "assistant",
  text: `Hi — I'm your SOW assistant for **${clientName.toUpperCase()}**. I've read every meeting, transcript, and document in this workspace. Try _"Generate SOW"_, or ask anything about the engagement.`,
  welcome: true,
});

export default function ChatPanel({ clientName, onSowGenerated }) {
  const [threads, setThreads] = useState([]);
  const [currentThreadId, setCurrentThreadId] = useState(null);
  const [messages, setMessages] = useState([WELCOME_MSG(clientName)]);
  const [input, setInput] = useState("");
  const [sending, setSending] = useState(false);
  const [sows, setSows] = useState([]);
  const [showThreads, setShowThreads] = useState(false);
  const [showDrafts, setShowDrafts] = useState(false);
  const scrollRef = useRef(null);

  // Load threads + SOWs on mount (and when client changes)
  const reloadThreads = useCallback(async () => {
    try {
      const t = await ClientsAPI.threads(clientName);
      setThreads(t);
      return t;
    } catch (e) {
      return [];
    }
  }, [clientName]);

  const reloadSows = useCallback(async () => {
    try {
      const s = await ClientsAPI.sows(clientName);
      setSows(s);
    } catch (e) {}
  }, [clientName]);

  useEffect(() => {
    (async () => {
      const t = await reloadThreads();
      await reloadSows();
      // If threads exist, auto-load the most recent
      if (t.length > 0) {
        await loadThread(t[0].id);
      } else {
        setCurrentThreadId(null);
        setMessages([WELCOME_MSG(clientName)]);
      }
    })();
    // eslint-disable-next-line
  }, [clientName]);

  useEffect(() => {
    scrollRef.current?.scrollTo({
      top: scrollRef.current.scrollHeight,
      behavior: "smooth",
    });
  }, [messages, sending]);

  const loadThread = async (threadId) => {
    setShowThreads(false);
    try {
      const t = await ClientsAPI.thread(clientName, threadId);
      setCurrentThreadId(t.id);
      if (!t.messages || t.messages.length === 0) {
        setMessages([WELCOME_MSG(clientName)]);
      } else {
        setMessages(t.messages);
      }
    } catch (e) {
      toast.error("Couldn't load thread");
    }
  };

  const newThread = async () => {
    setShowThreads(false);
    try {
      const t = await ClientsAPI.createThread(clientName);
      setCurrentThreadId(t.id);
      setMessages([WELCOME_MSG(clientName)]);
      await reloadThreads();
    } catch (e) {
      toast.error("Couldn't create thread");
    }
  };

  const removeThread = async (id, e) => {
    e?.stopPropagation();
    try {
      await ClientsAPI.deleteThread(clientName, id);
      const remaining = threads.filter((t) => t.id !== id);
      setThreads(remaining);
      if (currentThreadId === id) {
        if (remaining.length > 0) {
          await loadThread(remaining[0].id);
        } else {
          setCurrentThreadId(null);
          setMessages([WELCOME_MSG(clientName)]);
        }
      }
    } catch (e) {
      toast.error("Couldn't delete thread");
    }
  };

  const send = async (text) => {
    const msg = (text ?? input).trim();
    if (!msg || sending) return;
    setInput("");
    setMessages((m) => [
      ...m.filter((x) => !x.welcome),
      { role: "user", text: msg },
    ]);
    setSending(true);
    try {
      const r = await ClientsAPI.chat(clientName, msg, currentThreadId);
      setCurrentThreadId(r.session_id);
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
        await reloadSows();
        toast.success(`SOW ${r.sow.version} ready`);
        onSowGenerated && onSowGenerated();
      }
      await reloadThreads();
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
  const currentThread = threads.find((t) => t.id === currentThreadId);

  return (
    <aside
      className="w-[380px] xl:w-[420px] bg-surface border-l border-border flex flex-col h-full shadow-chat"
      data-testid="chat-panel"
    >
      {/* Header: Thread switcher + new */}
      <div className="px-5 py-4 border-b border-border relative">
        <div className="flex items-center gap-2 mb-1">
          <MessageSquare className="w-3.5 h-3.5 text-accent" />
          <span className="text-[10px] uppercase tracking-widest text-text-tertiary font-semibold">
            SOW Copilot
          </span>
        </div>
        <div className="flex items-center gap-2 mt-1">
          <button
            data-testid="thread-switcher"
            onClick={() => setShowThreads((s) => !s)}
            className="flex-1 min-w-0 flex items-center gap-2 text-left bg-surface-subtle hover:bg-border rounded-lg px-3 py-2 transition-colors"
          >
            <History className="w-3.5 h-3.5 text-text-tertiary shrink-0" />
            <span className="text-sm text-text-primary font-medium truncate flex-1">
              {currentThread?.title || "New thread"}
            </span>
            <ChevronDown
              className={
                "w-3.5 h-3.5 text-text-tertiary transition-transform " +
                (showThreads ? "rotate-180" : "")
              }
            />
          </button>
          <button
            data-testid="new-thread-btn"
            onClick={newThread}
            title="New thread"
            className="w-9 h-9 grid place-items-center rounded-lg bg-text-primary hover:bg-black text-white transition-all"
          >
            <Plus className="w-4 h-4" />
          </button>
        </div>

        {showThreads && (
          <div
            data-testid="threads-dropdown"
            className="absolute top-full left-5 right-5 mt-2 bg-surface border border-border rounded-xl shadow-hover overflow-hidden z-20 max-h-[320px] overflow-y-auto animate-fade-in"
          >
            {threads.length === 0 ? (
              <div className="px-4 py-6 text-center text-xs text-text-tertiary">
                No previous threads
              </div>
            ) : (
              threads.map((t) => (
                <button
                  key={t.id}
                  data-testid={`thread-${t.id}`}
                  onClick={() => loadThread(t.id)}
                  className={
                    "w-full text-left px-4 py-3 border-b border-border last:border-0 hover:bg-surface-subtle transition-colors group " +
                    (t.id === currentThreadId ? "bg-accent-subtle" : "")
                  }
                >
                  <div className="flex items-start justify-between gap-2">
                    <div className="min-w-0 flex-1">
                      <div className="text-sm text-text-primary font-medium truncate">
                        {t.title || "New thread"}
                      </div>
                      <div className="text-[11px] text-text-tertiary mt-0.5 flex items-center gap-2">
                        <span className="font-mono tabular-nums">
                          {formatRelative(t.updated_at)}
                        </span>
                        <span>·</span>
                        <span>
                          {t.message_count} msg{t.message_count === 1 ? "" : "s"}
                        </span>
                      </div>
                    </div>
                    <span
                      data-testid={`delete-thread-${t.id}`}
                      onClick={(e) => removeThread(t.id, e)}
                      className="text-text-tertiary hover:text-status-recording opacity-0 group-hover:opacity-100 transition-opacity p-1"
                    >
                      <Trash2 className="w-3.5 h-3.5" />
                    </span>
                  </div>
                </button>
              ))
            )}
          </div>
        )}
      </div>

      {/* Drafts pill (latest + collapsible older versions) */}
      {latestSow && (
        <div className="px-5 pt-4">
          <a
            href={`${API_BASE}/clients/${clientName}/sow/${latestSow.filename}`}
            target="_blank"
            rel="noreferrer"
            data-testid="download-sow-btn"
            className="block w-full bg-accent hover:bg-accent-hover text-white rounded-xl px-4 py-3 transition-all hover:shadow-hover"
          >
            <div className="flex items-center gap-3">
              <FileDown className="w-5 h-5 shrink-0" />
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
          {sows.length > 1 && (
            <button
              data-testid="toggle-drafts"
              onClick={() => setShowDrafts((s) => !s)}
              className="mt-2 w-full flex items-center justify-between text-[11px] text-text-secondary hover:text-text-primary px-1 py-1 transition-colors"
            >
              <span>
                {showDrafts ? "Hide" : "Show"} {sows.length - 1} older draft
                {sows.length - 1 === 1 ? "" : "s"}
              </span>
              <ChevronDown
                className={
                  "w-3.5 h-3.5 transition-transform " + (showDrafts ? "rotate-180" : "")
                }
              />
            </button>
          )}
          {showDrafts && sows.length > 1 && (
            <div className="mt-1 space-y-1 animate-fade-in">
              {sows.slice(1).map((s) => (
                <a
                  key={s.filename}
                  href={`${API_BASE}/clients/${clientName}/sow/${s.filename}`}
                  target="_blank"
                  rel="noreferrer"
                  data-testid={`download-sow-${s.version}`}
                  className="flex items-center gap-3 px-3 py-2 rounded-lg bg-surface-subtle hover:bg-border transition-colors"
                >
                  <FileText className="w-3.5 h-3.5 text-text-tertiary shrink-0" />
                  <div className="flex-1 min-w-0">
                    <div className="text-xs text-text-primary font-medium">
                      SOW {s.version}
                    </div>
                    <div className="text-[10px] text-text-tertiary font-mono tabular-nums">
                      {formatRelative(s.generated_at)} · {(s.size / 1024).toFixed(0)} KB
                    </div>
                  </div>
                  <FileDown className="w-3.5 h-3.5 text-text-tertiary" />
                </a>
              ))}
            </div>
          )}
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

      {/* Suggestions (only on welcome screen) */}
      {messages.length === 1 && messages[0].welcome && (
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
