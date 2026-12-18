"""
Work Unit 6 deployment and production-safety configuration tests.
"""

import asyncio
import json
from pathlib import Path
import unittest
from unittest.mock import patch

from starlette.requests import Request

from app.core.config import Settings, safe_database_summary
from app.main import app, security_headers_middleware, unhandled_exception_handler


BACKEND_ROOT = Path(__file__).resolve().parents[1]
REPO_ROOT = BACKEND_ROOT.parent


async def _call_asgi(method: str, path: str, headers: list[tuple[bytes, bytes]] | None = None):
    status_code = 0
    response_headers: dict[str, str] = {}
    body_chunks: list[bytes] = []

    scope = {
        "type": "http",
        "asgi": {"version": "3.0"},
        "http_version": "1.1",
        "method": method,
        "scheme": "https",
        "path": path,
        "raw_path": path.encode("ascii"),
        "query_string": b"",
        "headers": headers or [],
        "client": ("127.0.0.1", 12345),
        "server": ("api.nutriscan.app", 443),
    }

    async def receive():
        return {"type": "http.request", "body": b"", "more_body": False}

    async def send(message):
        nonlocal status_code
        if message["type"] == "http.response.start":
            status_code = message["status"]
            for k, v in message.get("headers", []):
                response_headers[k.decode("latin-1").lower()] = v.decode("latin-1")
        elif message["type"] == "http.response.body":
            body_chunks.append(message.get("body", b""))

    await app(scope, receive, send)
    body = b"".join(body_chunks).decode("utf-8")
    return status_code, response_headers, body


class TestDeploymentConfig(unittest.TestCase):
    def test_production_defaults_disable_docs_and_localhost_cors(self) -> None:
        prod = Settings(
            environment="production",
            database_url="postgresql://postgres.proj:secret@aws-0-ap-south-1.pooler.supabase.com:6543/postgres",
            jwt_secret_key="prod-secret-random-entropy-value-over-32-chars",
            _env_file=None,
        )
        self.assertTrue(prod.is_production)
        self.assertFalse(prod.docs_enabled)
        self.assertEqual(prod.cors_origins, [])

    def test_production_rejects_weak_and_wildcard_cors_origins(self) -> None:
        with self.assertRaises(ValueError):
            Settings(
                environment="production",
                database_url="postgresql://postgres:secret@aws-0-ap-south-1.pooler.supabase.com:6543/postgres",
                jwt_secret_key="password",
                _env_file=None,
            )

        with self.assertRaises(ValueError):
            Settings(
                environment="production",
                database_url="postgresql://postgres:secret@aws-0-ap-south-1.pooler.supabase.com:6543/postgres",
                jwt_secret_key="valid-random-secret-string-over-32-chars",
                cors_origins=["*"],
                _env_file=None,
            )

    def test_comma_separated_cors_and_alembic_url_override(self) -> None:
        cfg = Settings(
            environment="production",
            database_url="postgresql://postgres.proj:secret@aws-0-ap-south-1.pooler.supabase.com:6543/postgres",
            alembic_database_url="postgresql://postgres.proj:secret@aws-0-ap-south-1.pooler.supabase.com:5432/postgres",
            jwt_secret_key="valid-random-secret-string-over-32-chars",
            cors_origins="https://nutriscan.app, https://admin.nutriscan.app",
            trusted_proxies="*",
            _env_file=None,
        )
        self.assertEqual(cfg.cors_origins, ["https://nutriscan.app", "https://admin.nutriscan.app"])
        self.assertEqual(cfg.trusted_proxies, ["*"])
        self.assertIn(":5432/", cfg.normalized_alembic_database_url)
        self.assertIn(":6543/", cfg.normalized_database_url)

    def test_safe_database_summary_never_exposes_credentials(self) -> None:
        summary = safe_database_summary(
            "postgresql://my_db_user:UltraSecretPass99@aws-0-ap-south-1.pooler.supabase.com:6543/postgres?sslmode=require"
        )
        serialized = json.dumps(summary)
        self.assertNotIn("my_db_user", serialized)
        self.assertNotIn("UltraSecretPass99", serialized)
        self.assertEqual(summary["host"], "aws-0-ap-south-1.pooler.supabase.com")
        self.assertEqual(summary["port"], 6543)
        self.assertTrue(summary["pooler"])
        self.assertFalse(summary["local"])

    def test_health_readiness_security_headers_and_sanitized_errors(self) -> None:
        status_code, headers, raw = asyncio.run(_call_asgi("GET", "/health"))
        self.assertEqual(status_code, 200)
        self.assertEqual(json.loads(raw)["status"], "ok")
        self.assertEqual(headers.get("x-content-type-options"), "nosniff")
        self.assertEqual(headers.get("x-frame-options"), "DENY")
        self.assertEqual(headers.get("referrer-policy"), "no-referrer")

        with patch("app.main.check_database_connection", return_value=(True, None)):
            r_status, _, r_raw = asyncio.run(_call_asgi("GET", "/health/ready"))
            self.assertEqual(r_status, 200)
            self.assertEqual(json.loads(r_raw)["database"], "ok")

        with patch("app.main.check_database_connection", return_value=(False, "OperationalError")):
            u_status, _, u_raw = asyncio.run(_call_asgi("GET", "/health/ready"))
            self.assertEqual(u_status, 503)
            self.assertEqual(json.loads(u_raw)["status"], "unavailable")

        dummy_req = Request({"type": "http", "method": "GET", "path": "/", "headers": []})
        err_resp = asyncio.run(
            unhandled_exception_handler(dummy_req, RuntimeError("postgresql://secret_leak"))
        )
        self.assertEqual(err_resp.status_code, 500)
        self.assertNotIn("secret_leak", err_resp.body.decode("utf-8"))
        self.assertEqual(json.loads(err_resp.body.decode("utf-8"))["detail"], "Internal server error")

    def test_deployment_artifacts_exist_without_live_secrets(self) -> None:
        dockerfile = (BACKEND_ROOT / "Dockerfile").read_text(encoding="utf-8")
        self.assertIn("gunicorn", dockerfile)
        self.assertIn("UvicornWorker", dockerfile)
        self.assertIn("USER appuser", dockerfile)
        self.assertIn("/health", dockerfile)

        env_example = (BACKEND_ROOT / ".env.example").read_text(encoding="utf-8")
        self.assertIn("DATABASE_URL=", env_example)
        self.assertIn("ALEMBIC_DATABASE_URL=", env_example)
        self.assertIn("JWT_SECRET_KEY=your_generate", env_example)
        self.assertIn("GEMINI_API_KEY=your_gemini", env_example)
        self.assertNotIn("AIza", env_example)

        render_yaml = (REPO_ROOT / "render.yaml").read_text(encoding="utf-8")
        self.assertIn("healthCheckPath: /health/ready", render_yaml)
        self.assertIn("runtime: docker", render_yaml)
        self.assertIn("ENVIRONMENT", render_yaml)

        guide = (REPO_ROOT / "DEPLOYMENT.md").read_text(encoding="utf-8")
        self.assertIn("## Step 1:", guide)
        self.assertIn("## Step 10:", guide)
        self.assertIn("--dart-define=NUTRISCAN_API_URL=", guide)
