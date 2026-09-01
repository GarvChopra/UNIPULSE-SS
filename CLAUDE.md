# UniPulse — Societal Innovation Collaboration Portal

Smart India Hackathon 2026, problem statement **SIH26043**. Submitting organisation:
**Department of Higher & Technical Education**, Government of Jharkhand.
Category **Software**, theme **Smart Education** — all confirmed from the official listing
on 2026-08-30. Repository: `shoyo-shashwat/SIH`.

> Digital platform to crowdsource societal challenges and facilitate collaborative
> problem solving through universities and industry partnerships.

The product is **UniPulse**. "AreaPulse" was the earlier working name and appears throughout
the source briefs — treat it as historical there. AreaPulse remains the correct name for the
prior codebase listed below; that reference is not renamed.

## Read this first

This is a **fresh repository**. It is not a fork. Two prior codebases were audited on
2026-08-30 to decide what gets reused; that audit is the starting point for all work here.

**Only code is pushed. Nothing else, ever.** The whole of `docs/` is gitignored, along with
every document, diagram and generated page anywhere in the tree — `.docx`, `.pdf`, `.pptx`,
`.xlsx`, `.svg`, standalone `.html`. This is permanent, not a temporary measure. The paths
below are on disk, not in the repository.

- `docs/research/2026-08-30-nevo-areapulse-sih26043-fit.md` — full component-level audit
  of both prior repos against the seven components the problem statement asks for.
- `docs/research/2026-08-30-mvp-scope.md` — MVP feature scope, merged from the six source
  briefs. Settles what to build; the audit settles what to reuse.
