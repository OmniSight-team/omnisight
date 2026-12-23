"""create reports and report_citations

Revision ID: e1a7c3d9b5f2
Revises: d5f2b8c4a6e1
Create Date: 2026-12-14 18:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


# revision identifiers, used by Alembic.
revision: str = 'e1a7c3d9b5f2'
# The head of `master` on Sun 13 Dec (week-12 shared rules): Cyrine's migration starts from the same head, and
# one `alembic merge heads` migration joins them when both branches are merged.
down_revision: Union[str, Sequence[str], None] = 'd5f2b8c4a6e1'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

STATUS = ('queued', 'gathering_evidence', 'writing', 'done', 'failed')


def upgrade() -> None:
    """Upgrade schema."""
    # OMNI-1302: incident reports (FR-7, D-74).
    op.create_table(
        'reports',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('alert_id', sa.Integer(), nullable=False),
        sa.Column('status', sa.Enum(*STATUS, name='report_status'), server_default='queued', nullable=False),
        sa.Column('narrative', sa.String(), nullable=True),
        sa.Column('timeline', postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column('error', sa.String(), nullable=True),
        sa.Column('generated_by', sa.Integer(), nullable=True),
        sa.Column('model', sa.String(), nullable=True),
        sa.Column('generation', postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('finished_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('finalised_at', sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint("(status IN ('done', 'failed')) = (finished_at IS NOT NULL)",
                           name='ck_reports_finished_when_final'),
        sa.CheckConstraint("(status = 'failed') = (error IS NOT NULL)", name='ck_reports_error_when_failed'),
        sa.ForeignKeyConstraint(['alert_id'], ['alerts.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['generated_by'], ['users.id'], ondelete='SET NULL'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_reports_alert_id', 'reports', ['alert_id'])
    op.create_index('ix_reports_status_id', 'reports', ['status', 'id'])
    op.create_table(
        'report_citations',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('report_id', sa.Integer(), nullable=False),
        sa.Column('cite_id', sa.String(), nullable=False),
        sa.Column('segment_id', sa.Integer(), nullable=True),
        sa.Column('camera_id', sa.Integer(), nullable=True),
        sa.Column('video_id', sa.Integer(), nullable=True),
        sa.Column('timestamp_s', sa.Float(), nullable=False),
        sa.Column('rank', sa.Integer(), nullable=False),
        sa.CheckConstraint('(camera_id IS NULL) <> (video_id IS NULL)', name='ck_report_citations_camera_or_video'),
        sa.ForeignKeyConstraint(['report_id'], ['reports.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['segment_id'], ['segments.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['camera_id'], ['cameras.id']),
        sa.ForeignKeyConstraint(['video_id'], ['videos.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('report_id', 'cite_id', name='uq_report_citations_report_cite'),
    )
    op.create_index('ix_report_citations_report_id', 'report_citations', ['report_id'])


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index('ix_report_citations_report_id', table_name='report_citations')
    op.drop_table('report_citations')
    op.drop_index('ix_reports_status_id', table_name='reports')
    op.drop_index('ix_reports_alert_id', table_name='reports')
    op.drop_table('reports')
    sa.Enum(name='report_status').drop(op.get_bind(), checkfirst=True)
