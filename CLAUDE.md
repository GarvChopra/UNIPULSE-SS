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

**Research is local-only and is not pushed.** `docs/research/`, `docs/*.docx` and
`docs/build-ledger.html` are gitignored — only code goes to the remote. The paths below are
on disk, not in the repository.

- `docs/research/2026-08-30-nevo-areapulse-sih26043-fit.md` — full component-level audit
  of both prior repos against the seven components the problem statement asks for.
- `docs/research/2026-08-30-mvp-scope.md` — MVP feature scope, merged from the six source
  briefs. Settles what to build; the audit settles what to reuse.
- `docs/build-ledger.html` — the audit as a reviewable brief
  (published at https://claude.ai/code/artifact/baa865c0-9fb5-4015-bca3-7a1ad0f4330a).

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
- **Auth** — reuse AreaPulse's JWT/OAuth, or is there a government SSO requirement
  (DigiLocker / MeriPehchaan)?

## Conventions

- Python 3.12, Flask, SQLAlchemy 2.x, Alembic. Never hand-edit schema — always a migration.
- Secrets come from the environment. Never commit a key.
- Services stay framework-agnostic where NEVO's already are: no Flask imports in
  scoring, matching or assessment modules, so they stay callable and testable in isolation.