- `docs/build-ledger.html` — the audit as a reviewable brief
  (published at https://claude.ai/code/artifact/baa865c0-9fb5-4015-bca3-7a1ad0f4330a).

## The MVP contract — every Expected Solution component, on screen

**Set 2026-08-31. This is the scope floor and it is not negotiable downward.**

The MVP is defined by the **Expected Solution** section of `docs/sih26043-problem-statement.md`,
not by the briefs and not by what is convenient to build. All **seven components** must exist
in real, working, basic form, and **all seven must appear in the demo**. Depth is optional;
presence is not.

Rules that follow from it:

- **Breadth before depth.** A component present in its smallest honest form beats a component
  built beautifully while another is missing. Finish the seventh before deepening the first.
- **Where the PS is thin, build the smallest honest version — never skip.** Several actors and
  verbs in the PS are named without mechanics ("expert evaluation", "approvals", "solution
  validation", "technology transfer", CSR organisations, research labs, innovation hubs). Thin
  is not absent. Build a minimal real version and say plainly that the PS did not specify it.
- **Nothing in the seven is deferred to "phase 2" without the user saying so in that message.**
- **If it is not in the demo, it is not done.** Every component needs a beat, even a ten-second
  one. This tightens "demo-first sequencing" in *Settled architecture decisions* — that rule
  chose between features of equal cost; this one says the seven are not a choice at all.
- **Seed content. Never fake computation.** Set 2026-09-01, and it is how the screen count was
  cut from ~20 to 15. Hand-authored *data* is legitimate: institution capability profiles,
  department lists, partner profiles, region trees. Building a CRUD editor for that data is not
  required for the MVP — seed it. But **anything derived must compute from real rows**: the
  credibility score, the routing match and its reason sentence, cluster promotion, the PO
  mapping, every dashboard number. A seeded computation is a lie a judge will find.

The USP work (the nine features) sits *on top of* this floor. It never substitutes for it.

## Ground rules for the build phase

Set 2026-09-01, before the first line of code. These are not style preferences.

### Do not go wild on your own

The design is closed. **Build what "The MVP features we are building" says, and nothing else.**

- No feature that is not on that list. No screen outside the fifteen. **No dependency that is not
  in the stack table** — if you think you need one, ask.
- Do not refactor code you were not asked to touch.
- Do not re-open a settled decision because a different approach occurred to you mid-file. If
  something genuinely does not survive contact with the code, **say so and ask** — never quietly
  substitute a different design and never leave the substitution undocumented.
- Finish the task you were given before starting the one you noticed on the way.

**Why this is strict here specifically:** fifteen screens across seven components with no code
written yet is already the schedule risk. Every "while I was in there" is paid for out of the
demo. Adding "just a small admin CRUD" re-adds a screen that was deliberately cut.

### Integrity — code is held to the same standard as the data

- **Never fabricate a number, a score, or a confidence.** If a computation is not ready, label it
  and show the label — the `not evaluated for this domain` pattern is the template.
- **Seed content. Never fake computation.** Hand-authored data is fine; a hardcoded result that
  pretends to be computed is not.
- **If a check fails, say so and show the output.** If a step was skipped, say it was skipped.
  A half-finished task reported as done costs more than one reported as half-finished.
- **Do not claim a feature works until it has been run.** "Should work" is not a status.
- The invariants below are correctness rules. Breaking one is a bug, not a trade-off.

### The interface must be understandable by someone who does not code

The room holds technical and non-technical judges at the same time, and the screen is projected.

- **Plain language in the interface.** "Problems reported", not "submissions ingested".
  "Suggested for you", not "routed queue". Define any unavoidable term inline, once.
- **Every screen says what it is for**, on the screen, in one line.
- **Legible in 25 seconds** (decision 30) and readable from the back of a room. Type big enough,
  contrast high enough, and never more than one thing competing for attention.
- **Show the reason, not just the result.** A score with no explanation is a magic number; the
  reason sentence is what makes it trustworthy. This applies everywhere a number appears.
- Reasonable, conventional interactions. This is not the place for invention.

### Always live-demoable, and build toward one moment that lands

- **Every increment must run.** Never leave the working tree in a state that cannot be shown.
  After each vertical slice the demo should be *longer*, never broken.
- Between two features of equal cost, build the one a judge can watch working.
- **Polish belongs at the three peaks** and nowhere else: the pattern assembling from scattered
  reports · the board re-sorting with its reason sentence · the Learning Ledger generating the
  accreditation report. Everything else can be plain.
- **The wow is comprehension, not animation.** The moment that lands is when a judge watches the
  board re-sort and *understands why* — not a transition effect. Spend effort on making the
  mechanism visible, not on making the page move.

## Current state

**Last updated 2026-08-31**, covering the design session of 2026-08-30 and the scoping session
of 2026-08-31 (Q1, Q2, Q4, Q5, Q7 answered; the MVP contract set). This is the only
volatile part of this file. It exists so a brand-new session can pick up where the last one
stopped without replaying the chat. Whoever changes any of it updates this section too.

**Status: pre-implementation.** No application code has been written. `git ls-files` returns
exactly three files: `.gitignore`, `CLAUDE.md`, `README.md`. HEAD is `e18a94e`.

Nothing from the 2026-08-30 design session is committed, by standing instruction. It lives in
`docs/`, in the memory files, and in this section. **Do not commit or push anything unless the
user asks for it in that message** — a prior approval never carries forward.

### On disk but never pushed

All of `docs/` is gitignored. These exist locally only:

| Path | What it is |
|---|---|
| `docs/sih26043-problem-statement.md` | **The official PS body text, supplied 2026-08-30. Authoritative — it beats every brief, ledger and research document. Read it first.** |
| `docs/demo-ledger.html` | Demo beat sheet, the geography conflict, the trust adapter, open questions. Revision 2. **STALE as of 2026-09-01** — its ten beats at ≈9m35s are superseded by the 5:00 cut in decision 30 |
| `docs/mvp-ledger.html` | Roles, screens, features, tech stack, seed projects, the 5:00 demo cut. The build reference |
| `docs/workflow-diagram.html` | End-to-end workflow: six reports → one challenge → three proposals → one pilot |
| `docs/AreaPulse_SIH26043_Collaboration_Research.pdf` | Collaboration research. **Retained** — entity schemas, six-factor matching, Tata Steel model. Its §9 government gate is rejected; see below |
| `docs/AreaPulse_Research_Doc.docx` | **Discarded 2026-08-30. Do not use.** Dropped team formation and Jharkhand; caused confusion |
| `docs/research/2026-08-30-nevo-areapulse-sih26043-fit.md` | Component-level audit of both prior repos |
| `docs/research/2026-08-30-mvp-scope.md` | MVP scope merged from the six briefs; 7 inference blocks marked inline |
| `docs/build-ledger.html` | The audit as a reviewable brief |
| `docs/handoff-ledger.html` | Project state and handoff, for a co-developer |
| `docs/UniPulse_Project_State_and_Handoff_2026-08-30.docx` | The handoff, in Word |
| `docs/areapulse-overview.svg` | One-page diagram of the prior AreaPulse project, both branches |
| `docs/*.docx` (6 others) | The original source briefs |

Published artifacts (private until shared):

- Build ledger — https://claude.ai/code/artifact/baa865c0-9fb5-4015-bca3-7a1ad0f4330a (v3)
- Handoff ledger — https://claude.ai/code/artifact/9099da57-8922-4866-92a8-70fbf92d7385
- Demo ledger — https://claude.ai/code/artifact/da4ca530-47fd-4b01-8472-fadd03ea1ba8 (rev 2)
- Workflow diagram — https://claude.ai/code/artifact/88e8fd0a-a6f5-495b-a245-754128414c96
- MVP ledger — https://claude.ai/code/artifact/df1b6ebb-8849-4c78-a599-ef975a0aad89 (roles, screens, features, stack)

**claude-mem is unreliable here.** Verified 2026-08-31: the worker runs, but its store had not
been written since 2026-08-30 04:18 despite a `PostToolUse` hook on `*` and a full day of work.
Do not treat it as the safety net. The memory files, `docs/` and this section are what persist.

### Reference clones on this machine

- `C:/Users/shash/areapulse-2` — AreaPulse. `main` @ `c399d90`, `gov-site` @ `0a611ac`, both
  fetched. **The second branch is `gov-site`, not `gov-ngo`** — `gov-ngo` is only a local
  folder name. The two branches are *orphans*: separate root commits, no shared files. `main`
  is the citizen app and AI pipeline (60 files); `gov-site` is the Gov + NGO dashboards
  (79 files). They meet only at the issue data model.
- `C:/Users/shash/sih-reference/NEVO` — NEVO @ `2a72e25`, branch `nevo`.
- Ignore `~/Areapulse`, `~/Areapulse CURSOR`, `~/Areapulse KIRO`, `~/Main-areapulse` — stale
  decoy checkouts, not the verified commits.

### Measured facts worth not re-deriving

- Searching all ~14,000 lines of both prior codebases for *university / faculty / student /
  mentor / team / patent / incubation* returned **2 matches, both incidental**. The university
  module does not exist in either repo. It is the actual build.
- The routing engine is `NEVO app/services/demand_matching.py`, 235 lines, framework-agnostic.
  `HIGH_THRESHOLD = 0.88` gives auto_suggest; `MEDIUM_THRESHOLD = 0.72` gives show_candidates
  (`MAX_CANDIDATES = 3`); below that, no_match.
- "Offline" in AreaPulse means *the ML model runs locally without an API call*. It does not
  mean offline submission. Do not cite it as evidence of offline-first support.
- AreaPulse's spam classifiers were trained on Delhi civic-infrastructure text only.

### Decided on 2026-08-30 — the design session

Nine decisions. They supersede the source briefs and the collaboration PDF wherever they
disagree. Do not re-litigate them without new information.

1. **Government does not choose the university.** The collaboration PDF §9 proposed
   "Government validates → AI recommends → Government approves/modifies". The approval step is
   rejected: an officer cannot know faculty load, lab availability, or which cohort is free.
   Put an approval there and the bottleneck this platform exists to remove is rebuilt inside it.
2. **Validation is a rating, not a lock.** Credibility is assembled from several trust sources
   — platform AI, cluster size, submitter channel, evidence completeness, community
   confirmations, and an officer's tick. **Store attestations, derive the score**; never a
   stored column. A new trust source is a new attestation type, not a schema change. The
   officer's tick only ever adds weight and never blocks.
3. **The score sorts; it does not gate.** Build the board sort and the per-institution inbox
   priority now. The spam *floor* is deferred until there is a trained classifier. Four of the
   six inputs are ordinary rules and need no model — ship a real computed score with the AI
   input stubbed and labelled, never a fabricated number.
4. **Challenges are open.** Anyone may propose a solution; you do not have to be the obvious
   specialist. Many proposals per challenge, judged on merit. Modelled on SIH itself.
5. **Routing recommends; it does not allocate.** The engine surfaces a challenge higher in a
   well-matched institution's own list. It never stops anyone else from proposing. **But the
   PS text is allocation-flavoured** — "institutional assignment", "review *assigned*
   challenges" — so the routed inbox must stay visible for compliance. Open is an addition on
   top, never a replacement.
6. **Admin acceptance is non-exclusive.** One approval, held by the university admin
   (Innovation Cell / IIC / R&D office): accept, then assign department, then mentor. It means
   "we are entering a team", not "we own this". Several institutions may each field a team.
   States: `proposed → accepted → assigned`.
7. **Industry runs both ways.** A university finds a partner through the same engine and sends
   a request; a partner may also browse proposals and offer backing. Two conditions keep the
   industry invariant intact: nothing binds until the university accepts, and a proposal shown
   to a partner describes its team **by discipline, never by name**.
8. **One engine, two consumers — and the second matches on the gap.** Industry matching ranks
   partners against **what a proposal declared it lacks** (hardware, field testing, funding),
   not against the challenge's domain. A good-but-incomplete proposal is a well-specified
   matching input, not a reject. Industry profile fields are in collaboration PDF §6.
9. **Selection happens once, at deployment.** Nothing narrows the field while work is under
   way — parallel proposals all continue. The single point of selection is the pilot, because
   you cannot build three water systems in one village, and it belongs to the department or
   local body that owns the ground.

**Intake — what the platform accepts.** The test is *does this need inventing, or does it need
doing?* A known fix awaiting action is a grievance; a civil engineering department cannot fill
a pothole. **A challenge is done when it reads like an SIH problem statement.** Clustering is
the conversion mechanism: one pothole is a grievance, forty on the same stretch after every
monsoon is a drainage challenge. That reframes the deduplication USP — not "we merge
duplicates well" but "merging is how a complaint becomes a research question."

**The demo.** Ten beats, ≈9m35s, all seven mandatory modules, one continuous story with no
backtracking. Peaks at beat 3 (reports cluster, credibility assembles), beat 4 (the open board
shown unsorted, then re-sorted for one institution with reasons — the contrast *is* the
argument for the engine), and beats 6–7 (two proposals compete, a partner backs the incomplete
one). Competing proposals come from two **departments of the same college**, so the whole model
demonstrates with one live institution. Seeded partners must be labelled illustrative — an
existing MoU is not a commitment to this platform.

### Decided on 2026-08-31 — five of the seven open questions closed

Same standing as the nine above. Do not re-litigate without new information.

10. **Q1 — GL Bajaj is the internal round demo.** It exists to show *how the platform works*.
    Jharkhand comes after, as the next phase. Consequence: build order is GL Bajaj first, and
    seed data for the demo is GL Bajaj's own departments. See decision 14 for what this means
    for Jharkhand data.
11. **Q2 — USP scope is closed at nine.** The seven in `UniPulse_Feature_Brief` §3, plus the
    two deepest surfaces already named: **the routing engine** and **team formation**. No
    further USP features are outstanding. *(Inference on the user's "whatever we decided as
    the 2 and the other 7" — flagged to them; correct here if wrong.)*
12. **Q4 — community voice is scored, and carries a weight.** The community's answer at
    solution validation is an attestation like any other, with its own weight in the derived
    score. Not display-only. Reuses the mechanism from decision 2; costs no schema change.
13. **Q5 — yes, there is a `selected for pilot` state.** The PS names "pilot implementation"
    (component 4) and "implementation status" (component 5), so a pilot is in scope and
    something must be formally selected. Consistent with decision 9: selection happens once,
    at deployment, owned by the department or local body that owns the ground.
14. **Q7 — Jharkhand data is collected now, stored locally, and not demoed yet.** Gather the
    district/block/panchayat tree and the HEI list with departments and publicly listed labs,
    with a cited source per dataset, into a local folder. **Do not build the demo on it.** The
    demo runs on GL Bajaj — but the seed layer must be *swappable*, so pointing the same
    screens at the Jharkhand dataset is a configuration change, never a rewrite. Region tree
    and institution profiles are therefore loaded from data files, never hardcoded.

### Decided on 2026-09-01 — the remaining scope questions

15. **Q8 — responsive web, not a native app.** "Web and mobile interface" is satisfied by a
    responsive/PWA build. No second codebase.
16. **Q9 — research institutions and innovation hubs are partner types** carrying a capability
    profile, so the engine can match them from either side. The user's point stands: a
    university has its own research arm, so the two overlap in the real world — the profile,
    not the role, is what the engine reads.
17. **Q10 — two approvals only.** University admin accepts a challenge; government officer
    selects the pilot. No third approval is invented for component 5's "approvals".
18. **Q11 — milestones are university-set** from an editable default template. Government-set
    milestones would rebuild the bottleneck decision 1 removed.
19. **Q12 — in-app notifications only in the MVP**, behind a channel adapter so WhatsApp/SMS is
    a later drop-in. **Q13 — IP is tracked as declarations, never adjudicated.**

**Two mentors, one relationship.** A mentor is not a role — it is a `project_mentor` row with a
`mentor_kind` of `faculty` or `industry`. The faculty mentor owns the team, the learning outcome
and the institutional accountability, and always exists. The industry mentor is optional, is
attached to one project to advise on a **declared gap**, is granted through the university's
workflow, and never sees the team by name. The PS carries both: "assign faculty mentors"
(component 3) and "mentoring" as an industry activity (component 4).

**The government officer login is confirmed, and it is not a gate.** It was already required by
components 1, 6 and 7 before validation entered the argument — the dashboard alone is addressed
to "government departments". One login now carries four uses: submit, view the dashboard, attest
credibility (weight only, never a block — decision 2), and select the pilot.

**Pilot selection has an actor: the government officer, scoped to the owning district or
department.** This concretises decision 9, which named an owner but no user. It does not
contradict decision 1: government may not choose *who works* on a problem (upstream gate), but
does choose *what gets deployed on its ground* (downstream, after the work exists).

**A single-person report is always accepted.** Cluster size is one of six credibility inputs,
not an entry gate (decision 3). A lone, well-evidenced report from a PRI/ULB submitter can
outrank forty thin anonymous ones. Whether a single *service request* — the pothole case — is
accepted at all is still **Q6**, and this question made Q6 load-bearing.

### Decided 2026-09-01 — the Learning Ledger is the student surface

20. **Build the Learning Ledger, not a student workspace.** No kanban, no calendar, no time
    tracking, no file manager beyond component 5's deliverable upload, no chat beyond component
    7's project thread. A task board proves a student was busy; it does not prove learning.
    Say that out loud in the demo — the absence is a design decision, not a gap.
21. **The ledger is derived, like the credibility score.** Same architectural pattern. The only
    student-authored content is three reflection prompts, captured at transitions:
    at proposal *"what do you not know yet?"* (this is already the declared-gaps field from
    decision 8 — one field, two consumers), at mid-milestone *"what did you get wrong in your
    first assumption?"*, at close *"what can you now do that you couldn't before?"*. The
    human-authored invariant governs these: AI may summarise for display, never originate.
22. **Map to NBA Program Outcomes, contribute toward PEOs, and feed IIC reporting.** POs are
    *attained at graduation* and can be evidenced from project participation; PEOs are 3–5 year
    post-graduation objectives and can only be **contributed toward**, never evidenced by this
    platform. Keep that distinction visible — it is the difference between honest and oversold.
    *(Verify exact PO/PEO wording against NBA's current manual before any slide.)*
23. **Mentor and admin each get one screen and one button, not a workspace.** Faculty mentor:
    attest to a student's contribution (an attestation row — the engine's second consumer) and
    view their mentees' ledgers. University admin / IIC: generate the report. An industry mentor
    attests to **gap closure on the project, never about a named student** — otherwise the
    industry invariant leaks. The ledger is student- and college-visible; **never industry-visible.**
24. **Demo beat, confirmed by the user 2026-09-01:** a report is **generated on screen** showing
    the Learning Ledger — what the student came in with, what the project evidenced, their three
    reflections in their own words, and the mapped Program Outcomes with the triggering evidence.
    Framed as *"this is what the college reports to NBA."* The two teams **not** selected for the
    pilot have ledgers too — that turns "three proposals, one deployment, isn't that waste?" from
    a verbal defence into a screen.

### Decided 2026-09-01 — spam ML sidelined, offline dropped, seed shape set

25. **The spam classifier is sidelined; the seam stays.** No scikit-learn, no model file, no
    training in the MVP. Keep a **trust-source interface** with a classifier implementation that
    returns `not_evaluated`, and render that input on screen as *"AI content check — not evaluated
    for this domain."* Reasons, in order: running a Delhi-civic-infrastructure model against
    education/health/agriculture text emits confident labels from a distribution it has never
    seen, which is worse than abstaining; demo data is seeded so there is no spam to catch; it
    removes a live failure mode. Formalises the deferral already in decision 3.
    **Do not conflate two different classifiers.** The **spam classifier** is a filter and is
    sidelined. The **domain classifier** is *categorisation*, is explicitly required by PS
    component 2, and stays — it runs on the Cohere embeddings already computed for dedup and
    routing, so it needs no ML dependency at all.
26. **Offline-first is dropped. The PS never asked for it.** Measured 2026-09-01: the full PS text
    contains **zero** occurrences of *offline, sync, connectivity, network, internet, bandwidth,*
    or *remote area*. The only interface language in the document is *"an intuitive web and mobile
    interface"* — satisfied by responsive web (decision 15). It came from the source briefs, and
    `CLAUDE.md` already recorded that its data model was once invented from a single sentence —
    that sentence was a brief's, not the PS's. Stop calling it a USP; a claimed differentiator
    that cannot be demonstrated is a liability. The real substance of the concern is already
    answered by the **PRI/ULB submitter** (files on behalf of someone without a smartphone) and by
    the deferred WhatsApp/SMS adapter. **This frees a USP slot — the Learning Ledger is the
    stronger ninth.**
27. **Seed three projects, not one.** One project cannot both run live and show a verified outcome;
    the timeline would be incoherent and a judge would notice.
    - **Project A — the live story.** Reports → cluster → promotion → challenge → open board → two
      proposals from two departments of one college → partner backs the incomplete one → project →
      `selected for pilot`. Ends there. Outcome stays `awaiting data`, which is correct.
    - **Project B — completed, historical.** Finished months ago; nobody clicks it live. Carries a
      verified outcome with evidence, a filed IP declaration, a startup record, a completed
      milestone chain, an industry partner, and Learning Ledgers with mentor attestations. **Use a
      different domain from A** so the dashboard's domain split is not a single bar. This is the
      fix for the empty-dashboard risk: one real completed row makes the pending ones read as
      rigour rather than as unfinished work.
    - **Project C — unclaimed.** A challenge nobody picked up, credibility still rising. One row,
      and it is the live prop for the escalation question.

### Decided 2026-09-01 — Q8 and Q9 closed

28. **Q8 — timed first refusal, then the board opens. Approved.** Three stages, and **no human
    gates any of them; the clock is the mechanism.**
    `routed` → the top-matched institutions (N = 3, matching NEVO's `MAX_CANDIDATES`) see it in
    their inbox with a visible countdown · window expires → `open`, every institution sees it ·
    a second window expires with nobody accepting → `unclaimed`, surfaced on the government
    dashboard, where an officer may invite an institution directly.
    **The window controls visibility, not exclusivity.** This is the subtlety that keeps the
    earlier decisions intact:
    - An acceptance during the window does **not** close the challenge. It still opens on expiry.
      Decision 6 (acceptance is non-exclusive) is untouched.
    - Decision 4 (challenges are open) is untouched in substance — they are open, just after a
      short delay.
    - **Decision 5 is amended**, deliberately: "routing recommends, it does not allocate" becomes
      **"routing allocates a time-boxed first refusal, then recommends."**
    - An explicit **decline accelerates** — if all matched institutions decline, it opens
      immediately rather than waiting out the clock. A decline reason is human-authored, per the
      standing invariant.
    Window length is **config, not magic**. Show the value on screen the way the promotion
    thresholds are shown, so a judge reads it as policy. Demo instances are pre-seeded at
    different stages rather than waiting on a live timer.
    **What this buys:** the PS's "institutional assignment" language is satisfied literally; it
    cannot bottleneck because it is time-boxed (decision 1 objected to a *human approval* gate,
    not to a clock); and "what if nobody picks it up?" is answered with a screen, not a sentence.
29. **Q9 — the demo is Greater Noida geography with GL Bajaj as the institution.** Framing below.
    **At the internal round this is a strength, not a compromise:** the judges are GL Bajaj
    faculty, so they can *falsify* the routing reason sentence. A demo the room can check beats a
    Jharkhand demo it cannot. Say so out loud.
    Pair it with the swappability proof: the region tree is configuration (decision 14), and
    `jharkhand-data/regions/districts.csv` holds all 24 real districts from an official source.
    Show the state selector loading them. **Do not fabricate Jharkhand institution data to fill
    the other half** — there is none, by the audit, and inventing it breaks the data rule.
    **Consequence — the data-collection priority has flipped.** GL Bajaj's own departments, from
    its own website, are now more urgent than the AISHE institution list, because the demo runs on
    them and the routing reason sentence must be verifiable by people in the room.

### Decided 2026-09-01 — the demo is FIVE minutes

30. **The demo budget is 5:00, not 9:35.** This supersedes the ten-beat ≈9m35s plan in
    `docs/demo-ledger.html`, which is now **stale — do not build to it.**
    **The seven-component contract survives.** All seven still appear. What changes is *how*:
    - **Stop demonstrating components. Tell one story in which they are unavoidable.** You never
      "demo component 6" — you land on the dashboard at the end and it is simply there.
    - **No live typing.** Forms are pre-filled; states are pre-seeded and jumped between. A live
      timer is never waited on.
    - **One screen per component, not three.**
    - Three peaks get the time — the pattern assembling (45s), the board re-sorting with its
      reason sentence (40s), the Learning Ledger and accreditation report (35s). Everything else
      is 15–30s.
    **The cut, 5:00 exactly:** open 20s · one report submitted, duplicate check fires 30s · the
    cluster, credibility and promotion 45s · the board unsorted then re-sorted, with the
    first-refusal countdown visible 40s · accept, team, two competing proposals 40s · partner
    offers on the declared gap 25s · project milestones and pilot selection 25s · Learning Ledger
    and the report generated on screen 35s · government dashboard 25s · **the citizen's
    notification lands, loop closed 15s.**
    **Build implication — this is not only a presentation change.** Screens must be legible in
    25 seconds. The two competing proposals must be viewable **side by side**, not sequentially.
    The dashboard must read at a glance. This is an information-design constraint on what we
    build, not just on how it is narrated.
    **Moved out of the demo and into Q&A ammunition** — one click away, never in the 5 minutes:
    the Jharkhand region swap · the `unclaimed` escalation screen (Project C) · where the AI runs
    and where it deliberately does not · the CSR/industry incentive · IP ownership.
    **Unresolved:** whether 5:00 is the whole slot or the demo portion of a longer one. Ask before
    the beat sheet is finalised.

### GL Bajaj capability data — collected 2026-09-01, and it changes the demo story

Lives in `demo-data/` (gitignored), with its own `SOURCES.md`. 26 rows from the institution's own
site, **https://www.glbitm.org** — note `.org`, not `.ac.in`, which does not respond. Do not
confuse it with GL Bajaj *College* of Technology and Management or GL Bajaj *Institute of
Management*; separate entities in the same group.

**9 UG departments:** CSE · CSE (AI) · CSE (AIML) · CSE (Data Science) · CS & IT · Electrical and
Computer · Electronics and Communication · Mechanical · Applied Science and Humanities.
**PG:** MBA · MBA (Business Analytics) · MCA.
**7 centres of excellence:** Palo Alto Networks · CISCO · NVIDIA AI Learning and Research ·
AICTE Idea Lab · AR/VR · Advance Robotics Lab · Wipro-Oracle.
**Innovation structures:** Institute Innovation Cell (IIC) · Innovation and Incubation Cell ·
Institute Incubation Center · **IPR Cell** · GLBCRI · Institute Industry Cell.

**GL Bajaj has no Civil, Environmental, Water or Geo department.** Verified by grep. Any demo
story requiring civil works — the drainage and pothole examples used throughout this file to
explain the *mechanism* — **cannot be routed to GL Bajaj credibly**, and the judges are the
faculty who would know. Those examples stay as explanations; they must not become the seed.

**Four colleges seeded, 2026-09-01 — competition is now between institutions, not departments.**
`demo-data/institution-capabilities.csv`, 70 rows, all primary-sourced from each institution's own
site. This **supersedes** the earlier plan that competing proposals come from two departments of
one college; that constraint existed only because one live institution was assumed.

| Institution | Distinctive | Lacks |
|---|---|---|
| GL Bajaj (`glbitm.org`) | CS/AI/ML/Data Science, ECE, Mechanical, NVIDIA AI, AICTE Idea Lab, Robotics | **civil, health, agriculture** |
| Galgotias College (`galgotiacollege.edu`) | **Civil Engineering**, Electrical, ECE incl. VLSI, Mechanical | health, agriculture |
| Gautam Buddha University (`gbu.ac.in`) | **NIDM (disaster management)**, Drone Technology, Alternative Energy Mobility, Biotechnology | health, agriculture |
| Sharda University (`sharda.ac.in`) | **Five health schools**, **Agricultural Sciences**, Bio-Science | hard engineering depth |

**Granularity is recorded, never smoothed — and resolved where it matters (deeper pass, same
day).** GBU's School of Engineering and Sharda's School of Engineering & Science were collected at
**department level with named specialisations**, so **all four institutions now compare at the
same level for engineering**, which is what the three seeded challenges are scored on. GBU's
remaining 7 schools and Sharda's remaining 14 stay coarse; neither is the target of a seeded
challenge. `demo-data/SOURCES.md` records which rows are departments, programmes or schools —
a programme list has never been relabelled as departments.

**Why this mattered (and where it still does).** The admin is a genuine safety net: routing
recommends, the board is open, and an admin can accept anything regardless of rank — so an
ordinary mis-ranking is a nudge being slightly off, not a wrong outcome. **But decision 28's
first-refusal window is the one mechanism where rank has teeth**: during the window only the top
three see the challenge, so a college ranked fourth because its website is vague genuinely does
not see it. Approving Q8 is what turned ranking from cosmetic into consequential.

**Design refinement that follows — the reason sentence must expose its own granularity.** If the
admin is the one judging fit, the reason is *decision support for a human*, not just a ranking
explanation. So it states the level it matched at: *"Civil Engineering — Geotechnical,
Geomatics"* reads differently from *"School of Engineering"*, and the admin can weigh it. An
honest reason beats a confident one.

**Routing for the groundwater challenge is now four genuinely different disciplinary approaches**,
all real: GL Bajaj monitoring and forecasting (ECE + Data Science) · GBU subsurface and survey
(Civil with Geomatics/Geotechnical/Environmental + Drone Technology) · Sharda environmental
science (Civil Environmental + Physics & Environmental Sciences) · Galgotias structures and
instrumentation (Civil + ECE). This makes *"three proposals, one deployment, and that is not
waste"* demonstrable rather than defensive — three different sets of students learn three
different things and you can point at what each one was.

**Three challenges, designed so routing visibly discriminates** — full plan in
`demo-data/seed-plan.md`. Challenge 1 groundwater monitoring routes to GL Bajaj, Galgotias and
GBU (three proposals, three colleges, then industry backing and pilot selection). Challenge 2
health screening routes **only to Sharda**. Challenge 3 waterlogging routes to GBU and Galgotias
and **explicitly not to GL Bajaj**. **Two of three route away from the host college** — in front
of GL Bajaj faculty that is what makes the engine credible rather than flattering.

**Keyword-versus-semantics example, found in the real data — keep it for Q&A.** A plain keyword
search for `civil` returns Gautam Buddha University's *School of Buddhist Studies and
Civili**zation***. A genuine false positive from real rows, and far more convincing than asserting
that semantic search is better.

**The story must fit sensing, data and hardware.** Recommended shape for Project A:
**groundwater or borewell monitoring.** It sits in the PS's `water_resources` domain without
needing civil works; it is genuinely multidisciplinary — ECE for the sensor, CSE (Data Science)
for prediction, Mechanical for field housing; **two departments of the same college can compete
credibly** (a prediction-led proposal against a sensor-network proposal), which is what the demo
requires; the natural declared gap is field deployment and hardware funding, which slots the
industry partner in; and recurrence-after-repair works as the promotion signal.

**The IPR Cell is a genuine find** — it makes the IP declaration surface (PS component 5) land on
a real office that already exists at this college, rather than on an invented one.

**Two useful validations of the seeded story:** the *Institute Industry Cell* is a real
counterpart for the industry module, and the *IIC* is the admin role this design already assigns
(decision 6) — both exist here under those names.

### Known defects, not yet fixed

- Non-code files reached the remote in commits `50ba874` (two research files) and `f6e90ae`
  (`docs/handoff-ledger.html`). They are untracked now, but the content is still readable in
  those commits' history on GitHub. Clearing it needs a history rewrite and a force-push.
  **Not decided, not done.**

### Blocked on the user — NOTHING. All questions closed 2026-09-01

**Q1–Q9 are all answered.** Their resolutions are recorded in the dated decision sections above;
Q3's full reasoning is below because it is the newest and the least obvious.

The standing rule that produced them still applies to anything new: **never fill a gap with an
assumption.** Ask the moment a gap appears; if it goes unanswered, flag it here and in `docs/`,
and do no work that depends on it. Work that does not depend on it still proceeds.

**Q3 — CLOSED 2026-09-01. Ranking applies to challenges. Proposals are never ranked.**

Ranking orders **challenges inside each institution's own inbox** — every college sees the same
pool in a different order. It never orders one college's proposal above another's.

**There is no honest mechanism for "how well a proposal solves the problem", and we are not going
to invent one.** Text similarity between proposal and challenge measures *topical overlap*, so the
top-scoring proposal would be the one that restates the problem in the same words — it rewards
echoing the brief. And there is no ground truth: nobody knows which solution works until it is
built, which is the entire reason a pilot exists. *"How does your AI know which engineering
solution is better?"* has no good answer, and a fabricated one would cost the credibility earned
everywhere else.

**Industry backing is displayed prominently and never sorts.** It is genuinely relevant to a pilot
decision — it means the thing can actually get built — but if backing moved a proposal up the
officer's list, a partner's money would be influencing selection. That brushes the industry
invariant (the institution mediates; industry does not decide) and decision 9 (selection belongs
to whoever owns the ground). **Showing and sorting are different acts: one informs a human, the
other quietly decides for them.**

**Instead: proposals are shown side by side with a factual strip.** Every line countable or true,
zero adjectives — team disciplines · faculty mentor's field · gaps declared · industry backing and
what it offers · evidence attached · milestones defined. The officer reads it and decides.
**The platform assembles; the human judges.**

**Default order is submission order, labelled as such on screen** so position cannot be read as
preference.

**The derived one-line summary is permitted, with a hard boundary.** *"Three disciplines. One
declared gap, now covered by a partner offering field testing. Six milestones defined."* This is
allowed under the human-authored invariant — summarising factual fields is *simplifying recorded
reasoning*, not originating it. **The summary may state what is there. It may never evaluate.**
Never *"the strongest of the three"* or *"most likely to succeed."*

**This adds no screen.** The comparison lives on **screen 6, Challenge detail**, which already
lists that challenge's proposals. The count stays at fifteen. It also satisfies decision 30's
requirement that competing proposals be viewable side by side rather than sequentially.

**Still open: nothing.** Q1–Q9 are all closed.
**The argument for open over allocation — use the fourth reason, it is the strongest.** (1) An
officer cannot know faculty load or lab availability. (2) Allocation has a single point of
failure. (3) Merit, as SIH itself does it. (4) **Under Smart Education, allocation is worse at the
actual objective** — the deliverable is student learning, so allocating one challenge to one
university means one team learns, while an open board means three teams learn. Allocation does not
merely risk a bottleneck; it directly produces less of what the theme measures. Reason 4 is
currently unused in the pitch and it reframes the whole argument.

**Q6 — CLOSED 2026-09-01. There is no separate grievance track.** One intake, one pool, two
consumers. This replaces the earlier two-track proposal and is cheaper, because nothing has to
be classified as grievance-or-challenge at the door.

- **Every report is accepted.** Never rejected for being alone, never edited, never overwritten.
- **The signal pool** holds every accepted report. Visible to the reporter, on the public map,
  and on the government dashboard's *Signal pool* tab — patterns surfaced first, list beneath.
  The officer is not expected to read reports one by one.
- **The challenge board holds only promoted challenges.** A single report never reaches a
  university. Board quality is protected by the promotion criteria, not by rejecting reports.
- **Two audiences, one pool:** the raw pool is the government's product (*where to send a repair
  crew*); promoted challenges are the university's product (*what to invent*).
- **Expectation management is the real risk.** A citizen whose report goes nowhere must see it
  acknowledged, mapped, counted, and be told *what would make it promote* ("3 more nearby
  reports"). Transparency instead of a promise.

**Promotion — how a grievance becomes a challenge.** The governing idea: *a systemic fault is a
fault that survives its own repair.* A single report carries no systemic signal; the signal only
exists in patterns across reports over time. Two paths, neither silent:

- **System-detected** — density in one geographic unit · **recurrence after a report was marked
  resolved (the strongest signal)** · seasonality across cycles · cross-domain co-occurrence on
  one corridor (potholes + waterlogging ⇒ drainage, not surface).
- **Human-raised** — a reporter or PRI/ULB submitter explicitly flags it as recurring or
  widespread. This is the explicit-user-action half of the no-silent-clustering invariant.

On firing, the system does **not** create a finished challenge: it drafts a statement from the
reports, **labelled draft**, and puts it on the board. Nothing human blocks it. An officer may
sharpen the wording; the university sharpens it again on accept — framing the research question
is legitimately part of the research.

**Four of the six promotion signals are ordinary SQL** (density via PostGIS, recurrence and
seasonality via timestamps, co-occurrence via classifier + PostGIS). Only semantic matching
(pgvector) and the draft statement (LLM, labelled, editable) are AI. Mirrors decision 3. Say so
plainly — most of the mechanism cannot hallucinate, and that is a strength.

**The system does not diagnose.** It detects a pattern and phrases a hypothesis. Working out the
actual cause is the students' research. Never present this as AI root-cause analysis; a technical
judge will take it apart. Framed correctly it is *better* under Smart Education — if the AI
diagnosed it, there would be nothing left to learn.

**Duplicate confirmation — REFINED 2026-09-01.** Asked of the **new reporter at submission**, not
of the original reporters: the near-match is shown to them in-session with its photo — *"is this
the same problem?"* Yes ⇒ they join as a corroborator. No ⇒ separate report, and that "no" is
itself data (two distinct things at one place). Better than the earlier proposal — they are
already in the session, they can see what they are matching against, and nobody gets notification
spam. Still satisfies the no-silent-clustering invariant.

## How to start a fresh session

**This file and the memory files load on their own.** `docs/` does not — those sit on disk and
are never read unless asked for. That is the only thing you have to point at.

1. Open a terminal in this folder and run `claude`. Do **not** use `--continue` or `--resume`;
   the point is to drop the old transcript, which is the expensive part.
2. Paste the opener below. Nothing else needs reinstalling.

**The opener — use this every time:**

```
Read CLAUDE.md including Current state, then read docs/sih26043-problem-statement.md
in full. Confirm back: the nine decisions from 2026-08-30, the open questions Q1-Q7
and what each freezes, and the known defects. Then wait.
```

The problem statement file is the one thing that must be read explicitly. It is authoritative
and it beats every brief, ledger and research document — but nothing loads it for you.

**Add one line for the task at hand:**

| Doing | Add |
|---|---|
| **Building — the normal case from 2026-09-01** | `Design is closed: Q1-Q9 all answered. Read "The MVP features we are building" and "Roles and screens", then demo-data/seed-plan.md. Do not re-open settled decisions.` |
| Continuing the design discussion | `Also read docs/workflow-diagram.html. Note docs/demo-ledger.html is stale — decision 30 supersedes it.` |
| Anything touching the prior code | `Clone the reference repos listed in CLAUDE.md first.` |
| Entity schemas | `Also read docs/AreaPulse_SIH26043_Collaboration_Research.pdf §6 and §14.` |

**The design phase closed on 2026-09-01.** Q1 through Q9 are all answered and recorded above. A
build session's job is to build what is written here, not to redesign it. If something genuinely
does not survive contact with the code, say so and ask — but do not quietly substitute a different
design.

**Do not** paste chat history back in, and do not rely on claude-mem to have kept it — verified
2026-08-31, its store had not been written for a full day of work. If something from an older
session is genuinely needed and is not in this file, the memory files or `docs/`, it is gone;
say so rather than reconstructing it from guesswork.


## Prior codebases (reference only — do not fork)

| Repo | Commit | What it is |
|---|---|---|
| [NEVO](https://github.com/shoyo-shashwat/NEVO/tree/nevo) | `2a72e25` (branch `nevo`) | "BRICS People First". Flask 3.1 + SQLAlchemy 2 + PostGIS + pgvector. Citizen complaints semantically clustered into collective demand, then government decisions → projects → outcomes. |
| [AreaPulse](https://github.com/shoyo-shashwat/Areapulse-new) | `c399d90` (branch `main`) | Flask 3.0, no ORM, triple-fallback store. Civic issue reporting with AR/WhatsApp/map intake and a seven-stage AI integrity pipeline. |

Clone them locally when lifting code. Neither is a dependency of this project.

## Settled architecture decisions

These follow from the audit. Do not re-litigate them without new information.

1. **Postgres + SQLAlchemy + Alembic**, taken from NEVO's model. AreaPulse's
   triple-fallback store hand-codes every read path three times with no migrations;
   this data model has ~12 interlinked entities and needs an ORM.
2. **PostGIS and pgvector from day one.** Geographic queries serve the district
   dashboard; the vector column is the routing engine. Retrofitting either is expensive.
3. **AreaPulse's layering, NEVO's schema.** Repository pattern, dependency injection
   and infrastructure-free domain dataclasses from AreaPulse; aggregate roots and
   invariants from NEVO.
4. **Real authentication replaces demo actors.** NEVO's ten seeded session identities
   cannot represent a registered university. AreaPulse's JWT/bcrypt/OAuth stack is the
   base, extended with an organisation entity.
5. **One routing engine, two consumers.** University matching and industry matching are
   the same cosine-similarity problem over different capability profiles. Build it once.
6. **Domain-driven design, monolithic Flask.** Model the domain properly — bounded
   contexts, aggregate roots, domain services that do not know about HTTP. But ship it as
   one Flask application, not microservices. The complexity budget goes into the model,
   not the deployment topology.
7. **Role-based access control from the start.** Citizen, institutional submitter (PRI /
   ULB / department), student, faculty, university admin, industry partner, government
   officer. Roles are not a late addition — the industry invariant below is an
   authorisation rule, and authorisation rules retrofitted are authorisation rules
   forgotten.
8. **Demo-first sequencing.** Between two features of equal cost, build the one a judge
   can watch working. The UI carries a mixed audience — technical and non-technical in
   the same room — so it must be visually easy to read, with a clear flow and stated
   objectives on screen. Polish belongs where it is visible.

## Invariants

These are correctness rules, not style preferences. The first five were load-bearing in
NEVO and remain so here; the last comes from the source briefs.

- **A human decision's reason is human-authored.** AI may simplify recorded reasoning for
  display; it must never originate it. Applies to a university accepting or declining a
  routed challenge, and to any government decision.
- **Derived counts are never stored columns.** Contributor and report counts are computed
  by query so one person filing ten submissions still counts as one contributor.
- **Outcomes are never auto-verified.** An outcome defaults to "awaiting data" and stays
  there until real evidence arrives. A completed project with an unresolved outcome is
  correct, not a bug.
- **Raw citizen input is write-once.** Clarification rounds update structured fields; they
  never overwrite what the person originally said.
- **No cluster or assignment is created silently.** Either a high-confidence suggestion the
  user confirms, or an explicit user action.
- **Industry attaches to a project, never to a student.** Every industry relationship is
  mediated by the institution. A partner's edge terminates at a university project; the
  collaboration request originates from the university side; industry mentors are approved
  project mentors granted through the university's workflow, not a parallel channel. No
  industry-visible view may enumerate students outside a project that partner is attached
  to. The briefs are explicit that the goal is a structured institutional pathway, "not to
  give companies a directory of student contacts." A "browse students by skill" surface for
  partners violates this even though it looks helpful.
  **Clarified 2026-08-30**, so partners can browse *proposals* without breaking it: an offer
  is not a partnership — nothing binds until the university accepts, so the institution still
  mediates even when industry moved first; and a proposal shown to a partner describes its
  team by discipline, never by name ("three students — civil, electronics, data science — with
  a faculty mentor in water resources").
- **Credibility is derived, never stored.** Each trust source writes an attestation row; the
  score is a function over those rows. Corollary of the derived-counts rule, and the reason a
  new trust source costs nothing.
- **Nothing human blocks a challenge from reaching a university.** The only gate on the board
  is a spam floor owned by the classifier, not by a person. An officer's verification adds
  weight and never withholds permission.

## The USP

The problem statement sits under **Smart Education** — the deliverable is *student
learning*, not civic repair. The demo's climax is therefore not "problem gets solved" but
"problem reaches the right student team with the right mentor, and their work is tracked
to an outcome."

**Scope, closed 2026-08-31: nine features.** The seven in `UniPulse_Feature_Brief` §3, plus the
two deepest surfaces below — the routing engine and team formation. Q2 is answered; nothing is
outstanding. These sit *on top of* the seven PS components in **The MVP contract**, never
instead of them.

The two deepest surfaces:

1. **The routing engine.** A citizen's plain-language problem (including Hindi/Hinglish)
   is embedded and matched against real university department capability profiles, landing
   with a confidence score and a stated reason. Two-thirds of this already exists in NEVO's
   `demand_matching.py` — re-pointed from clustering duplicates to matching institutions.
   It now runs **twice**: once challenge → institutions, once proposal-gaps → partners.
2. **Team formation.** Multidisciplinary student teams, faculty mentor assignment,
   per-team workspace. This is the learning-outcome surface of the whole product.

The seven from the brief: confidence-scored deduplication and area clustering · PRI/ULB
intake channel · multilingual and voice submission · offline-first sync · explainable routing ·
structured IP and outcome tracking · district and sector drill-down.

**Three proposals, one deployment, and that is not waste.** Under Smart Education the
deliverable is student learning, so a proposal that never gets built is a completed learning
outcome, not a failure. Have that answer ready.

## Roles and screens

Set 2026-09-01. Fifteen screens, seven roles, six login types. Anything not on this list is out
of the MVP until the user adds it.

**Seven roles, but they do not multiply screens.** Six distinct login types; two type fields
absorb eleven of the sixteen actor labels the PS names.

| Module | Roles |
|---|---|
| Citizen | Citizen · Institutional submitter *(= citizen + `organisation_type`; PRI / ULB / department)* |
| University | Student · Faculty · University admin (Innovation Cell / IIC / R&D office) |
| Industry | Industry partner *(+ `partner_type`: industry, startup, MSME, CSR org, research institution, innovation hub)* |
| **Special** | **Government officer** — the only role spanning all three modules |

**Two naming traps, both previously caused confusion in session:**

- **"District officer" is not a role.** It is the government officer, scoped to a district or
  department by a field on the account. One role, one login.
- **"Mentor" is not a role.** It is a `project_mentor` row with `mentor_kind` of `faculty` or
  `industry`. Component 7 lists mentors as a notification audience, which makes it look like a
  role; it is a relationship on a project.

### The fifteen screens

| Module | # | Screen | Notes |
|---|---|---|---|
| **Shell** | 1 | Login / register | |
| | 2 | Notification feed | In-app only (decision 19), behind a channel adapter |
| **Citizen** | 3 | Submit a report | Duplicate check happens inside this flow, not as a screen |
| | 4 | Public map + report detail | Carries the "mine" filter; reused by the government officer |
| **University** | 5 | Challenge board | Tabs: *Suggested for you* / *All open* — decision 5 |
| | 6 | Challenge detail | Accept button for admins. **Shows competing proposals side by side, in submission order, never ranked** (Q3) |
| | 7 | Proposal | Write, declare gaps, view — one screen, edited in place |
| | 8 | Team formation | Across ≥2 departments; assigns the faculty mentor |
| | 9 | Institution dashboard | Tabs: *Our projects* / *My mentees*; faculty attest from here |
| | 10 | Learning Ledger | Decisions 20–24. Student, faculty, admin. **Never industry** |
| | 11 | NBA / IIC report | Generated on screen — confirmed demo beat, decision 24 |
| **Industry** | 12 | Matched proposals | Ranked on declared gaps — decision 8 |
| | 13 | My offers | Both directions — decision 7 |
| **Cross** | 14 | Project | Milestones, deliverables, log, IP record, messages. University-owned; industry and government read it |
| | 15 | Government dashboard | Tabs: *Analytics* (aggregates, PS component 6) / *Signal pool* (reports, patterns first) |

**Buttons, never screens:** officer attestation · mentor attestation · accept a challenge ·
select for pilot · confirm a duplicate.

**Dropped to reach 15, per "seed content, never fake computation":** the institution profile
editor, the partner profile editor, a separate proposal detail screen, "my mentees" as its own
screen, "my submissions" as its own screen.

**Seven of fifteen screens are the University module.** That is correct, not an imbalance: the
theme is Smart Education, both USP surfaces live there, and the audit measured the prior
codebases at ~0% coverage of it (2 incidental matches in ~14,000 lines) against ~80% for citizen
intake. The build effort skews harder toward University than the screen count alone suggests.

## The MVP features we are building

Set 2026-09-01. **This is the build list.** It is the same list as `docs/mvp-ledger.html` and
neither may drift from the other. Grouped by the PS's seven Expected Solution components, because
that is the scope floor (see **The MVP contract**). Anything not here is out until the user adds it.

### 1 · Anyone can report a problem — *PS component 1*

- One form: type the problem, add a photo, add a video or document, drop a pin on the map.
- English, Hindi or Hinglish.
- Five reporter types. **Same form** — the account carries `organisation_type` and a different
  default trust weight. Institutional submitters are not a separate flow.
- **Duplicate check inside the flow**: if something similar exists nearby, it is shown to the
  **new reporter, at submission**, with its photo — *"is this the same problem?"* Yes joins them as
  a corroborator; no keeps it separate, and that "no" is itself data.
- Raw citizen input is write-once. Never edited, never overwritten.
- Responsive web. Nothing to install.

### 2 · The system sorts, scores and promotes — *PS component 2*

- **Every report is accepted.** None rejected for being alone.
- **Domain classification** into the PS's ten themes, on Cohere embeddings — no ML dependency.
- **Credibility score from six inputs**: cluster size · submitter channel · evidence completeness ·
  community confirmations · officer attestation · AI content check. **Derived from attestation
  rows, never a stored column. It orders the list; it never blocks anything.**
  The AI input renders as `not evaluated for this domain` — visible, labelled, never fabricated.
- **Promotion into a challenge**, on any of: density in one geographic unit · **recurrence after a
  report was marked resolved (the strongest signal)** · seasonality across cycles · cross-domain
  co-occurrence on one corridor. Plus a **human-raised path** — a reporter or PRI/ULB submitter
  flags it as recurring or widespread.
- On firing: an LLM **drafts** the challenge statement, labelled draft and human-editable. Nothing
  human blocks it reaching the board.
- **Routing** produces a ranked institution list with a plain-English reason sentence that
  **states the granularity it matched at** (department-level versus school-level), because the
  reason is decision support for the admin, not just a ranking explanation.

### 3 · Colleges pick up challenges and build teams — *PS component 3*

- **Timed first refusal** (decision 28): `routed` to the top 3 matched institutions with a visible
  countdown → `open` to all on expiry → `unclaimed` on the government dashboard. **No human gate;
  the clock is the mechanism.** The window controls *visibility, not exclusivity* — an acceptance
  during it does not close the challenge. An explicit decline opens it sooner.
- Two views: **Suggested for you** (ranked, with reasons) and **All open**.
- The IIC accepts → assigns a department → assigns a faculty mentor.
- **Acceptance is non-exclusive.** Several institutions may each field a team.
- Team formation across **two or more departments**.
- A proposal **declares what it lacks** — hardware, field testing, funding.
- **Competing proposals are shown side by side on the challenge detail screen**, in submission
  order, labelled as such. **Never ranked** — see Q3. Each carries a factual strip (team
  disciplines · mentor's field · gaps declared · industry backing and what it offers · evidence
  attached · milestones defined) and one derived sentence that states what is there and never
  evaluates.

### 4 · Companies come in on what is missing — *PS component 4*

- One partner profile with `partner_type` covering all six the PS names. Type differences are
  **form defaults, not six modules**.
- **The same matching engine, run a second time** — against a proposal's declared gaps, not the
  challenge's domain.
- Both directions: the university requests, or a partner browses and offers.
- **Nothing binds until the university accepts.**
- A partner sees the team **by discipline, never by name**.
- An industry mentor may be attached to one project, granted through the university's workflow.

### 5 · Projects tracked to the end — *PS component 5*

- A project is created when a proposal is accepted.
- Milestones **the university sets**, from an editable default template.
- Deliverables, documents, testing outcomes, and a full event log.
- **IP recorded as declarations** — type, status (`disclosed → filed → published → granted`), who
  filed. **We record; we never adjudicate ownership.**
- `selected_for_pilot`, set by the **government officer** scoped to the owning district.
- Outcomes default to `awaiting data` and stay there until real evidence arrives.

### 6 · What the student learned — *the Smart Education surface*

- A **Learning Ledger** per student, **derived** from events they already generate.
- The only student-authored content is **three reflection prompts**: at proposal *"what do you not
  know yet?"* (this is the declared-gaps field — one field, two consumers) · at mid-milestone
  *"what did you get wrong in your first assumption?"* · at close *"what can you now do that you
  couldn't before?"*
- Shows **the delta** — declared skills in, evidenced capability out.
- **Faculty mentor attests** per student — an attestation row, the engine's second consumer.
  Industry mentors attest to **gap closure on the project, never about a named student.**
- Maps to **NBA Program Outcomes** with the triggering evidence. **PEOs are contributed toward,
  never evidenced** — say the limit out loud.
- **One button generates the accreditation report on screen.** Confirmed demo beat.
- **Losing teams have ledgers too.**
- **Deliberately not built:** no task board, no calendar, no time tracking, no file manager beyond
  the deliverable upload, no chat beyond the project thread. Say so in the demo.
- Student- and college-visible. **Never industry-visible.**

### 7 · Dashboards for government — *PS component 6*

- Every metric the PS names, **computed by query, never stored**: submissions · domain split ·
  institutional participation · industry engagement · completion rates · **patents · startups
  created** · community impact.
- Drill-down by **district** and **sector**, from the region tree and the ten domains.
- Second tab on the raw pool: **what keeps coming back, and which repairs did not hold** —
  patterns surfaced first, list beneath. Actionable for a district officer even when nothing is a
  research question.
- Impact reads `awaiting data` until evidence exists.

### 8 · Everyone stays informed — *PS component 7*

- Per-role notification feed driven by the event log.
- Threaded messaging on a project.
- **The reporting citizen is told at every step** — merged, promoted, accepted, proposed, piloted.
  If ten people reported it, all ten are told.
- In-app only, **behind a channel adapter** so WhatsApp/SMS drops in later.

### Not in the MVP

Offline-first sync (decision 26 — the PS never asked for it) · a trained spam classifier
(decision 25 — seam only) · a native mobile app (decision 15) · institution and partner profile
**editors** (seed the data instead) · a student workspace (decision 20) · Redis, Firebase, Twilio,
flask-cors · microservices.

## Build split at a glance

Citizen intake is roughly 80% covered by prior code. The university module — the actual
point of the problem statement — is roughly 15% covered. See the ledger for the
component-by-component breakdown.

| Module | Reuse | Build |
|---|---|---|
| Citizen &amp; community intake | Evidence model, region tree, AI extraction, voice (NEVO); integrity pipeline, WhatsApp, auth (AreaPulse) | Organisational submitters (PRI / ULB / departments) |
| University collaboration | Semantic routing engine, two-stage scoring, human-decision invariant (NEVO) | Institution &amp; capability profiles, discipline taxonomy, team formation, proposal object |
| Industry partnership | Opportunity/commitment flow (AreaPulse NGO module), investment alignment states (NEVO) | Typed partnership offers, partner capability profiles |
| Lifecycle &amp; analytics | Project/outcome lifecycle, event log (NEVO); deadline engine, dashboard aggregation, notifications (AreaPulse) | IP/patent/startup registry, metrics rollup store, threaded messaging |

## Open before implementation

The live question list is `Blocked on the user` above — Q1 to Q7. What remains here is the
work-shaped rather than answer-shaped:

- **Demo seed data — collected 2026-09-01, in `demo-data/` (gitignored).** 80 rows across **four
  real Greater Noida colleges**, all primary-sourced, plus `SOURCES.md` and `seed-plan.md`.
  Engineering is department-level for all four, so the seeded challenges score fairly. **Still
  missing: faculty specialisation and named labs** — the PS names faculty specialisation as a
  routing input and it is not inferable from a department name. GBU's ICT school page returns
  HTTP 500 and stays at school level.
- **Jharkhand seed data — collected and then audited down, 2026-09-01.** Lives in
  `jharkhand-data/` (gitignored): `README.md`, `SOURCES.md`, `GAPS.md`, three CSVs.
  **What survives: 64 rows.** 24 district names (IGOD, Govt of India, updated 25 Aug 2026) ·
  Ranchi's 18 blocks with panchayat and village counts (ranchi.nic.in, updated 14 Aug 2026) ·
  22 BIT Mesra departments and centres (the institution's own site). Shape is deliberate —
  **one district deep, all districts shallow.**
  **Removed in the audit — do not reintroduce:** the 66-row institution list, all non-BIT-Mesra
  departments, the `ps_domains` mapping, district area/population/HQ, the block subdivision
  column. `SOURCES.md` records each removal and its reason.
  **There is now no institution list and no domain mapping at all.** Deferred by the user —
  build first. `GAPS.md` names the authoritative source for every gap.
  **Retracted:** the earlier "accessibility has almost no coverage in Jharkhand" finding rested
  on the removed mapping and removed institution list. It no longer stands as evidence. It may
  still be true — re-establish it or drop it, but do not cite it.
- **Spam model retraining** — AreaPulse's classifiers were trained on Delhi civic-
  infrastructure text. This platform accepts education, healthcare and agriculture
  submissions, where that model has never been evaluated. **This is now load-bearing**: with
  no human gate on the board, the classifier is the only spam filter. The credibility floor
  stays deferred until it is trained.
- **Offline-first sync** — a USP in the brief and a strong twenty-second demo moment, but the
  one feature whose data model was previously invented from a single sentence. Design it
  before promising it.
- **Auth — RESOLVED 2026-08-30.** The full PS body text was retrieved and names no
  authentication requirement: no DigiLocker, no MeriPehchaan, no SSO. AreaPulse's
  JWT/bcrypt/OAuth extended with an organisation entity stands. No further investigation needed.

## Conventions

- Python 3.12, Flask, SQLAlchemy 2.x, Alembic. Never hand-edit schema — always a migration.
- **Every import is pinned in `requirements.txt`. No exceptions, from the first commit.**
  Set 2026-09-01. AreaPulse's `train_spam_model.py` imports `pandas` and `scikit-learn` and
  neither appears in its `requirements.txt`, so its model cannot be reproducibly retrained. **Do
  not inherit that defect** — when lifting code, check what it imports against what it pins, and
  pin anything missing before the code lands here. A dependency that is used but not declared is
  a build that works only on the machine it was written on.
- Secrets come from the environment. Never commit a key.
- Services stay framework-agnostic where NEVO's already are: no Flask imports in
  scoring, matching or assessment modules, so they stay callable and testable in isolation.
- **Only code is pushed — permanently.** All of `docs/` is gitignored, plus documents,
  diagrams and generated pages anywhere in the tree. Before creating a new kind of non-code
  artefact, add its pattern to `.gitignore` first. Research material is shared directly,
  never cloned. If something non-code reaches the remote it is a defect, not a convenience:
  untrack it and say so, because the content stays readable in that commit's history.

## How to work here

These are working rules for anyone — human or AI — contributing to this project. They came
from repeated correction during setup, so treat them as settled, not as suggestions.

### Ask; do not infer

**The source briefs are not a specification.** They are pitch and feature material. Where a
brief is silent, ambiguous, or two briefs disagree, *ask* — do not pick a reading and build
on it. This has already gone wrong once: an entire data-model design for offline sync was
invented from a single sentence and written in the same voice as the quoted material.

Ask before: resolving a conflict between documents, choosing a build order, designing a
model the briefs only gesture at, or attaching numbers and estimates to anything.

Do the parts that do not depend on the answer first, then batch the questions. Blocking on
every uncertainty is as unhelpful as assuming past them.

### Separate what is known from what is guessed

Every document in `docs/` marks its own claims. Keep doing it:

**Collected data is held to a harder standard than prose.** Set by the user 2026-09-01, after an
audit cut `jharkhand-data/` from 184 rows to 64. It applies to every dataset this project ever
collects, not just that folder:

- **Primary sources only.** An official government portal, or the institution's own site.
  Tertiary sources — Wikipedia included — do not qualify, however current the page is.
- **Record the source's own last-updated date**, next to the source, per dataset. Not the date
  you fetched it. If the source publishes no date, say its currency is unverified.
- **Nothing self-authored may sit in a dataset.** A mapping or judgment you produced is an
  editorial decision to be owned as one, in prose — never a column that reads like data.
- **Stale fails, even when the content looks right.** Two datasets were dropped purely on source
  age (four years and eighteen months).
- **Delete, do not quarantine.** A quarantined copy is a copy somebody eventually uses. Record
  the removal and the source to re-collect from; the data is re-derivable, the false confidence
  is not recoverable.
- **When a removal invalidates an earlier finding, retract the finding in writing.**

- **Verified** — quoted from a source, or measured directly from the code.
- **Inference** — reasoning. No authority. Confirm before building on it.
- **Unverified** — could not be confirmed from any source. Say so; do not let silence
  read as absence of a requirement.

The failure mode is not being wrong. It is being wrong *in the same voice as being right*,
so the reader cannot tell which is which.

### Write plainly, and explain new things with an analogy

Short sentences. No jargon, or define it where it first appears. When introducing anything
new — a routing engine, an invariant, a migration strategy — lead with a real-world
comparison, then the technical detail.

This applies to explanations and summaries, not to code, commit messages, or documents
written for an external audience. Do not over-explain what the reader already knows.

### Report honestly

If a check fails, say so and show the output. If a step was skipped, say it was skipped. A
half-finished task reported as done costs more than one reported as half-finished.
