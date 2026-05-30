import React, { useEffect, useState } from "react";
import ReactMarkdown from "react-markdown";
import { ClientsAPI, API_BASE } from "../lib/api";
import { formatDate, formatClock } from "../lib/utils";
import { ArrowLeft, Clock, Users, ListChecks, Image as ImageIcon } from "lucide-react";
import { StatusBadge } from "./MeetingsList";

const FALLBACK_KEYFRAME_IMAGES = [
  "https://images.unsplash.com/photo-1748006708587-4b252a6e17fd?crop=entropy&cs=srgb&fm=jpg&w=600&q=80",
  "https://images.unsplash.com/photo-1692255359792-bc8bf9985925?crop=entropy&cs=srgb&fm=jpg&w=600&q=80",
  "https://images.unsplash.com/photo-1556761175-5973dc0f32e7?crop=entropy&cs=srgb&fm=jpg&w=600&q=80",
  "https://images.unsplash.com/photo-1551836022-d5d88e9218df?crop=entropy&cs=srgb&fm=jpg&w=600&q=80",
];

const KIND_COLORS = {
  decision: "#327A59",
  discussion: "#737373",
  action: "#BF5745",
  slide_change: "#E59434",
};

export default function MeetingDetail({ clientName, meetingId, onBack }) {
  const [data, setData] = useState(null);

  useEffect(() => {
    setData(null);
    ClientsAPI.meeting(clientName, meetingId).then(setData);
  }, [clientName, meetingId]);

  if (!data)
    return (
      <div className="text-text-tertiary text-sm py-10">Loading meeting…</div>
    );

  const { meta, notes_markdown, transcript, slides, inner_timeline } = data;
  const isProcessing = meta.status !== "done" && meta.status !== "error";
  const isError = meta.status === "error";

  return (
    <div className="animate-fade-in">
      <button
        onClick={onBack}
        data-testid="back-to-meetings"
        className="inline-flex items-center gap-2 text-sm text-text-secondary hover:text-text-primary transition-colors mb-6"
      >
        <ArrowLeft className="w-4 h-4" /> All meetings
      </button>

      <div className="flex items-center gap-3 mb-3">
        <StatusBadge stage={meta.stage} status={meta.status} />
        <span className="text-xs text-text-tertiary tabular-nums font-mono">
          {formatDate(meta.date)}
        </span>
      </div>
      <h1 className="font-display text-4xl tracking-tight text-text-primary leading-tight mb-3">
        {meta.title}
      </h1>
      <div className="flex items-center gap-5 text-xs text-text-secondary mb-10">
        {meta.duration_min && (
          <span className="inline-flex items-center gap-1.5">
            <Clock className="w-3 h-3" /> {meta.duration_min} min
          </span>
        )}
        {meta.participants?.length > 0 && (
          <span className="inline-flex items-center gap-1.5">
            <Users className="w-3 h-3" /> {meta.participants.join(", ")}
          </span>
        )}
      </div>

      {isError ? (
        <div className="bg-surface border border-red-100 rounded-2xl p-7 shadow-card">
          <div className="text-[10px] uppercase tracking-widest text-status-recording font-semibold mb-2">
            Pipeline error
          </div>
          <p className="text-sm text-text-secondary leading-relaxed">
            {meta.error || "The Recall.ai bot couldn't join this meeting. This is normal for test meeting URLs — try a real Google Meet link."}
          </p>
        </div>
      ) : isProcessing ? (
        <ProcessingStages clientName={clientName} meetingId={meetingId} />
      ) : (
        <>
          {/* Notes / MoM */}
          <section className="bg-surface border border-border rounded-2xl p-7 shadow-card mb-8">
            <SectionLabel icon={ListChecks} text="Minutes of Meeting" />
            <div className="prose-sow mt-3">
              <ReactMarkdown>{notes_markdown}</ReactMarkdown>
            </div>
          </section>

          {/* Keyframes */}
          {slides?.slides?.length > 0 && (
            <section className="mb-8">
              <SectionLabel icon={ImageIcon} text="Slide Keyframes" />
              <div className="mt-4 grid grid-cols-2 md:grid-cols-3 gap-4">
                {slides.slides.map((s, i) => {
                  const realUrl = `${API_BASE}/clients/${clientName}/meetings/${meetingId}/keyframes/${s.frame}`;
                  return (
                  <div
                    key={s.frame}
                    className="bg-surface border border-border rounded-xl overflow-hidden shadow-card hover:shadow-hover transition-all duration-300"
                  >
                    <img
                      src={realUrl}
                      alt={s.title}
                      className="h-32 w-full object-cover bg-surface-subtle"
                      onError={(e) => {
                        e.currentTarget.src =
                          FALLBACK_KEYFRAME_IMAGES[i % FALLBACK_KEYFRAME_IMAGES.length];
                      }}
                    />
                    <div className="p-3">
                      <div className="flex items-center justify-between mb-1">
                        <span className="text-[10px] uppercase tracking-widest font-semibold text-text-tertiary">
                          {s.title}
                        </span>
                        <span className="text-[10px] font-mono text-text-tertiary tabular-nums">
                          {formatClock(s.t)}
                        </span>
                      </div>
                      <p className="text-xs text-text-secondary leading-relaxed line-clamp-2">
                        {s.description}
                      </p>
                    </div>
                  </div>
                );})}
              </div>
            </section>
          )}

          {/* Inner timeline */}
          {inner_timeline?.events?.length > 0 && (
            <section className="mb-8">
              <SectionLabel text="Inner timeline" />
              <div className="mt-4 bg-surface border border-border rounded-2xl p-6 shadow-card">
                <div className="relative border-l border-border ml-3 pl-6 space-y-5">
                  {inner_timeline.events.map((e, i) => (
                    <div key={i} className="relative">
                      <div
                        className="absolute -left-[31px] top-1 w-2 h-2 rounded-full"
                        style={{ backgroundColor: KIND_COLORS[e.kind] || "#A3A3A3" }}
                      />
                      <div className="flex items-baseline gap-3 mb-0.5">
                        <span
                          className="text-[10px] uppercase tracking-widest font-semibold"
                          style={{ color: KIND_COLORS[e.kind] || "#737373" }}
                        >
                          {e.kind.replace("_", " ")}
                        </span>
                        <span className="text-[10px] font-mono text-text-tertiary tabular-nums">
                          {formatClock(e.t_start)}
                        </span>
                        <span className="text-[10px] text-text-tertiary uppercase tracking-wider">
                          · {e.topic}
                        </span>
                      </div>
                      <p className="text-sm text-text-primary leading-relaxed">
                        {e.text}
                      </p>
                    </div>
                  ))}
                </div>
              </div>
            </section>
          )}

          {/* Transcript */}
          {transcript?.segments?.length > 0 && (
            <section className="mb-8">
              <SectionLabel text="Transcript excerpts" />
              <div className="mt-4 bg-surface border border-border rounded-2xl p-6 shadow-card space-y-4">
                {transcript.segments.map((s, i) => (
                  <div key={i} className="flex gap-4">
                    <div className="text-[10px] font-mono text-text-tertiary tabular-nums pt-1 min-w-[40px]">
                      {formatClock(s.start)}
                    </div>
                    <div className="flex-1">
                      <div className="text-xs font-semibold text-text-primary mb-0.5">
                        {s.speaker}
                      </div>
                      <p className="text-sm text-text-secondary leading-relaxed">
                        {s.text}
                      </p>
                    </div>
                  </div>
                ))}
              </div>
            </section>
          )}
        </>
      )}
    </div>
  );
}

