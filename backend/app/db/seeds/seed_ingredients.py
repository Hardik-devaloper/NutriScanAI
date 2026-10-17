"""
NutriScan AI - Idempotent Ingredient Seeder
Safely populates verified USDA FoodData Central raw ingredients into the foods and food_portions tables.

Safety Invariants:
1. Matches existing foods using natural key: (data_source, source_code).
2. Matches portions using natural key: (food_id, unit_name).
3. By default (overwrite=False), existing reviewed records are NEVER silently overwritten.
4. If an existing record has modifications vs incoming seed data, differences are reported and the record is skipped unless overwrite=True is explicitly passed.
5. Never deletes existing catalog rows or user meal entries.
6. Runs within a managed database transaction.
"""

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.base import Base
from app.db.seeds.ingredient_catalog_data import INGREDIENT_CATALOG
from app.db.session import SessionLocal
from app.models.food import Food, FoodPortion


@dataclass
class SeedReport:
    foods_inserted: int = 0
    foods_updated: int = 0
    foods_skipped_identical: int = 0
    foods_skipped_modified: int = 0
    portions_inserted: int = 0
    portions_updated: int = 0
    portions_skipped_identical: int = 0
    portions_skipped_modified: int = 0
    diff_warnings: List[str] = field(default_factory=list)

    @property
    def total_foods_processed(self) -> int:
        return (
            self.foods_inserted
            + self.foods_updated
            + self.foods_skipped_identical
            + self.foods_skipped_modified
        )

    @property
    def total_portions_processed(self) -> int:
        return (
            self.portions_inserted
            + self.portions_updated
            + self.portions_skipped_identical
            + self.portions_skipped_modified
        )


def _check_food_diff(existing: Food, incoming: Dict[str, Any]) -> List[str]:
    """Check for field discrepancies between existing DB food and incoming seed data."""
    diffs = []
    fields_to_compare = [
        "name",
        "regional_name",
        "category",
        "dietary_type",
        "calories_per_100g",
        "protein_per_100g",
        "carbs_per_100g",
        "fat_per_100g",
        "fiber_per_100g",
        "sugar_per_100g",
        "sodium_mg_per_100g",
    ]
    for f in fields_to_compare:
        existing_val = getattr(existing, f)
        incoming_val = incoming.get(f)
        if existing_val != incoming_val:
            diffs.append(f"{f}: existing={existing_val!r} != incoming={incoming_val!r}")
    return diffs


def _check_portion_diff(existing: FoodPortion, incoming: Dict[str, Any]) -> List[str]:
    """Check for field discrepancies between existing DB portion and incoming portion data."""
    diffs = []
    if existing.gram_weight != incoming["gram_weight"]:
        diffs.append(
            f"gram_weight: existing={existing.gram_weight} != incoming={incoming['gram_weight']}"
        )
    if existing.description != incoming.get("description"):
        diffs.append(
            f"description: existing={existing.description!r} != incoming={incoming.get('description')!r}"
        )
    if existing.is_default != incoming.get("is_default", False):
        diffs.append(
            f"is_default: existing={existing.is_default} != incoming={incoming.get('is_default')}"
        )
    return diffs


