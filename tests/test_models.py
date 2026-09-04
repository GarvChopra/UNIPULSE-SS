"""Model-layer checks. Plain asserts, no framework — pytest is not in the stack table.

Run:  .venv\\Scripts\\python tests\\test_models.py

These guard the invariants that fail SILENTLY. Nothing here touches the database,
so it runs while Neon is asleep.
"""

from __future__ import annotations

import pathlib
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

from app.extensions import db  # noqa: E402
from app.models import Attestation, Outcome, Report  # noqa: E402


def test_raw_text_is_write_once() -> None:
    """Raw citizen input is write-once. Clarification never overwrites it."""
    r = Report(raw_text="paani nahi aa raha hai teen din se")
    assert r.raw_text == "paani nahi aa raha hai teen din se"
    try:
        r.raw_text = "edited by someone else"
    except ValueError:
        pass
    else:
        raise AssertionError("raw_text was overwritten — the write-once invariant is broken")
    assert r.raw_text == "paani nahi aa raha hai teen din se"


def test_no_derived_value_has_a_column() -> None:
    """Credibility, counts and the ledger are DERIVED. A column means something writes it.

    Architecture Rule 3: "there is no credibility_score column, no total_reports
    column, and no learning_ledger table. If one appears, that is the bug."
    """
    banned_columns = {
        "credibility_score",
        "credibility",
        "trust_score",
        "total_reports",
        "report_count",
        "contributor_count",
        "proposal_score",
        "proposal_rank",
    }
    banned_tables = {"learning_ledger", "credibility_scores", "po_mapping"}

    found = [
        f"{table}.{column}"
        for table, t in db.metadata.tables.items()
        for column in t.columns.keys()
        if column in banned_columns
    ]
    assert not found, f"derived values must never be stored columns: {found}"

    clash = banned_tables & set(db.metadata.tables)
    assert not clash, f"derived things must never be tables: {sorted(clash)}"


def test_not_evaluated_is_representable() -> None:
    """The AI content check has no answer for our domains and must not invent one."""
    assert Attestation.__table__.c.value.nullable, (
        "attestations.value must be nullable — 'not evaluated for this domain' is a "
        "first-class value, not missing data"
    )
    a = Attestation(subject_type="report", subject_id=1, source_kind="ai_content_check")
    assert a.value is None


def test_outcomes_default_to_awaiting_data() -> None:
    """Outcomes are never auto-verified. A completed project with no outcome is correct."""
    assert Outcome.__table__.c.status.default.arg == "awaiting_data"


def test_every_model_file_is_re_exported() -> None:
    """A model file missing from models/__init__.py is invisible to Alembic.

    `flask db migrate` only sees what has been imported, so an unexported file
    silently produces a migration with the table missing — and the gap surfaces
    on the deploy that matters. The banned-column scan above reads the same
    metadata, so without this check it would share that exact blind spot.
    """
    models_dir = pathlib.Path(__file__).resolve().parent.parent / "app" / "models"
    exported = (models_dir / "__init__.py").read_text(encoding="utf-8")
    missing = [
        f.stem
        for f in sorted(models_dir.glob("*.py"))
        if f.stem != "__init__" and f"from .{f.stem} import" not in exported
    ]
    assert not missing, (
        f"model files not re-exported in app/models/__init__.py: {missing}. "
        "Alembic cannot see them and will generate a migration without their tables."
    )


def test_alembic_uses_the_direct_url() -> None:
    """Migrations must bypass Neon's pooler. Skips until migrations/ exists (step 4).

    Flask-Migrate binds Alembic to SQLALCHEMY_DATABASE_URI, which config.py
    ENFORCES to be the pooled endpoint — the very thing that corrupts migrations,
    because transaction-mode pooling leaks session state between clients. So
    migrations/env.py must be pointed at DIRECT_URL when it is generated.
    """
    env_py = pathlib.Path(__file__).resolve().parent.parent / "migrations" / "env.py"
    if not env_py.exists():
        print("       (skipped: migrations/ not generated yet — this is build step 4)")
        return
    assert "DIRECT_URL" in env_py.read_text(encoding="utf-8"), (
        "migrations/env.py does not reference DIRECT_URL, so Alembic is running "
        "through Neon's transaction-mode pooler. That corrupts migrations."
    )


def test_no_migration_hardcodes_the_embedding_dimension() -> None:
    """The vector width lives in app/constants.py and nowhere else.

    Alembic autogenerate emits `VECTOR(dim=1024)` as a literal, so this has to
    be caught every time a migration touching an embedding column is generated.
    NEVO's 1024-versus-1536 corruption happened exactly because the schema and
    the client each carried their own copy of the number — and a wrong dimension
    reaching pgvector breaks similarity search WITHOUT raising anything.
    """
    versions = pathlib.Path(__file__).resolve().parent.parent / "migrations" / "versions"
    if not versions.exists():
        return
    offenders = [
        f.name
        for f in sorted(versions.glob("*.py"))
        if re.search(r"dim\s*=\s*\d+", f.read_text(encoding="utf-8"))
    ]
    assert not offenders, (
        f"migration hardcodes a vector dimension: {offenders}. "
        "Import EMBED_DIMENSION from app.constants instead."
    )


def main() -> int:
    # No app, no app context, no .env. Importing the models is what registers
    # them on db.metadata, and none of these checks touch the database — so this
    # runs on a fresh clone and while Neon is asleep.
    checks = [
        test_raw_text_is_write_once,
        test_no_derived_value_has_a_column,
        test_not_evaluated_is_representable,
        test_outcomes_default_to_awaiting_data,
        test_every_model_file_is_re_exported,
        test_alembic_uses_the_direct_url,
        test_no_migration_hardcodes_the_embedding_dimension,
    ]
    for check in checks:
        check()
        print(f"  ok   {check.__name__}")
    print(f"\n{len(checks)} checks passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
