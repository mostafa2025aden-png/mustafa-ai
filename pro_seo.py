import os
import re
import json
import datetime
import requests
from tools import web_search, read_url, make_image, blogger_manager, gsc_inspector


def _yemen_now_iso():
    tz = datetime.timezone(datetime.timedelta(hours=3))
    return datetime.datetime.now(tz).isoformat(timespec="seconds")


def _inject_blogposting_schema(title, html_content, image_url=""):
    if '"@type":"BlogPosting"' in html_content or '"@type": "BlogPosting"' in html_content:
        return html_content
    plain = re.sub(r"<[^>]+>", " ", html_content)
    plain = re.sub(r"\s+", " ", plain).strip()
    desc = plain[:155].strip()
    now_iso = _yemen_now_iso()
    schema = {
        "@context": "https://schema.org",
        "@type": "BlogPosting",
        "headline": title[:110],
        "description": desc,
        "datePublished": now_iso,
        "dateModified": now_iso,
        "inLanguage": "ar",
        "author": {"@type": "Person", "name": "مصطفى"},
        "publisher": {"@type": "Organization", "name": "دليل مصطفى التقني"},
    }
    if image_url and image_url.startswith("http"):
        schema["image"] = [image_url]
    script_tag = f'<script type="application/ld+json">{json.dumps(schema, ensure_ascii=False)}</script>'
    return html_content + "\n" + script_tag


def _call_gemini_article(prompt):
    api_key = (os.environ.get("GEMINI_API_KEY") or "").strip()
    if not api_key:
        raise RuntimeError("GEMINI_API_KEY غير معرف")
    models = ["gemini-3.6-flash", "gemini-3.5-flash", "gemini-3.5-flash-lite"]
    last_err = ""
    for m in models:
        try:
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{m}:generateContent?key={api_key}"
            payload = {
                "contents": [{"role": "user", "parts": [{"text": prompt}]}],
                "generationConfig": {"temperature": 0.4, "maxOutputTokens": 8192},
            }
            res = requests.post(url, json=payload, timeout=90)
            if res.status_code == 200:
                data = res.json()
                parts = (((data.get("candidates") or [{}])[0]).get("content") or {}).get("parts") or []
                text = "".join(p.get("text", "") for p in parts).strip()
                if text:
                    return text
            last_err = res.text[:250]
        except Exception as e:
            last_err = str(e)
    if "429" in last_err or "RESOURCE_EXHAUSTED" in last_err:
        from provider_errors import gemini_failure_message
        raise RuntimeError(gemini_failure_message([last_err]))
    raise RuntimeError(f"فشل توليد المقال من Gemini: {last_err}")


def pro_publish_article(topic="", labels="تقنية, شروحات, اليمن", auto_image=True):
    topic = (topic or "").strip() or "أفضل إعدادات تسريع الإنترنت وتقليل استهلاك البيانات على الأندرويد والآيفون في اليمن 2026"

    existing_posts = blogger_manager(action="list")
    search_data = web_search(topic)

    urls = re.findall(r"https?://[^\s\)\"'>]+", search_data or "")
    verified_sources = []
    for u in urls[:2]:
        verified_sources.append(f"المصدر: {u}\n{read_url(u)[:2000]}")
    sources_text = "\n---\n".join(verified_sources) if verified_sources else search_data[:4000]

    prompt = f"""أنت المحرر التقني الأول لمدونة مصطفى (mustafa-guides.blogspot.com).
اكتب مقالاً عربياً احترافياً متوافقاً مع SEO (لا يقل عن 1200 كلمة) حول الموضوع التالي:
{topic}

المصادر الحية الموثوقة (التزم بالأرقام والأكواد والخطوات الصحيحة منها فقط، ولا تخترع أي معلومة أو رابط):
{sources_text}

المقالات المنشورة سابقاً في المدونة (اختر منها 2 إلى 4 روابط حقيقية ذات صلة فقط للربط الداخلي، ولا تخترع أي رابط):
{existing_posts[:3500]}

الشروط الصارمة للتنسيق والمحتوى:
1. أرجع النتيجة بصيغة JSON صالحة فقط بدون أي نص خارج JSON، بهذا الشكل:
{{"title": "عنوان جذاب متوافق مع SEO", "labels": "{labels}", "image_prompt": "وصف إنجليزي دقيق لصورة تقنية بدون أشخاص", "html_content": "محتوى المقال الكامل بصيغة HTML"}}
2. داخل html_content:
   - ابدأ بصندوق خلاصة سريعة بعنوان: 📌 الزبدة / الخلاصة السريعة (تحديث 2026).
   - اشرح الخطوات بوضوح لكل من الأندرويد والآيفون.
   - أضف جدول مقارنة HTML منسق، وقائمة تحقق تفاعلية باستخدام <details><summary>...</summary>...</details>.
   - أضف 4-5 أسئلة شائعة بصيغة (س: ... / ج: ...) بدون أخطاء إملائية.
   - لا تضع أي روابط واتساب عامة مثل https://whatsapp.com.
"""

    raw = _call_gemini_article(prompt)
    raw = re.sub(r"^```json\s*|\s*```$", "", raw.strip(), flags=re.I)
    match = re.search(r"\{.*\}", raw, flags=re.S)
    if not match:
        return "فشل استخراج JSON من رد الذكاء الاصطناعي أثناء تجهيز المقال."

    article = json.loads(match.group(0))
    title = (article.get("title") or topic).strip()
    html_content = (article.get("html_content") or "").strip()
    final_labels = (article.get("labels") or labels).strip()
    img_prompt = (article.get("image_prompt") or f"modern technology smartphone network guide {topic}").strip()

    html_content = re.sub(r"\bق:\s*", "س: ", html_content)
    html_content = re.sub(r'https?://(?:www\.)?whatsapp\.com/?["\'\s>]?', "", html_content)

    word_count = len(re.sub(r"<[^>]+>", " ", html_content).split())
    if word_count < 1200:
        return f"تم إيقاف النشر: عدد كلمات المقال ({word_count}) أقل من الحد الأدنى المطلوب (1200 كلمة)."

    image_url = ""
    if auto_image:
        image_url = make_image(f"FOR_BLOG_ARTICLE {img_prompt}", width=1536, height=1536)

    html_content = _inject_blogposting_schema(title, html_content, image_url=image_url)
    pub_res = blogger_manager(
        action="post",
        title=title,
        content=html_content,
        labels=final_labels,
        image_url=image_url,
    )

    url_match = re.search(r"https?://[^\s]+", pub_res or "")
    if url_match:
        inspect_res = gsc_inspector(action="inspect", page_url=url_match.group(0))
        return f"{pub_res}\n\n{inspect_res}"
    return pub_res
