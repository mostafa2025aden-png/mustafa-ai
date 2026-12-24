"""Read-only SEO description suggestions and Blogger theme XML checks.

These helpers never write to Blogger or change a live theme.
"""
from __future__ import annotations

from html import unescape
from html.parser import HTMLParser
import re
import xml.etree.ElementTree as ET


class _VisibleText(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self._hidden = 0

    def handle_starttag(self, tag: str, attrs) -> None:
        if tag.lower() in {"script", "style", "noscript", "svg"}:
            self._hidden += 1

    def handle_endtag(self, tag: str) -> None:
        if tag.lower() in {"script", "style", "noscript", "svg"} and self._hidden:
            self._hidden -= 1

    def handle_data(self, data: str) -> None:
        if not self._hidden and data:
            self.parts.append(data)


def visible_text(content: str) -> str:
    parser = _VisibleText()
    parser.feed(content or "")
    parser.close()
    return re.sub(r"\s+", " ", unescape(" ".join(parser.parts))).strip()


def _clip(text: str, limit: int) -> str:
    text = re.sub(r"\s+", " ", text).strip()
    if len(text) <= limit:
        return text
    candidate = text[: limit + 1]
    boundary = candidate.rfind(" ")
    if boundary >= max(30, int(limit * 0.65)):
        candidate = candidate[:boundary]
    else:
        candidate = candidate[:limit]
    return candidate.rstrip(" ,،؛:.-") + "…"


def suggest_description(title: str, content: str, max_length: int = 155) -> str:
    """Create a factual excerpt suggestion; it does not save it to Blogger."""
    if not isinstance(max_length, int) or not 80 <= max_length <= 160:
        raise ValueError("max_length must be between 80 and 160 characters.")
    text = visible_text(content)
    if not text:
        return _clip((title or "").strip(), max_length)
    # Prefer the opening passage; avoid duplicating the title when it is repeated verbatim.
    if title and text.casefold().startswith(title.strip().casefold()):
        text = text[len(title.strip()):].lstrip(" :-–—،.")
    if not text:
        text = visible_text(content)
    # Keep up to two opening sentences when they fit, otherwise clip cleanly.
    sentences = re.split(r"(?<=[.!?؟])\s+", text)
    candidate = " ".join(sentences[:2]).strip()
    if len(candidate) < 70 and len(sentences) > 2:
        candidate = " ".join(sentences[:3]).strip()
    if len(candidate) < 70 and title:
        candidate = f"{title.strip()}: {candidate}"
    return _clip(candidate or text, max_length)


def inspect_theme_xml(theme_xml: str) -> dict:
    """Check XML well-formedness and common SEO/accessibility template patterns."""
    if not isinstance(theme_xml, str) or not theme_xml.strip():
        raise ValueError("theme_xml must be a non-empty XML string.")
    try:
        root = ET.fromstring(theme_xml)
    except ET.ParseError as exc:
        return {
            "valid_xml": False,
            "parse_error": str(exc)[:240],
            "checks": [],
            "note": "Syntax validation only; this does not upload or apply a Blogger theme.",
        }

    metas = []
    for element in root.iter():
        if element.tag.rsplit("}", 1)[-1].lower() == "meta":
            attrs = {key.rsplit("}", 1)[-1].lower(): value for key, value in element.attrib.items()}
            if attrs.get("name", "").lower() == "description":
                metas.append(attrs)

    descriptions = [
        item for item in metas
        if item.get("content") or item.get("expr:content")
    ]
    dynamic = any(
        any(token in (item.get("expr:content") or item.get("content") or "")
            for token in ("data:view.description", "data:blog.metaDescription"))
        for item in descriptions
    )
    viewport = [
        item for item in (
            {key.rsplit("}", 1)[-1].lower(): value for key, value in element.attrib.items()}
            for element in root.iter()
            if element.tag.rsplit("}", 1)[-1].lower() == "meta"
        )
        if item.get("name", "").lower() == "viewport"
    ]
    viewport_text = " ".join(item.get("content", "") for item in viewport).lower()
    blocks_zoom = bool(re.search(r"(?:user-scalable\s*=\s*no|maximum-scale\s*=\s*1(?:\.0+)?)", viewport_text))
    return {
        "valid_xml": True,
        "description_meta_tags": len(descriptions),
        "dynamic_description_detected": dynamic,
        "viewport_meta_tags": len(viewport),
        "viewport_blocks_zoom": blocks_zoom,
        "checks": [
            {"check": "dynamic_page_description", "passed": dynamic,
             "detail": "A Blogger dynamic description binding was found." if dynamic else
             "No data:view.description or data:blog.metaDescription binding was detected."},
            {"check": "mobile_zoom", "passed": not blocks_zoom,
             "detail": "Viewport allows user zoom." if not blocks_zoom else
             "Viewport appears to disable or restrict user zoom."},
        ],
        "note": "XML well-formedness and static pattern checks only. This does not prove Blogger will accept the theme, and it does not upload or apply it.",
    }
