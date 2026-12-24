"""report manual incident

Revision ID: d0a5b2c7e4f6
Revises: c9f4a1b6d3e5
Create Date: 2026-12-24 19:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


# revision identifiers, used by Alembic.
revision: str = 'd0a5b2c7e4f6'
down_revision: Union[str, Sequence[str], None] = 'c9f4a1b6d3e5'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    # OMNI-1405 (D-75): a report on a manual incident (a site, the member it is seen from, a time) instead of an alert.
    op.add_column('reports', sa.Column('incident', postgresql.JSONB(astext_type=sa.Text()), nullable=True))
    op.alter_column('reports', 'alert_id', existing_type=sa.Integer(), nullable=True)
    op.create_check_constraint('ck_reports_alert_or_incident', 'reports', '(alert_id IS NULL) <> (incident IS NULL)')


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_constraint('ck_reports_alert_or_incident', 'reports', type_='check')
    op.execute('DELETE FROM reports WHERE alert_id IS NULL')
    op.alter_column('reports', 'alert_id', existing_type=sa.Integer(), nullable=False)
    op.drop_column('reports', 'incident')
