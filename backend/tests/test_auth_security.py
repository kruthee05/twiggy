import hashlib
import unittest

from pydantic import ValidationError

from backend.config import Settings
from backend.schemas.auth import SignupRequest
from backend.services.auth import (
    hash_password,
    password_needs_rehash,
    verify_password,
)


class AuthSecurityTests(unittest.TestCase):
    def test_password_hash_uses_unique_salted_pbkdf2_values(self):
        first = hash_password("correct horse battery staple")
        second = hash_password("correct horse battery staple")

        self.assertTrue(first.startswith("pbkdf2_sha256$"))
        self.assertNotEqual(first, second)
        self.assertTrue(verify_password("correct horse battery staple", first))
        self.assertFalse(verify_password("wrong password", first))
        self.assertFalse(password_needs_rehash(first))

    def test_legacy_fixed_salt_hash_can_be_verified_and_upgraded(self):
        password = "legacy-password"
        legacy_hash = hashlib.sha256(
            ("twiggy_genie_salt_2026_" + password).encode("utf-8")
        ).hexdigest()

        self.assertTrue(verify_password(password, legacy_hash))
        self.assertFalse(verify_password("not-the-password", legacy_hash))
        self.assertTrue(password_needs_rehash(legacy_hash))

    def test_signup_rejects_short_passwords(self):
        with self.assertRaises(ValidationError):
            SignupRequest(name="Test", email="test@example.com", password="short")

    def test_jwt_secret_must_be_at_least_32_characters(self):
        with self.assertRaises(ValidationError):
            Settings(JWT_SECRET="too-short")


if __name__ == "__main__":
    unittest.main()
