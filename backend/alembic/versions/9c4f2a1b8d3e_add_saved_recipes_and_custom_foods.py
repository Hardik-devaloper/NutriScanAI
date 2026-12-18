"""add_saved_recipes_and_custom_foods

Revision ID: 9c4f2a1b8d3e
Revises: 6a61d302c16f
Create Date: 2026-12-16 00:30:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '9c4f2a1b8d3e'
down_revision: Union[str, Sequence[str], None] = '6a61d302c16f'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Add created_by_user_id to foods and create saved_recipes table."""
    with op.batch_alter_table('foods') as batch_op:
        batch_op.add_column(sa.Column('created_by_user_id', sa.Integer(), nullable=True))
        batch_op.create_index('ix_foods_created_by_user_id', ['created_by_user_id'], unique=False)
        batch_op.create_foreign_key(
            'fk_foods_created_by_user_id_users',
            'users',
            ['created_by_user_id'],
            ['id'],
            ondelete='SET NULL',
        )

    op.create_table(
        'saved_recipes',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('user_id', sa.Integer(), nullable=False),
        sa.Column('title', sa.String(length=200), nullable=False),
        sa.Column('description', sa.Text(), nullable=True),
        sa.Column('servings', sa.Integer(), nullable=False),
        sa.Column('prep_time_minutes', sa.Integer(), nullable=True),
        sa.Column('cook_time_minutes', sa.Integer(), nullable=True),
        sa.Column('cuisine', sa.String(length=80), nullable=True),
        sa.Column('ingredients_json', sa.Text(), nullable=False),
        sa.Column('instructions_json', sa.Text(), nullable=False),
        sa.Column('nutrition_json', sa.Text(), nullable=False),
        sa.Column('safety_json', sa.Text(), nullable=False),
        sa.Column('nutrition_explanation', sa.Text(), nullable=True),
        sa.Column('estimated_cost_inr', sa.String(length=100), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_saved_recipes_user_id', 'saved_recipes', ['user_id'], unique=False)


def downgrade() -> None:
    """Drop saved_recipes and created_by_user_id from foods."""
    op.drop_index('ix_saved_recipes_user_id', table_name='saved_recipes')
    op.drop_table('saved_recipes')

    with op.batch_alter_table('foods') as batch_op:
        batch_op.drop_constraint('fk_foods_created_by_user_id_users', type_='foreignkey')
        batch_op.drop_index('ix_foods_created_by_user_id')
        batch_op.drop_column('created_by_user_id')
