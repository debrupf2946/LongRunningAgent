"""Seed realistic Honda demo data so the timeline + topic threads shine."""

from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone, timedelta
from pathlib import Path


def _iso(d: datetime) -> str:
    return d.replace(tzinfo=timezone.utc).isoformat()


def _w(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, default=str))


def seed_demo_data(data_dir: Path, templates_dir: Path) -> None:
    """Seeds Honda + Patagonia clients with full meeting history."""
    _seed_template(templates_dir)
    _seed_honda(data_dir)
    _seed_patagonia(data_dir)


def _seed_template(templates_dir: Path) -> None:
    p = templates_dir / "sow_template.md"
    if p.exists():
        return
    p.write_text(
        """## Project Overview
## Scope
## Deliverables
## Timeline
## Pricing
## Acceptance
## Open Questions
"""
    )


def _seed_honda(data_dir: Path) -> None:
    client = data_dir / "honda"
    if client.exists():
        return  # don't overwrite
    (client / "meetings").mkdir(parents=True, exist_ok=True)
    (client / "docs").mkdir(exist_ok=True)
    (client / "sow").mkdir(exist_ok=True)

    base = datetime(2026, 1, 5, 14, 0)

    _w(
        client / "client.json",
        {
            "name": "honda",
            "display_name": "Honda Motor Co.",
            "industry": "Automotive",
            "description": "Global automotive manufacturer — engaging on a connected-vehicle dashboard initiative.",
            "brief": "Connected-vehicle dashboard refresh for the 2027 model lineup. Three working sessions across kickoff, design review, and pricing alignment.",
            "logo_url": "https://images.unsplash.com/photo-1742997742821-3b9c571b6571?crop=entropy&cs=srgb&fm=jpg&w=200&q=80",
            "accent": "#BF5745",
            "contacts": ["Mira Tanaka (Product)", "Kenji Sato (Engineering)", "Laila Brooks (Procurement)"],
            "created_at": _iso(base - timedelta(days=10)),
            "updated_at": _iso(base + timedelta(days=30)),
        },
    )

    # ---- Meeting 1: Kickoff (Jan 5) ----
    m1 = client / "meetings" / "2026-01-05__kickoff"
    m1.mkdir(parents=True, exist_ok=True)
    _w(
        m1 / "meeting.json",
        {
            "id": "2026-01-05__kickoff",
            "title": "Kickoff — Connected Dashboard Initiative",
            "date": _iso(base),
            "duration_min": 48,
            "stage": "complete",
            "status": "done",
            "meeting_url": "https://meet.google.com/abc-defg-hij",
            "bot_id": "bot_seed_001",
            "participants": ["Mira Tanaka", "Kenji Sato", "Alex Park (PM)", "Sam Hwang (Lead Eng)"],
        },
    )
    (m1 / "notes.md").write_text(
        """## Summary

Kickoff for the 2027 connected-vehicle dashboard refresh. Aligned on goals: cleaner driver-attention surface, persistent CarPlay/Android Auto handoff, and a new energy-flow visualization for hybrid trims. Initial scope of work and timeline established.

## Decisions

- Project will run over **12 weeks** in four phases: Discovery → Design → Build → Launch.
- Bi-weekly steering committee review with Mira + Kenji.
- Energy-flow visualization is in scope for hybrid trims only (Phase 2).

## Action Items

- **Alex (PM)** — Send updated SOW draft and project plan by Jan 13.
- **Kenji** — Share current HMI architecture docs and SDK access.
- **Mira** — Confirm brand asset bundle and accessibility requirements.

## Open Questions

- Final delivery format for handoff (Figma vs production-ready React Native?).
- Co-launch marketing date — currently tentative early Q3.
"""
    )
    _w(
        m1 / "transcript.json",
        {
            "segments": [
                {"start": 14.0, "end": 22.0, "speaker": "Alex (PM)", "text": "Thanks everyone — let's set the goals for this engagement. Mira, want to lead off?"},
                {"start": 22.5, "end": 38.0, "speaker": "Mira Tanaka", "text": "Our north star is reducing driver distraction. The current dashboard is too busy. We need calmer surfaces, especially around energy and navigation."},
                {"start": 240.0, "end": 270.0, "speaker": "Kenji Sato", "text": "Energy-flow visualization is exciting — but let's scope it to hybrid trims only for now."},
                {"start": 494.0, "end": 520.0, "speaker": "Alex (PM)", "text": "Twelve weeks, four phases. We'll lock the SOW by next week."},
            ]
        },
    )
    (m1 / "keyframes").mkdir(exist_ok=True)
    _w(
        m1 / "keyframes" / "slides.json",
        {
            "slides": [
                {"frame": "frame_0001.jpg", "t": 14, "title": "Kickoff Agenda", "description": "Agenda outlining goals, scope, timeline, next steps."},
                {"frame": "frame_0002.jpg", "t": 162, "title": "Current Dashboard Audit", "description": "Heatmap of attention-heavy regions on the existing dashboard."},
                {"frame": "frame_0003.jpg", "t": 240, "title": "Phase Plan", "description": "Four-phase plan — Discovery, Design, Build, Launch."},
                {"frame": "frame_0004.jpg", "t": 494, "title": "Next Steps", "description": "Action items and timeline."},
            ]
        },
    )
    _w(
        m1 / "timeline.json",
        {
            "events": [
                {"t_start": 14, "t_end": 38, "topic": "Goals", "kind": "discussion", "text": "Reduce driver distraction; calmer surfaces."},
                {"t_start": 162, "t_end": 180, "topic": "Design", "kind": "slide_change", "text": "Slide 2: Current Dashboard Audit"},
                {"t_start": 240, "t_end": 270, "topic": "Scope", "kind": "decision", "text": "Energy-flow viz limited to hybrid trims."},
                {"t_start": 494, "t_end": 520, "topic": "Timeline", "kind": "decision", "text": "12 weeks, four phases."},
            ]
        },
    )

    # ---- Meeting 2: Design Review (Jan 19) ----
    m2 = client / "meetings" / "2026-01-19__design-review"
    m2.mkdir(parents=True, exist_ok=True)
    base2 = base + timedelta(days=14)
    _w(
        m2 / "meeting.json",
        {
            "id": "2026-01-19__design-review",
            "title": "Design Review — Cluster + Center Stack",
            "date": _iso(base2),
            "duration_min": 54,
            "stage": "complete",
            "status": "done",
            "meeting_url": "https://meet.google.com/xyz-klmn-opq",
            "bot_id": "bot_seed_002",
            "participants": ["Mira Tanaka", "Laila Brooks", "Alex Park (PM)", "Priya Shah (Design)"],
        },
    )
    (m2 / "notes.md").write_text(
        """## Summary

Reviewed first round of cluster and center-stack designs. Mira loved the calmer typography and reduced color count. Laila raised pricing — the team agreed to move from $40/unit to $36/unit with a 50k-volume tier. Discussed open accessibility requirement for color-contrast across high-glare conditions.

## Decisions

- **Pricing** updated: **$36/unit** (was $40/unit) with volume tier kicking in above 50k units.
- Adopt the calmer typography variant ("Variant B").
- High-glare contrast testing added to QA scope.

## Action Items

- **Priya (Design)** — Send Variant B figma to Mira for stakeholder review by Jan 22.
- **Laila** — Confirm procurement sign-off on revised pricing by Jan 26.
- **Alex** — Update SOW to reflect the pricing and QA scope changes.

## Open Questions

- Whether the volume tier should activate at 50k or 75k units long-term.
"""
    )
    _w(
        m2 / "transcript.json",
        {
            "segments": [
                {"start": 18.0, "end": 32.0, "speaker": "Priya Shah", "text": "Walking through the cluster — Variant B uses a single neutral palette with a single accent."},
                {"start": 462.0, "end": 500.0, "speaker": "Laila Brooks", "text": "On pricing — we'd love to land at thirty-six dollars per unit with a fifty-thousand volume tier. Can we make that work?"},
                {"start": 500.0, "end": 530.0, "speaker": "Alex (PM)", "text": "Yes. We'll move from forty to thirty-six and reflect that in the SOW."},
                {"start": 1100.0, "end": 1140.0, "speaker": "Mira Tanaka", "text": "Add high-glare contrast testing — drivers struggle in afternoon sun in our long-tail markets."},
            ]
        },
    )
    (m2 / "keyframes").mkdir(exist_ok=True)
    _w(
        m2 / "keyframes" / "slides.json",
        {
            "slides": [
                {"frame": "frame_0001.jpg", "t": 18, "title": "Cluster — Variant A", "description": "Initial cluster design with dual accent colors."},
                {"frame": "frame_0002.jpg", "t": 220, "title": "Cluster — Variant B", "description": "Calmer single-accent variant with reduced glyphs."},
                {"frame": "frame_0003.jpg", "t": 462, "title": "Pricing Model", "description": "$36/unit base with volume-tier discount activating at 50k units."},
                {"frame": "frame_0004.jpg", "t": 1100, "title": "Accessibility", "description": "High-glare scenarios — contrast targets across daylight conditions."},
            ]
        },
    )
    _w(
        m2 / "timeline.json",
        {
            "events": [
                {"t_start": 18, "t_end": 90, "topic": "Design", "kind": "discussion", "text": "Reviewed Variant A vs Variant B for the cluster."},
                {"t_start": 220, "t_end": 260, "topic": "Design", "kind": "slide_change", "text": "Slide 2: Variant B — calmer accent palette"},
                {"t_start": 462, "t_end": 530, "topic": "Pricing", "kind": "decision", "text": "Pricing: $40/unit → $36/unit with 50k volume tier."},
                {"t_start": 1100, "t_end": 1140, "topic": "QA", "kind": "decision", "text": "Add high-glare contrast testing to QA scope."},
            ]
        },
    )

    # ---- Meeting 3: Pricing Alignment (Feb 2) ----
    m3 = client / "meetings" / "2026-02-02__pricing-alignment"
    m3.mkdir(parents=True, exist_ok=True)
    base3 = base + timedelta(days=28)
    _w(
        m3 / "meeting.json",
        {
            "id": "2026-02-02__pricing-alignment",
            "title": "Pricing Alignment + Phase 2 Scope",
            "date": _iso(base3),
            "duration_min": 41,
            "stage": "complete",
            "status": "done",
            "meeting_url": "https://meet.google.com/qrs-tuvw-xyz",
            "bot_id": "bot_seed_003",
            "participants": ["Mira Tanaka", "Laila Brooks", "Kenji Sato", "Alex Park (PM)"],
        },
    )
    (m3 / "notes.md").write_text(
        """## Summary

Procurement signed off on the revised pricing. Laila pushed back slightly and we landed on **$34/unit** with the volume tier moving to **40k units**. Phase 2 scope expanded to include energy-flow viz for the new EV trim in addition to hybrid. Co-launch marketing date locked for September 10.

## Decisions

- **Final pricing**: **$34/unit** with volume tier at **40k units** (was $36/unit at 50k).
- Phase 2 scope now includes **EV trim** energy-flow viz.
- Co-launch marketing date locked: **September 10, 2026**.

## Action Items

- [ ] **Alex** — Regenerate SOW with final pricing + expanded Phase 2 scope by Feb 5.
- [ ] **Kenji** — Provide EV trim HMI specifications by Feb 9.
- [ ] **Mira** — Confirm legal sign-off on co-launch press strategy.

## Open Questions

- None outstanding — proceed to SOW v2.
"""
    )
    _w(
        m3 / "transcript.json",
        {
            "segments": [
                {"start": 22.0, "end": 60.0, "speaker": "Laila Brooks", "text": "Procurement signed off, but we'd love to push to thirty-four dollars at forty thousand volume."},
                {"start": 60.0, "end": 92.0, "speaker": "Alex (PM)", "text": "We can do that — final pricing thirty-four per unit, volume tier at forty thousand."},
                {"start": 410.0, "end": 450.0, "speaker": "Mira Tanaka", "text": "And let's add EV trim to the energy-flow viz scope. The launch lineup needs it."},
                {"start": 1330.0, "end": 1360.0, "speaker": "Alex (PM)", "text": "Co-launch locked for September tenth. I'll regen the SOW with these changes."},
            ]
        },
    )
    (m3 / "keyframes").mkdir(exist_ok=True)
    _w(
        m3 / "keyframes" / "slides.json",
        {
            "slides": [
                {"frame": "frame_0001.jpg", "t": 22, "title": "Pricing — Final", "description": "$34/unit with volume tier at 40k units."},
                {"frame": "frame_0002.jpg", "t": 410, "title": "Phase 2 Scope", "description": "Energy-flow viz extended to hybrid AND EV trims."},
                {"frame": "frame_0003.jpg", "t": 1330, "title": "Launch Calendar", "description": "Co-launch locked for September 10, 2026."},
            ]
        },
    )
    _w(
        m3 / "timeline.json",
        {
            "events": [
                {"t_start": 22, "t_end": 92, "topic": "Pricing", "kind": "decision", "text": "Pricing finalized: $34/unit @ 40k volume tier."},
                {"t_start": 410, "t_end": 450, "topic": "Scope", "kind": "decision", "text": "Phase 2 expanded to include EV trim energy-flow viz."},
                {"t_start": 1330, "t_end": 1360, "topic": "Launch", "kind": "decision", "text": "Co-launch locked: September 10, 2026."},
            ]
        },
    )

    # ---- Topics (across meetings) ----
    _w(
        client / "topics.json",
        {
            "topics": {
                "Pricing": [
                    {"ts": _iso(base2), "meeting_id": m2.name, "meeting_title": "Design Review", "value": "$40/unit → $36/unit", "note": "Volume tier at 50k units"},
                    {"ts": _iso(base3), "meeting_id": m3.name, "meeting_title": "Pricing Alignment", "value": "$36/unit → $34/unit", "note": "Volume tier moved to 40k units"},
                ],
                "Scope": [
                    {"ts": _iso(base), "meeting_id": m1.name, "meeting_title": "Kickoff", "value": "Energy-flow viz: hybrid only", "note": "Phase 2 scope"},
                    {"ts": _iso(base3), "meeting_id": m3.name, "meeting_title": "Pricing Alignment", "value": "Energy-flow viz: hybrid + EV", "note": "Expanded to include EV trim"},
                ],
                "Timeline": [
                    {"ts": _iso(base), "meeting_id": m1.name, "meeting_title": "Kickoff", "value": "12-week engagement, 4 phases", "note": "Discovery → Design → Build → Launch"},
                    {"ts": _iso(base3), "meeting_id": m3.name, "meeting_title": "Pricing Alignment", "value": "Co-launch: Sept 10, 2026", "note": "Locked"},
                ],
            }
        },
    )

    # ---- Master timeline (events newest first) ----
    events = [
        {
            "id": str(uuid.uuid4()),
            "ts": _iso(base3 + timedelta(hours=1)),
            "type": "topic_update",
            "title": "Pricing changed: $36/unit → $34/unit",
            "summary": "Volume tier moved from 50k to 40k units (Pricing Alignment).",
            "ref": {"meeting_id": m3.name, "topic": "Pricing"},
        },
        {
            "id": str(uuid.uuid4()),
            "ts": _iso(base3 + timedelta(minutes=30)),
            "type": "meeting_added",
            "title": "Pricing Alignment + Phase 2 Scope",
            "summary": "Final pricing locked; Phase 2 scope expanded to EV trim; co-launch Sept 10.",
            "ref": {"meeting_id": m3.name},
        },
        {
            "id": str(uuid.uuid4()),
            "ts": _iso(base2 + timedelta(hours=2)),
            "type": "topic_update",
            "title": "Pricing changed: $40/unit → $36/unit",
            "summary": "Volume tier introduced at 50k units (Design Review).",
            "ref": {"meeting_id": m2.name, "topic": "Pricing"},
        },
        {
            "id": str(uuid.uuid4()),
            "ts": _iso(base2 + timedelta(hours=1)),
            "type": "meeting_added",
            "title": "Design Review — Cluster + Center Stack",
            "summary": "Variant B adopted; pricing renegotiated; high-glare QA added.",
            "ref": {"meeting_id": m2.name},
        },
        {
            "id": str(uuid.uuid4()),
            "ts": _iso(base + timedelta(days=4)),
            "type": "doc_added",
            "title": "Document uploaded: hmi_architecture_v2.pdf",
            "summary": "Kenji shared current HMI architecture and SDK access notes.",
            "ref": {"filename": "hmi_architecture_v2.pdf"},
        },
        {
            "id": str(uuid.uuid4()),
            "ts": _iso(base + timedelta(hours=1)),
            "type": "meeting_added",
            "title": "Kickoff — Connected Dashboard Initiative",
            "summary": "Goals + 12-week phase plan agreed; energy-flow viz scoped to hybrid.",
            "ref": {"meeting_id": m1.name},
        },
        {
            "id": str(uuid.uuid4()),
            "ts": _iso(base - timedelta(days=10)),
            "type": "client_created",
            "title": "Workspace created",
            "summary": "Honda workspace initialised.",
            "ref": {},
        },
    ]
    _w(client / "timeline.json", {"events": events})

    # ---- Seed a placeholder doc ----
    (client / "docs" / "hmi_architecture_v2.pdf").write_bytes(b"%PDF-1.4\n% Seed placeholder\n")


