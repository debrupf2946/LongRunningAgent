import React, { useEffect, useState } from "react";
import {
  CalendarClock,
  FileText,
  Sparkles,
  GitBranch,
  Plus,
} from "lucide-react";
import { ClientsAPI } from "../lib/api";
import { formatRelative } from "../lib/utils";

const EVENT_ICONS = {
  meeting_added: CalendarClock,
  doc_added: FileText,
  sow_generated: Sparkles,
  topic_update: GitBranch,
  client_created: Plus,
};

const EVENT_COLORS = {
  meeting_added: "#1A1A1A",
  doc_added: "#737373",
  sow_generated: "#BF5745",
  topic_update: "#E59434",
  client_created: "#A3A3A3",
};

export default function MasterTimeline({ clientName, refreshKey, onOpenMeeting }) {
  const [events, setEvents] = useState([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    setLoading(true);
    ClientsAPI.timeline(clientName)
      .then(setEvents)
      .finally(() => setLoading(false));
  }, [clientName, refreshKey]);

  if (loading) {
    return <div className="text-text-tertiary text-sm">Loading timeline…</div>;
  }
  if (!events.length) {
    return (
      <div className="text-text-tertiary text-sm py-10">
        No events yet. Send a bot to a meeting to populate this timeline.
      </div>
    );
  }

  return (
    <div>
      <div className="text-[10px] uppercase tracking-widest text-text-tertiary font-semibold mb-2">
        Master timeline
      </div>
      <h2 className="font-display text-3xl tracking-tight text-text-primary mb-10">
        Everything that's happened.
      </h2>
      <div className="relative border-l border-border ml-5 pl-10 space-y-10">
        {events.map((ev) => {
          const Icon = EVENT_ICONS[ev.type] || CalendarClock;
          const color = EVENT_COLORS[ev.type] || "#1A1A1A";
          const clickable = ev.type === "meeting_added" && ev.ref?.meeting_id;
          return (
            <div
              key={ev.id}
              data-testid={`timeline-event-${ev.type}`}
              className={
                "group relative animate-fade-in " +
                (clickable ? "cursor-pointer" : "")
              }
              onClick={() =>
                clickable && onOpenMeeting && onOpenMeeting(ev.ref.meeting_id)
              }
            >
              {/* Icon node */}
              <div
                className="absolute -left-[58px] top-0 w-9 h-9 rounded-full bg-surface border border-border grid place-items-center shadow-card"
                style={{ color }}
              >
                <Icon className="w-4 h-4" />
              </div>
              <div className="flex items-center gap-3 mb-2">
                <span className="text-[10px] uppercase tracking-widest font-semibold text-text-tertiary">
                  {labelForType(ev.type)}
                </span>
                <span className="text-[10px] text-text-tertiary tabular-nums font-mono">
                  {formatRelative(ev.ts)}
                </span>
              </div>
              <div
                className={
                  "font-display text-lg tracking-tight text-text-primary leading-snug " +
                  (clickable ? "group-hover:text-accent transition-colors" : "")
                }
              >
                {ev.title}
              </div>
              {ev.summary && (
                <p className="text-sm text-text-secondary leading-relaxed mt-1">
                  {ev.summary}
                </p>
              )}
              {ev.type === "topic_update" && ev.title?.includes("→") && (
                <TopicDiff title={ev.title} />
              )}
            </div>
          );
        })}
      </div>
    </div>
  );
}

function TopicDiff({ title }) {
  const m = title.match(/:\s*(.+?)\s*→\s*(.+)$/);
  if (!m) return null;
  return (
    <div className="mt-3 inline-flex items-center gap-2 text-[11px] font-mono">
      <span className="px-2 py-1 rounded bg-surface-subtle border border-border text-text-secondary line-through">
        {m[1]}
      </span>
      <span className="text-text-tertiary">→</span>
      <span className="px-2 py-1 rounded bg-accent-subtle border border-accent/20 text-accent font-medium">
        {m[2]}
      </span>
    </div>
  );
}

function labelForType(t) {
  return (
    {
      meeting_added: "Meeting",
      doc_added: "Document",
      sow_generated: "SOW",
      topic_update: "Topic change",
      client_created: "Workspace",
    }[t] || t
  );
}
