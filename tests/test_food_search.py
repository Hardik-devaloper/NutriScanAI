import unittest
from fastapi import HTTPException
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.api.foods import get_food_detail, search_foods
from app.db.base import Base
from app.models.food import Food, FoodPortion


class TestFoodSearchEndpoints(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.engine = create_engine("sqlite:///:memory:", echo=False)
        cls.TestingSessionLocal = sessionmaker(
            bind=cls.engine, autoflush=False, autocommit=False
        )
        Base.metadata.create_all(bind=cls.engine)

    @classmethod
    def tearDownClass(cls):
        Base.metadata.drop_all(bind=cls.engine)
        cls.engine.dispose()

    def setUp(self):
        self.db: Session = self.TestingSessionLocal()

        # Seed sample verified foods with portions
        self.food_wheat = Food(
            name="Whole Wheat Flour",
            regional_name="गेहूं का आटा",
            category="Grains & Flours",
            dietary_type="vegan",
            data_source="USDA_FDC",
            preparation_type="raw",
            data_confidence="verified",
            calories_per_100g=340.0,
            protein_per_100g=13.21,
            carbs_per_100g=71.97,
            fat_per_100g=2.5,
            fiber_per_100g=10.7,
            sugar_per_100g=0.41,
            sodium_mg_per_100g=5.0,
        )
        self.db.add(self.food_wheat)
        self.db.flush()

        self.portion_katori = FoodPortion(
            food_id=self.food_wheat.id,
            unit_name="katori",
            gram_weight=100.0,
            description="1 standard katori (100g)",
            is_default=True,
        )
        self.portion_cup = FoodPortion(
            food_id=self.food_wheat.id,
            unit_name="cup",
            gram_weight=120.0,
            description="1 cup flour (120g)",
            is_default=False,
        )
        self.portion_gram = FoodPortion(
            food_id=self.food_wheat.id,
            unit_name="g",
            gram_weight=1.0,
            description="1 gram",
            is_default=False,
        )
        self.db.add_all([self.portion_katori, self.portion_cup, self.portion_gram])

        self.food_rice = Food(
            name="White Rice",
            regional_name="कच्चा चावल",
            category="Grains & Flours",
            dietary_type="vegan",
            data_source="USDA_FDC",
            preparation_type="raw",
            data_confidence="verified",
            calories_per_100g=365.0,
            protein_per_100g=7.13,
            carbs_per_100g=79.95,
            fat_per_100g=0.66,
            fiber_per_100g=1.3,
            sugar_per_100g=0.12,
            sodium_mg_per_100g=1.0,
        )
        self.db.add(self.food_rice)
        self.db.flush()

        self.portion_rice_cup = FoodPortion(
            food_id=self.food_rice.id,
            unit_name="cup",
            gram_weight=185.0,
            description="1 cup raw rice (185g)",
            is_default=True,
        )
        self.db.add(self.portion_rice_cup)

        self.food_oil = Food(
            name="Mustard Oil",
            regional_name="सरसों का तेल",
            category="Fats & Oils",
            dietary_type="vegan",
            data_source="ICMR_NIN_IFCT_2017",
            preparation_type="raw",
            data_confidence="verified",
            calories_per_100g=884.0,
            protein_per_100g=0.0,
            carbs_per_100g=0.0,
            fat_per_100g=100.0,
            fiber_per_100g=None,  # Nullable micronutrient
            sugar_per_100g=None,
            sodium_mg_per_100g=None,
        )
        self.db.add(self.food_oil)
        self.db.commit()

    def tearDown(self):
        self.db.rollback()
        self.db.query(FoodPortion).delete()
        self.db.query(Food).delete()
        self.db.commit()
        self.db.close()

    def test_search_by_name(self):
        results = search_foods(q="wheat", limit=10, db=self.db)
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0].name, "Whole Wheat Flour")
        self.assertEqual(results[0].data_confidence, "verified")
        self.assertEqual(len(results[0].portions), 3)

    def test_search_by_regional_name(self):
        results = search_foods(q="चावल", limit=10, db=self.db)
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0].name, "White Rice")

    def test_search_by_category(self):
        results = search_foods(q="Grains", limit=10, db=self.db)
        self.assertEqual(len(results), 2)
        names = [r.name for r in results]
        self.assertIn("Whole Wheat Flour", names)
        self.assertIn("White Rice", names)

    def test_search_case_insensitive(self):
        results = search_foods(q="wHoLe whEat", limit=10, db=self.db)
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0].name, "Whole Wheat Flour")

    def test_search_empty_whitespace_fails(self):
        with self.assertRaises(HTTPException) as cm:
            search_foods(q="   ", limit=10, db=self.db)
        self.assertEqual(cm.exception.status_code, 400)

    def test_search_limit_respected(self):
        results = search_foods(q="Grains", limit=1, db=self.db)
        self.assertEqual(len(results), 1)

    def test_search_preserves_nullable_micronutrients(self):
        results = search_foods(q="Mustard Oil", limit=5, db=self.db)
        self.assertEqual(len(results), 1)
        self.assertIsNone(results[0].fiber_per_100g)
        self.assertIsNone(results[0].sugar_per_100g)
        self.assertIsNone(results[0].sodium_mg_per_100g)

    def test_get_food_detail_success(self):
        food = get_food_detail(food_id=self.food_wheat.id, db=self.db)
        self.assertEqual(food.id, self.food_wheat.id)
        self.assertEqual(food.name, "Whole Wheat Flour")
        self.assertEqual(len(food.portions), 3)
        portion_names = [p.unit_name for p in food.portions]
        self.assertIn("katori", portion_names)
        self.assertIn("cup", portion_names)
        self.assertIn("g", portion_names)

    def test_get_food_detail_not_found(self):
        with self.assertRaises(HTTPException) as cm:
            get_food_detail(food_id=999999, db=self.db)
        self.assertEqual(cm.exception.status_code, 404)