function SectionLabel({ icon: Icon, text }) {
  return (
    <div className="flex items-center gap-2 text-[10px] uppercase tracking-widest font-semibold text-text-tertiary">
      {Icon && <Icon className="w-3 h-3" />} {text}
    </div>
  );
}

const STAGES = [
  { key: "joining", label: "Joining call" },
  { key: "recording", label: "Recording" },
  { key: "downloading", label: "Downloading media" },
  { key: "transcribing", label: "Transcribing (Whisper)" },
  { key: "extracting_slides", label: "Extracting slides" },
  { key: "writing_notes", label: "Writing minutes" },
  { key: "complete", label: "Complete" },
];

function ProcessingStages({ clientName, meetingId }) {
  const [stage, setStage] = useState("joining");

  useEffect(() => {
    let alive = true;
    const tick = async () => {
      try {
        const r = await ClientsAPI.meetingStatus(clientName, meetingId);
        if (!alive) return;
        setStage(r.stage || "joining");
        if (r.status === "done") {
          // reload page-level data after a beat
          setTimeout(() => window.location.reload(), 800);
        }
      } catch (e) {}
    };
    const id = setInterval(tick, 1500);
    tick();
    return () => {
      alive = false;
      clearInterval(id);
    };
  }, [clientName, meetingId]);

  const currentIdx = STAGES.findIndex((s) => s.key === stage);
  return (
    <div className="bg-surface border border-border rounded-2xl p-8 shadow-card">
      <SectionLabel text="Live pipeline" />
      <h3 className="font-display text-2xl tracking-tight text-text-primary mt-3 mb-1">
        Processing your meeting…
      </h3>
      <p className="text-sm text-text-secondary mb-7">
        Each stage takes a few seconds. Stay on this page or come back later.
      </p>
      <div className="space-y-4">
        {STAGES.map((s, i) => {
          const state =
            i < currentIdx ? "done" : i === currentIdx ? "active" : "pending";
          return (
            <div
              key={s.key}
              className="flex items-center gap-4"
              data-testid={`pipeline-stage-${s.key}`}
            >
              <div
                className={
                  "w-6 h-6 rounded-full grid place-items-center text-[10px] font-mono " +
                  (state === "done"
                    ? "bg-status-success text-white"
                    : state === "active"
                    ? "bg-accent text-white animate-pulse-dot"
                    : "bg-surface-subtle text-text-tertiary border border-border")
                }
              >
                {state === "done" ? "✓" : i + 1}
              </div>
              <div
                className={
                  "text-sm " +
                  (state === "active"
                    ? "text-text-primary font-medium"
                    : state === "done"
                    ? "text-text-secondary"
                    : "text-text-tertiary")
                }
              >
                {s.label}
              </div>
              {state === "active" && (
                <span className="text-[10px] uppercase tracking-widest text-accent font-semibold ml-auto">
                  In progress
                </span>
              )}
            </div>
          );
        })}
      </div>
    </div>
  );
}
