"""Idempotent demo-only SmartMeal seed. Never touches non-demo rows."""
import os

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.session import SessionLocal
from app.models.marketplace import PartnerRestaurant, RestaurantMember, RestaurantMenuItem
from app.models.user import User

RESTAURANTS = [
    (
        "protein-kitchen",
        "Protein Kitchen",
        "High Protein / Fitness Meals",
        "Bengaluru",
        "Macro-friendly bowls, wraps, and lean protein meals prepared fresh for fitness goals.",
        "SMARTMEAL_OWNER_PROTEIN_EMAIL",
        [
            (
                "Grilled Chicken Protein Bowl",
                219,
                ["chicken", "rice", "broccoli", "tomato"],
                "non_vegetarian",
                42, 48, 12, 520, 6,
                [],
                ["lunch", "dinner"],
            ),
            (
                "Chicken Rice Bowl",
                189,
                ["chicken", "rice", "onion", "pepper"],
                "non_vegetarian",
                36, 52, 10, 470, 5,
                [],
                ["lunch", "dinner"],
            ),
            (
                "Egg Protein Meal",
                149,
                ["egg", "rice", "spinach", "tomato"],
                "eggitarian",
                23, 42, 14, 390, 5,
                ["egg"],
                ["breakfast", "lunch", "dinner"],
            ),
            (
                "Paneer Protein Bowl",
                199,
                ["paneer", "rice", "capsicum", "onion"],
                "vegetarian",
                28, 54, 18, 510, 5,
                ["dairy", "milk"],
                ["lunch", "dinner"],
            ),
            (
                "High Protein Chicken Wrap",
                179,
                ["chicken", "whole wheat wrap", "lettuce", "yogurt"],
                "non_vegetarian",
                34, 38, 11, 410, 6,
                ["gluten", "dairy"],
                ["lunch", "dinner", "snack"],
            ),
            (
                "Boiled Egg Meal",
                129,
                ["egg", "potato", "cucumber", "tomato"],
                "eggitarian",
                19, 32, 12, 330, 4,
                ["egg"],
                ["breakfast", "lunch", "snack"],
            ),
        ],
    ),
    (
        "south-indian-healthy-hub",
        "South Indian Healthy Hub",
        "South Indian Healthy Food",
        "Bengaluru",
        "Wholesome South Indian classics made with millets, lentils, and fresh vegetables.",
        "SMARTMEAL_OWNER_SOUTH_EMAIL",
        [
            (
                "Pesarattu",
                119,
                ["moong dal", "ginger", "green chilli", "onion"],
                "vegan",
                16, 34, 6, 270, 7,
                [],
                ["breakfast", "snack", "dinner"],
            ),
            (
                "Idli with Sambar",
                109,
                ["rice", "urad dal", "lentils", "vegetables"],
                "vegan",
                12, 48, 5, 290, 6,
                [],
                ["breakfast", "lunch", "dinner"],
            ),
            (
                "Ragi Dosa",
                129,
                ["ragi", "rice", "urad dal"],
                "vegan",
                9, 38, 4, 230, 6,
                [],
                ["breakfast", "snack", "dinner"],
            ),
            (
                "Egg Dosa",
                149,
                ["egg", "rice", "urad dal", "onion"],
                "eggitarian",
                17, 39, 10, 320, 4,
                ["egg"],
                ["breakfast", "dinner"],
            ),
            (
                "Vegetable Upma",
                99,
                ["semolina", "carrot", "peas", "onion"],
                "vegetarian",
                8, 42, 9, 290, 5,
                ["gluten"],
                ["breakfast", "snack"],
            ),
            (
                "South Indian Veg Meal",
                179,
                ["rice", "lentils", "vegetables", "curd"],
                "vegetarian",
                14, 68, 12, 470, 8,
                ["dairy", "milk"],
                ["lunch", "dinner"],
            ),
        ],
    ),
    (
        "green-bowl-cafe",
        "Green Bowl Cafe",
        "Vegetarian / Healthy Meals",
        "Bengaluru",
        "Fresh vegetarian and plant-forward bowls, salads, and balanced grain meals.",
        "SMARTMEAL_OWNER_GREEN_EMAIL",
        [
            (
                "Paneer Power Bowl",
                209,
                ["paneer", "quinoa", "spinach", "tomato"],
                "vegetarian",
                28, 42, 19, 460, 7,
                ["dairy", "milk"],
                ["lunch", "dinner"],
            ),
            (
                "Millet Vegetable Bowl",
                169,
                ["millet", "broccoli", "carrot", "peas"],
                "vegan",
                12, 54, 9, 360, 8,
                [],
                ["lunch", "dinner"],
            ),
            (
                "Chickpea Protein Salad",
                159,
                ["chickpea", "cucumber", "tomato", "lettuce"],
                "vegan",
                19, 38, 8, 340, 9,
                [],
                ["lunch", "dinner", "snack"],
            ),
            (
                "Mixed Vegetable Meal",
                149,
                ["brown rice", "vegetables", "lentils"],
                "vegan",
                13, 58, 8, 390, 8,
                [],
                ["lunch", "dinner"],
            ),
            (
                "Healthy Curd Rice",
                119,
                ["rice", "curd", "cucumber", "ginger"],
                "vegetarian",
                10, 48, 9, 310, 3,
                ["dairy", "milk"],
                ["lunch", "dinner", "snack"],
            ),
            (
                "Sprouts Salad",
                129,
                ["sprouts", "cucumber", "tomato", "lemon"],
                "vegan",
                14, 26, 4, 210, 8,
                [],
                ["breakfast", "lunch", "snack"],
            ),
        ],
    ),
]


