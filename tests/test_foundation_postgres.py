"""
Tests for Work Unit 1: PostgreSQL/Supabase URL normalization, pool config,
production validation, DB readiness checks, Gemini header auth, and AI rate limits.
"""

import asyncio
import base64
import json
import unittest
from unittest.mock import patch

from fastapi import HTTPException
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.api.coach import chat_with_coach
from app.api.scanner import analyze_food_photo
from app.core.config import (
    Settings,
    is_local_database_host,
    is_supabase_pooler_url,
    normalize_database_url,
)
from app.core.rate_limit import limiter
from app.db.base import Base
from app.db.session import build_engine_kwargs, check_database_connection
from app.main import health_check, readiness_check
from app.models.user import User
from app.schemas.coach import CoachChatRequest
from app.schemas.scanner import ScannerAnalyzeRequest
from app.services.ai_recipe_generator import GeminiProvider


class TestPostgresFoundation(unittest.TestCase):
    def setUp(self) -> None:
        limiter.reset()

    def tearDown(self) -> None:
        limiter.reset()

    def test_database_url_normalization_for_render_and_supabase(self) -> None:
        self.assertEqual(
            normalize_database_url("postgres://user:pass@db.example.com:5432/app"),
            "postgresql+psycopg://user:pass@db.example.com:5432/app",
        )
        self.assertEqual(
            normalize_database_url("postgresql://user:pass@db.example.com:5432/app"),
            "postgresql+psycopg://user:pass@db.example.com:5432/app",
        )
        self.assertEqual(
            normalize_database_url("postgresql+psycopg://user:pass@db.example.com:5432/app"),
            "postgresql+psycopg://user:pass@db.example.com:5432/app",
        )
        self.assertEqual(
            normalize_database_url("sqlite:///./test.db"),
            "sqlite:///./test.db",
        )

    def test_supabase_pooler_and_ssl_engine_kwargs(self) -> None:
        supabase_pooler = "postgresql://postgres.proj:secret@aws-0-ap-south-1.pooler.supabase.com:6543/postgres"
        self.assertFalse(is_local_database_host(supabase_pooler))
        self.assertTrue(is_supabase_pooler_url(supabase_pooler))

        kwargs = build_engine_kwargs(supabase_pooler)
        self.assertEqual(kwargs["connect_args"]["sslmode"], "require")
        self.assertIsNone(kwargs["connect_args"]["prepare_threshold"])
        self.assertTrue(kwargs["pool_pre_ping"])

        local_pg = "postgresql://nutriscan:pw@127.0.0.1:5432/nutriscan_db"
        self.assertTrue(is_local_database_host(local_pg))
        local_kwargs = build_engine_kwargs(local_pg)
        self.assertNotIn("sslmode", local_kwargs["connect_args"])
        self.assertNotIn("prepare_threshold", local_kwargs["connect_args"])

    def test_production_settings_reject_weak_jwt_and_sqlite(self) -> None:
        with self.assertRaises(ValueError):
            Settings(
                environment="production",
                database_url="postgresql://u:p@db.supabase.co:5432/postgres",
                jwt_secret_key="short-secret",
                _env_file=None,
            )

        with self.assertRaises(ValueError):
            Settings(
                environment="production",
                database_url="sqlite:///./prod.db",
                jwt_secret_key="a" * 40,
                _env_file=None,
            )

        prod_ok = Settings(
            environment="production",
            database_url="postgres://u:p@db.supabase.co:6543/postgres",
            jwt_secret_key="x" * 48,
            _env_file=None,
        )
        self.assertTrue(prod_ok.is_production)
        self.assertTrue(prod_ok.normalized_database_url.startswith("postgresql+psycopg://"))

    def test_health_and_readiness_checks(self) -> None:
        live = health_check()
        self.assertTrue(live["success"])
        self.assertEqual(live["status"], "ok")

        engine = create_engine(
            "sqlite:///:memory:",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        SessionLocal = sessionmaker(bind=engine)
        with SessionLocal() as db:
            ok, err = check_database_connection(db)
            self.assertTrue(ok)
            self.assertIsNone(err)
        engine.dispose()

        with patch("app.main.check_database_connection", return_value=(True, None)):
            res = readiness_check()
            self.assertTrue(res["success"])
            self.assertEqual(res["database"], "ok")

        with patch("app.main.check_database_connection", return_value=(False, "OperationalError")):
            resp = readiness_check()
            self.assertEqual(resp.status_code, 503)
            payload = json.loads(resp.body.decode("utf-8"))
            self.assertFalse(payload["success"])
            self.assertEqual(payload["error"], "OperationalError")

    def test_gemini_uses_header_not_query_param_and_ai_endpoints_rate_limited(self) -> None:
        provider = GeminiProvider(api_key="super-secret-gemini-key", model_name="gemini-flash-lite-latest")
        mock_recipe = json.dumps(
            {
                "candidates": [
                    {
                        "content": {
                            "parts": [
                                {
                                    "text": json.dumps(
                                        {
                                            "title": "Dal Tadka",
                                            "description": "Home style dal",
                                            "servings": 2,
                                            "prep_time_minutes": 10,
                                            "cook_time_minutes": 15,
                                            "ingredients": [
                                                {"name": "Water", "quantity": 200, "unit": "ml"}
                                            ],
                                            "instructions": ["Boil dal"],
                                        }
                                    )
                                }
                            ]
                        }
                    }
                ]
            }
        ).encode("utf-8")

        with patch("app.services.ai_recipe_generator._send_gemini_request", return_value=(200, mock_recipe)) as mock_send:
            asyncio.run(provider.generate_structured_recipe("prompt", "sys"))
            called_endpoint = mock_send.call_args[0][0]
            called_api_key = mock_send.call_args[0][3]
            self.assertNotIn("key=", called_endpoint)
            self.assertEqual(called_api_key, "super-secret-gemini-key")

        # Coach rate limiting
        engine = create_engine(
            "sqlite:///:memory:",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        Base.metadata.create_all(bind=engine)
        SessionLocal = sessionmaker(bind=engine)
        db = SessionLocal()
        user = User(email="rate@nutriscan.ai", password_hash="x", full_name="Rate User")
        db.add(user)
        db.commit()
        db.refresh(user)

        coach_body = json.dumps(
            {
                "candidates": [
                    {
                        "content": {
                            "parts": [
                                {"text": json.dumps({"reply": "Eat dal.", "suggested_followups": []})}
                            ]
                        }
                    }
                ]
            }
        ).encode("utf-8")

        from app.core.config import settings

        try:
            with patch.object(settings, "gemini_api_key", "k"), \
                 patch.object(settings, "rate_limit_enabled", True), \
                 patch.object(settings, "rate_limit_coach_requests", 1), \
                 patch("app.services.ai_coach._send_gemini_request", return_value=(200, coach_body)) as mock_coach:
                asyncio.run(chat_with_coach(CoachChatRequest(message="hi"), current_user=user, db=db))
                self.assertNotIn("key=", mock_coach.call_args[0][0])
                with self.assertRaises(HTTPException) as ctx:
                    asyncio.run(chat_with_coach(CoachChatRequest(message="hi again"), current_user=user, db=db))
                self.assertEqual(ctx.exception.status_code, 429)

            tiny_png = base64.b64encode(b"\x89PNG\r\n\x1a\n" + b"\x00" * 32).decode("ascii")
            scan_body = json.dumps(
                {
                    "candidates": [
                        {
                            "content": {
                                "parts": [
                                    {"text": json.dumps({"dish_summary": "Water", "items": []})}
                                ]
                            }
                        }
                    ]
                }
            ).encode("utf-8")

            with patch.object(settings, "gemini_api_key", "k"), \
                 patch.object(settings, "rate_limit_enabled", True), \
                 patch.object(settings, "rate_limit_scanner_requests", 1), \
                 patch("app.api.scanner._send_gemini_request", return_value=(200, scan_body)) as mock_scan:
                asyncio.run(
                    analyze_food_photo(
                        ScannerAnalyzeRequest(image_base64=tiny_png, mime_type="image/png"),
                        current_user=user,
                        db=db,
                    )
                )
                self.assertNotIn("key=", mock_scan.call_args[0][0])
                with self.assertRaises(HTTPException) as ctx2:
                    asyncio.run(
                        analyze_food_photo(
                            ScannerAnalyzeRequest(image_base64=tiny_png, mime_type="image/png"),
                            current_user=user,
                            db=db,
                        )
                    )
                self.assertEqual(ctx2.exception.status_code, 429)
        finally:
            db.close()
            engine.dispose()
