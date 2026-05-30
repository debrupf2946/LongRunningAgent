import React, { useState } from "react";
import { X } from "lucide-react";
import { ClientsAPI } from "../lib/api";
import { toast } from "sonner";

export default function NewClientModal({ onClose, onCreated }) {
  const [name, setName] = useState("");
  const [description, setDescription] = useState("");
  const [submitting, setSubmitting] = useState(false);

  const submit = async (e) => {
    e.preventDefault();
    if (!name.trim()) return;
    setSubmitting(true);
    try {
      await ClientsAPI.create({
        name: name.trim().toLowerCase().replace(/[^a-z0-9_-]+/g, "-"),
        description,
      });
      toast.success("Client created");
      onCreated();
    } catch (err) {
      toast.error(err.response?.data?.detail || "Failed to create client");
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
              New Workspace
            </div>
            <h2 className="font-display text-2xl tracking-tight text-text-primary">
              Add a client
            </h2>
          </div>
          <button
            type="button"
            data-testid="close-new-client"
            onClick={onClose}
            className="text-text-tertiary hover:text-text-primary transition-colors"
          >
            <X className="w-5 h-5" />
          </button>
        </div>
        <div className="space-y-5">
          <div>
            <label className="text-xs uppercase tracking-widest text-text-tertiary font-semibold">
              Client name
            </label>
            <input
              data-testid="new-client-name"
              value={name}
              onChange={(e) => setName(e.target.value)}
              autoFocus
              placeholder="e.g. Patagonia"
              className="mt-2 w-full px-4 py-3 bg-surface-subtle border border-border rounded-xl text-sm text-text-primary placeholder:text-text-tertiary focus:outline-none focus:border-border-focus"
            />
          </div>
          <div>
            <label className="text-xs uppercase tracking-widest text-text-tertiary font-semibold">
              One-line description
            </label>
            <input
              data-testid="new-client-description"
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              placeholder="What's the deal?"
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
            data-testid="submit-new-client"
            disabled={submitting || !name.trim()}
            className="px-5 py-2 text-sm font-medium bg-text-primary hover:bg-black text-white rounded-full transition-all disabled:opacity-40"
          >
            {submitting ? "Creating…" : "Create workspace"}
          </button>
        </div>
      </form>
    </div>
  );
}
