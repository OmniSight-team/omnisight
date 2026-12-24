"""create sites

Revision ID: c9f4a1b6d3e5
Revises: b8e3f0a5c2d4
Create Date: 2026-12-24 10:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


# revision identifiers, used by Alembic.
revision: str = 'c9f4a1b6d3e5'
down_revision: Union[str, Sequence[str], None] = 'b8e3f0a5c2d4'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    # OMNI-1404 (D-75): sites, their members (cameras or uploaded videos) and the hand-set overlap of each pair.
    domain = postgresql.ENUM('surveillance', 'sports', 'traffic', name='domain', create_type=False)
    op.create_table(
        'sites',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('name', sa.String(), nullable=False),
        sa.Column('kind', sa.String(), nullable=False),
        sa.Column('domain', domain, nullable=False),
        sa.Column('description', sa.String(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.CheckConstraint("kind IN ('camera', 'video')", name='ck_sites_kind'),
        sa.UniqueConstraint('name', name='uq_sites_name'),
    )
    op.create_table(
        'site_members',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('site_id', sa.Integer(), sa.ForeignKey('sites.id', ondelete='CASCADE'), nullable=False),
        sa.Column('camera_id', sa.Integer(), sa.ForeignKey('cameras.id', ondelete='CASCADE'), nullable=True),
        sa.Column('video_id', sa.Integer(), sa.ForeignKey('videos.id', ondelete='CASCADE'), nullable=True),
        sa.Column('position', sa.Integer(), nullable=False),
        sa.Column('offset_s', sa.Float(), server_default='0', nullable=False),
        sa.CheckConstraint('(camera_id IS NULL) <> (video_id IS NULL)', name='ck_site_members_camera_or_video'),
        sa.CheckConstraint('camera_id IS NULL OR offset_s = 0', name='ck_site_members_camera_no_offset'),
        sa.UniqueConstraint('camera_id', name='uq_site_members_camera'),
        sa.UniqueConstraint('video_id', name='uq_site_members_video'),
        sa.UniqueConstraint('site_id', 'position', name='uq_site_members_site_position'),
    )
    op.create_index('ix_site_members_site_id', 'site_members', ['site_id'])
    op.create_table(
        'site_overlaps',
        sa.Column('member_a_id', sa.Integer(), sa.ForeignKey('site_members.id', ondelete='CASCADE'),
                  primary_key=True),
        sa.Column('member_b_id', sa.Integer(), sa.ForeignKey('site_members.id', ondelete='CASCADE'),
                  primary_key=True),
        sa.Column('overlap', sa.Float(), nullable=False),
        sa.CheckConstraint('member_a_id < member_b_id', name='ck_site_overlaps_pair_order'),
        sa.CheckConstraint('overlap >= 0 AND overlap <= 1', name='ck_site_overlaps_range'),
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_table('site_overlaps')
    op.drop_index('ix_site_members_site_id', table_name='site_members')
    op.drop_table('site_members')
    op.drop_table('sites')
