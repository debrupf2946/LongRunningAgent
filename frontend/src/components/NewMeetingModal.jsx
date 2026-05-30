import React, { useState } from "react";
import { X, Video } from "lucide-react";
import { ClientsAPI } from "../lib/api";
import { toast } from "sonner";

export default function NewMeetingModal({ clientName, onClose, onStarted }) {
  const [url, setUrl] = useState("https://meet.google.com/");
  const [title, setTitle] = useState("");
  const [submitting, setSubmitting] = useState(false);

  const submit = async (e) => {
    e.preventDefault();
    if (!url.trim()) return;
    setSubmitting(true);
    try {
      const m = await ClientsAPI.startMeeting(clientName, {
        meeting_url: url.trim(),
        title: title.trim() || undefined,
      });
      toast.success("Bot dispatched");
      onStarted(m);
    } catch (err) {
      toast.error("Failed to start meeting");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div
      className="fixed inset-0 z-50 bg-black/30 backdrop-blur-sm grid place-items-center px-4 animate-fade-in"
      onClick={onClose}
    >
      <form
        onClick={(e) => e.stopPropagation()}
        onSubmit={submit}
        className="bg-surface w-full max-w-md rounded-2xl shadow-hover border border-border p-8 animate-slide-up"
      >
        <div className="flex items-start justify-between mb-6">
          <div>
            <div className="text-[10px] uppercase tracking-widest text-accent font-semibold mb-2">
              Send Bot
            </div>
            <h2 className="font-display text-2xl tracking-tight text-text-primary">
              Join a live meeting
            </h2>
            <p className="text-sm text-text-secondary mt-2 leading-relaxed">
              Paste a Google Meet link and we'll send a recording bot. The pipeline
              will transcribe, extract slides, and write minutes.
            </p>
          </div>
          <button
            type="button"
            data-testid="close-new-meeting"
            onClick={onClose}
            className="text-text-tertiary hover:text-text-primary transition-colors"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        <div className="space-y-5">
          <div>
            <label className="text-xs uppercase tracking-widest text-text-tertiary font-semibold">
              Meeting URL
            </label>
            <div className="mt-2 flex items-center gap-2 bg-surface-subtle border border-border rounded-xl px-3 py-2.5 focus-within:border-border-focus">
              <Video className="w-4 h-4 text-text-tertiary" />
              <input
                data-testid="meeting-url-input"
                value={url}
                onChange={(e) => setUrl(e.target.value)}
                autoFocus
                placeholder="https://meet.google.com/abc-defg-hij"
                className="flex-1 bg-transparent text-sm text-text-primary placeholder:text-text-tertiary focus:outline-none"
              />
            </div>
          </div>
          <div>
            <label className="text-xs uppercase tracking-widest text-text-tertiary font-semibold">
              Optional title
            </label>
            <input
              data-testid="meeting-title-input"
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              placeholder="Weekly sync"
              className="mt-2 w-full px-4 py-3 bg-surface-subtle border border-border rounded-xl text-sm text-text-primary placeholder:text-text-tertiary focus:outline-none focus:border-border-focus"
            />
          </div>
        </div>

        <div className="flex items-center justify-end gap-3 mt-8">
          <button
            type="button"
            onClick={onClose}
            className="px-4 py-2 text-sm text-text-secondary hover:text-text-primary transition-colors"
          >
            Cancel
          </button>
          <button
            type="submit"
            data-testid="submit-meeting"
            disabled={submitting}
            className="px-5 py-2 text-sm font-medium bg-text-primary hover:bg-black text-white rounded-full transition-all disabled:opacity-40"
          >
            {submitting ? "Dispatching…" : "Send bot"}
          </button>
        </div>
      </form>
    </div>
  );
}
