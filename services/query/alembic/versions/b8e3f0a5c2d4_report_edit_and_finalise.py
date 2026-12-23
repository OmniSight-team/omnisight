"""report edit and finalise

Revision ID: b8e3f0a5c2d4
Revises: a7d2e9c4f1b3
Create Date: 2026-12-23 18:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


# revision identifiers, used by Alembic.
revision: str = 'b8e3f0a5c2d4'
down_revision: Union[str, Sequence[str], None] = 'a7d2e9c4f1b3'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    # OMNI-1403 (D-75): an operator's edit beside the model's text, who edited it last and when; who finalised it.
    op.add_column('reports', sa.Column('edited', postgresql.JSONB(astext_type=sa.Text()), nullable=True))
    op.add_column('reports', sa.Column('edited_by', sa.Integer(), nullable=True))
    op.add_column('reports', sa.Column('edited_at', sa.DateTime(timezone=True), nullable=True))
    op.add_column('reports', sa.Column('finalised_by', sa.Integer(), nullable=True))
    op.create_foreign_key('fk_reports_edited_by_users', 'reports', 'users', ['edited_by'], ['id'], ondelete='SET NULL')
    op.create_foreign_key('fk_reports_finalised_by_users', 'reports', 'users', ['finalised_by'], ['id'],
                          ondelete='SET NULL')
    # An edit says when; only a finished report is edited or finalised.
    op.create_check_constraint('ck_reports_edit_recorded', 'reports', '(edited IS NULL) = (edited_at IS NULL)')
    op.create_check_constraint('ck_reports_final_only_when_done', 'reports',
                               "(finalised_at IS NULL AND edited IS NULL) OR status = 'done'")


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_constraint('ck_reports_final_only_when_done', 'reports', type_='check')
    op.drop_constraint('ck_reports_edit_recorded', 'reports', type_='check')
    op.drop_constraint('fk_reports_finalised_by_users', 'reports', type_='foreignkey')
    op.drop_constraint('fk_reports_edited_by_users', 'reports', type_='foreignkey')
    op.drop_column('reports', 'finalised_by')
    op.drop_column('reports', 'edited_at')
    op.drop_column('reports', 'edited_by')
    op.drop_column('reports', 'edited')
