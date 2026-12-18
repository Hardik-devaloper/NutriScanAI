"""
Idempotent combined catalog seeder for NutriScan AI (USDA + Indian foods).
Safe to run repeatedly during deployments or database initialization.
"""

from app.db.seeds.seed_indian_foods import seed_indian_foods
from app.db.seeds.seed_ingredients import seed_ingredients
from app.db.session import SessionLocal


def seed_all(*, overwrite: bool = False) -> None:
    with SessionLocal() as db:
        usda_report = seed_ingredients(db, overwrite=overwrite)
        indian_report = seed_indian_foods(db, overwrite=overwrite)
        print(
            f"USDA foods: inserted={usda_report.foods_inserted}, "
            f"skipped_identical={usda_report.foods_skipped_identical}, "
            f"portions_inserted={usda_report.portions_inserted}"
        )
        print(
            f"Indian foods: inserted={indian_report.foods_inserted}, "
            f"skipped_identical={indian_report.foods_skipped_identical}, "
            f"portions_inserted={indian_report.portions_inserted}"
        )


if __name__ == "__main__":
    seed_all()
