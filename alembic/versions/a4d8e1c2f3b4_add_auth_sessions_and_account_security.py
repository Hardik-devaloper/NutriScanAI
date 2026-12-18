"""add_auth_sessions_and_account_security

Revision ID: a4d8e1c2f3b4
Revises: 9c4f2a1b8d3e
Create Date: 2026-12-17 23:55:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'a4d8e1c2f3b4'
down_revision: Union[str, Sequence[str], None] = '9c4f2a1b8d3e'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Add security columns on users and create user_sessions and auth_action_tokens."""
    with op.batch_alter_table('users') as batch_op:
        batch_op.add_column(sa.Column('token_version', sa.Integer(), server_default='1', nullable=False))
        batch_op.add_column(sa.Column('email_verified', sa.Boolean(), server_default=sa.false(), nullable=False))
        batch_op.add_column(sa.Column('email_verified_at', sa.DateTime(), nullable=True))
        batch_op.add_column(sa.Column('password_changed_at', sa.DateTime(), nullable=True))

    op.create_table(
        'user_sessions',
        sa.Column('id', sa.String(length=36), nullable=False),
        sa.Column('user_id', sa.Integer(), nullable=False),
        sa.Column('token_hash', sa.String(length=64), nullable=False),
        sa.Column('previous_token_hash', sa.String(length=64), nullable=True),
        sa.Column('device_name', sa.String(length=120), nullable=True),
        sa.Column('device_platform', sa.String(length=40), nullable=True),
        sa.Column('user_agent', sa.String(length=255), nullable=True),
        sa.Column('ip_address', sa.String(length=64), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.Column('last_used_at', sa.DateTime(), nullable=False),
        sa.Column('expires_at', sa.DateTime(), nullable=False),
        sa.Column('revoked_at', sa.DateTime(), nullable=True),
        sa.Column('revocation_reason', sa.String(length=64), nullable=True),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_user_sessions_user_id', 'user_sessions', ['user_id'], unique=False)
    op.create_index('ix_user_sessions_token_hash', 'user_sessions', ['token_hash'], unique=True)
    op.create_index('ix_user_sessions_previous_token_hash', 'user_sessions', ['previous_token_hash'], unique=False)
    op.create_index('ix_user_sessions_user_revoked', 'user_sessions', ['user_id', 'revoked_at'], unique=False)

    op.create_table(
        'auth_action_tokens',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('user_id', sa.Integer(), nullable=False),
        sa.Column('purpose', sa.String(length=32), nullable=False),
        sa.Column('token_hash', sa.String(length=64), nullable=False),
        sa.Column('expires_at', sa.DateTime(), nullable=False),
        sa.Column('used_at', sa.DateTime(), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_auth_action_tokens_user_id', 'auth_action_tokens', ['user_id'], unique=False)
    op.create_index('ix_auth_action_tokens_purpose', 'auth_action_tokens', ['purpose'], unique=False)
    op.create_index('ix_auth_action_tokens_token_hash', 'auth_action_tokens', ['token_hash'], unique=True)


def downgrade() -> None:
    """Drop auth_action_tokens, user_sessions, and security columns on users."""
    op.drop_index('ix_auth_action_tokens_token_hash', table_name='auth_action_tokens')
    op.drop_index('ix_auth_action_tokens_purpose', table_name='auth_action_tokens')
    op.drop_index('ix_auth_action_tokens_user_id', table_name='auth_action_tokens')
    op.drop_table('auth_action_tokens')

    op.drop_index('ix_user_sessions_user_revoked', table_name='user_sessions')
    op.drop_index('ix_user_sessions_previous_token_hash', table_name='user_sessions')
    op.drop_index('ix_user_sessions_token_hash', table_name='user_sessions')
    op.drop_index('ix_user_sessions_user_id', table_name='user_sessions')
    op.drop_table('user_sessions')

    with op.batch_alter_table('users') as batch_op:
        batch_op.drop_column('password_changed_at')
        batch_op.drop_column('email_verified_at')
        batch_op.drop_column('email_verified')
        batch_op.drop_column('token_version')
