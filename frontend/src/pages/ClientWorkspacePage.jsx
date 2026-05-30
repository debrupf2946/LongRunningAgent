import React, { useEffect, useState, useCallback } from "react";
import { Link, useParams, useNavigate, Routes, Route } from "react-router-dom";
import {
  ArrowLeft,
  Activity,
  CalendarClock,
  FileText,
  Layers,
  Send,
  Loader2,
  FileDown,
  Plus,
} from "lucide-react";
import { ClientsAPI } from "../lib/api";
import { initials } from "../lib/utils";
import MasterTimeline from "../components/MasterTimeline";
import MeetingsList from "../components/MeetingsList";
import MeetingDetail from "../components/MeetingDetail";
import DocsTab from "../components/DocsTab";
import TopicsTab from "../components/TopicsTab";
import ChatPanel from "../components/ChatPanel";
import NewMeetingModal from "../components/NewMeetingModal";

const TABS = [
  { key: "timeline", label: "Timeline", icon: Activity },
  { key: "meetings", label: "Meetings", icon: CalendarClock },
  { key: "topics", label: "Topics", icon: Layers },
  { key: "docs", label: "Docs", icon: FileText },
];

export default function ClientWorkspacePage() {
  const { name } = useParams();
  const navigate = useNavigate();
  const [client, setClient] = useState(null);
  const [tab, setTab] = useState("timeline");
  const [showNewMeeting, setShowNewMeeting] = useState(false);
  const [refreshKey, setRefreshKey] = useState(0);
  const [activeMeetingId, setActiveMeetingId] = useState(null);

  const refreshAll = useCallback(() => setRefreshKey((k) => k + 1), []);

  useEffect(() => {
    ClientsAPI.get(name).then(setClient).catch(() => navigate("/clients"));
  }, [name, navigate]);

  if (!client) {
    return (
      <div className="min-h-screen grid place-items-center text-text-tertiary text-sm">
        Loading workspace…
      </div>
    );
  }

  return (
    <div className="flex h-screen bg-background overflow-hidden">
      {/* Main column */}
      <div className="flex-1 flex flex-col overflow-hidden">
        {/* Header */}
        <header className="sticky top-0 z-30 backdrop-blur-xl bg-background/80 border-b border-border">
          <div className="px-10 py-5">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-4">
                <Link
                  to="/clients"
                  data-testid="back-to-clients"
                  className="text-text-tertiary hover:text-text-primary transition-colors"
                >
                  <ArrowLeft className="w-4 h-4" />
                </Link>
                <div
                  className="w-11 h-11 rounded-xl flex items-center justify-center font-display font-medium text-sm text-white"
                  style={{ backgroundColor: client.accent || "#BF5745" }}
                >
                  {initials(client.display_name)}
                </div>
                <div>
                  <div className="text-[10px] uppercase tracking-widest text-text-tertiary font-semibold">
                    {client.industry || "Client Workspace"}
                  </div>
                  <h1 className="font-display text-2xl tracking-tight text-text-primary leading-tight">
                    {client.display_name}
                  </h1>
                </div>
              </div>
              <div className="flex items-center gap-3">
                <button
                  data-testid="new-meeting-btn"
                  onClick={() => setShowNewMeeting(true)}
                  className="inline-flex items-center gap-2 text-sm font-medium bg-text-primary hover:bg-black text-white px-4 py-2 rounded-full transition-all"
                >
                  <Plus className="w-4 h-4" /> Send bot to meeting
                </button>
              </div>
            </div>

            {/* Brief */}
            {client.brief && (
              <p className="mt-5 text-sm text-text-secondary max-w-3xl leading-relaxed">
                <span className="text-text-tertiary uppercase tracking-widest text-[10px] font-semibold mr-2">
                  Brief
                </span>
                {client.brief}
              </p>
            )}

            {/* Tabs */}
            <nav className="mt-7 flex items-center gap-1">
              {TABS.map((t) => {
                const Icon = t.icon;
                const active = tab === t.key;
                return (
                  <button
                    key={t.key}
                    data-testid={`tab-${t.key}`}
                    onClick={() => {
                      setTab(t.key);
                      setActiveMeetingId(null);
                    }}
                    className={
                      "inline-flex items-center gap-2 px-4 py-2 text-sm rounded-full transition-all " +
                      (active
                        ? "bg-text-primary text-white"
                        : "text-text-secondary hover:bg-surface-subtle hover:text-text-primary")
                    }
                  >
                    <Icon className="w-3.5 h-3.5" />
                    {t.label}
                  </button>
                );
              })}
            </nav>
          </div>
        </header>

        {/* Content */}
        <main className="flex-1 overflow-y-auto">
          <div className="px-10 py-10 max-w-[920px]">
            {tab === "timeline" && (
              <MasterTimeline
                clientName={name}
                refreshKey={refreshKey}
                onOpenMeeting={(id) => {
                  setTab("meetings");
                  setActiveMeetingId(id);
                }}
              />
            )}
            {tab === "meetings" &&
              (activeMeetingId ? (
                <MeetingDetail
                  clientName={name}
                  meetingId={activeMeetingId}
                  onBack={() => setActiveMeetingId(null)}
                />
              ) : (
                <MeetingsList
                  clientName={name}
                  refreshKey={refreshKey}
                  onOpen={setActiveMeetingId}
                />
              ))}
            {tab === "topics" && (
              <TopicsTab clientName={name} refreshKey={refreshKey} />
            )}
            {tab === "docs" && (
              <DocsTab
                clientName={name}
                refreshKey={refreshKey}
                onChanged={refreshAll}
              />
            )}
          </div>
        </main>
      </div>

      {/* Chat panel */}
      <ChatPanel clientName={name} onSowGenerated={refreshAll} />

      {showNewMeeting && (
        <NewMeetingModal
          clientName={name}
          onClose={() => setShowNewMeeting(false)}
          onStarted={(meeting) => {
            setShowNewMeeting(false);
            setTab("meetings");
            setActiveMeetingId(meeting.id);
            refreshAll();
          }}
        />
      )}
    </div>
  );
}
