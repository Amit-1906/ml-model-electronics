"""initial schema

Revision ID: 0001
Revises:
Create Date: 2026-01-01
"""
from alembic import op
revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    import os, sys
    sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..")))
    from backend.app.database.base import Base
    from backend.app.models import db as models  # noqa
    Base.metadata.create_all(bind=op.get_bind())


def downgrade() -> None:
    import os, sys
    sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..")))
    from backend.app.database.base import Base
    from backend.app.models import db as models  # noqa
    Base.metadata.drop_all(bind=op.get_bind())
