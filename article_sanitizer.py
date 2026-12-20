"""Small allowlist HTML sanitizer for AI-generated Blogger article markup."""
import html
import json
import re
import urllib.parse
from html.parser import HTMLParser


_ALLOWED_TAGS = {
    "a", "b", "blockquote", "br", "caption", "code", "div", "em", "figcaption",
    "figure", "h2", "h3", "h4", "hr", "i", "img", "li", "ol", "p", "pre",
    "section", "small", "span", "strong", "table", "tbody", "td", "th",
    "thead", "tr", "u", "ul",
}
_VOID_TAGS = {"br", "hr", "img"}
_DROP_CONTENT_TAGS = {"script", "style", "iframe", "object", "embed", "form", "svg", "math"}
_ALLOWED_ATTRS = {"alt", "colspan", "dir", "height", "href", "rel", "rowspan", "src", "target", "title", "width"}
_ALLOWED_STYLE = {
    "background", "background-color", "border", "border-bottom", "border-left",
    "border-radius", "border-right", "border-top", "box-shadow", "color", "display",
    "font-size", "font-weight", "line-height", "list-style", "margin", "margin-bottom",
    "margin-left", "margin-right", "margin-top", "max-width", "padding", "text-align",
    "text-decoration", "vertical-align", "width",
}
_SAFE_CSS_VALUE = re.compile(r"^[a-zA-Z0-9#(),.%\s+\-]+$")


def _safe_url(value, image=False):
    raw = str(value or "").strip()
    if not raw or any(ord(ch) < 32 for ch in raw):
        return ""
    try:
        parsed = urllib.parse.urlsplit(raw)
        allowed = {"https"} if image else {"https", "http", "mailto"}
        if parsed.scheme.lower() not in allowed:
            return ""
        if parsed.scheme.lower() in {"http", "https"}:
            if not parsed.hostname or parsed.username or parsed.password:
                return ""
            if parsed.port not in (None, 80, 443):
                return ""
        elif image:
            return ""
        return raw
    except (TypeError, ValueError):
        return ""


def safe_article_url(value, image=False):
    """Public wrapper for article URL validation."""
    return _safe_url(value, image=image)


def safe_json_script_dumps(value):
    """Serialize JSON safely inside an HTML script element."""
    return (
        json.dumps(value, ensure_ascii=False)
        .replace("&", "\\\\u0026")
        .replace("<", "\\\\u003c")
        .replace(">", "\\\\u003e")
        .replace("\\u2028", "\\\\u2028")
        .replace("\\u2029", "\\\\u2029")
    )


def _safe_style(value):
    declarations = []
    for part in str(value or "").split(";"):
        if ":" not in part:
            continue
        prop, raw = part.split(":", 1)
        prop = prop.strip().lower()
        val = raw.strip()
        low = val.lower()
        if (
            prop not in _ALLOWED_STYLE
            or not val
            or not _SAFE_CSS_VALUE.fullmatch(val)
            or any(token in low for token in ("url(", "expression", "javascript", "@import", "behavior", "binding"))
        ):
            continue
        declarations.append(f"{prop}:{val}")
    return ";".join(declarations)


class _ArticleSanitizer(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts = []
        self.drop_depth = 0
        self.stack = []

    def handle_starttag(self, tag, attrs):
        tag = tag.lower()
        if self.drop_depth:
            if tag not in _VOID_TAGS:
                self.drop_depth += 1
            return
        if tag in _DROP_CONTENT_TAGS:
            self.drop_depth = 1
            return
        if tag not in _ALLOWED_TAGS:
            return
        safe_attrs = []
        values = dict(attrs)
        for key, value in attrs:
            key = (key or "").lower()
            value = str(value or "")
            if key == "style":
                style = _safe_style(value)
                if style:
                    safe_attrs.append(("style", style))
                continue
            if key not in _ALLOWED_ATTRS:
                continue
            if key == "dir" and value.lower() not in {"rtl", "ltr", "auto"}:
                continue
            if key == "href":
                value = _safe_url(value, image=False)
                if not value:
                    continue
            if key == "src":
                value = _safe_url(value, image=True)
                if not value:
                    continue
            if key in {"width", "height", "colspan", "rowspan"} and not re.fullmatch(r"\d{1,4}", value):
                continue
            if key in {"alt", "title"}:
                value = value[:300]
            safe_attrs.append((key, value))
        if tag == "a" and values.get("target") == "_blank":
            safe_attrs = [(k, v) for k, v in safe_attrs if k != "rel"]
            safe_attrs.append(("rel", "noopener noreferrer"))
        attrs_text = "".join(f' {k}="{html.escape(v, quote=True)}"' for k, v in safe_attrs)
        self.parts.append(f"<{tag}{attrs_text}>")
        if tag not in _VOID_TAGS:
            self.stack.append(tag)

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if tag.lower() not in _VOID_TAGS:
            self.handle_endtag(tag)

    def handle_endtag(self, tag):
        tag = tag.lower()
        if self.drop_depth:
            self.drop_depth -= 1
            return
        if tag not in _ALLOWED_TAGS or tag in _VOID_TAGS:
            return
        if tag in self.stack:
            while self.stack:
                current = self.stack.pop()
                self.parts.append(f"</{current}>")
                if current == tag:
                    break

    def handle_data(self, data):
        if not self.drop_depth:
            self.parts.append(html.escape(data, quote=False))

    def handle_entityref(self, name):
        if not self.drop_depth:
            self.parts.append(f"&amp;{html.escape(name)};")

    def handle_charref(self, name):
        if not self.drop_depth:
            self.parts.append(f"&#{html.escape(name)};")

    def handle_comment(self, data):
        return

    def finish(self):
        while self.stack:
            self.parts.append(f"</{self.stack.pop()}>")
        return "".join(self.parts)


def sanitize_article_html(content):
    parser = _ArticleSanitizer()
    parser.feed(str(content or ""))
    parser.close()
    return parser.finish()
