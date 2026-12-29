"""Create users, groups, memberships and latest locations."""

import sqlalchemy as sa
from alembic import op

revision = '0001'
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table('users',
    sa.Column('id', sa.BigInteger(), sa.Identity(always=True), nullable=False),
    sa.Column('name', sa.Text(), nullable=False),
    sa.Column('email', sa.Text(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_users'))
    )
    op.create_index('uq_users_email_lower', 'users', [sa.literal_column('lower(email)')], unique=True)
    op.create_table('groups',
    sa.Column('id', sa.BigInteger(), sa.Identity(always=True), nullable=False),
    sa.Column('name', sa.Text(), nullable=False),
    sa.Column('created_by', sa.BigInteger(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.ForeignKeyConstraint(['created_by'], ['users.id'], name=op.f('fk_groups_created_by')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_groups'))
    )
    op.create_table('group_members',
    sa.Column('id', sa.BigInteger(), sa.Identity(always=True), nullable=False),
    sa.Column('group_id', sa.BigInteger(), nullable=False),
    sa.Column('user_id', sa.BigInteger(), nullable=False),
    sa.Column('role', sa.Text(), server_default='member', nullable=False),
    sa.Column('status', sa.Text(), server_default='pending', nullable=False),
    sa.Column('location_sharing_enabled', sa.Boolean(), server_default=sa.text('false'), nullable=False),
    sa.Column('joined_at', sa.DateTime(timezone=True), nullable=True),
    sa.CheckConstraint("(status <> 'pending' OR joined_at IS NULL) AND (status <> 'active' OR joined_at IS NOT NULL)", name=op.f('ck_group_members_joined_at_matches_status')),
    sa.CheckConstraint("role IN ('owner', 'admin', 'member')", name=op.f('ck_group_members_role_valid')),
    sa.CheckConstraint("status = 'active' OR NOT location_sharing_enabled", name=op.f('ck_group_members_sharing_only_when_active')),
    sa.CheckConstraint("status IN ('pending', 'active', 'removed')", name=op.f('ck_group_members_status_valid')),
    sa.ForeignKeyConstraint(['group_id'], ['groups.id'], name=op.f('fk_group_members_group_id'), ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], name=op.f('fk_group_members_user_id'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_group_members')),
    sa.UniqueConstraint('group_id', 'user_id', name=op.f('uq_group_members_group_id_user_id'))
    )
    op.create_index('ix_group_members_user_id', 'group_members', ['user_id'], unique=False)
    op.create_index('uq_group_members_one_owner', 'group_members', ['group_id'], unique=True, postgresql_where=sa.text("role = 'owner' AND status <> 'removed'"))
    op.create_table('latest_locations',
    sa.Column('group_member_id', sa.BigInteger(), autoincrement=False, nullable=False),
    sa.Column('latitude', sa.Double(), nullable=False),
    sa.Column('longitude', sa.Double(), nullable=False),
    sa.Column('accuracy', sa.Double(), nullable=False),
    sa.Column('captured_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('received_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint("accuracy >= 0 AND accuracy < 'infinity'::float8", name=op.f('ck_latest_locations_accuracy_valid')),
    sa.CheckConstraint('latitude BETWEEN -90 AND 90', name=op.f('ck_latest_locations_latitude_valid')),
    sa.CheckConstraint('longitude BETWEEN -180 AND 180', name=op.f('ck_latest_locations_longitude_valid')),
    sa.ForeignKeyConstraint(['group_member_id'], ['group_members.id'], name=op.f('fk_latest_locations_group_member_id'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('group_member_id', name=op.f('pk_latest_locations'))
    )


def downgrade() -> None:
    op.drop_table('latest_locations')
    op.drop_index('uq_group_members_one_owner', table_name='group_members', postgresql_where=sa.text("role = 'owner' AND status <> 'removed'"))
    op.drop_index('ix_group_members_user_id', table_name='group_members')
    op.drop_table('group_members')
    op.drop_table('groups')
    op.drop_index('uq_users_email_lower', table_name='users')
    op.drop_table('users')
