"""Public-URL validation for outbound page reads.

Reject local, private, reserved, and non-HTTP destinations before making
outbound requests. Redirects are checked independently instead of followed
automatically.
"""
import ipaddress
import socket
from urllib.parse import urljoin, urlsplit

import requests


_REDIRECT_CODES = {301, 302, 303, 307, 308}
_BLOCKED_SUFFIXES = (
    ".localhost",
    ".local",
    ".internal",
    ".home.arpa",
    ".lan",
)


def is_safe_public_url(url):
    """Return True only for an HTTP(S) URL resolving exclusively to public IPs."""
    if not isinstance(url, str) or not url or len(url) > 2048:
        return False
    try:
        parsed = urlsplit(url.strip())
        if parsed.scheme.lower() not in {"http", "https"}:
            return False
        if parsed.username is not None or parsed.password is not None:
            return False
        host = (parsed.hostname or "").rstrip(".").lower()
        if not host or host == "localhost" or host.endswith(_BLOCKED_SUFFIXES):
            return False
        port = parsed.port or (443 if parsed.scheme.lower() == "https" else 80)
        if not 1 <= port <= 65535:
            return False
        try:
            address = ipaddress.ip_address(host)
        except ValueError:
            if "." not in host:
                return False
            records = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
            addresses = {item[4][0].split("%", 1)[0] for item in records}
            if not addresses:
                return False
            return all(ipaddress.ip_address(item).is_global for item in addresses)
        return address.is_global
    except (ValueError, OSError, socket.gaierror):
        return False


def safe_public_get(url, headers=None, timeout=7, max_redirects=4):
    """GET a public URL, validating every redirect destination before fetching."""
    current = url
    for _ in range(max_redirects + 1):
        if not is_safe_public_url(current):
            raise ValueError("يُسمح بفتح روابط HTTP/HTTPS العامة فقط؛ العنوان محلي أو خاص أو غير صالح.")
        response = requests.get(
            current,
            headers=headers,
            timeout=timeout,
            allow_redirects=False,
        )
        if response.status_code not in _REDIRECT_CODES:
            return response
        location = response.headers.get("Location")
        if not location:
            return response
        current = urljoin(current, location)
    raise ValueError("تجاوز الرابط الحد المسموح لإعادة التوجيه.")
