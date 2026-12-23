"""merge the reports and integrations heads

Revision ID: f3c9a2e7d4b1
Revises: 2638bc129ee8, e1a7c3d9b5f2
Create Date: 2026-12-23 12:00:00.000000

"""
from typing import Sequence, Union


# revision identifiers, used by Alembic.
revision: str = 'f3c9a2e7d4b1'
# Sprint 12's two migrations both start from d5f2b8c4a6e1 (week-12 shared rules): Cyrine's api_keys and
# api_requests (slice 15) and Ahmad's reports and report_citations (slice 13). This joins them; it changes nothing.
down_revision: Union[str, Sequence[str], None] = ('2638bc129ee8', 'e1a7c3d9b5f2')
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Nothing to do: the two branches touch different tables."""


def downgrade() -> None:
    """Nothing to do."""
