import unittest
from unittest.mock import Mock, patch

from supabase_auth import AuthSession, SupabaseAuth, SupabaseAuthError


USER_ID = "7c968b7e-17ce-4b0d-a253-d56be405b10c"


class SupabaseAuthTests(unittest.TestCase):
    @patch("supabase_auth.requests.post")
    def test_sign_in_normalizes_email_and_builds_session(self, post):
        response = Mock(ok=True)
        response.json.return_value = {
            "access_token": "access-token",
            "refresh_token": "refresh-token",
            "expires_at": 1_900_000_000,
            "user": {"id": USER_ID, "email": "owner@example.com"},
        }
        post.return_value = response

        session = SupabaseAuth(
            "https://project.supabase.co/", "anon-key"
        ).sign_in(" OWNER@EXAMPLE.COM ", "password")

        self.assertEqual(session.user_id, USER_ID)
        self.assertEqual(session.email, "owner@example.com")
        self.assertEqual(session.access_token, "access-token")
        self.assertEqual(session.refresh_token, "refresh-token")
        self.assertEqual(
            post.call_args.args[0],
            "https://project.supabase.co/auth/v1/token?grant_type=password",
        )
        self.assertEqual(post.call_args.kwargs["headers"]["apikey"], "anon-key")
        self.assertEqual(
            post.call_args.kwargs["json"],
            {"email": "owner@example.com", "password": "password"},
        )

    @patch("supabase_auth.requests.post")
    def test_signup_without_session_waits_for_email_confirmation(self, post):
        response = Mock(ok=True)
        response.json.return_value = {"id": USER_ID, "email": "owner@example.com"}
        post.return_value = response

        session = SupabaseAuth(
            "https://project.supabase.co", "anon-key"
        ).sign_up("owner@example.com", "password")

        self.assertIsNone(session)

    @patch("supabase_auth.requests.post")
    def test_refresh_renews_a_supabase_session(self, post):
        response = Mock(ok=True)
        response.json.return_value = {
            "access_token": "new-access-token",
            "refresh_token": "new-refresh-token",
            "expires_in": 3600,
            "user": {"id": USER_ID, "email": "owner@example.com"},
        }
        post.return_value = response

        session = SupabaseAuth(
            "https://project.supabase.co", "anon-key"
        ).refresh("old-refresh-token")

        self.assertEqual(session.access_token, "new-access-token")
        self.assertEqual(session.refresh_token, "new-refresh-token")
        self.assertEqual(
            post.call_args.args[0],
            "https://project.supabase.co/auth/v1/token?grant_type=refresh_token",
        )
        self.assertEqual(
            post.call_args.kwargs["json"],
            {"refresh_token": "old-refresh-token"},
        )

    @patch("supabase_auth.requests.post")
    def test_auth_error_does_not_return_a_session(self, post):
        response = Mock(ok=False)
        response.json.return_value = {"msg": "Invalid login credentials"}
        post.return_value = response

        with self.assertRaisesRegex(
            SupabaseAuthError, "Invalid login credentials"
        ):
            SupabaseAuth("https://project.supabase.co", "anon-key").sign_in(
                "owner@example.com", "wrong-password"
            )

    def test_session_state_rejects_invalid_user_id(self):
        session_state = {
            "access_token": "access-token",
            "refresh_token": "refresh-token",
            "expires_at": 1_900_000_000,
            "user_id": "not-a-uuid",
            "email": "owner@example.com",
        }

        with self.assertRaises(ValueError):
            AuthSession.from_state(session_state)
