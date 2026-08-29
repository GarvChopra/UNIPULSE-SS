# UniPulse

**Societal Innovation Collaboration Portal** — Smart India Hackathon 2026, problem statement
**SIH26043** — Department of Higher & Technical Education, Government of Jharkhand.
Category *Software*, theme *Smart Education*.

> A digital platform that crowdsources societal challenges and turns them into collaborative
> student projects, through universities and industry partnerships.

## The idea

A citizen notices a real problem in their area and reports it in plain language. UniPulse
structures that report, removes duplicates, and works out which university department is
actually equipped to solve it — then routes it there with a confidence score and a written
reason for the match.

From there it becomes student work: a multidisciplinary team forms, a faculty mentor is
assigned, and the project is tracked through proposal, prototype, testing and pilot to a
measured outcome.

The theme is Smart Education, so the deliverable is **student learning**, not civic repair.
The point is not that the problem gets fixed — it is that the problem reaches the right
student team with the right mentor, and their work is followed all the way to an outcome.

```
citizen report → structured challenge → matched university → student team + mentor
    → project → prototype → pilot → measured outcome
```

## Status

**Pre-implementation.** Two prior codebases have been audited to decide what gets reused, and
the feature scope has been settled from the source briefs. No application code has been
written yet.

## Planned stack

- Python 3.12, Flask
- PostgreSQL with **PostGIS** (geographic queries for the district dashboard) and **pgvector**
  (the routing engine's similarity search)
- SQLAlchemy 2.x with Alembic migrations

## Repository layout

| Path | Contents |
|---|---|
| `CLAUDE.md` | Architecture decisions, invariants and working conventions |
| `docs/` | Research, audits and source briefs — kept local, not committed |

Research documents are deliberately gitignored. Only code is pushed.

## Prior codebases

Neither is a dependency, and this repository is not a fork of either. Both were audited on
2026-08-30 and are referenced only when lifting specific components.

| Repo | What it is |
|---|---|
| [NEVO](https://github.com/shoyo-shashwat/NEVO/tree/nevo) | Flask + PostGIS + pgvector. Citizen complaints semantically clustered into collective demand, tracked through to outcomes. |
| [AreaPulse](https://github.com/shoyo-shashwat/Areapulse-new) | Flask civic issue reporting with AR/WhatsApp/map intake and an AI integrity pipeline. |

AreaPulse was this project's earlier working name. The product is now **UniPulse**.