def seed(db: Session) -> int:
    if settings.is_production or os.getenv("SMARTMEAL_DEMO_MODE", "false").lower() not in {"1", "true", "yes"}:
        raise RuntimeError(
            "Marketplace seed requires non-production environment and SMARTMEAL_DEMO_MODE=true."
        )
    created = 0
    for slug, name, cuisine, location, description, owner_env, dishes in RESTAURANTS:
        restaurant = db.scalar(select(PartnerRestaurant).where(PartnerRestaurant.slug == slug))
        if restaurant is None:
            restaurant = PartnerRestaurant(
                slug=slug,
                name=name,
                cuisine=cuisine,
                description=description,
                location_label=location,
                is_demo=True,
                is_active=True,
                is_open=True,
                delivery_enabled=False,
                pickup_enabled=True,
                prep_minutes=25,
                minimum_order_paise=0,
                schedule={"daily": "09:00-21:00"},
            )
            db.add(restaurant)
            db.flush()
            created += 1
        elif not restaurant.is_demo:
            raise RuntimeError(f"Refusing to reuse non-demo restaurant slug: {slug}")

        for (
            dish_name,
            price,
            ingredients,
            diet,
            protein,
            carbs,
            fat,
            kcal,
            fiber,
            allergens,
            meal_types,
        ) in dishes:
            exists = db.scalar(
                select(RestaurantMenuItem.id).where(
                    RestaurantMenuItem.restaurant_id == restaurant.id,
                    RestaurantMenuItem.name == dish_name,
                )
            )
            if exists is None:
                db.add(
                    RestaurantMenuItem(
                        restaurant_id=restaurant.id,
                        name=dish_name,
                        description="Freshly prepared single-serving meal. Nutrition values are estimated.",
                        price_paise=price * 100,
                        ingredients=ingredients,
                        allergens=allergens,
                        nutrition={
                            "calories": kcal,
                            "protein": protein,
                            "carbs": carbs,
                            "fat": fat,
                            "fiber": fiber,
                        },
                        nutrition_status="estimated",
                        diet=diet,
                        meal_types=meal_types,
                        prep_minutes=20,
                        is_available=True,
                        is_active=True,
                    )
                )

        owner_email = os.getenv(owner_env, "").strip().lower()
        if owner_email:
            owner = db.scalar(
                select(User).where(User.email == owner_email, User.is_active.is_(True))
            )
            if owner is None:
                raise RuntimeError(
                    f"Configured demo owner must exist as an active account: {owner_env}"
                )
            member = db.scalar(
                select(RestaurantMember).where(
                    RestaurantMember.restaurant_id == restaurant.id,
                    RestaurantMember.user_id == owner.id,
                )
            )
            if member is None:
                db.add(
                    RestaurantMember(
                        restaurant_id=restaurant.id,
                        user_id=owner.id,
                        role="owner",
                        is_active=True,
                    )
                )
    db.commit()
    return created


if __name__ == "__main__":
    with SessionLocal() as session:
        print(f"Created {seed(session)} demo restaurants (existing demo seed rows preserved).")
