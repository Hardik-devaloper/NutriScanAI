from logging.config import fileConfig

from alembic import context
from sqlalchemy import engine_from_config, pool

from app.core.config import settings
from app.db.base import Base
from app.db.session import build_engine_kwargs
from app.models.auth_session import AuthActionToken, UserSession  # noqa: F401
from app.models.body_metrics import BodyweightLog, BodyMeasurement, CustomMeasurementDef  # noqa: F401
from app.models.food import Food, FoodPortion, MealEntry  # noqa: F401
from app.models.kitchen import GroceryItem, PantryItem, UserKitchenSettings  # noqa: F401
from app.models.planning import MealPlan, UserProgressRecord  # noqa: F401
from app.models.profile import UserProfile  # noqa: F401
from app.models.saved_recipe import SavedRecipe  # noqa: F401
from app.models.user import User  # noqa: F401
from app.models.marketplace import PartnerRestaurant, RestaurantMember, RestaurantMenuItem, RestaurantOrder, RestaurantOrderItem, RestaurantOrderStatusHistory, RestaurantCommissionEvent  # noqa: F401
from app.models.water import WaterLog  # noqa: F401
from app.models.workout import (  # noqa: F401
    CustomExercise,
    PersonalRecord,
    WorkoutExercise,
    WorkoutRoutine,
    WorkoutSession,
    WorkoutSet,
)


config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = Base.metadata


def get_database_url() -> str:
    return settings.normalized_alembic_database_url


def run_migrations_offline() -> None:
    url = get_database_url()

    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )

    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    configuration = config.get_section(
        config.config_ini_section,
        {},
    )

    url = get_database_url()
    configuration["sqlalchemy.url"] = url
    engine_kwargs = build_engine_kwargs(url, for_migrations=True)
    connect_args = engine_kwargs.get("connect_args", {})

    connectable = engine_from_config(
        configuration,
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
        connect_args=connect_args,
    )

    with connectable.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
        )

        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()