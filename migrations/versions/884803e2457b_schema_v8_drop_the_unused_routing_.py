"""schema v8 drop the unused routing_matches table

Revision ID: 884803e2457b
Revises: 657dde0b56f6
Create Date: 2026-09-03 22:16:35.107268

"""
from alembic import op
import sqlalchemy as sa
# This project uses PostGIS and pgvector types. Alembic emits them but does not
# import them, so they are imported here for every migration. Unused imports in
# a migration that needs neither are harmless.
import geoalchemy2  # noqa: F401
import pgvector.sqlalchemy  # noqa: F401

# NEVER hardcode the vector width. It lives in app/constants.py alone.
from app.constants import EMBED_DIMENSION  # noqa: F401


# revision identifiers, used by Alembic.
revision = '884803e2457b'
down_revision = '657dde0b56f6'
branch_labels = None
depends_on = None


def upgrade():
    # Hand-written, per migrations/env.py's own documented trade-off: a table
    # removed from models/ is never auto-dropped, on purpose (note 1 there).
    # Confirmed dead by /code-review on slice 8 — zero writes anywhere in
    # app/, seed/ or scripts/; routing is computed LIVE by
    # services/routing.rank_institutions(), the same "derived, never stored"
    # pattern used everywhere else. See models/challenges.py's Challenge
    # class for the fuller note.
    op.drop_table('routing_matches')


def downgrade():
    op.create_table(
        'routing_matches',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('challenge_id', sa.Integer(), nullable=False),
        sa.Column('institution_id', sa.Integer(), nullable=False),
        sa.Column('rank', sa.Integer(), nullable=False),
        sa.Column('score', sa.Float(), nullable=False),
        sa.Column('matched_capability_id', sa.Integer(), nullable=True),
        sa.Column('matched_level', sa.String(length=32), nullable=True),
        sa.Column('reason_sentence', sa.Text(), nullable=False),
        sa.ForeignKeyConstraint(['challenge_id'], ['challenges.id']),
        sa.ForeignKeyConstraint(['institution_id'], ['institutions.id']),
        sa.ForeignKeyConstraint(['matched_capability_id'], ['institution_capabilities.id']),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('challenge_id', 'institution_id', name='uq_routing_pair'),
    )
    op.create_index(op.f('ix_routing_matches_challenge_id'), 'routing_matches', ['challenge_id'])
    op.create_index(op.f('ix_routing_matches_institution_id'), 'routing_matches', ['institution_id'])
