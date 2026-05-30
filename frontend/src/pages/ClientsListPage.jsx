import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Plus, Search, ArrowUpRight, Sparkles, Briefcase } from "lucide-react";
import { ClientsAPI } from "../lib/api";
import { initials, formatRelative } from "../lib/utils";
import NewClientModal from "../components/NewClientModal";

export default function ClientsListPage() {
  const [clients, setClients] = useState([]);
  const [q, setQ] = useState("");
  const [loading, setLoading] = useState(true);
  const [showNew, setShowNew] = useState(false);

  const load = async () => {
    setLoading(true);
    try {
      const data = await ClientsAPI.list();
      setClients(data);
    } finally {
      setLoading(false);
    }
  };
  useEffect(() => {
    load();
  }, []);

  const filtered = clients.filter(
    (c) =>
      !q ||
      c.display_name.toLowerCase().includes(q.toLowerCase()) ||
      (c.industry || "").toLowerCase().includes(q.toLowerCase())
  );

  return (
    <div className="min-h-screen bg-background">
      {/* Header */}
      <header className="sticky top-0 z-40 backdrop-blur-xl bg-background/80 border-b border-border">
        <div className="max-w-[1280px] mx-auto px-10 py-5 flex items-center justify-between">
          <div className="flex items-center gap-3">
            <div className="w-8 h-8 rounded-lg bg-text-primary text-white grid place-items-center">
              <Sparkles className="w-4 h-4" />
            </div>
            <div>
              <div className="font-display text-base font-medium tracking-tight text-text-primary">
                SOW Copilot
              </div>
              <div className="text-[10px] uppercase tracking-widest text-text-tertiary font-medium">
                Meeting · Memory · Mandate
              </div>
            </div>
          </div>
          <button
            data-testid="new-client-btn"
            onClick={() => setShowNew(true)}
            className="inline-flex items-center gap-2 bg-text-primary hover:bg-black text-white text-sm font-medium px-4 py-2 rounded-full transition-all duration-200 hover:shadow-hover"
          >
            <Plus className="w-4 h-4" /> New client
          </button>
        </div>
      </header>

      {/* Hero */}
      <section className="max-w-[1280px] mx-auto px-10 pt-16 pb-10">
        <div className="text-[11px] uppercase tracking-widest font-semibold text-accent mb-5">
          ⏤ Client Workspaces
        </div>
        <h1 className="font-display text-5xl md:text-6xl tracking-tight leading-[0.95] text-text-primary max-w-3xl">
          Every client meeting,<br />
          <span className="font-serif italic text-text-secondary font-normal">
            a billable SOW.
          </span>
        </h1>
        <p className="text-base text-text-secondary mt-6 max-w-xl leading-relaxed">
          A living memory of every conversation, decision and document — distilled
          into on-template Statements of Work, ready to send.
        </p>
      </section>

      {/* Search */}
      <section className="max-w-[1280px] mx-auto px-10 mb-6">
        <div className="relative max-w-md">
          <Search className="absolute left-4 top-1/2 -translate-y-1/2 w-4 h-4 text-text-tertiary" />
          <input
            data-testid="clients-search"
            value={q}
            onChange={(e) => setQ(e.target.value)}
            placeholder="Search clients, industries..."
            className="w-full pl-11 pr-4 py-3 bg-surface border border-border rounded-full text-sm text-text-primary placeholder:text-text-tertiary focus:outline-none focus:border-border-focus transition-colors"
          />
        </div>
      </section>

      {/* Grid */}
      <section className="max-w-[1280px] mx-auto px-10 pb-24">
        {loading ? (
          <div className="text-text-tertiary text-sm py-10">Loading workspaces…</div>
        ) : filtered.length === 0 ? (
          <div className="text-text-tertiary text-sm py-10">No clients yet.</div>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
            {filtered.map((c) => (
              <ClientCard key={c.name} c={c} />
            ))}
          </div>
        )}
      </section>

      {showNew && (
        <NewClientModal
          onClose={() => setShowNew(false)}
          onCreated={() => {
            setShowNew(false);
            load();
          }}
        />
      )}
    </div>
  );
}

function ClientCard({ c }) {
  return (
    <Link
      to={`/clients/${c.name}`}
      data-testid={`client-card-${c.name}`}
      className="group relative block bg-surface border border-border rounded-2xl p-7 shadow-card hover:shadow-hover hover:-translate-y-0.5 hover:border-border-focus transition-all duration-300"
    >
      <div className="flex items-start justify-between mb-6">
        <div
          className="w-12 h-12 rounded-xl flex items-center justify-center font-display font-medium text-base text-white tracking-tight"
          style={{ backgroundColor: c.accent || "#BF5745" }}
        >
          {initials(c.display_name)}
        </div>
        <ArrowUpRight className="w-4 h-4 text-text-tertiary group-hover:text-text-primary transition-colors" />
      </div>
      <div className="font-display text-xl tracking-tight text-text-primary font-medium leading-tight mb-1">
        {c.display_name}
      </div>
      <div className="text-xs text-text-tertiary mb-4 uppercase tracking-wider font-medium">
        {c.industry || "—"}
      </div>
      <p className="text-sm text-text-secondary leading-relaxed line-clamp-3 min-h-[60px]">
        {c.brief || c.description || "—"}
      </p>
      <div className="flex items-center gap-4 mt-6 pt-5 border-t border-border">
        <div className="flex items-center gap-1.5 text-xs text-text-secondary">
          <Briefcase className="w-3.5 h-3.5" />
          <span className="font-medium tabular-nums">{c.meetings_count}</span>
          <span className="text-text-tertiary">
            meeting{c.meetings_count === 1 ? "" : "s"}
          </span>
        </div>
        <div className="text-xs text-text-tertiary">
          Updated {formatRelative(c.updated_at)}
        </div>
      </div>
    </Link>
  );
}
