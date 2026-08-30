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

## Current state

**Last updated 2026-08-30.** This is the only volatile part of this file. It exists so a
brand-new session can pick up where the last one stopped without replaying the chat. Whoever
changes any of it updates this section in the same commit.

**Status: pre-implementation.** No application code has been written. `git ls-files` returns
exactly three files: `.gitignore`, `CLAUDE.md`, `README.md`. HEAD is `4fbfccc`.

### On disk but never pushed

All of `docs/` is gitignored. These exist locally only:

| Path | What it is |
|---|---|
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

### Known defects, not yet fixed

- Non-code files reached the remote in commits `50ba874` (two research files) and `f6e90ae`
  (`docs/handoff-ledger.html`). They are untracked now, but the content is still readable in
  those commits' history on GitHub. Clearing it needs a history rewrite and a force-push.
  **Not decided, not done.**

### Blocked on the user

- **The research is incomplete.** The user is extending it and will supply the material. Do
  not start the domain model before it arrives.
- **USP scope conflict** — unresolved. See `Open before implementation` below.
- The full official SIH26043 body text has not been retrieved. The metadata is confirmed; the
  descriptive text is unread and may name an auth requirement.

## How to start a fresh session

Everything above loads automatically. Nothing needs reinstalling — skills, claude-mem and the
memory files are global, not per-session.

1. Open a terminal in this folder and run `claude`. Do **not** use `--continue` or `--resume`;
   the point is to drop the old transcript, which is the expensive part.
2. That is all. `CLAUDE.md` and the memory index load on startup.

To have the assistant prove it is oriented before it touches anything, paste this as the
first message:

```
Read CLAUDE.md including the Current state section. Confirm back to me: the repo
status, what is blocked on me, and the known defects. Then wait for instructions.
```

If something from an older conversation is genuinely needed, ask the assistant to search
claude-mem for it rather than pasting the history back in.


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

## The USP

The problem statement sits under **Smart Education** — the deliverable is *student
learning*, not civic repair. The demo's climax is therefore not "problem gets solved" but
"problem reaches the right student team with the right mentor, and their work is tracked
to an outcome."

Two things get polish; everything else is competent and plain:

1. **The routing engine.** A citizen's plain-language problem (including Hindi/Hinglish)
   is embedded and matched against real university department capability profiles, landing
   with a confidence score and a stated reason. Two-thirds of this already exists in NEVO's
   `demand_matching.py` — re-pointed from clustering duplicates to matching institutions.
2. **Team formation.** Multidisciplinary student teams, faculty mentor assignment,
   per-team workspace. This is the learning-outcome surface of the whole product.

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

- **USP scope conflict** — `CLAUDE.md` names two polish targets (routing engine, team
  formation); `UniPulse_Feature_Brief` names seven, and does not include team formation.
  See §5 of `docs/research/2026-08-30-mvp-scope.md`. Unresolved; decide before building.
- **Jharkhand seed data** — district/block/panchayat tree, and a list of Jharkhand HEIs
  with their departments. The routing demo is only convincing against real institution names.
- **Spam model retraining** — AreaPulse's classifiers were trained on Delhi civic-
  infrastructure text. This platform accepts education, healthcare and agriculture
  submissions, where that model has never been evaluated.
- **Auth** — investigated 2026-08-30. No evidence found that SIH26043 or SIH generally
  requires government SSO (DigiLocker / MeriPehchaan). The full problem statement body
  text has not been retrieved, so this is not settled. Default meanwhile: AreaPulse's
  JWT/bcrypt/OAuth extended with an organisation entity. Low risk — if SSO is later
  required it is an extra login route on the same tables, not a rebuild.

## Conventions

- Python 3.12, Flask, SQLAlchemy 2.x, Alembic. Never hand-edit schema — always a migration.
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
