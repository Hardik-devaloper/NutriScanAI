"""
Unit tests for the Raw Ingredient Catalog Seeder.
Tests idempotency, source traceability, preservation of NULL nutrients,
portion relationships, positive gram weights, and protection against overwriting
reviewed data.
Uses an isolated in-memory SQLite database.
"""

import unittest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker

from app.db.base import Base
from app.db.seeds.ingredient_catalog_data import INGREDIENT_CATALOG
from app.db.seeds.seed_ingredients import seed_ingredients
from app.models.food import Food, FoodPortion


class TestIngredientSeeder(unittest.TestCase):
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

    def tearDown(self):
        self.db.rollback()
        # Clean test tables between tests
        self.db.query(FoodPortion).delete()
        self.db.query(Food).delete()
        self.db.commit()
        self.db.close()

    def test_first_run_seeds_all_catalog_items(self):
        """Test that the first seed execution inserts all catalog items and their portions."""
        report = seed_ingredients(self.db, overwrite=False)

        expected_food_count = len(INGREDIENT_CATALOG)
        self.assertEqual(report.foods_inserted, expected_food_count)
        self.assertEqual(report.foods_updated, 0)
        self.assertEqual(report.foods_skipped_identical, 0)
        self.assertEqual(report.foods_skipped_modified, 0)
        self.assertGreater(report.portions_inserted, expected_food_count)

        # Verify DB counts
        db_foods = self.db.scalars(select(Food)).all()
        self.assertEqual(len(db_foods), expected_food_count)

    def test_seed_is_100_percent_idempotent(self):
        """Test that running the seed a second time causes zero inserts, zero updates, and skips all."""
        # First run
        report_1 = seed_ingredients(self.db, overwrite=False)
        self.assertEqual(report_1.foods_inserted, len(INGREDIENT_CATALOG))

        # Second run
        report_2 = seed_ingredients(self.db, overwrite=False)
        self.assertEqual(report_2.foods_inserted, 0)
        self.assertEqual(report_2.foods_updated, 0)
        self.assertEqual(report_2.foods_skipped_identical, len(INGREDIENT_CATALOG))
        self.assertEqual(report_2.foods_skipped_modified, 0)
        self.assertEqual(report_2.portions_inserted, 0)
        self.assertEqual(report_2.portions_updated, 0)
        self.assertEqual(report_2.portions_skipped_identical, report_1.portions_inserted)

    def test_protects_reviewed_data_from_overwrite_by_default(self):
        """Test that if a record is modified in the DB, overwrite=False skips it and warns, without overwriting."""
        seed_ingredients(self.db, overwrite=False)

        # Simulate a manual review change in DB: e.g. custom adjusted calories for Oats
        oats = self.db.scalar(
            select(Food).where(Food.source_code == "173904")
        )
        self.assertIsNotNone(oats)
        oats.calories_per_100g = 399.0  # Modified in DB
        self.db.commit()

        # Re-run with overwrite=False
        report = seed_ingredients(self.db, overwrite=False)
        self.assertEqual(report.foods_inserted, 0)
        self.assertEqual(report.foods_updated, 0)
        self.assertEqual(report.foods_skipped_modified, 1)
        self.assertTrue(any("173904" in w for w in report.diff_warnings))

        # Verify value was NOT overwritten
        self.db.refresh(oats)
        self.assertEqual(oats.calories_per_100g, 399.0)

    def test_explicit_overwrite_updates_modified_data(self):
        """Test that passing overwrite=True updates the modified record to match seed catalog."""
        seed_ingredients(self.db, overwrite=False)

        oats = self.db.scalar(
            select(Food).where(Food.source_code == "173904")
        )
        oats.calories_per_100g = 399.0
        self.db.commit()

        # Re-run with overwrite=True
        report = seed_ingredients(self.db, overwrite=True)
        self.assertEqual(report.foods_updated, 1)

        self.db.refresh(oats)
        self.assertEqual(oats.calories_per_100g, 379.0)

    def test_source_traceability_and_licensing_integrity(self):
        """Test that every item has valid USDA_FDC attribution, numeric source_code, and verified confidence."""
        seed_ingredients(self.db, overwrite=False)
        foods = self.db.scalars(select(Food)).all()

        for food in foods:
            self.assertEqual(food.data_source, "USDA_FDC")
            self.assertTrue(food.source_code.isdigit(), f"Source code {food.source_code} is not a valid numeric FDC ID")
            self.assertIn("FoodData Central", food.source_attribution)
            self.assertEqual(food.preparation_type, "raw")
            self.assertEqual(food.data_confidence, "verified")

    def test_nullable_nutrients_preserved_as_none_not_zero(self):
        """Test that nutrients unmeasured or non-existent (e.g. dietary fiber in whole egg or chicken) remain None."""
        seed_ingredients(self.db, overwrite=False)

        egg = self.db.scalar(select(Food).where(Food.source_code == "171287"))
        self.assertIsNotNone(egg)
        self.assertIsNone(egg.fiber_per_100g, "Whole egg fiber must be None (SQL NULL), not 0.0")

        chicken = self.db.scalar(select(Food).where(Food.source_code == "171077"))
        self.assertIsNotNone(chicken)
        self.assertIsNone(chicken.fiber_per_100g, "Chicken breast fiber must be None (SQL NULL), not 0.0")

        milk = self.db.scalar(select(Food).where(Food.source_code == "171265"))
        self.assertIsNotNone(milk)
        self.assertIsNone(milk.fiber_per_100g, "Milk fiber must be None (SQL NULL), not 0.0")

        oil = self.db.scalar(select(Food).where(Food.source_code == "171413"))
        self.assertIsNotNone(oil)
        self.assertIsNone(oil.fiber_per_100g, "Olive oil fiber must be None (SQL NULL), not 0.0")

    def test_portion_gram_weights_are_strictly_positive(self):
        """Test that every single portion across all foods has gram_weight > 0."""
        seed_ingredients(self.db, overwrite=False)
        portions = self.db.scalars(select(FoodPortion)).all()

        self.assertGreater(len(portions), 50)
        for p in portions:
            self.assertGreater(p.gram_weight, 0.0, f"Portion {p.unit_name} has invalid gram weight: {p.gram_weight}")
            self.assertIsNotNone(p.food_id)
            self.assertIsNotNone(p.unit_name)

    def test_food_portions_relationship(self):
        """Test that food.portions correctly traverses the 1:N relationship."""
        seed_ingredients(self.db, overwrite=False)
        wheat = self.db.scalar(select(Food).where(Food.source_code == "168893"))
        self.assertIsNotNone(wheat)
        self.assertGreater(len(wheat.portions), 0)
        portion_names = [p.unit_name for p in wheat.portions]
        self.assertIn("katori", portion_names)
        self.assertIn("cup", portion_names)
        self.assertIn("g", portion_names)


if __name__ == "__main__":
    unittest.main()
