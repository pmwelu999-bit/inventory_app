import json
import unittest
from unittest.mock import MagicMock, patch

from db import get_connection


USER_ID = "7c968b7e-17ce-4b0d-a253-d56be405b10c"


class DatabaseIsolationTests(unittest.TestCase):
    @patch("db.get_database_url", return_value="postgresql://test")
    @patch("db.psycopg.connect")
    def test_connection_sets_authenticated_role_and_user_claims(
        self, connect, _get_database_url
    ):
        connection = MagicMock()
        connection_context = MagicMock()
        connection_context.__enter__.return_value = connection
        connect.return_value = connection_context

        with get_connection(USER_ID) as actual_connection:
            self.assertIs(actual_connection, connection)

        self.assertEqual(
            connection.execute.call_args_list[0].args[0],
            "SET LOCAL ROLE authenticated",
        )
        claim_query, claim_values = connection.execute.call_args_list[1].args
        self.assertIn("request.jwt.claim.sub", claim_query)
        self.assertEqual(claim_values[0], USER_ID)
        self.assertEqual(json.loads(claim_values[1]), {
            "sub": USER_ID,
            "role": "authenticated",
        })

    @patch("db.psycopg.connect")
    def test_invalid_user_id_never_opens_database_connection(self, connect):
        with self.assertRaises(ValueError):
            with get_connection("not-a-user-id"):
                pass

        connect.assert_not_called()
