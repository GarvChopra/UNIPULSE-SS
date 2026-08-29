---
date: 2026-08-30
repos:
  - name: NEVO (BRICS People First)
    url: https://github.com/shoyo-shashwat/NEVO/tree/nevo
    git_commit: 2a72e25f86c8db4dd4ca68f56839cb476429cd7c
    branch: nevo
    committed: 2026-08-29
  - name: AreaPulse
    url: https://github.com/shoyo-shashwat/Areapulse-new
    git_commit: c399d90f9172e1f78c357fc6f68186d0a1bbf03b
    branch: main
    committed: 2026-08-07
topic: "Research NEVO + AreaPulse and map them to SIH26043 (crowdsourced societal-challenges platform), then scope a new project"
tags: [research, codebase, nevo, areapulse, sih26043, civic-tech, flask]
status: complete
---

# Research: NEVO + AreaPulse vs SIH26043

## Research Question

For SIH26043 — *"Digital platform to crowdsource societal challenges and facilitate
collaborative problem solving through universities and industry partnerships"*
(Government of Jharkhand / NEP 2020 context) — document what the two existing
codebases **NEVO** and **AreaPulse** actually contain, how each maps to the
problem statement, where the gaps are, and what a new project should reuse from each.

## Summary

Both repos are **Python 3.12 + Flask + Jinja server-rendered monoliths** by
overlapping authors (Shashwat Shukla on both) for the **civic-issue reporting**
domain. Neither was built for SIH26043, but both cover the *"citizen submits a
local problem → it is triaged → an authority acts → outcome is tracked"* spine
that SIH26043 also needs. The SIH26043-specific half — **university routing,
multidisciplinary team formation, industry/CSR partnership, project-lifecycle /
IP tracking, and government analytics dashboards** — exists in **neither** codebase
and is the bulk of the new build.

| Dimension | NEVO (BRICS People First) | AreaPulse |
|---|---|---|
| Core idea | Citizen complaints **aggregated into collective "demand clusters"** → government prioritisation decisions → projects → outcomes | Individual civic issues → AI pipeline → government/NGO dashboards → resolution in 24–48h |
| Stack | Flask 3.1, SQLAlchemy 2, **Postgres + PostGIS + pgvector**, Alembic migrations, blueprints | Flask 3.0, **triple-fallback store: Postgres → Firebase → in-memory**, no ORM, hand-rolled SQL |
| AI | Groq (field extraction, clarification, decision simplification), **Cohere Embed v4 (1536-d) for semantic clustering**, ElevenLabs (voice→text) | Groq Llama-4-Scout (vision classify, severity, spam, draft replies, triage), pHash dedup, EXIF/ELA/C2PA AI-image detection |
| Actors | citizen, MP, planning_officer, admin (seeded demo actors, **no real auth**) | citizen, gov_officer, ngo_manager, admin (**JWT + bcrypt + Google OAuth**) |
| Multi-tenant | **Yes** — Country / AdministrativeRegion tree (India, Brazil, Russia), i18n translations | No — hard-coded to Delhi (36 seeded neighbourhoods) |
| Architecture discipline | High — aggregate roots, derived-not-stored counts, "AI never authors decisions" invariant, blueprints never cross-import | High — `domain/` dataclasses with zero infra imports, repository pattern + dependency injection, service layer |
| Extra channels | voice reports | **AR camera PWA + WhatsApp (Twilio) + map-tap**, email dispatch (Resend), print-to-PDF complaint letters |
| Maturity | Single squashed commit; migrations + seed; deploy config for Render | Single squashed commit; ~6k LOC in `app.py`+`ai_engine.py`+`database.py`; live on Render |

### Key file map

