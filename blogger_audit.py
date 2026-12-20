import os
import re
import requests
from html.parser import HTMLParser


class _BlogAuditHTMLParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts = []
        self.h2 = 0
        self.images = 0
        self.images_without_alt = 0
        self._skip = 0

    def handle_starttag(self, tag, attrs):
        tag = tag.lower()
        attrs = dict(attrs or [])
        if tag in ("script", "style"):
            self._skip += 1
        if tag == "h2":
            self.h2 += 1
        if tag == "img":
            self.images += 1
            if not (attrs.get("alt") or "").strip():
                self.images_without_alt += 1

    def handle_endtag(self, tag):
        if tag.lower() in ("script", "style") and self._skip:
            self._skip -= 1

    def handle_data(self, data):
        if data and not self._skip:
            self.parts.append(data)


def analyze_blogger_posts(posts):
    posts = list(posts or [])
    issues = {
        "عنوان مفقود": [], "عنوان قصير أو طويل": [],
        "محتوى أقل من 300 كلمة": [], "بدون تصنيفات": [],
        "بدون عنوان فرعي H2": [], "بدون صور": [],
        "صور بلا نص بديل ALT": [],
    }
    titles = {}
    total_words = 0
    for post in posts:
        title = str(post.get("title") or "").strip()
        display = title or f"مقال بلا عنوان (ID: {post.get('id', 'غير معروف')})"
        if not title:
            issues["عنوان مفقود"].append(display)
        elif len(title) < 25 or len(title) > 70:
            issues["عنوان قصير أو طويل"].append(display)
        normalized = re.sub(r"\s+", " ", title).casefold()
        if normalized:
            titles.setdefault(normalized, []).append(display)
        parser = _BlogAuditHTMLParser()
        try:
            parser.feed(str(post.get("content") or ""))
            parser.close()
        except Exception:
            pass
        words = len(re.findall(r"\w+", " ".join(parser.parts), flags=re.UNICODE))
        total_words += words
        if words < 300:
            issues["محتوى أقل من 300 كلمة"].append(f"{display} ({words} كلمة)")
        if not (post.get("labels") or []):
            issues["بدون تصنيفات"].append(display)
        if not parser.h2:
            issues["بدون عنوان فرعي H2"].append(display)
        if not parser.images:
            issues["بدون صور"].append(display)
        elif parser.images_without_alt:
            issues["صور بلا نص بديل ALT"].append(f"{display} ({parser.images_without_alt} صورة)")
    duplicates = [v for v in titles.values() if len(v) > 1]
    return {"total": len(posts), "total_words": total_words,
            "average_words": round(total_words / len(posts)) if posts else 0,
            "duplicates": duplicates, "issues": issues}


def format_blogger_audit_report(posts):
    data = analyze_blogger_posts(posts)
    lines = [
        "تقرير تدقيق Blogger للقراءة فقط",
        f"عدد المقالات التي جرى جلبها وتحليل محتواها: {data['total']}",
        f"إجمالي الكلمات التقريبي: {data['total_words']} | متوسط الكلمات للمقال: {data['average_words']}",
        f"عناوين مكررة: {len(data['duplicates'])} مجموعة",
    ]
    for group in data["duplicates"][:10]:
        lines.append("• تكرار عنوان: " + " / ".join(group[:5]))
    lines.append("")
    for label, affected in data["issues"].items():
        lines.append(f"- {label}: {len(affected)}")
        for item in affected[:12]:
            lines.append(f"  • {item}")
        if len(affected) > 12:
            lines.append(f"  • وملاحظات أخرى: {len(affected) - 12}")
    lines.append("لم يتم تعديل أو نشر أي مقال.")
    return "\n".join(lines)


def blogger_audit(token_provider):
    """Fetch all live Blogger posts page-by-page and audit them read-only."""
    blog_id = (os.environ.get("BLOG_ID") or "").strip()
    if not blog_id:
        return "خطأ: متغير البيئة BLOG_ID غير معرف."
    access_token, err = token_provider()
    if err:
        return err
    headers = {"Authorization": f"Bearer {access_token}", "Content-Type": "application/json"}
    api_base = f"https://www.googleapis.com/blogger/v3/blogs/{blog_id}/posts"
    posts, page_token = [], None
    try:
        for _ in range(100):
            params = {"maxResults": 100, "status": "live"}
            if page_token:
                params["pageToken"] = page_token
            response = requests.get(api_base, headers=headers, params=params, timeout=25)
            if response.status_code != 200:
                return f"فشل جلب مقالات Blogger للتدقيق (HTTP {response.status_code}): {response.text[:500]}"
            data = response.json()
            items = data.get("items", [])
            if not isinstance(items, list):
                return "تعذر تدقيق المقالات: استجابة Blogger غير صالحة."
            posts.extend(items)
            page_token = data.get("nextPageToken")
            if not page_token or not items:
                break
        else:
            return "توقف التدقيق الوقائي بعد 100 صفحة؛ لم يتم إعلان اكتمال الجلب."
        return format_blogger_audit_report(posts)
    except Exception as exc:
        return f"تعذر إكمال تدقيق Blogger للقراءة فقط: {type(exc).__name__}: {str(exc)[:300]}"


def confirmed_blogger_action(media, expected_action):
    """Trust only a positive result returned by the Blogger API wrapper."""
    if not isinstance(media, dict):
        return ""
    for item in media.get("tool_results", []):
        if not isinstance(item, dict) or item.get("tool") != "blogger_manager_bot":
            continue
        if item.get("action") != expected_action:
            continue
        result = str(item.get("result") or "")
        marker = "تم نشر المقال بنجاح!" if expected_action == "post" else "تم تعديل المقال بنجاح!"
        if marker in result and "الرابط:" in result:
            return result
    return ""
