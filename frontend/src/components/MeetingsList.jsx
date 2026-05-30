import React, { useEffect, useState } from "react";
import { ClientsAPI } from "../lib/api";
import { formatDate } from "../lib/utils";
import { ChevronRight, Clock, Users } from "lucide-react";

export default function MeetingsList({ clientName, refreshKey, onOpen }) {
  const [meetings, setMeetings] = useState([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    setLoading(true);
    ClientsAPI.meetings(clientName)
      .then(setMeetings)
      .finally(() => setLoading(false));
  }, [clientName, refreshKey]);

  if (loading) return <div className="text-text-tertiary text-sm">Loading meetings…</div>;
  if (!meetings.length)
    return (
      <div className="text-text-tertiary text-sm py-10">
        No meetings yet — click "Send bot to meeting" to begin.
      </div>
    );

  return (
    <div>
      <div className="text-[10px] uppercase tracking-widest text-text-tertiary font-semibold mb-2">
        Meetings
      </div>
      <h2 className="font-display text-3xl tracking-tight text-text-primary mb-10">
        Working sessions.
      </h2>
      <div className="space-y-3">
        {meetings.map((m) => (
          <button
            key={m.id}
            data-testid={`meeting-row-${m.id}`}
            onClick={() => onOpen(m.id)}
            className="w-full text-left bg-surface border border-border rounded-2xl p-5 shadow-card hover:shadow-hover hover:-translate-y-0.5 hover:border-border-focus transition-all duration-300 group"
          >
            <div className="flex items-center justify-between">
              <div className="flex-1 min-w-0">
                <div className="flex items-center gap-3 mb-1.5">
                  <StatusBadge stage={m.stage} status={m.status} />
                  <span className="text-xs text-text-tertiary tabular-nums font-mono">
                    {formatDate(m.date)}
                  </span>
                </div>
                <div className="font-display text-lg tracking-tight text-text-primary group-hover:text-accent transition-colors truncate">
                  {m.title}
                </div>
                <div className="flex items-center gap-4 mt-2 text-xs text-text-secondary">
                  {m.duration_min && (
                    <span className="inline-flex items-center gap-1.5">
                      <Clock className="w-3 h-3" />
                      {m.duration_min} min
                    </span>
                  )}
                  {m.participants?.length > 0 && (
                    <span className="inline-flex items-center gap-1.5">
                      <Users className="w-3 h-3" />
                      {m.participants.length} participants
                    </span>
                  )}
                </div>
              </div>
              <ChevronRight className="w-4 h-4 text-text-tertiary group-hover:text-text-primary transition-colors" />
            </div>
          </button>
        ))}
      </div>
    </div>
  );
}

export function StatusBadge({ stage, status }) {
  if (status === "error" || stage === "error") {
    return (
      <span className="inline-flex items-center gap-1.5 px-2 py-0.5 rounded-full bg-red-50 text-status-recording text-[10px] font-medium border border-red-100 uppercase tracking-wider">
        <span className="w-1.5 h-1.5 rounded-full bg-status-recording" />
        Error
      </span>
    );
  }
  if (status === "done" || stage === "complete") {
    return (
      <span className="inline-flex items-center gap-1.5 px-2 py-0.5 rounded-full bg-emerald-50 text-status-success text-[10px] font-medium border border-emerald-100 uppercase tracking-wider">
        <span className="w-1.5 h-1.5 rounded-full bg-status-success" />
        Processed
      </span>
    );
  }
  if (stage === "recording") {
    return (
      <span className="inline-flex items-center gap-1.5 px-2 py-0.5 rounded-full bg-red-50 text-status-recording text-[10px] font-medium border border-red-100 uppercase tracking-wider">
        <span className="w-1.5 h-1.5 rounded-full bg-status-recording animate-pulse-dot" />
        Recording
      </span>
    );
  }
  return (
    <span className="inline-flex items-center gap-1.5 px-2 py-0.5 rounded-full bg-orange-50 text-status-processing text-[10px] font-medium border border-orange-100 uppercase tracking-wider">
      <span className="w-1.5 h-1.5 rounded-full bg-status-processing animate-pulse-dot" />
      {stage || "Processing"}
    </span>
  );
}