```
NEVO/
  app/
    __init__.py                 app factory, "/" + "/login"
    auth/{session,actors}.py     seeded-demo-actor role selector (no real auth)
    models/
      shared.py                 Country, AdministrativeRegion (self-ref tree), Category, EventLog
      citizen_models.py         Report (Draft→Unclustered→Clustered), Contribution, Verification, Evidence
      demand_cluster.py         DemandCluster aggregate — centroid (PostGIS), embedding (pgvector 1536)
      government_models.py      GovernmentDecision (reason = human-only), Project, Outcome
      reference_data.py         Infra / Demographic / GovernmentInvestment seeded reference rows
    services/
      groq_client.py            extract_report_fields, ask_clarification, simplify_decision_for_citizen
      cohere_client.py          embed_text / embed_texts (asymmetric search_query vs search_document)
      demand_matching.py        pgvector cosine search → auto_suggest / show_candidates / no_match tiers
      gap_assessment.py         InfrastructureGapAssessment (computed fresh, never stored)
      investment_alignment.py   5 alignment states (UNADDRESSED … ALIGNED)
      priority_scoring.py       Stage 1 evidence confidence + Stage 2 priority (volume ≠ Stage 2)
    citizen/routes.py            report flow, demand result, community, map, timeline, verify
    government/routes.py         dashboard (4 lenses), evidence detail, decision workspace, propose/track project, outcome
  migrations/versions/*          4 Alembic migrations (initial, geo+embeddings, gps latlng, embedding dim fix)

Areapulse/
  app.py                        ~2,300 LOC — every route (citizen/gov/ngo/ai/whatsapp/email/admin)
  ai_engine.py                  ~1,600 LOC — vision, spam (kw→ML→LLM), pHash dup, AI-image ensemble, cross-modal, insights, draft
  database.py                   ~1,600 LOC — Postgres/Firebase/memory fallback, schema, seed, SLA, escalation, dup-merge
  classifier.py                 keyword tag + severity fallback
  domain/{models,constants}.py  Issue/NGO/AuthUser dataclasses; Delhi coords, SLA_HOURS, thresholds
  repositories/                 interfaces + DatabaseIssueRepository / user_repository (repository pattern)
  services/                     ai, auth (JWT), ban, cache, issue, notification (Twilio), rate_limit, sla, storage, validation
  train_spam_model.py           offline sklearn spam-classifier trainer; models/*.pkl committed
```

## Detailed Findings

### NEVO — collective-demand model

- **Report lifecycle** (`app/models/citizen_models.py:28`): a `Report` is created
  immediately as `status='Draft'`; Groq `extract_report_fields`
  (`services/groq_client.py:118`) fills category / location / severity / summary;
  once category + location resolve it flips to `Unclustered`. `original_raw_input`
  is **write-once** — a hard invariant repeated in code comments.
- **Semantic clustering** (`services/demand_matching.py:94`): the report summary is
  embedded with Cohere (`input_type="search_query"`), compared against
  `demand_clusters.embedding` via pgvector `<=>` cosine distance, and routed by
  confidence tier: `>=0.88` auto-suggest one cluster, `>=0.72` show up to 3
  candidates, else `no_match` → citizen must explicitly start a new cluster
  (never auto-created).
- **DemandCluster aggregate** (`app/models/demand_cluster.py:38`): owns
  `Contribution` and `Verification` children. `total_reports` /
  `unique_contributors` are **Python properties computed via DB COUNT** — never
  stored columns (anti-gaming: one citizen filing 10 reports = 1 contributor).
  `community_sentiment` ("82% still affected") is display-only and never touches
  `active_status`.
- **Government side** (`app/government/routes.py`): `decision_workspace` records a
  `GovernmentDecision` whose `reason` **must** come from `request.form` — comments
  and model docstrings forbid AI from ever authoring it. `propose_project` /
  `update_project_status` / `record_outcome` move a `Project` through
  `Planning → Approval → Tender → Construction → Completion`; `Outcome` defaults to
  `AwaitingOutcomeData` and is never auto-verified.
- **Priority scoring** (`services/priority_scoring.py`): two pure-function stages.
  Stage 1 = evidence confidence (uses volume, data freshness, alignment). Stage 2
  = priority (severity + population + gap + trend + alignment) — **volume is
  explicitly forbidden in Stage 2**; `severity × report_count` is banned.
