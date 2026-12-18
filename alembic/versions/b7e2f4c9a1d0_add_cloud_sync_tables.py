"""add_cloud_sync_tables

Revision ID: b7e2f4c9a1d0
Revises: a4d8e1c2f3b4
Create Date: 2026-12-18 00:25:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'b7e2f4c9a1d0'
down_revision: Union[str, Sequence[str], None] = 'a4d8e1c2f3b4'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade meal_entries & saved_recipes for sync and create all Work Unit 3 cloud tables."""
    # 1. Upgrade meal_entries preserving existing records
    with op.batch_alter_table('meal_entries') as batch_op:
        batch_op.add_column(sa.Column('client_id', sa.String(length=64), nullable=True))
        batch_op.add_column(
            sa.Column('entry_source', sa.String(length=32), server_default='catalog', nullable=False)
        )
        batch_op.add_column(sa.Column('recipe_id', sa.Integer(), nullable=True))
        batch_op.add_column(sa.Column('extra_macros_json', sa.Text(), nullable=True))
        batch_op.add_column(sa.Column('deleted_at', sa.DateTime(), nullable=True))

    op.execute(
        "UPDATE meal_entries SET client_id = 'legacy-meal-' || CAST(id AS VARCHAR) WHERE client_id IS NULL"
    )

    with op.batch_alter_table('meal_entries') as batch_op:
        batch_op.alter_column('client_id', existing_type=sa.String(length=64), nullable=False)
        batch_op.create_unique_constraint('uq_meal_entries_user_client', ['user_id', 'client_id'])
        batch_op.create_foreign_key(
            'fk_meal_entries_recipe_id_saved_recipes',
            'saved_recipes',
            ['recipe_id'],
            ['id'],
            ondelete='SET NULL',
        )
        batch_op.create_index('ix_meal_entries_recipe_id', ['recipe_id'], unique=False)
        batch_op.create_index('ix_meal_entries_user_updated', ['user_id', 'updated_at'], unique=False)

    # 2. Upgrade saved_recipes preserving existing records
    with op.batch_alter_table('saved_recipes') as batch_op:
        batch_op.add_column(sa.Column('client_id', sa.String(length=64), nullable=True))
        batch_op.add_column(sa.Column('updated_at', sa.DateTime(), nullable=True))
        batch_op.add_column(sa.Column('deleted_at', sa.DateTime(), nullable=True))

    op.execute(
        "UPDATE saved_recipes SET client_id = 'legacy-recipe-' || CAST(id AS VARCHAR) WHERE client_id IS NULL"
    )
    op.execute(
        "UPDATE saved_recipes SET updated_at = created_at WHERE updated_at IS NULL"
    )

    with op.batch_alter_table('saved_recipes') as batch_op:
        batch_op.alter_column('client_id', existing_type=sa.String(length=64), nullable=False)
        batch_op.alter_column('updated_at', existing_type=sa.DateTime(), nullable=False)
        batch_op.create_unique_constraint('uq_saved_recipes_user_client', ['user_id', 'client_id'])
        batch_op.create_index('ix_saved_recipes_user_updated', ['user_id', 'updated_at'], unique=False)

    # 3. Water tracking
    op.create_table(
        'water_logs',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('user_id', sa.Integer(), nullable=False),
        sa.Column('client_id', sa.String(length=64), nullable=False),
        sa.Column('logged_at', sa.DateTime(), nullable=False),
        sa.Column('date', sa.String(length=10), nullable=False),
        sa.Column('amount_ml', sa.Integer(), nullable=False),
        sa.Column('note', sa.String(length=255), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.Column('updated_at', sa.DateTime(), nullable=False),
        sa.Column('deleted_at', sa.DateTime(), nullable=True),
        sa.CheckConstraint('amount_ml > 0', name='check_water_logs_amount_positive'),
        sa.CheckConstraint('amount_ml <= 10000', name='check_water_logs_amount_max'),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('user_id', 'client_id', name='uq_water_logs_user_client'),
    )
    op.create_index('ix_water_logs_user_id', 'water_logs', ['user_id'], unique=False)
    op.create_index('ix_water_logs_user_date', 'water_logs', ['user_id', 'date'], unique=False)
    op.create_index('ix_water_logs_user_updated', 'water_logs', ['user_id', 'updated_at'], unique=False)

    # 4. Bodyweight & body measurements
    op.create_table(
        'bodyweight_logs',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('user_id', sa.Integer(), nullable=False),
        sa.Column('client_id', sa.String(length=64), nullable=False),
        sa.Column('logged_at', sa.DateTime(), nullable=False),
        sa.Column('date', sa.String(length=10), nullable=False),
        sa.Column('weight_kg', sa.Float(), nullable=False),
        sa.Column('note', sa.String(length=500), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.Column('updated_at', sa.DateTime(), nullable=False),
        sa.Column('deleted_at', sa.DateTime(), nullable=True),
        sa.CheckConstraint('weight_kg > 0', name='check_bodyweight_logs_weight_positive'),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('user_id', 'client_id', name='uq_bodyweight_logs_user_client'),
    )
    op.create_index('ix_bodyweight_logs_user_id', 'bodyweight_logs', ['user_id'], unique=False)
    op.create_index('ix_bodyweight_logs_user_date', 'bodyweight_logs', ['user_id', 'date'], unique=False)
    op.create_index('ix_bodyweight_logs_user_updated', 'bodyweight_logs', ['user_id', 'updated_at'], unique=False)

    op.create_table(
        'body_measurements',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('user_id', sa.Integer(), nullable=False),
        sa.Column('client_id', sa.String(length=64), nullable=False),
        sa.Column('logged_at', sa.DateTime(), nullable=False),
        sa.Column('date', sa.String(length=10), nullable=False),
        sa.Column('metric_key', sa.String(length=64), nullable=False),
        sa.Column('value', sa.Float(), nullable=False),
        sa.Column('left_value', sa.Float(), nullable=True),
        sa.Column('right_value', sa.Float(), nullable=True),
        sa.Column('low_value', sa.Float(), nullable=True),
        sa.Column('pulse', sa.Integer(), nullable=True),
        sa.Column('unit', sa.String(length=20), nullable=True),
        sa.Column('note', sa.String(length=500), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.Column('updated_at', sa.DateTime(), nullable=False),
        sa.Column('deleted_at', sa.DateTime(), nullable=True),
        sa.CheckConstraint('value >= 0', name='check_body_measurements_value_non_negative'),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('user_id', 'client_id', name='uq_body_measurements_user_client'),
    )
    op.create_index('ix_body_measurements_user_id', 'body_measurements', ['user_id'], unique=False)
    op.create_index(
        'ix_body_measurements_user_key_date',
        'body_measurements',
        ['user_id', 'metric_key', 'date'],
        unique=False,
    )
    op.create_index('ix_body_measurements_user_updated', 'body_measurements', ['user_id', 'updated_at'], unique=False)

    op.create_table(
        'custom_measurement_defs',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('user_id', sa.Integer(), nullable=False),
        sa.Column('client_id', sa.String(length=64), nullable=False),
        sa.Column('name', sa.String(length=100), nullable=False),
        sa.Column('unit', sa.String(length=20), nullable=False),
        sa.Column('is_length', sa.Boolean(), nullable=False),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.Column('updated_at', sa.DateTime(), nullable=False),
        sa.Column('deleted_at', sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('user_id', 'client_id', name='uq_custom_measurement_defs_user_client'),
    )
    op.create_index('ix_custom_measurement_defs_user_id', 'custom_measurement_defs', ['user_id'], unique=False)
    op.create_index(
        'ix_custom_measurement_defs_user_updated',
        'custom_measurement_defs',
        ['user_id', 'updated_at'],
        unique=False,
    )

    # 5. Workouts, routines, custom exercises, personal records
    op.create_table(
        'workout_sessions',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('user_id', sa.Integer(), nullable=False),
        sa.Column('client_id', sa.String(length=64), nullable=False),
        sa.Column('routine_client_id', sa.String(length=64), nullable=True),
        sa.Column('name', sa.String(length=160), nullable=True),
        sa.Column('started_at', sa.DateTime(), nullable=False),
        sa.Column('date', sa.String(length=10), nullable=False),
        sa.Column('duration_sec', sa.Integer(), nullable=False),
        sa.Column('hr_avg', sa.Integer(), nullable=True),
        sa.Column('hr_max', sa.Integer(), nullable=True),
        sa.Column('sleep_hours', sa.Float(), nullable=True),
        sa.Column('energy_level', sa.Integer(), nullable=True),
        sa.Column('rating_stars', sa.Integer(), nullable=True),
        sa.Column('strain', sa.Float(), nullable=True),
        sa.Column('is_deload', sa.Boolean(), nullable=False),
        sa.Column('route_json', sa.Text(), nullable=True),
        sa.Column('total_volume_kg', sa.Float(), nullable=False),
        sa.Column('total_sets', sa.Integer(), nullable=False),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.Column('updated_at', sa.DateTime(), nullable=False),
        sa.Column('deleted_at', sa.DateTime(), nullable=True),
        sa.CheckConstraint('duration_sec >= 0', name='check_workout_sessions_duration_non_negative'),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('user_id', 'client_id', name='uq_workout_sessions_user_client'),
    )
    op.create_index('ix_workout_sessions_user_id', 'workout_sessions', ['user_id'], unique=False)
    op.create_index('ix_workout_sessions_user_date', 'workout_sessions', ['user_id', 'date'], unique=False)
    op.create_index('ix_workout_sessions_user_updated', 'workout_sessions', ['user_id', 'updated_at'], unique=False)

    op.create_table(
        'workout_exercises',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('session_id', sa.Integer(), nullable=False),
        sa.Column('user_id', sa.Integer(), nullable=False),
        sa.Column('client_id', sa.String(length=64), nullable=False),
        sa.Column('exercise_key', sa.String(length=100), nullable=False),
        sa.Column('exercise_name', sa.String(length=160), nullable=False),
        sa.Column('primary_muscle', sa.String(length=64), nullable=False),
        sa.Column('order_index', sa.Integer(), nullable=False),
        sa.Column('incline', sa.Float(), nullable=True),
        sa.Column('calories', sa.Float(), nullable=True),
        sa.ForeignKeyConstraint(['session_id'], ['workout_sessions.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('session_id', 'client_id', name='uq_workout_exercises_session_client'),
    )
    op.create_index('ix_workout_exercises_session_id', 'workout_exercises', ['session_id'], unique=False)
    op.create_index('ix_workout_exercises_user_id', 'workout_exercises', ['user_id'], unique=False)
    op.create_index('ix_workout_exercises_user_key', 'workout_exercises', ['user_id', 'exercise_key'], unique=False)

    op.create_table(
        'workout_sets',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('workout_exercise_id', sa.Integer(), nullable=False),
        sa.Column('user_id', sa.Integer(), nullable=False),
        sa.Column('set_index', sa.Integer(), nullable=False),
        sa.Column('reps', sa.Integer(), nullable=False),
        sa.Column('weight_kg', sa.Float(), nullable=False),
        sa.Column('set_kind', sa.String(length=20), nullable=False),
        sa.Column('rpe', sa.Float(), nullable=True),
        sa.Column('duration_sec', sa.Integer(), nullable=True),
        sa.Column('distance_km', sa.Float(), nullable=True),
        sa.Column('note', sa.String(length=255), nullable=True),
        sa.Column('left_reps', sa.Integer(), nullable=True),
        sa.Column('right_reps', sa.Integer(), nullable=True),
        sa.CheckConstraint('reps >= 0', name='check_workout_sets_reps_non_negative'),
        sa.CheckConstraint('weight_kg >= 0', name='check_workout_sets_weight_non_negative'),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['workout_exercise_id'], ['workout_exercises.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_workout_sets_workout_exercise_id', 'workout_sets', ['workout_exercise_id'], unique=False)
    op.create_index('ix_workout_sets_user_id', 'workout_sets', ['user_id'], unique=False)

    op.create_table(
        'workout_routines',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('user_id', sa.Integer(), nullable=False),
        sa.Column('client_id', sa.String(length=64), nullable=False),
        sa.Column('name', sa.String(length=160), nullable=False),
        sa.Column('group_name', sa.String(length=100), nullable=True),
        sa.Column('color_hex', sa.String(length=24), nullable=True),
        sa.Column('archived', sa.Boolean(), nullable=False),
        sa.Column('config_json', sa.Text(), nullable=False),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.Column('updated_at', sa.DateTime(), nullable=False),
        sa.Column('deleted_at', sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('user_id', 'client_id', name='uq_workout_routines_user_client'),
    )
    op.create_index('ix_workout_routines_user_id', 'workout_routines', ['user_id'], unique=False)
    op.create_index('ix_workout_routines_user_updated', 'workout_routines', ['user_id', 'updated_at'], unique=False)

    op.create_table(
        'custom_exercises',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('user_id', sa.Integer(), nullable=False),
        sa.Column('client_id', sa.String(length=64), nullable=False),
        sa.Column('name', sa.String(length=160), nullable=False),
        sa.Column('primary_muscle', sa.String(length=64), nullable=False),
        sa.Column('secondary_muscles_json', sa.Text(), nullable=False),
        sa.Column('equipment', sa.String(length=64), nullable=False),
        sa.Column('difficulty', sa.String(length=32), nullable=False),
        sa.Column('mode', sa.String(length=32), nullable=False),
        sa.Column('kind', sa.String(length=32), nullable=False),
        sa.Column('steps_json', sa.Text(), nullable=False),
        sa.Column('aliases_json', sa.Text(), nullable=False),
        sa.Column('art', sa.String(length=120), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.Column('updated_at', sa.DateTime(), nullable=False),
        sa.Column('deleted_at', sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('user_id', 'client_id', name='uq_custom_exercises_user_client'),
    )
    op.create_index('ix_custom_exercises_user_id', 'custom_exercises', ['user_id'], unique=False)
    op.create_index('ix_custom_exercises_user_updated', 'custom_exercises', ['user_id', 'updated_at'], unique=False)

    op.create_table(
        'personal_records',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('user_id', sa.Integer(), nullable=False),
        sa.Column('client_id', sa.String(length=64), nullable=False),
        sa.Column('exercise_key', sa.String(length=100), nullable=False),
        sa.Column('exercise_name', sa.String(length=160), nullable=False),
        sa.Column('pr_kind', sa.String(length=20), nullable=False),
        sa.Column('best_value', sa.Float(), nullable=False),
        sa.Column('one_rm_kg', sa.Float(), nullable=True),
        sa.Column('achieved_at', sa.DateTime(), nullable=False),
        sa.Column('source_session_client_id', sa.String(length=64), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.Column('updated_at', sa.DateTime(), nullable=False),
        sa.Column('deleted_at', sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('user_id', 'client_id', name='uq_personal_records_user_client'),
    )
    op.create_index('ix_personal_records_user_id', 'personal_records', ['user_id'], unique=False)
    op.create_index('ix_personal_records_user_ex', 'personal_records', ['user_id', 'exercise_key', 'pr_kind'], unique=False)
    op.create_index('ix_personal_records_user_updated', 'personal_records', ['user_id', 'updated_at'], unique=False)

    # 6. Pantry & Grocery
    op.create_table(
        'pantry_items',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('user_id', sa.Integer(), nullable=False),
        sa.Column('client_id', sa.String(length=64), nullable=False),
        sa.Column('name', sa.String(length=200), nullable=False),
        sa.Column('quantity', sa.Float(), nullable=False),
        sa.Column('unit', sa.String(length=40), nullable=False),
        sa.Column('category', sa.String(length=80), nullable=False),
        sa.Column('expiry_date', sa.String(length=10), nullable=True),
        sa.Column('low_stock_threshold', sa.Float(), nullable=False),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.Column('updated_at', sa.DateTime(), nullable=False),
        sa.Column('deleted_at', sa.DateTime(), nullable=True),
        sa.CheckConstraint('quantity >= 0', name='check_pantry_items_qty_non_negative'),
        sa.CheckConstraint('low_stock_threshold >= 0', name='check_pantry_items_threshold_non_negative'),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('user_id', 'client_id', name='uq_pantry_items_user_client'),
    )
    op.create_index('ix_pantry_items_user_id', 'pantry_items', ['user_id'], unique=False)
    op.create_index('ix_pantry_items_user_updated', 'pantry_items', ['user_id', 'updated_at'], unique=False)

    op.create_table(
        'grocery_items',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('user_id', sa.Integer(), nullable=False),
        sa.Column('client_id', sa.String(length=64), nullable=False),
        sa.Column('name', sa.String(length=200), nullable=False),
        sa.Column('quantity', sa.Float(), nullable=False),
        sa.Column('unit', sa.String(length=40), nullable=False),
        sa.Column('estimated_cost_inr', sa.Float(), nullable=False),
        sa.Column('purchased', sa.Boolean(), nullable=False),
        sa.Column('source_label', sa.String(length=120), nullable=False),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.Column('updated_at', sa.DateTime(), nullable=False),
        sa.Column('deleted_at', sa.DateTime(), nullable=True),
        sa.CheckConstraint('quantity >= 0', name='check_grocery_items_qty_non_negative'),
        sa.CheckConstraint('estimated_cost_inr >= 0', name='check_grocery_items_cost_non_negative'),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('user_id', 'client_id', name='uq_grocery_items_user_client'),
    )
    op.create_index('ix_grocery_items_user_id', 'grocery_items', ['user_id'], unique=False)
    op.create_index('ix_grocery_items_user_updated', 'grocery_items', ['user_id', 'updated_at'], unique=False)

    op.create_table(
        'user_kitchen_settings',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('user_id', sa.Integer(), nullable=False),
        sa.Column('grocery_budget_inr', sa.Float(), nullable=True),
        sa.Column('currency', sa.String(length=8), nullable=False),
        sa.Column('updated_at', sa.DateTime(), nullable=False),
        sa.CheckConstraint(
            'grocery_budget_inr IS NULL OR grocery_budget_inr >= 0',
            name='check_kitchen_settings_budget_non_negative',
        ),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('user_id'),
    )
    op.create_index('ix_user_kitchen_settings_user_id', 'user_kitchen_settings', ['user_id'], unique=True)

    # 7. Meal plans & Progress records
    op.create_table(
        'meal_plans',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('user_id', sa.Integer(), nullable=False),
        sa.Column('client_id', sa.String(length=64), nullable=False),
        sa.Column('name', sa.String(length=200), nullable=False),
        sa.Column('plan_type', sa.String(length=40), nullable=False),
        sa.Column('color_hex', sa.String(length=24), nullable=True),
        sa.Column('items_json', sa.Text(), nullable=False),
        sa.Column('notes', sa.Text(), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.Column('updated_at', sa.DateTime(), nullable=False),
        sa.Column('deleted_at', sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('user_id', 'client_id', name='uq_meal_plans_user_client'),
    )
    op.create_index('ix_meal_plans_user_id', 'meal_plans', ['user_id'], unique=False)
    op.create_index('ix_meal_plans_user_updated', 'meal_plans', ['user_id', 'updated_at'], unique=False)

    op.create_table(
        'user_progress_records',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('user_id', sa.Integer(), nullable=False),
        sa.Column('client_id', sa.String(length=64), nullable=False),
        sa.Column('record_type', sa.String(length=64), nullable=False),
        sa.Column('date', sa.String(length=10), nullable=True),
        sa.Column('payload_json', sa.Text(), nullable=False),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.Column('updated_at', sa.DateTime(), nullable=False),
        sa.Column('deleted_at', sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('user_id', 'client_id', name='uq_user_progress_records_user_client'),
    )
    op.create_index('ix_user_progress_records_user_id', 'user_progress_records', ['user_id'], unique=False)
    op.create_index(
        'ix_user_progress_records_user_type',
        'user_progress_records',
        ['user_id', 'record_type'],
        unique=False,
    )
    op.create_index(
        'ix_user_progress_records_user_updated',
        'user_progress_records',
        ['user_id', 'updated_at'],
        unique=False,
    )


def downgrade() -> None:
    """Revert Work Unit 3 tables and columns cleanly."""
    op.drop_index('ix_user_progress_records_user_updated', table_name='user_progress_records')
    op.drop_index('ix_user_progress_records_user_type', table_name='user_progress_records')
    op.drop_index('ix_user_progress_records_user_id', table_name='user_progress_records')
    op.drop_table('user_progress_records')

    op.drop_index('ix_meal_plans_user_updated', table_name='meal_plans')
    op.drop_index('ix_meal_plans_user_id', table_name='meal_plans')
    op.drop_table('meal_plans')

    op.drop_index('ix_user_kitchen_settings_user_id', table_name='user_kitchen_settings')
    op.drop_table('user_kitchen_settings')

    op.drop_index('ix_grocery_items_user_updated', table_name='grocery_items')
    op.drop_index('ix_grocery_items_user_id', table_name='grocery_items')
    op.drop_table('grocery_items')

    op.drop_index('ix_pantry_items_user_updated', table_name='pantry_items')
    op.drop_index('ix_pantry_items_user_id', table_name='pantry_items')
    op.drop_table('pantry_items')

    op.drop_index('ix_personal_records_user_updated', table_name='personal_records')
    op.drop_index('ix_personal_records_user_ex', table_name='personal_records')
    op.drop_index('ix_personal_records_user_id', table_name='personal_records')
    op.drop_table('personal_records')

    op.drop_index('ix_custom_exercises_user_updated', table_name='custom_exercises')
    op.drop_index('ix_custom_exercises_user_id', table_name='custom_exercises')
    op.drop_table('custom_exercises')

    op.drop_index('ix_workout_routines_user_updated', table_name='workout_routines')
    op.drop_index('ix_workout_routines_user_id', table_name='workout_routines')
    op.drop_table('workout_routines')

    op.drop_index('ix_workout_sets_user_id', table_name='workout_sets')
    op.drop_index('ix_workout_sets_workout_exercise_id', table_name='workout_sets')
    op.drop_table('workout_sets')

    op.drop_index('ix_workout_exercises_user_key', table_name='workout_exercises')
    op.drop_index('ix_workout_exercises_user_id', table_name='workout_exercises')
    op.drop_index('ix_workout_exercises_session_id', table_name='workout_exercises')
    op.drop_table('workout_exercises')

    op.drop_index('ix_workout_sessions_user_updated', table_name='workout_sessions')
    op.drop_index('ix_workout_sessions_user_date', table_name='workout_sessions')
    op.drop_index('ix_workout_sessions_user_id', table_name='workout_sessions')
    op.drop_table('workout_sessions')

    op.drop_index('ix_custom_measurement_defs_user_updated', table_name='custom_measurement_defs')
    op.drop_index('ix_custom_measurement_defs_user_id', table_name='custom_measurement_defs')
    op.drop_table('custom_measurement_defs')

    op.drop_index('ix_body_measurements_user_updated', table_name='body_measurements')
    op.drop_index('ix_body_measurements_user_key_date', table_name='body_measurements')
    op.drop_index('ix_body_measurements_user_id', table_name='body_measurements')
    op.drop_table('body_measurements')

    op.drop_index('ix_bodyweight_logs_user_updated', table_name='bodyweight_logs')
    op.drop_index('ix_bodyweight_logs_user_date', table_name='bodyweight_logs')
    op.drop_index('ix_bodyweight_logs_user_id', table_name='bodyweight_logs')
    op.drop_table('bodyweight_logs')

    op.drop_index('ix_water_logs_user_updated', table_name='water_logs')
    op.drop_index('ix_water_logs_user_date', table_name='water_logs')
    op.drop_index('ix_water_logs_user_id', table_name='water_logs')
    op.drop_table('water_logs')

    with op.batch_alter_table('meal_entries') as batch_op:
        batch_op.drop_index('ix_meal_entries_user_updated')
        batch_op.drop_index('ix_meal_entries_recipe_id')
        batch_op.drop_constraint('fk_meal_entries_recipe_id_saved_recipes', type_='foreignkey')
        batch_op.drop_constraint('uq_meal_entries_user_client', type_='unique')
        batch_op.drop_column('deleted_at')
        batch_op.drop_column('extra_macros_json')
        batch_op.drop_column('recipe_id')
        batch_op.drop_column('entry_source')
        batch_op.drop_column('client_id')

    with op.batch_alter_table('saved_recipes') as batch_op:
        batch_op.drop_index('ix_saved_recipes_user_updated')
        batch_op.drop_constraint('uq_saved_recipes_user_client', type_='unique')
        batch_op.drop_column('deleted_at')
        batch_op.drop_column('updated_at')
        batch_op.drop_column('client_id')
