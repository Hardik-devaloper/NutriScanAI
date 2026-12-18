"""
NutriScan AI - Idempotent Indian Food Catalog Seeder

Populates regional North & South Indian dishes and ingredients without touching
verified USDA_FDC rows seeded by seed_ingredients().
"""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.seeds.indian_foods_data import INDIAN_FOOD_CATALOG
from app.db.seeds.seed_ingredients import SeedReport, _check_food_diff, _check_portion_diff
from app.db.session import SessionLocal
from app.models.food import Food, FoodPortion


def seed_indian_foods(db: Session, *, overwrite: bool = False) -> SeedReport:
    """Idempotently seed curated Indian foods and portions into foods/food_portions."""
    report = SeedReport()

    for item in INDIAN_FOOD_CATALOG:
        data_source = item["data_source"]
        source_code = item["source_code"]

        existing_food = db.scalar(
            select(Food).where(
                Food.data_source == data_source,
                Food.source_code == source_code,
            )
        )

        if existing_food is None:
            new_food = Food(
                name=item["name"],
                regional_name=item.get("regional_name"),
                category=item["category"],
                dietary_type=item["dietary_type"],
                brand=item.get("brand"),
                barcode=item.get("barcode"),
                data_source=data_source,
                source_code=source_code,
                source_attribution=item.get("source_attribution"),
                preparation_type=item["preparation_type"],
                data_confidence=item["data_confidence"],
                serving_basis=item["serving_basis"],
                calories_per_100g=item["calories_per_100g"],
                protein_per_100g=item["protein_per_100g"],
                carbs_per_100g=item["carbs_per_100g"],
                fat_per_100g=item["fat_per_100g"],
                fiber_per_100g=item.get("fiber_per_100g"),
                sugar_per_100g=item.get("sugar_per_100g"),
                sodium_mg_per_100g=item.get("sodium_mg_per_100g"),
            )
            db.add(new_food)
            db.flush()
            report.foods_inserted += 1
            food_record = new_food
        else:
            diffs = _check_food_diff(existing_food, item)
            if not diffs:
                report.foods_skipped_identical += 1
            elif overwrite:
                for key in (
                    "name",
                    "regional_name",
                    "category",
                    "dietary_type",
                    "source_attribution",
                    "preparation_type",
                    "data_confidence",
                    "serving_basis",
                    "calories_per_100g",
                    "protein_per_100g",
                    "carbs_per_100g",
                    "fat_per_100g",
                    "fiber_per_100g",
                    "sugar_per_100g",
                    "sodium_mg_per_100g",
                ):
                    setattr(existing_food, key, item.get(key))
                db.flush()
                report.foods_updated += 1
            else:
                report.foods_skipped_modified += 1
                report.diff_warnings.append(f"Food ({data_source}, {source_code}): {'; '.join(diffs)}")
            food_record = existing_food

        for portion in item.get("portions", []):
            existing_portion = db.scalar(
                select(FoodPortion).where(
                    FoodPortion.food_id == food_record.id,
                    FoodPortion.unit_name == portion["unit_name"],
                )
            )
            if existing_portion is None:
                db.add(
                    FoodPortion(
                        food_id=food_record.id,
                        unit_name=portion["unit_name"],
                        gram_weight=portion["gram_weight"],
                        description=portion.get("description"),
                        is_default=portion.get("is_default", False),
                    )
                )
                report.portions_inserted += 1
            else:
                p_diffs = _check_portion_diff(existing_portion, portion)
                if not p_diffs:
                    report.portions_skipped_identical += 1
                elif overwrite:
                    existing_portion.gram_weight = portion["gram_weight"]
                    existing_portion.description = portion.get("description")
                    existing_portion.is_default = portion.get("is_default", False)
                    report.portions_updated += 1
                else:
                    report.portions_skipped_modified += 1
                    report.diff_warnings.append(
                        f"Portion ({food_record.name}, {portion['unit_name']}): {'; '.join(p_diffs)}"
                    )

    db.commit()
    return report


if __name__ == "__main__":
    with SessionLocal() as session:
        summary = seed_indian_foods(session)
        print(
            f"Indian foods seeded: inserted={summary.foods_inserted}, "
            f"skipped_identical={summary.foods_skipped_identical}, "
            f"portions_inserted={summary.portions_inserted}"
        )
