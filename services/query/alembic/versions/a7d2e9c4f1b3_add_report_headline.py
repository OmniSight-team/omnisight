"""add the report headline

Revision ID: a7d2e9c4f1b3
Revises: f3c9a2e7d4b1
Create Date: 2026-12-23 16:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'a7d2e9c4f1b3'
down_revision: Union[str, Sequence[str], None] = 'f3c9a2e7d4b1'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    # OMNI-1402 (D-75): one line naming what happened, with its citations. NULL on a report made before it.
    op.add_column('reports', sa.Column('headline', sa.String(), nullable=True))


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_column('reports', 'headline')
