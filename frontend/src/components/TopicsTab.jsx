import React, { useEffect, useState } from "react";
import { ClientsAPI } from "../lib/api";
import { GitBranch } from "lucide-react";
import { formatDate } from "../lib/utils";

export default function TopicsTab({ clientName, refreshKey }) {
  const [topics, setTopics] = useState({});
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    setLoading(true);
    ClientsAPI.topics(clientName)
      .then(setTopics)
      .finally(() => setLoading(false));
  }, [clientName, refreshKey]);

  if (loading) return <div className="text-text-tertiary text-sm">Loading…</div>;
  const names = Object.keys(topics || {});
  if (!names.length)
    return (
      <div className="text-text-tertiary text-sm py-10">
        No topic threads yet — topics form once meetings are processed.
      </div>
    );

  return (
    <div>
      <div className="text-[10px] uppercase tracking-widest text-text-tertiary font-semibold mb-2">
        Topic threads
      </div>
      <h2 className="font-display text-3xl tracking-tight text-text-primary mb-10">
        How decisions evolved.
      </h2>
      <div className="space-y-8">
        {names.map((topicName) => (
          <div key={topicName} className="bg-surface border border-border rounded-2xl p-7 shadow-card">
            <div className="flex items-center gap-2 mb-5">
              <GitBranch className="w-4 h-4 text-accent" />
              <h3 className="font-display text-xl tracking-tight text-text-primary">
                {topicName}
              </h3>
              <span className="text-xs text-text-tertiary tabular-nums">
                · {topics[topicName].length} update
                {topics[topicName].length === 1 ? "" : "s"}
              </span>
            </div>
            <div className="relative border-l border-border ml-2 pl-6 space-y-5">
              {topics[topicName].map((e, i) => (
                <div key={i} className="relative" data-testid={`topic-${topicName}-entry-${i}`}>
                  <div className="absolute -left-[31px] top-1 w-2 h-2 rounded-full bg-accent" />
                  <div className="flex items-baseline gap-3 mb-1">
                    <span className="text-[10px] uppercase tracking-widest text-text-tertiary font-semibold">
                      {e.meeting_title}
                    </span>
                    <span className="text-[10px] font-mono text-text-tertiary tabular-nums">
                      {formatDate(e.ts)}
                    </span>
                  </div>
                  <div className="text-sm text-text-primary font-medium">{e.value}</div>
                  {e.note && (
                    <div className="text-xs text-text-secondary mt-0.5">{e.note}</div>
                  )}
                </div>
              ))}
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
