import hmac
import unittest
from unittest.mock import patch

from verification import verify_webhook


class VerificationTests(unittest.TestCase):
    secret = b"fixture-only"
    body = b'{"id": 42}\n'

    def setUp(self):
        digest = hmac.digest(self.secret, b"1700000000." + self.body, "sha256")
        self.headers = {"X-Timestamp": "1700000000", "X-Signature-256": "sha256=" + digest.hex()}

    def check(self, now=1700000000, **options):
        return verify_webhook(self.body, self.headers, self.secret, now=now, **options)

    def test_size_limit_is_inclusive_and_precedes_hashing(self):
        self.assertTrue(self.check(max_body_bytes=len(self.body)))
        with patch("verification.hmac.new") as mac:
            self.assertFalse(self.check(max_body_bytes=len(self.body) - 1))
            self.assertFalse(self.check(max_body_bytes=0))
            mac.assert_not_called()

    def test_invalid_size_limit(self):
        for limit in (-1, False, 1.5, "10"):
            with self.subTest(limit=limit), self.assertRaises(ValueError):
                self.check(max_body_bytes=limit)

    def test_raw_bytes_and_secret(self):
        self.assertTrue(self.check())
        self.assertFalse(verify_webhook(self.body, self.headers, b"wrong", now=1700000000))
        self.body = self.body.rstrip()
        self.assertFalse(self.check())

    def test_skew_boundaries(self):
        self.assertTrue(self.check(1700000300))
        self.assertFalse(self.check(1700000301))
        self.assertFalse(self.check(1699999699))
        self.assertFalse(self.check(1700000006, tolerance=5))

    def test_timestamp_cannot_be_refreshed(self):
        self.headers["X-Timestamp"] = "1700001000"
        self.assertFalse(self.check(1700001000))

    def test_ambiguous_and_malformed_headers(self):
        original = self.headers.copy()
        self.headers = {k.lower(): v for k, v in original.items()}
        self.assertTrue(self.check())
        self.headers.update(original)
        self.assertFalse(self.check())
        for key in original:
            self.headers = original.copy()
            del self.headers[key]
            self.assertFalse(self.check())
            for value in ("", "bad", None, " 1700000000", "sha256=" + "x" * 64):
                self.headers[key] = value
                self.assertFalse(self.check())
