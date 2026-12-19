import unittest
from unittest.mock import patch

from url_safety import is_safe_public_url, safe_public_get


class PublicUrlSafetyTests(unittest.TestCase):
    def test_rejects_non_http_schemes_and_credentials(self):
        for url in (
            "file:///etc/passwd",
            "ftp://example.com/file",
            "http://user:pass@example.com/",
            "javascript:alert(1)",
        ):
            with self.subTest(url=url):
                self.assertFalse(is_safe_public_url(url))

    def test_rejects_local_and_private_ip_addresses(self):
        for url in (
            "http://localhost/",
            "http://127.0.0.1/",
            "http://10.0.0.8/",
            "http://172.16.0.1/",
            "http://192.168.1.1/",
            "http://169.254.169.254/",
            "http://[::1]/",
            "http://service.internal/",
        ):
            with self.subTest(url=url):
                self.assertFalse(is_safe_public_url(url))

    def test_accepts_public_ip(self):
        self.assertTrue(is_safe_public_url("https://8.8.8.8/dns-query"))

    @patch("url_safety.socket.getaddrinfo")
    def test_accepts_hostname_only_when_all_dns_answers_are_public(self, getaddrinfo):
        getaddrinfo.return_value = [
            (2, 1, 6, "", ("93.184.216.34", 443))
        ]
        self.assertTrue(is_safe_public_url("https://example.com/"))

        getaddrinfo.return_value.append((2, 1, 6, "", ("10.0.0.5", 443)))
        self.assertFalse(is_safe_public_url("https://example.com/"))

    @patch("url_safety.socket.getaddrinfo", side_effect=OSError("DNS unavailable"))
    def test_rejects_unresolvable_hostname(self, _getaddrinfo):
        self.assertFalse(is_safe_public_url("https://example.com/"))

    @patch("url_safety.requests.get")
    def test_blocks_redirect_to_private_address(self, get):
        response = type("Response", (), {
            "status_code": 302,
            "headers": {"Location": "http://127.0.0.1/admin"},
        })()
        get.return_value = response
        with patch("url_safety.socket.getaddrinfo", return_value=[
            (2, 1, 6, "", ("93.184.216.34", 443))
        ]):
            with self.assertRaises(ValueError):
                safe_public_get("https://example.com/")
        get.assert_called_once()

    @patch("url_safety.requests.get")
    @patch("url_safety.socket.getaddrinfo")
    def test_follows_public_redirects_manually(self, getaddrinfo, get):
        getaddrinfo.return_value = [(2, 1, 6, "", ("93.184.216.34", 443))]
        first = type("Response", (), {
            "status_code": 302,
            "headers": {"Location": "https://www.example.com/page"},
        })()
        final = type("Response", (), {"status_code": 200, "headers": {}})()
        get.side_effect = [first, final]
        result = safe_public_get("https://example.com/")
        self.assertIs(result, final)
        self.assertEqual(get.call_count, 2)
        self.assertFalse(get.call_args_list[0].kwargs["allow_redirects"])


if __name__ == "__main__":
    unittest.main()