def _seed_patagonia(data_dir: Path) -> None:
    client = data_dir / "patagonia"
    if client.exists():
        return
    (client / "meetings").mkdir(parents=True, exist_ok=True)
    (client / "docs").mkdir(exist_ok=True)
    (client / "sow").mkdir(exist_ok=True)
    base = datetime(2026, 1, 12, 11, 0)
    _w(
        client / "client.json",
        {
            "name": "patagonia",
            "display_name": "Patagonia",
            "industry": "Retail / Sustainability",
            "description": "Outdoor apparel brand — exploring a circular-economy resale platform.",
            "brief": "Resale platform pilot. One kickoff session captured so far; second meeting scheduled.",
            "logo_url": None,
            "accent": "#327A59",
            "contacts": ["Erin Vasquez (Brand)", "Marcus Hill (E-comm)"],
            "created_at": _iso(base - timedelta(days=4)),
            "updated_at": _iso(base + timedelta(hours=1)),
        },
    )
    _w(client / "timeline.json", {
        "events": [{
            "id": str(uuid.uuid4()),
            "ts": _iso(base),
            "type": "client_created",
            "title": "Workspace created",
            "summary": "Patagonia workspace initialised — kickoff scheduled.",
        }]
    })
    _w(client / "topics.json", {"topics": {}})