- **Dashboards** are computed fresh per request from ≤20 clusters
  (`government/routes.py:40`), split into MP vs planning-officer lenses. No stored
  analytics, no time-series.
- **Multi-country**: `Country` + self-referential `AdministrativeRegion`
  (`national → state_province → district_municipality → constituency`) with
  `Category.translations` JSON per ISO-639-1 code. Seeded for IN/BR/RU.
- **Auth is demo-only** (`app/auth/session.py`): 10 hard-coded actors, Flask
  session, `@require_role(...)` decorator. No passwords, no registration.

### AreaPulse — high-throughput individual-issue pipeline

- **Three intake channels**: AR camera PWA (separate deploy), WhatsApp via Twilio
  (`app.py:1430` `/whatsapp`), and map-tap web. `/report` (`app.py:801`) is the
  common POST endpoint.
- **Submission pipeline** (`services/issue_service.py:161`): validate length →
  resolve coords (GPS or `AREA_COORDS` centroid) → `classifier.auto_classify`
  keyword tag → rate-limit → **7-stage AI validation** → 50 m/7-day geographic
  dedup (merge + upvote instead of new row) → insert.
- **AI validation** (`ai_engine.py:1318` `validate_submission`): ban check →
  text spam (keyword+gibberish → sklearn `.pkl` → Groq LLM few-shot, strong
  Hindi/Hinglish handling) → coordinate spam (Haversine) → **AI-generated-image
  ensemble** (EXIF/ELA/C2PA/HF, permanent ban on detect ≥78 %) → pHash duplicate
  → vision civic-issue gate → cross-modal text-vs-image consistency.
- **SLA engine** (`services/sla_service.py` + `domain/constants.py`): per-category
  Indian municipal norms (sewage 24 h … pothole 168 h), `safe/soon/overdue`
  state, auto-escalation on breach, crowd escalation at 25 upvotes.
- **Roles**: real auth — `services/auth_service.py` (JWT, bcrypt, refresh),
  Google OAuth (`app.py:549`). `domain/models.py:AuthUser` carries
  `role ∈ {citizen, gov_officer, ngo_manager, admin}`, gov `tags` (department →
  which issue types), NGO `operating_areas`.
- **NGO module**: "where you're needed most" opportunity cards, commit-to-project
  workflow, public directory, nearby-NGO lookup, AI focus-area recommendations
  (note: `/gov/ai-triage`, `/gov/ai-draft-response`, `/ngo/ai-recommendations`
  currently **301-redirect to an external portal** — `app.py:2051` — the logic
  was moved out of this repo).
- **Analytics** (`app.py:1039` `/stats`): anonymous read-only — by tag / area /
  severity / status, resolution rate, avg resolution hours, SLA breach rate,
  per-department performance. Computed fresh from ≤500 issues, no persistence.
- **Persistence** (`database.py`): tries Postgres, falls back to Firebase
  Firestore, falls back to in-memory seed — every read/write path is triple-coded.
  Hand-written SQL and `_pg_row_to_issue` mappers; no ORM/migrations.
- **Architecture**: `domain/` dataclasses forbid infra imports; `repositories/`
  define abstract interfaces with `DatabaseIssueRepository` impl; `issue_service`
  is wired via `configure(...)` dependency injection at startup.

### Mapping to SIH26043

SIH26043 expects a **Societal Innovation Collaboration Portal** with seven
components. Coverage today:

