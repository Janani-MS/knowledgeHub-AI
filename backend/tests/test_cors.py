import os
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

with patch.dict(
    os.environ,
    {
        "SUPABASE_URL": "https://example.supabase.co",
        "SUPABASE_SECRET_KEY": "test-key",
        "GEMINI_API_KEY": "test-key",
        "FRONTEND_ORIGINS": (
            "http://localhost:5173, https://knowledgehub-test.vercel.app"
        ),
    },
):
    from app.main import app


class CorsMiddlewareTests(unittest.TestCase):
    def setUp(self) -> None:
        self.client = TestClient(app)

    def test_allowed_origin_preflight_succeeds_with_required_headers(self) -> None:
        response = self.client.options(
            "/documents?limit=50",
            headers={
                "Origin": "http://localhost:5173",
                "Access-Control-Request-Method": "GET",
                "Access-Control-Request-Headers": "authorization,content-type",
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.headers["access-control-allow-origin"],
            "http://localhost:5173",
        )
        self.assertEqual(
            {
                method.strip()
                for method in response.headers["access-control-allow-methods"].split(",")
            },
            {"GET", "POST", "DELETE", "OPTIONS"},
        )
        allowed_headers = response.headers["access-control-allow-headers"].lower()
        self.assertIn("authorization", allowed_headers)
        self.assertIn("content-type", allowed_headers)

    def test_configured_additional_frontend_origin_is_allowed(self) -> None:
        response = self.client.options(
            "/documents?limit=50",
            headers={
                "Origin": "https://knowledgehub-test.vercel.app",
                "Access-Control-Request-Method": "GET",
                "Access-Control-Request-Headers": "authorization,content-type",
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.headers["access-control-allow-origin"],
            "https://knowledgehub-test.vercel.app",
        )

    def test_unapproved_origin_receives_no_cors_access(self) -> None:
        response = self.client.options(
            "/documents?limit=50",
            headers={
                "Origin": "https://unapproved.example",
                "Access-Control-Request-Method": "GET",
                "Access-Control-Request-Headers": "authorization,content-type",
            },
        )

        self.assertEqual(response.status_code, 400)
        self.assertNotIn("access-control-allow-origin", response.headers)


if __name__ == "__main__":
    unittest.main()