def seed_ingredients(db: Session, overwrite: bool = False) -> SeedReport:
    """
    Idempotently seeds raw ingredients from INGREDIENT_CATALOG into PostgreSQL.
    
    Args:
        db: Active SQLAlchemy database session.
        overwrite: If True, updates existing records if differences are found.
                   If False (default), skips modified records to protect reviewed data.
                   
    Returns:
        SeedReport detailing inserted, updated, and skipped counts.
    """
    report = SeedReport()

    for item in INGREDIENT_CATALOG:
        data_source = item["data_source"]
        source_code = item["source_code"]

        # 1. Lookup food by natural key
        existing_food = db.scalar(
            select(Food).where(
                Food.data_source == data_source,
                Food.source_code == source_code,
            )
        )

        target_food: Food

        if existing_food is None:
            # Insert new food
            target_food = Food(
                name=item["name"],
                regional_name=item.get("regional_name"),
                category=item["category"],
                dietary_type=item["dietary_type"],
                brand=item.get("brand"),
                barcode=item.get("barcode"),
                data_source=data_source,
                source_code=source_code,
                source_attribution=item.get("source_attribution"),
                preparation_type=item.get("preparation_type", "raw"),
                data_confidence=item.get("data_confidence", "verified"),
                serving_basis=item.get("serving_basis", "100g"),
                calories_per_100g=item["calories_per_100g"],
                protein_per_100g=item["protein_per_100g"],
                carbs_per_100g=item["carbs_per_100g"],
                fat_per_100g=item["fat_per_100g"],
                fiber_per_100g=item.get("fiber_per_100g"),
                sugar_per_100g=item.get("sugar_per_100g"),
                sodium_mg_per_100g=item.get("sodium_mg_per_100g"),
            )
            db.add(target_food)
            db.flush()  # Obtain target_food.id for portions
            report.foods_inserted += 1
        else:
            target_food = existing_food
            diffs = _check_food_diff(existing_food, item)
            if not diffs:
                report.foods_skipped_identical += 1
            else:
                if overwrite:
                    # Explicitly authorized overwrite
                    existing_food.name = item["name"]
                    existing_food.regional_name = item.get("regional_name")
                    existing_food.category = item["category"]
                    existing_food.dietary_type = item["dietary_type"]
                    existing_food.calories_per_100g = item["calories_per_100g"]
                    existing_food.protein_per_100g = item["protein_per_100g"]
                    existing_food.carbs_per_100g = item["carbs_per_100g"]
                    existing_food.fat_per_100g = item["fat_per_100g"]
                    existing_food.fiber_per_100g = item.get("fiber_per_100g")
                    existing_food.sugar_per_100g = item.get("sugar_per_100g")
                    existing_food.sodium_mg_per_100g = item.get("sodium_mg_per_100g")
                    report.foods_updated += 1
                else:
                    msg = f"Food '{item['name']}' ({source_code}) has differences but overwrite=False: {'; '.join(diffs)}"
                    report.diff_warnings.append(msg)
                    report.foods_skipped_modified += 1

        # 2. Process portions for target_food
        for portion_item in item.get("portions", []):
            unit_name = portion_item["unit_name"]
            existing_portion = db.scalar(
                select(FoodPortion).where(
                    FoodPortion.food_id == target_food.id,
                    FoodPortion.unit_name == unit_name,
                )
            )

            if existing_portion is None:
                new_portion = FoodPortion(
                    food_id=target_food.id,
                    unit_name=unit_name,
                    gram_weight=portion_item["gram_weight"],
                    description=portion_item.get("description"),
                    is_default=portion_item.get("is_default", False),
                )
                db.add(new_portion)
                report.portions_inserted += 1
            else:
                portion_diffs = _check_portion_diff(existing_portion, portion_item)
                if not portion_diffs:
                    report.portions_skipped_identical += 1
                else:
                    if overwrite:
                        existing_portion.gram_weight = portion_item["gram_weight"]
                        existing_portion.description = portion_item.get("description")
                        existing_portion.is_default = portion_item.get("is_default", False)
                        report.portions_updated += 1
                    else:
                        msg = f"Portion '{unit_name}' for food '{item['name']}' differs but overwrite=False: {'; '.join(portion_diffs)}"
                        report.diff_warnings.append(msg)
                        report.portions_skipped_modified += 1

    db.commit()
    return report


if __name__ == "__main__":
    import sys
    allow_overwrite = "--overwrite" in sys.argv
    print(f"Starting ingredient seeder (overwrite={allow_overwrite})...")
    db = SessionLocal()
    try:
        summary = seed_ingredients(db, overwrite=allow_overwrite)
        print("\n--- Seeding Summary ---")
        print(f"Foods inserted:           {summary.foods_inserted}")
        print(f"Foods updated:            {summary.foods_updated}")
        print(f"Foods skipped (identical): {summary.foods_skipped_identical}")
        print(f"Foods skipped (modified):  {summary.foods_skipped_modified}")
        print(f"Portions inserted:        {summary.portions_inserted}")
        print(f"Portions updated:         {summary.portions_updated}")
        print(f"Portions skipped (ident): {summary.portions_skipped_identical}")
        print(f"Portions skipped (modif): {summary.portions_skipped_modified}")
        if summary.diff_warnings:
            print("\n--- Diff Warnings ---")
            for w in summary.diff_warnings:
                print(f"  * {w}")
    finally:
        db.close()
