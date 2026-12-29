"""Tests for Linux portable crypto, Cloudflare gateway auth, /healthz, and proxy cookies."""
from __future__ import annotations

import atexit
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

# Isolate test DB and data directory BEFORE importing app (matches test_app.py).
_TMP = tempfile.TemporaryDirectory()
atexit.register(_TMP.cleanup)
os.environ.setdefault("BINHTAN_DATA", _TMP.name)
os.environ.setdefault("BVBT_MONGO_DB", "binhtan_ai_test")
if os.environ["BVBT_MONGO_DB"] == "binhtan_ai_test":
    from pymongo import MongoClient as _MC
    _mc = _MC(os.environ.get("BVBT_MONGO_URL") or "mongodb://127.0.0.1:27017")
    _mc.drop_database("binhtan_ai_test")
    _mc.close()

from fastapi.testclient import TestClient
from pymongo import MongoClient

import access
import claude_store as store
import knowledge as k
import lean_runtime
from app import app


class CloudGatewayTests(unittest.TestCase):
    def test_portable_aesgcm_roundtrip_and_tamper_rejection(self):
        with tempfile.TemporaryDirectory() as td, patch.dict(
            os.environ,
            {
                "BVBT_FORCE_PORTABLE_CRYPTO": "1",
                "BINHTAN_DATA": td,
            },
            clear=False,
        ):
            os.environ.pop("BVBT_DATA_KEY", None)
            secret_text = "Nội dung nội bộ Bệnh viện Đa khoa Bình Tân — mật 123."
            blob = access.protect(secret_text)
            self.assertIsInstance(blob, bytes)
            self.assertTrue(blob.startswith(b"BTGCM1"))
            self.assertEqual(access.reveal(blob), secret_text)
            # Key file created once and reused
            self.assertTrue((Path(td) / ".data-key").is_file())
            # Tampering must raise
            tampered = blob[:-1] + bytes([blob[-1] ^ 0xFF])
            with self.assertRaises(Exception):
                access.reveal(tampered)

        # Also test explicit BVBT_DATA_KEY derivation
        with patch.dict(
            os.environ,
            {
                "BVBT_FORCE_PORTABLE_CRYPTO": "1",
                "BVBT_DATA_KEY": "explicit-cloud-data-key-material",
            },
            clear=False,
        ):
            blob2 = access.protect(b"hello-vietnam")
            self.assertTrue(blob2.startswith(b"BTGCM1"))
            self.assertEqual(access.reveal(blob2), "hello-vietnam")

    def test_gateway_secret_and_public_origin_enforcement(self):
        worker_origin = "https://binhtan-ai.christina-web.workers.dev"
        with patch.dict(
            os.environ,
            {
                "BVBT_GATEWAY_SECRET": "test-gw-secret-999",
                "BVBT_PUBLIC_ORIGINS": worker_origin,
                "BVBT_TRUST_PROXY": "1",
            },
            clear=False,
        ):
            client = TestClient(app)
            # /healthz remains accessible without gateway secret
            hz = client.get("/healthz")
            self.assertEqual(hz.status_code, 200)
            body = hz.json()
            self.assertTrue(body["ok"])
            self.assertTrue(body["mongo"])
            self.assertTrue(body["rattle"])

            # Direct access to /api/chat without gateway secret is blocked
            blocked = client.post(
                "/api/chat",
                headers={"X-BT": "1", "Origin": worker_origin},
                json={"q": "BHYT là gì?"},
            )
            self.assertEqual(blocked.status_code, 403)

            # Wrong gateway secret is blocked
            wrong = client.post(
                "/api/chat",
                headers={"X-BT": "1", "Origin": worker_origin, "X-BT-Gateway-Key": "wrong"},
                json={"q": "BHYT là gì?"},
            )
            self.assertEqual(wrong.status_code, 403)

            # Wrong Origin is blocked even with valid gateway secret
            bad_origin = client.post(
                "/api/chat",
                headers={
                    "X-BT": "1",
                    "Origin": "https://evil.example.com",
                    "X-BT-Gateway-Key": "test-gw-secret-999",
                },
                json={"q": "BHYT là gì?"},
            )
            self.assertEqual(bad_origin.status_code, 403)

            # Valid gateway secret + allowed Worker Origin succeeds
            ok = client.post(
                "/api/chat",
                headers={
                    "X-BT": "1",
                    "Origin": worker_origin,
                    "X-BT-Gateway-Key": "test-gw-secret-999",
                },
                json={"q": "BHYT là gì?"},
            )
            self.assertEqual(ok.status_code, 200)
            self.assertEqual(ok.json().get("rattle", {}).get("verdict"), "pass")

    def test_healthz_reports_mongo_lean_gemini_rattle(self):
        lean_runtime.lean_check(refresh=False)
        client = TestClient(app)
        resp = client.get("/healthz")
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertTrue(data["ok"])
        self.assertTrue(data["mongo"])
        self.assertTrue(data["leanVerified"])
        self.assertTrue(data["rattle"])
        self.assertIn("geminiConfigured", data)
        self.assertIn("geminiModel", data)

    def test_env_admin_password_seed_and_secure_proxy_cookie(self):
        test_db_name = "binhtan_ai_cloud_seed_test"
        mongo_url = os.environ.get("BVBT_MONGO_URL") or "mongodb://127.0.0.1:27017"
        mc = MongoClient(mongo_url)
        mc.drop_database(test_db_name)
        env_admin_pw = "CloudAdminPass#2026"
        try:
            with tempfile.TemporaryDirectory() as td, patch.dict(
                os.environ,
                {
                    "BVBT_ADMIN_PASSWORD": env_admin_pw,
                    "BVBT_TRUST_PROXY": "1",
                },
                clear=False,
            ), patch.object(store, "DB_NAME", test_db_name), patch.object(
                store, "_client", None
            ), patch.object(
                k, "DATA", Path(td)
            ), patch.object(
                k, "SQLITE_LEGACY", Path(td) / "local.sqlite3"
            ):
                k.init()
                # Admin password came from env, so first-login.txt only contains staff
                first_login = (Path(td) / "first-login.txt").read_text(encoding="utf-8")
                self.assertNotIn(env_admin_pw, first_login)
                self.assertIn("staff = ", first_login)

                client = TestClient(app)
                login_res = client.post(
                    "/api/login",
                    headers={"X-BT": "1", "X-Forwarded-Proto": "https"},
                    json={"name": "admin", "pw": env_admin_pw},
                )
                self.assertEqual(login_res.status_code, 200)
                set_cookie = login_res.headers.get("set-cookie", "")
                self.assertIn("HttpOnly", set_cookie)
                self.assertIn("SameSite=strict", set_cookie)
                self.assertIn("Secure", set_cookie)

                # Logout also includes Secure flag under proxied HTTPS
                logout_res = client.post(
                    "/api/logout",
                    headers={"X-BT": "1", "X-Forwarded-Proto": "https"},
                )
                self.assertEqual(logout_res.status_code, 200)
                logout_cookie = logout_res.headers.get("set-cookie", "")
                self.assertIn("Secure", logout_cookie)
                if store._client is not None:
                    store._client.close()
        finally:
            mc.drop_database(test_db_name)
            mc.close()


if __name__ == "__main__":
    unittest.main()
