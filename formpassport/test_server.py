import unittest

from fastapi import HTTPException

from .server import PROFILES, resolve_public_host, validate_target, value_for_field, variants


class FormPassportUnitTests(unittest.TestCase):
    def test_detects_email_by_type(self):
        kind, value = value_for_field({"type": "email"}, PROFILES["YE"])
        self.assertEqual(kind, "email")
        self.assertEqual(value, PROFILES["YE"]["email"])

    def test_detects_phone_by_autocomplete(self):
        field = {"type": "tel", "autocomplete": "tel"}
        kind, value = value_for_field(field, PROFILES["SA"])
        self.assertEqual(kind, "phone")
        self.assertEqual(value, PROFILES["SA"]["phone"])

    def test_detects_arabic_address_field(self):
        field = {"name": "shipping_address", "type": "text"}
        kind, value = value_for_field(field, PROFILES["YE"])
        self.assertEqual(kind, "address")
        self.assertEqual(value, PROFILES["YE"]["address"])

    def test_name_variants_cover_edge_cases(self):
        cases = variants("name", PROFILES["GB"]["name"], PROFILES["GB"])
        labels = [label for label, _ in cases]
        self.assertIn("اسم من كلمة واحدة", labels)
        self.assertIn("اسم عربي", labels)
        self.assertIn("اسم طويل", labels)
        self.assertIn("أحرف خاصة", labels)

    def test_address_multiline_variant_contains_real_newlines(self):
        cases = variants("address", PROFILES["YE"]["address"], PROFILES["YE"])
        multiline = dict(cases)["عنوان متعدد الأسطر"]
        self.assertEqual(multiline.splitlines(), ["Building 12", "Street 4", "District 9"])

    def test_rejects_unsupported_url_scheme(self):
        with self.assertRaises(HTTPException):
            validate_target("file:///etc/passwd")

    def test_rejects_url_credentials(self):
        with self.assertRaises(HTTPException):
            validate_target("https://user:pass@example.com")

    def test_rejects_loopback_destination(self):
        with self.assertRaises(ValueError):
            resolve_public_host("127.0.0.1", 80)

    def test_rejects_nonstandard_port(self):
        with self.assertRaises(ValueError):
            resolve_public_host("example.com", 8080)


if __name__ == "__main__":
    unittest.main()
