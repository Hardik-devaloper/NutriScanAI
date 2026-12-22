import asyncio
import os
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from fastapi import HTTPException
from pydantic import ValidationError
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from app.api.marketplace import (
    cancel_order,
    create_menu_item,
    create_order,
    customer_order,
    customer_orders,
    demo_mode,
    get_menu_item,
    meal_recommendations,
    owner_dashboard,
    owner_menu,
    owner_order_detail,
    owner_orders,
    refund_order,
    search_marketplace,
    search_menu,
    set_availability,
    set_open_status,
    set_price,
    update_menu_item,
    update_order_status,
)
from app.core.config import settings
from app.db.base import Base
from app.db.seeds.seed_marketplace import seed
from app.models.marketplace import (
    PartnerRestaurant,
    RestaurantCommissionEvent,
    RestaurantMember,
    RestaurantMenuItem,
    RestaurantOrder,
    RestaurantOrderItem,
    RestaurantOrderStatusHistory,
)
from app.models.user import User
from app.schemas.marketplace import (
    MenuAvailabilityIn,
    MenuItemCreateIn,
    MenuItemUpdateIn,
    MenuPriceIn,
    MenuSearchIn,
    OrderCreateIn,
    OrderLineIn,
    RecommendationIn,
    RefundIn,
    StatusUpdateIn,
)


class SmartMealMarketplaceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
        Base.metadata.create_all(cls.engine)

    def setUp(self):
        os.environ["SMARTMEAL_DEMO_MODE"] = "true"
        self.db = Session(self.engine)
        self.db.query(RestaurantCommissionEvent).delete()
        self.db.query(RestaurantOrderStatusHistory).delete()
        self.db.query(RestaurantOrderItem).delete()
        self.db.query(RestaurantOrder).delete()
        self.db.query(RestaurantMenuItem).delete()
        self.db.query(RestaurantMember).delete()
        self.db.query(PartnerRestaurant).delete()
        self.db.query(User).delete()
        self.customer = User(
            email="customer@example.test",
            password_hash="x",
            full_name="Demo Customer",
            is_active=True,
        )
        self.owner = User(
            email="owner@example.test",
            password_hash="x",
            full_name="Demo Owner",
            is_active=True,
        )
        self.other = User(
            email="other@example.test",
            password_hash="x",
            full_name="Other Owner",
            is_active=True,
        )
        self.db.add_all([self.customer, self.owner, self.other])
        self.db.flush()
        self.restaurant = PartnerRestaurant(
            slug="test-demo",
            name="Test Kitchen",
            cuisine="South Indian",
            description="demo",
            location_label="Demo",
            is_demo=True,
            is_active=True,
            is_open=True,
            delivery_enabled=False,
            pickup_enabled=True,
            prep_minutes=20,
            minimum_order_paise=0,
            schedule={},
        )
        self.db.add(self.restaurant)
        self.db.flush()
        self.menu = RestaurantMenuItem(
            restaurant_id=self.restaurant.id,
            name="Protein bowl",
            description="demo",
            price_paise=20000,
            ingredients=["chicken", "rice"],
            allergens=[],
            nutrition={"calories": 500, "protein": 32, "carbs": 50, "fat": 10, "fiber": 6},
            nutrition_status="estimated",
            diet="non_vegetarian",
            meal_types=["lunch", "snack"],
            prep_minutes=20,
            is_available=True,
            is_active=True,
        )
        self.paneer_menu = RestaurantMenuItem(
            restaurant_id=self.restaurant.id,
            name="Paneer bowl",
            description="dairy dish",
            price_paise=18000,
            ingredients=["paneer", "rice", "onion"],
            allergens=["milk"],
            nutrition={"calories": 460, "protein": 24, "carbs": 48, "fat": 16, "fiber": 7},
            nutrition_status="estimated",
            diet="vegetarian",
            meal_types=["lunch", "dinner"],
            prep_minutes=15,
            is_available=True,
            is_active=True,
        )
        self.unknown_ing_menu = RestaurantMenuItem(
            restaurant_id=self.restaurant.id,
            name="Mystery special",
            description="ingredients unlisted",
            price_paise=15000,
            ingredients=[],
            allergens=[],
            nutrition={"calories": 350, "protein": 15, "carbs": 40, "fat": 10},
            nutrition_status="estimated",
            diet="vegetarian",
            meal_types=["lunch"],
            prep_minutes=15,
            is_available=True,
            is_active=True,
        )
        self.db.add_all(
            [
                self.menu,
                self.paneer_menu,
                self.unknown_ing_menu,
                RestaurantMember(
                    restaurant_id=self.restaurant.id,
                    user_id=self.owner.id,
                    role="owner",
                    is_active=True,
                ),
            ]
        )
        self.db.commit()

    def tearDown(self):
        self.db.rollback()
        self.db.close()

    def order(self, key="order-key-0001", quantity=1):
        return create_order(
            OrderCreateIn(
                restaurant_id=self.restaurant.id,
                idempotency_key=key,
                fulfillment="pickup",
                payment_method="demo",
                items=[OrderLineIn(menu_item_id=self.menu.id, quantity=quantity)],
            ),
            user=self.customer,
            db=self.db,
        )

    def test_server_calculates_price_and_snapshots_nutrition(self):
        result = self.order(quantity=2)
        self.assertEqual(result["subtotal_paise"], 40000)
        self.assertEqual(result["total_paise"], 40000)
        self.assertTrue(result["created_at"].endswith("+00:00"))
        self.assertTrue(result["order_number"].startswith("SM-"))
        order = self.db.scalar(select(RestaurantOrder).where(RestaurantOrder.id == result["id"]))
        self.assertEqual(order.items[0].nutrition_snapshot["protein"], 32)
        self.assertEqual(order.items[0].quantity, 2)

    def test_idempotency_returns_one_order(self):
        one = self.order()
        two = self.order()
        self.assertEqual(one["id"], two["id"])
        self.assertEqual(self.db.query(RestaurantOrder).count(), 1)

    def test_invalid_quantity_and_duplicate_lines_rejected(self):
        with self.assertRaises(ValidationError):
            OrderLineIn(menu_item_id=self.menu.id, quantity=0)
        with self.assertRaises(ValidationError):
            OrderLineIn(menu_item_id=self.menu.id, quantity=21)
        with self.assertRaises(HTTPException) as err:
            create_order(
                OrderCreateIn(
                    restaurant_id=self.restaurant.id,
                    idempotency_key="dup-line-key-1",
                    items=[
                        OrderLineIn(menu_item_id=self.menu.id, quantity=1),
                        OrderLineIn(menu_item_id=self.menu.id, quantity=2),
                    ],
                ),
                user=self.customer,
                db=self.db,
            )
        self.assertEqual(err.exception.status_code, 422)

    def test_unavailable_item_and_closed_restaurant_rejected(self):
        self.menu.is_available = False
        self.db.commit()
        with self.assertRaises(HTTPException) as error:
            self.order()
        self.assertEqual(error.exception.status_code, 409)

        self.menu.is_available = True
        self.restaurant.is_open = False
        self.db.commit()
        with self.assertRaises(HTTPException) as error:
            self.order(key="closed-key-001")
        self.assertEqual(error.exception.status_code, 409)

    def test_demo_mode_never_active_in_production(self):
        with patch.dict(os.environ, {"SMARTMEAL_DEMO_MODE": "true"}), patch.object(
            settings, "environment", "production"
        ):
            self.assertFalse(demo_mode())

    def test_checkout_disabled_when_not_demo_mode(self):
        with patch.dict(os.environ, {"SMARTMEAL_DEMO_MODE": "false"}):
            with self.assertRaises(HTTPException) as error:
                self.order()
            self.assertEqual(error.exception.status_code, 503)

    def test_wrong_restaurant_item_is_rejected(self):
        other_restaurant = PartnerRestaurant(
            slug="other-demo",
            name="Other",
            cuisine="Other",
            description="",
            location_label="",
            is_demo=True,
            is_active=True,
            is_open=True,
            delivery_enabled=False,
            pickup_enabled=True,
            prep_minutes=20,
            minimum_order_paise=0,
            schedule={},
        )
        self.db.add(other_restaurant)
        self.db.commit()
        with self.assertRaises(HTTPException):
            create_order(
                OrderCreateIn(
                    restaurant_id=other_restaurant.id,
                    idempotency_key="order-key-0002",
                    items=[OrderLineIn(menu_item_id=self.menu.id, quantity=1)],
                ),
                user=self.customer,
                db=self.db,
            )

    def test_customer_order_isolation(self):
        result = self.order()
        self.assertEqual(customer_orders(user=self.customer, db=self.db)["items"][0]["id"], result["id"])
        self.assertEqual(customer_orders(user=self.other, db=self.db)["items"], [])
        with self.assertRaises(HTTPException) as error:
            customer_order(result["id"], user=self.other, db=self.db)
        self.assertEqual(error.exception.status_code, 404)

    def test_owner_isolation_and_order_detail(self):
        result = self.order()
        self.assertEqual(owner_orders(user=self.owner, db=self.db)["items"][0]["id"], result["id"])
        detail = owner_order_detail(result["id"], user=self.owner, db=self.db)
        self.assertEqual(detail["customer_name"], "Demo Customer")
        self.assertEqual(len(detail["timeline"]), 1)
        with self.assertRaises(HTTPException) as error:
            owner_orders(user=self.other, db=self.db)
        self.assertEqual(error.exception.status_code, 403)
        with self.assertRaises(HTTPException) as error:
            owner_order_detail(result["id"], user=self.other, db=self.db)
        self.assertEqual(error.exception.status_code, 403)

    def test_status_transition_and_commission_configurable(self):
        with patch.object(settings, "marketplace_commission_rate_bps", 1500):
            result = self.order()
        order_id = result["id"]
        update_order_status(order_id, StatusUpdateIn(status="ACCEPTED"), user=self.owner, db=self.db)
        # Invalid transition rejected
        with self.assertRaises(HTTPException) as err:
            update_order_status(order_id, StatusUpdateIn(status="DELIVERED"), user=self.owner, db=self.db)
        self.assertEqual(err.exception.status_code, 409)
        update_order_status(order_id, StatusUpdateIn(status="PREPARING"), user=self.owner, db=self.db)
        update_order_status(order_id, StatusUpdateIn(status="READY_FOR_PICKUP"), user=self.owner, db=self.db)
        completed = update_order_status(order_id, StatusUpdateIn(status="DELIVERED"), user=self.owner, db=self.db)
        self.assertEqual(completed["commission_paise"], 3000)  # 15% of 20000
        self.assertNotIn("demo", completed["message"].lower())
        self.assertEqual(
            len(
                self.db.scalars(
                    select(RestaurantCommissionEvent).where(RestaurantCommissionEvent.order_id == order_id)
                ).all()
            ),
            1,
        )
        # Repeated delivery rejected
        with self.assertRaises(HTTPException):
            update_order_status(order_id, StatusUpdateIn(status="DELIVERED"), user=self.owner, db=self.db)

    def test_cancel_before_and_after_acceptance(self):
        order_id = self.order()["id"]
        cancelled = cancel_order(order_id, user=self.customer, db=self.db)
        self.assertEqual(cancelled["status"], "CANCELLED")

        order_id_2 = self.order(key="order-key-0009")["id"]
        update_order_status(order_id_2, StatusUpdateIn(status="ACCEPTED"), user=self.owner, db=self.db)
        with self.assertRaises(HTTPException) as err:
            cancel_order(order_id_2, user=self.customer, db=self.db)
        self.assertEqual(err.exception.status_code, 409)

    def test_reject_requires_reason(self):
        order_id = self.order()["id"]
        with self.assertRaises(HTTPException) as err:
            update_order_status(order_id, StatusUpdateIn(status="REJECTED"), user=self.owner, db=self.db)
        self.assertEqual(err.exception.status_code, 422)
        rejected = update_order_status(
            order_id,
            StatusUpdateIn(status="REJECTED", reason="Out of stock"),
            user=self.owner,
            db=self.db,
        )
        self.assertEqual(rejected["status"], "REJECTED")
        self.assertEqual(rejected["commission_paise"], 0)

    def test_demo_refund_reverses_commission_and_updates_dashboard(self):
        order_id = self.order()["id"]
        for step in ("ACCEPTED", "PREPARING", "READY_FOR_PICKUP", "DELIVERED"):
            update_order_status(order_id, StatusUpdateIn(status=step), user=self.owner, db=self.db)
        dash_before = owner_dashboard(user=self.owner, db=self.db)
        self.assertEqual(dash_before["total_orders"], 1)
        self.assertEqual(dash_before["completed_orders"], 1)
        self.assertEqual(dash_before["completed_food_subtotal_paise"], 20000)
        self.assertEqual(dash_before["platform_commission_paise"], 2000)
        self.assertEqual(dash_before["restaurant_proceeds_paise"], 18000)

        refunded = refund_order(order_id, RefundIn(reason="Demo refund test"), user=self.owner, db=self.db)
        self.assertEqual(refunded["payment_status"], "DEMO_REFUNDED")
        events = self.db.scalars(
            select(RestaurantCommissionEvent).where(RestaurantCommissionEvent.order_id == order_id)
        ).all()
        self.assertEqual(sum(e.amount_paise for e in events), 0)

        # Double refund blocked
        with self.assertRaises(HTTPException) as err:
            refund_order(order_id, RefundIn(reason="Retry"), user=self.owner, db=self.db)
        self.assertEqual(err.exception.status_code, 409)

        dash_after = owner_dashboard(user=self.owner, db=self.db)
        self.assertEqual(dash_after["refunded_orders"], 1)
        self.assertEqual(dash_after["refunded_paise"], 20000)
        self.assertEqual(dash_after["platform_commission_paise"], 0)

    def test_owner_menu_crud_and_cross_restaurant_isolation(self):
        restaurant_b = PartnerRestaurant(
            slug="owner-b-demo",
            name="Owner B",
            cuisine="Other",
            description="demo",
            location_label="Demo",
            is_demo=True,
            is_active=True,
            is_open=True,
            delivery_enabled=False,
            pickup_enabled=True,
            prep_minutes=20,
            minimum_order_paise=0,
            schedule={},
        )
        self.db.add(restaurant_b)
        self.db.flush()
        self.db.add(
            RestaurantMember(
                restaurant_id=restaurant_b.id,
                user_id=self.other.id,
                role="owner",
                is_active=True,
            )
        )
        self.db.commit()

        # Owner creates & edits own menu item
        created = create_menu_item(
            MenuItemCreateIn(
                name="Dal Khichdi",
                description="Warm protein khichdi",
                price_paise=16500,
                ingredients=["rice", "moong dal", "ginger"],
                allergens=[],
                nutrition={"calories": 380, "protein": 18, "carbs": 56, "fat": 8, "fiber": 7},
                diet="vegetarian",
                meal_types=["lunch", "dinner"],
                prep_minutes=18,
            ),
            user=self.owner,
            db=self.db,
        )
        self.assertEqual(created["price_paise"], 16500)
        updated = update_menu_item(
            created["id"],
            MenuItemUpdateIn(price_paise=17500, is_available=False),
            user=self.owner,
            db=self.db,
        )
        self.assertEqual(updated["price_paise"], 17500)
        self.assertFalse(updated["is_available"])
        self.assertEqual(len(owner_menu(user=self.owner, db=self.db)["items"]), 4)

        # Toggle open status
        status_res = set_open_status(is_open=False, user=self.owner, db=self.db)
        self.assertFalse(status_res["is_open"])

        # Cross-restaurant edits blocked
        with self.assertRaises(HTTPException) as error:
            set_availability(self.menu.id, MenuAvailabilityIn(is_available=False), user=self.other, db=self.db)
        self.assertEqual(error.exception.status_code, 404)
        with self.assertRaises(HTTPException) as error:
            set_price(self.menu.id, MenuPriceIn(price_paise=9900), user=self.other, db=self.db)
        self.assertEqual(error.exception.status_code, 404)
        with self.assertRaises(HTTPException) as error:
            update_menu_item(self.menu.id, MenuItemUpdateIn(name="Hacked"), user=self.other, db=self.db)
        self.assertEqual(error.exception.status_code, 404)
        self.restaurant.is_open = True
        self.db.commit()
        order_id = self.order()["id"]
        with self.assertRaises(HTTPException) as error:
            update_order_status(order_id, StatusUpdateIn(status="ACCEPTED"), user=self.other, db=self.db)
        self.assertEqual(error.exception.status_code, 404)

    def test_search_and_allergy_safety_checks(self):
        # Dairy allergy must block paneer bowl via allergy taxonomy even though allergens=["milk"]
        res = search_menu(
            ingredients=[],
            cuisine=None,
            diet=None,
            max_price=300,
            meal_type="lunch",
            nutrition_preference=None,
            allergies=["dairy"],
            excluded_ingredients=[],
            limit=50,
            offset=0,
            db=self.db,
        )
        names = [x["name"] for x in res]
        self.assertIn("Protein bowl", names)
        self.assertNotIn("Paneer bowl", names)

        # Unlisted ingredients must be explicitly marked unverified and NOT allergy_safe
        unknown = get_menu_item(
            self.unknown_ing_menu.id,
            allergies=["dairy"],
            excluded_ingredients=[],
            db=self.db,
        )
        self.assertEqual(unknown["allergy_safety_status"], "unverified")
        self.assertFalse(unknown["allergy_safe"])

        # POST /search with excluded ingredient & vegetarian_protein & snacks normalization
        search_res = search_marketplace(
            MenuSearchIn(
                ingredients=[],
                meal_type="snacks",
                nutrition_preference="high_protein",
                max_price=250,
            ),
            db=self.db,
        )
        self.assertEqual([x["name"] for x in search_res["items"]], ["Protein bowl"])

        veg_prot = search_marketplace(
            MenuSearchIn(
                nutrition_preference="vegetarian_protein",
                excluded_ingredients=["onion"],
            ),
            db=self.db,
        )
        self.assertNotIn("Paneer bowl", [x["name"] for x in veg_prot["items"]])

    def test_recommendations_are_from_active_menu_and_ai_failure_falls_back(self):
        payload = RecommendationIn(
            ingredients=["chicken", "rice"],
            meal_type="lunch",
            nutrition_preference="high_protein",
            cuisine="South Indian",
            diet="non_vegetarian",
            max_price=250,
        )
        with patch("app.api.marketplace.settings.rate_limit_enabled", False), patch(
            "app.api.marketplace.get_ai_provider", side_effect=RuntimeError("offline")
        ):
            result = asyncio.run(meal_recommendations(payload, user=self.customer, db=self.db))
        self.assertFalse(result["ai_available"])
        self.assertEqual(result["source"], "active_database_menu")
        self.assertEqual([x["menu_item_id"] for x in result["recommendations"]], [self.menu.id])

    def test_recommendations_block_declared_allergens(self):
        payload = RecommendationIn(
            ingredients=["rice"],
            meal_type="lunch",
            nutrition_preference="balanced",
            cuisine="Any cuisine",
            diet="Any diet",
            max_price=300,
            allergies=["dairy"],
        )
        with patch("app.api.marketplace.settings.rate_limit_enabled", False), patch(
            "app.api.marketplace.get_ai_provider", side_effect=RuntimeError("offline")
        ):
            result = asyncio.run(meal_recommendations(payload, user=self.customer, db=self.db))
        ids = [x["menu_item_id"] for x in result["recommendations"]]
        self.assertIn(self.menu.id, ids)
        self.assertNotIn(self.paneer_menu.id, ids)
        self.assertGreaterEqual(result["skipped_for_safety"], 1)

    def test_recommendation_excludes_items_with_non_matching_ingredients(self):
        payload = RecommendationIn(
            ingredients=["oats"],
            meal_type="lunch",
            nutrition_preference="balanced",
            cuisine="Any cuisine",
            diet="Any diet",
            max_price=250,
        )
        with patch("app.api.marketplace.settings.rate_limit_enabled", False), patch(
            "app.api.marketplace.get_ai_provider", side_effect=RuntimeError("offline")
        ):
            result = asyncio.run(meal_recommendations(payload, user=self.customer, db=self.db))
        self.assertEqual(result["recommendations"], [])

    def test_ai_recipe_uses_existing_generator_and_is_separate_from_restaurant_inventory(self):
        class Provider:
            async def generate_structured_recipe(self, prompt, system_instruction):
                return object(), {"provider": "gemini"}

        payload = RecommendationIn(
            ingredients=["chicken", "rice"],
            meal_type="lunch",
            nutrition_preference="high_protein",
            cuisine="South Indian",
            diet="non_vegetarian",
            max_price=250,
        )
        safe = SimpleNamespace(
            model_dump=lambda **kwargs: {
                "title": "AI chicken bowl",
                "nutrition": {"calories": 400, "protein": 30},
            }
        )
        with patch("app.api.marketplace.settings.rate_limit_enabled", False), patch(
            "app.api.marketplace.get_ai_provider", return_value=Provider()
        ), patch(
            "app.api.marketplace.build_anonymized_prompt", return_value=("prompt", "system")
        ), patch("app.api.marketplace.validate_and_enrich_recipe", return_value=safe):
            result = asyncio.run(meal_recommendations(payload, user=self.customer, db=self.db))
        self.assertTrue(result["ai_available"])
        self.assertEqual(result["home_recipe"]["title"], "AI chicken bowl")
        self.assertEqual(result["recommendations"][0]["menu_item_id"], self.menu.id)

    def test_demo_seed_is_three_restaurants_and_repeat_safe(self):
        green = User(email="green@example.test", password_hash="x", full_name="Green Owner", is_active=True)
        south = User(email="south@example.test", password_hash="x", full_name="South Owner", is_active=True)
        self.db.add_all([green, south])
        self.db.commit()
        values = {
            "SMARTMEAL_DEMO_MODE": "true",
            "SMARTMEAL_OWNER_PROTEIN_EMAIL": self.owner.email,
            "SMARTMEAL_OWNER_SOUTH_EMAIL": south.email,
            "SMARTMEAL_OWNER_GREEN_EMAIL": green.email,
        }
        with patch.dict(os.environ, values), patch.object(settings, "environment", "test"):
            self.assertEqual(seed(self.db), 3)
            self.assertEqual(seed(self.db), 0)
        self.assertEqual(self.db.query(PartnerRestaurant).count(), 4)
        self.assertEqual(self.db.query(RestaurantMenuItem).count(), 21)  # 3 fixture items + 18 demo items
        self.assertEqual(self.db.query(RestaurantMember).count(), 4)

        seeded_slugs = {"protein-kitchen", "south-indian-healthy-hub", "green-bowl-cafe"}
        seeded = self.db.scalars(
            select(PartnerRestaurant).where(PartnerRestaurant.slug.in_(seeded_slugs))
        ).all()
        self.assertEqual(
            {r.name for r in seeded},
            {"Protein Kitchen", "South Indian Healthy Hub", "Green Bowl Cafe"},
        )
        forbidden = ("demo", "fictional", "sample restaurant")
        for r in seeded:
            self.assertTrue(r.is_demo)
            self.assertEqual(len(r.menu_items), 6)
            for text_val in (r.name, r.description, r.location_label, str(r.schedule)):
                lower = text_val.lower()
                for word in forbidden:
                    self.assertNotIn(word, lower, f"Forbidden branding word '{word}' in {text_val!r}")
            for item in r.menu_items:
                for text_val in (item.name, item.description):
                    lower = text_val.lower()
                    for word in forbidden:
                        self.assertNotIn(word, lower, f"Forbidden branding word '{word}' in {text_val!r}")

    def test_demo_seed_refuses_production(self):
        with patch.dict(os.environ, {"SMARTMEAL_DEMO_MODE": "true"}), patch.object(
            settings, "environment", "production"
        ):
            with self.assertRaises(RuntimeError):
                seed(self.db)

    def test_seed_can_provision_owner_and_customer_accounts_idempotently(self):
        env_values = {
            "SMARTMEAL_DEMO_MODE": "true",
            "SMARTMEAL_CREATE_ACCOUNTS": "true",
            "SMARTMEAL_OWNER_PROTEIN_EMAIL": "protein-owner@example.com",
            "SMARTMEAL_OWNER_SOUTH_EMAIL": "south-owner@example.com",
            "SMARTMEAL_OWNER_GREEN_EMAIL": "green-owner@example.com",
            "SMARTMEAL_SEED_OWNER_PASSWORD": "TestOwnerPass!23",
            "SMARTMEAL_SEED_CUSTOMER_EMAIL": "customer-seed@example.com",
            "SMARTMEAL_SEED_CUSTOMER_PASSWORD": "TestCustomerPass!23",
        }
        with patch.dict(os.environ, env_values), patch.object(settings, "environment", "staging"):
            self.assertEqual(seed(self.db), 3)
            self.assertEqual(seed(self.db), 0)

        for email, expected_slug in (
            ("protein-owner@example.com", "protein-kitchen"),
            ("south-owner@example.com", "south-indian-healthy-hub"),
            ("green-owner@example.com", "green-bowl-cafe"),
        ):
            owner = self.db.scalar(select(User).where(User.email == email))
            self.assertIsNotNone(owner)
            self.assertTrue(owner.is_active)
            assigned = self.db.scalar(
                select(PartnerRestaurant)
                .join(RestaurantMember)
                .where(
                    RestaurantMember.user_id == owner.id,
                    RestaurantMember.is_active.is_(True),
                    RestaurantMember.role == "owner",
                )
            )
            self.assertIsNotNone(assigned)
            self.assertEqual(assigned.slug, expected_slug)

        customer = self.db.scalar(select(User).where(User.email == "customer-seed@example.com"))
        self.assertIsNotNone(customer)

        # Short password must be rejected when creating missing owner accounts
        short_env = {
            **env_values,
            "SMARTMEAL_OWNER_PROTEIN_EMAIL": "new-short@example.com",
            "SMARTMEAL_SEED_OWNER_PASSWORD": "short",
        }
        with patch.dict(os.environ, short_env), patch.object(settings, "environment", "staging"):
            with self.assertRaises(RuntimeError):
                seed(self.db)

    def test_diary_entry_stores_multiplied_totals_without_double_count_and_deduplicates(self):
        from app.api.diary import create_diary_entry
        from app.models.food import MealEntry
        from app.schemas.diary import MealEntryCreate, MealType

        # Invalid quantity rejected
        with self.assertRaises(ValidationError):
            MealEntryCreate(
                client_id="smartmeal-order-1-item-bad",
                entry_source="custom",
                meal_type=MealType.LUNCH,
                food_name="Invalid dish",
                portion_quantity=0,
                portion_unit="serving(s)",
                calories=520,
            )

        payload = MealEntryCreate(
            client_id="smartmeal-order-77-item-0",
            entry_source="custom",
            meal_type=MealType.LUNCH,
            food_name="Grilled Chicken Bowl (marketplace order)",
            portion_quantity=2,
            portion_unit="serving(s)",
            calories=1040,
            protein=84,
            carbs=96,
            fat=24,
            fiber=12,
            data_confidence="restaurant_estimated",
        )
        first = create_diary_entry(payload, current_user=self.customer, db=self.db)
        second = create_diary_entry(payload, current_user=self.customer, db=self.db)
        self.assertEqual(first.id, second.id)
        self.assertEqual(first.portion_quantity, 2)
        self.assertEqual(first.calories, 1040.0)
        self.assertEqual(first.protein, 84.0)
        self.assertEqual(first.carbs, 96.0)
        self.assertEqual(first.fat, 24.0)
        self.assertEqual(first.fiber, 12.0)
        self.assertEqual(self.db.query(MealEntry).count(), 1)


if __name__ == "__main__":
    unittest.main()
