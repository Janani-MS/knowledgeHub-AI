import unittest
from types import SimpleNamespace
from unittest.mock import patch
from uuid import uuid4

from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient
from jwt.exceptions import PyJWKClientError

from app import auth


class SupabaseAuthTests(unittest.TestCase):
    def setUp(self) -> None:
        self.app = FastAPI()

        @self.app.get("/private")
        def private_route(user_id: str = Depends(auth.get_current_user_id)) -> dict[str, str]:
            return {"user_id": user_id}

        self.client = TestClient(self.app)
        self.user_id = str(uuid4())

    def test_jwks_endpoint_uses_supabase_url(self) -> None:
        self.assertTrue(auth.jwks_client.uri.endswith("/auth/v1/.well-known/jwks.json"))

    def test_missing_bearer_token_returns_401(self) -> None:
        response = self.client.get("/private")
        self.assertEqual(response.status_code, 401)
        self.assertEqual(response.headers["www-authenticate"], "Bearer")
        self.assertNotIn("token", response.text.lower())

    def test_valid_es256_token_returns_canonical_user_uuid(self) -> None:
        key = object()
        with (
            patch.object(
                auth.jwks_client,
                "get_signing_key_from_jwt",
                return_value=SimpleNamespace(key=key),
            ) as get_key,
            patch.object(auth.jwt, "decode", return_value={"sub": self.user_id}) as decode,
        ):
            response = self.client.get(
                "/private", headers={"Authorization": "Bearer test-token"}
            )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"user_id": self.user_id})
        get_key.assert_called_once_with("test-token")
        decode.assert_called_once_with(
            "test-token",
            key,
            algorithms=["ES256"],
            audience="authenticated",
            issuer=auth.issuer,
            options={"require": ["exp", "iss", "sub", "aud"]},
        )

    def test_decoder_configuration_requires_all_four_claims(self) -> None:
        with (
            patch.object(
                auth.jwks_client,
                "get_signing_key_from_jwt",
                return_value=SimpleNamespace(key=object()),
            ),
            patch.object(auth.jwt, "decode", return_value={"sub": self.user_id}) as decode,
        ):
            response = self.client.get(
                "/private", headers={"Authorization": "Bearer test-token"}
            )

        self.assertEqual(response.status_code, 200)
        options = decode.call_args.kwargs["options"]
        self.assertCountEqual(options["require"], ["exp", "iss", "sub", "aud"])

    def test_invalid_or_expired_token_returns_401(self) -> None:
        for error in (
            auth.jwt.InvalidSignatureError("invalid"),
            auth.jwt.ExpiredSignatureError("expired"),
            auth.jwt.InvalidIssuerError("issuer"),
        ):
            with self.subTest(error=type(error).__name__), patch.object(
                auth.jwks_client,
                "get_signing_key_from_jwt",
                return_value=SimpleNamespace(key=object()),
            ), patch.object(auth.jwt, "decode", side_effect=error):
                response = self.client.get(
                    "/private", headers={"Authorization": "Bearer private-token"}
                )
            self.assertEqual(response.status_code, 401)
            self.assertNotIn("private-token", response.text)

    def test_jwks_failure_returns_401_without_logging_token(self) -> None:
        with patch.object(
            auth.jwks_client,
            "get_signing_key_from_jwt",
            side_effect=PyJWKClientError("lookup failed"),
        ):
            response = self.client.get(
                "/private", headers={"Authorization": "Bearer private-token"}
            )
        self.assertEqual(response.status_code, 401)
        self.assertNotIn("private-token", response.text)

    def test_invalid_subject_returns_401(self) -> None:
        for subject in (None, 42, "not-a-uuid"):
            with self.subTest(subject=subject), patch.object(
                auth.jwks_client,
                "get_signing_key_from_jwt",
                return_value=SimpleNamespace(key=object()),
            ), patch.object(auth.jwt, "decode", return_value={"sub": subject}):
                response = self.client.get(
                    "/private", headers={"Authorization": "Bearer token"}
                )
            self.assertEqual(response.status_code, 401)


if __name__ == "__main__":
    unittest.main()