| SIH26043 component | NEVO | AreaPulse | Verdict |
|---|---|---|---|
| **1. Citizen engagement** — submit challenge w/ photo, video, docs, gelocation; also PRIs/ULBs/departments | Report flow + Evidence (photo/video/audio/document), GPS + region tree, voice input | AR/WhatsApp/map-tap, photo, GPS, landmark; citizen only | **Partial** — NEVO's Evidence model + region tree is the better base; neither has org/PRI/ULB accounts |
| **2. AI problem management** — auto-categorise, prioritise, **deduplicate**, route to universities by subject | Groq categorisation into 6 fixed domains; Cohere semantic **clustering** = dedup; 2-stage priority scoring; routing target = *government*, not universities | Groq 10-tag classify; keyword fallback; pHash + 50 m geo-dedup; SLA priority; routing target = *government department* | **Partial** — dedup + categorise + prioritise all exist (two different, both usable approaches); **routing to universities by academic discipline is missing entirely** |
| **3. University collaboration** — HEIs review, form multidisciplinary student+faculty teams, assign mentors, manage workflow, submit proposals | none | none | **Missing** |
| **4. Industry partnership** — industry/startup/MSME/CSR/labs for mentoring, funding, prototyping, pilots, tech transfer | none (`GovernmentInvestment` reference rows are read-only external data, not partners) | NGO module has the *shape* (directory, commit-to-opportunity, focus areas) but wrong entity | **Missing** — AreaPulse NGO module is the closest structural analogue |
| **5. Project lifecycle** — milestones, deliverables, approvals, docs, testing outcomes, **IP generation**, implementation status | `Project` (5 states) + `milestones` JSON + `Outcome` (before/after indicator, impact %) + `EventLog` append-only timeline | status workflow + `status_history` audit + escalation | **Partial** — NEVO's Project/Outcome/EventLog is a strong skeleton; no deliverables, approvals, documents, or IP/patent tracking |
| **6. Visual analytics dashboard** — real-time: submissions, university participation, industry collaboration, thematic trends, completion rates, patents, startups, district/sector impact | 4-lens gov dashboard, computed fresh, no history | `/stats` by tag/area/severity/status + dept performance, computed fresh, no history | **Partial** — both do fresh aggregates; neither stores time-series; no university/industry/IP metrics |
| **7. Notification & communication** — citizens ↔ universities ↔ industry ↔ mentors ↔ government across lifecycle | `flash` messages + citizen timeline (`EventLog`) | Twilio WhatsApp status pings, email dispatch (Resend), community feed | **Partial** — AreaPulse has real outbound channels (WhatsApp/email); NEVO has the timeline model; no threaded multi-party messaging |

### What the new project needs that neither repo has

1. **Institution accounts & onboarding** — HEIs, industry partners, PRIs/ULBs,
   government departments as first-class registered organisations (not seeded
   demo actors). AreaPulse's real auth (`auth_service.py`, JWT+OAuth) is the base.
2. **Academic-discipline routing** — map a categorised challenge to universities
   by department / research expertise / innovation-centre / faculty specialisation.
   Needs a new taxonomy + a matching engine (NEVO's Cohere embedding approach
   extends naturally: embed challenge, embed institution capability profiles,
   cosine match).
3. **Team formation** — multidisciplinary student+faculty teams per challenge,
   faculty mentor assignment, per-team workspace.
4. **Proposal / research-project objects** — university submits a solution
   proposal against a challenge; approval workflow.
5. **Industry collaboration objects** — partnership offers (mentorship / funding /
   prototyping / pilot / tech-transfer), matched to proposals or challenges.
   AreaPulse's NGO "commit to opportunity" flow is the closest existing pattern.
6. **Full project lifecycle** — extend NEVO's `Project`/`Outcome`/`EventLog` with
   deliverables, approvals, document attachments, testing outcomes, and an
   **IP/patent/startup** registry.
7. **Persistent analytics** — a metrics/rollup store (time-series) so the
   government dashboard can show trends, not just current snapshots.
8. **Multi-party threaded messaging** across citizen / university / industry /
   mentor / government, wired to WhatsApp + email (AreaPulse already has both
   transports).

### Recommended reuse split (for the new build)

