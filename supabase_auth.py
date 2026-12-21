from dataclasses import asdict, dataclass
import math
import time
import uuid

import requests


class SupabaseAuthError(RuntimeError):
    pass


@dataclass(frozen=True)
class AuthSession:
    access_token: str
    refresh_token: str
    expires_at: float
    user_id: str
    email: str

    def to_state(self) -> dict[str, str | float]:
        return asdict(self)

    @classmethod
    def from_state(cls, value: object) -> "AuthSession":
        if not isinstance(value, dict):
            raise ValueError("Invalid saved authentication session.")
        try:
            session = cls(
                access_token=str(value["access_token"]),
                refresh_token=str(value["refresh_token"]),
                expires_at=float(value["expires_at"]),
                user_id=str(uuid.UUID(str(value["user_id"]))),
                email=str(value["email"]).strip().casefold(),
            )
        except (KeyError, TypeError, ValueError) as error:
            raise ValueError("Invalid saved authentication session.") from error
        if (
            not session.access_token
            or not session.refresh_token
            or not session.email
            or not math.isfinite(session.expires_at)
        ):
            raise ValueError("Invalid saved authentication session.")
        return session


class SupabaseAuth:
    def __init__(self, project_url: str, api_key: str):
        self.project_url = project_url.rstrip("/")
        self.api_key = api_key

    def sign_up(self, email: str, password: str) -> AuthSession | None:
        payload = self._request(
            "/auth/v1/signup",
            {"email": email.strip().casefold(), "password": password},
        )
        return self._session_from_payload(payload)

    def sign_in(self, email: str, password: str) -> AuthSession:
        payload = self._request(
            "/auth/v1/token?grant_type=password",
            {"email": email.strip().casefold(), "password": password},
        )
        session = self._session_from_payload(payload)
        if session is None:
            raise SupabaseAuthError("Supabase Auth did not return a sign-in session.")
        return session

    def refresh(self, refresh_token: str) -> AuthSession:
        payload = self._request(
            "/auth/v1/token?grant_type=refresh_token",
            {"refresh_token": refresh_token},
        )
        session = self._session_from_payload(payload)
        if session is None:
            raise SupabaseAuthError("Your sign-in expired. Please sign in again.")
        return session

    def _request(self, path: str, payload: dict[str, str]) -> dict:
        try:
            response = requests.post(
                f"{self.project_url}{path}",
                headers={
                    "apikey": self.api_key,
                    "Content-Type": "application/json",
                },
                json=payload,
                timeout=15,
            )
        except requests.RequestException as error:
            raise SupabaseAuthError(
                "Could not reach Supabase Auth. Check the project URL and try again."
            ) from error

        try:
            body = response.json()
        except ValueError as error:
            raise SupabaseAuthError(
                "Supabase Auth returned an invalid response."
            ) from error
        if not isinstance(body, dict):
            raise SupabaseAuthError("Supabase Auth returned an invalid response.")

        if not response.ok:
            message = (
                body.get("msg")
                or body.get("message")
                or body.get("error_description")
            )
            if not isinstance(message, str) or not message.strip():
                message = "Supabase Auth rejected the request."
            raise SupabaseAuthError(message.strip()[:240])
        return body

    @staticmethod
    def _session_from_payload(payload: dict) -> AuthSession | None:
        access_token = payload.get("access_token")
        refresh_token = payload.get("refresh_token")
        user = payload.get("user")
        if not access_token or not refresh_token:
            return None
        if not isinstance(user, dict):
            raise SupabaseAuthError("Supabase Auth returned an invalid user.")

        try:
            user_id = str(uuid.UUID(str(user["id"])))
            expires_at_value = payload.get("expires_at")
            if expires_at_value is None:
                expires_at_value = time.time() + float(payload["expires_in"])
            expires_at = float(expires_at_value)
        except (KeyError, TypeError, ValueError) as error:
            raise SupabaseAuthError(
                "Supabase Auth returned an incomplete sign-in session."
            ) from error

        email = str(user.get("email", "")).strip().casefold()
        if not email:
            raise SupabaseAuthError("Supabase Auth returned a user without an email.")

        return AuthSession(
            access_token=str(access_token),
            refresh_token=str(refresh_token),
            expires_at=expires_at,
            user_id=user_id,
            email=email,
        )
