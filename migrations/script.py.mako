"""${message}

Revision ID: ${up_revision}
Revises: ${down_revision | comma,n}
Create Date: ${create_date}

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
${imports if imports else ""}

# revision identifiers, used by Alembic.
revision = ${repr(up_revision)}
down_revision = ${repr(down_revision)}
branch_labels = ${repr(branch_labels)}
depends_on = ${repr(depends_on)}


def upgrade():
    ${upgrades if upgrades else "pass"}


def downgrade():
    ${downgrades if downgrades else "pass"}