- **From NEVO**: the domain modelling discipline; `Country`/`AdministrativeRegion`
  tree (perfect for Jharkhand districts/blocks/panchayats); `Category` +
  translations; `Report`/`Evidence` multi-media model; **Cohere semantic
  matching** (`demand_matching.py`, `cohere_client.py`) — reuse for
  challenge→university routing; `Project`/`Outcome`/`EventLog` lifecycle skeleton;
  the "AI never authors human decisions" invariant; two-stage priority scoring;
  Alembic migrations + PostGIS/pgvector schema.
- **From AreaPulse**: real auth (`auth_service.py` JWT/bcrypt/OAuth); the
  repository-pattern + dependency-injection layering; the **7-stage AI validation
  / spam / AI-image / dedup pipeline** (`ai_engine.py`) — near-verbatim reuse for
  submission integrity; Twilio WhatsApp + Resend email notification transports;
  SLA engine pattern (repurpose for milestone deadlines); `/stats` aggregation
  code as the starting point for dashboards; the NGO "opportunity / commit"
  module as the template for the industry-partnership module.
- **Build new**: institution onboarding, discipline taxonomy + routing engine,
  team formation, proposal workflow, industry-partnership objects, IP/startup
  registry, persistent analytics store, threaded multi-party messaging.

### Architecture decision to make early

The two repos disagree on persistence: **NEVO = Postgres+ORM+migrations (clean,
single-DB)**; **AreaPulse = no-ORM triple-fallback (resilient, messy)**. The new
project should pick **NEVO's model** (Postgres + SQLAlchemy + Alembic +
PostGIS/pgvector) because the SIH26043 data model is relationship-heavy
(institutions ↔ challenges ↔ teams ↔ proposals ↔ partners ↔ projects ↔ IP) and
AreaPulse's hand-rolled-SQL approach does not scale to that many entities.

## Code References

- `NEVO/app/models/demand_cluster.py:38` — DemandCluster aggregate, PostGIS + pgvector columns
- `NEVO/app/services/demand_matching.py:94` — confidence-tiered semantic routing (reuse for university routing)
- `NEVO/app/services/cohere_client.py` — asymmetric embedding helper
- `NEVO/app/services/priority_scoring.py:60` — Stage 1 / Stage 2 scoring, volume-isolation invariant
- `NEVO/app/models/government_models.py:105` — Project / Outcome lifecycle skeleton
- `NEVO/app/models/shared.py:51` — AdministrativeRegion self-referential region tree
- `NEVO/app/government/routes.py:261` — decision_workspace, human-authored-reason invariant
- `Areapulse/ai_engine.py:1318` — validate_submission 7-stage pipeline
- `Areapulse/services/auth_service.py` — JWT + bcrypt auth (reuse)
- `Areapulse/services/issue_service.py:161` — DI'd submission pipeline, repository pattern
- `Areapulse/repositories/interfaces.py` — abstract repository contracts
- `Areapulse/services/sla_service.py` — pure-function SLA/deadline engine
- `Areapulse/app.py:1039` — `/stats` fresh-aggregate analytics
- `Areapulse/app.py:1430` — Twilio WhatsApp webhook; `app.py:1300` Resend email dispatch
- `Areapulse/domain/models.py` — dataclass domain layer, infra-import-free rule

## Open Questions

1. Is the new project a **fresh repo** or an **extension of NEVO** on a new branch?
   (NEVO's schema + services are the larger head-start.)
2. Target scope for a hackathon submission vs production — which of the 7
   components are demo-critical? (Citizen submit + AI routing to a university +
   one team + one industry partner + one dashboard is a coherent minimal demo.)
3. Jharkhand administrative data — is there a source for the district / block /
   panchayat tree and the HEI list (with departments) to seed?
4. Auth: reuse AreaPulse's JWT/OAuth as-is, or is there an SIH/government SSO
   requirement (e.g. DigiLocker / MeriPehchaan)?
5. Do the AreaPulse `models/*.pkl` spam classifiers need retraining on
   Jharkhand-context / multi-domain (health, agri, education) text rather than
   Delhi civic-infra text?
