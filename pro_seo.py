import os
import re
import json
import random
import datetime
import requests
import difflib

# ---------------------------------------------------------
# 1. Yemen Timezone & System Prompt Injector (Asia/Aden - UTC+3)
# ---------------------------------------------------------
def get_yemen_time_str():
    """Returns current date, time, and day of week in Yemen (Asia/Aden, UTC+3)."""
    utc_now = datetime.datetime.utcnow()
    yemen_now = utc_now + datetime.timedelta(hours=3)
    days_ar = {
        "Monday": "الإثنين",
        "Tuesday": "الثلاثاء",
        "Wednesday": "الأربعاء",
        "Thursday": "الخميس",
        "Friday": "الجمعة",
        "Saturday": "السبت",
        "Sunday": "الأحد"
    }
    day_name = days_ar.get(yemen_now.strftime("%A"), yemen_now.strftime("%A"))
    return yemen_now.strftime(f"%Y-%m-%d | %I:%M %p | اليوم: {day_name} (توقيت اليمن UTC+3)")

def inject_yemen_time(system_prompt_or_msg):
    """Injects real-time Yemen timestamp into system prompt or message."""
    time_info = f"\n[⏰ التاريخ والوقت الحالي بتوقيت اليمن: {get_yemen_time_str()}]\n"
    return f"{system_prompt_or_msg}\n{time_info}"


# ---------------------------------------------------------
# 2. Gemini API Call with Google Search & Model Fallback
# ---------------------------------------------------------
def gemini_generate_with_search(prompt, system_instruction=""):
    """Calls Gemini API with gemini-3.6-flash (fallback gemini-3.5-flash / lite) & Google Search active."""
    gemini_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not gemini_key:
        return "خطأ: مفتاح GEMINI_API_KEY غير موجود."

    sys_text = inject_yemen_time(system_instruction or "أنت كاتب مقالات وخبير SEO فائق الذكاء.")
    
    payload = {
        "systemInstruction": {"parts": [{"text": sys_text}]},
        "contents": [{"role": "user", "parts": [{"text": prompt}]}],
        "tools": [{"google_search": {}}],
    }

    host = "generativelanguage.googleapis.com"
    models_to_try = ["gemini-3.6-flash", "gemini-3.5-flash", "gemini-3.5-flash-lite"]
    
    for mod in models_to_try:
        url = f"https://{host}/v1beta/models/{mod}:generateContent"
        try:
            res = requests.post(url, headers={"x-goog-api-key": gemini_key}, json=payload, timeout=90).json()
            if "candidates" in res and res["candidates"]:
                parts = res["candidates"][0]["content"]["parts"]
                txt = "".join([p.get("text", "") for p in parts if "text" in p])
                if txt.strip():
                    return txt.strip()
        except Exception as e:
            print(f"Gemini error with model {mod}: {e}")
            continue

    return "عذراً، فشل توليد النص من نموذج Gemini."


# ---------------------------------------------------------
# 3. Google Sheets Integration (gviz API - Read Only)
# ---------------------------------------------------------
SPREADSHEET_ID = "1b9SUgGCCS51kXrYcshiSGNgzgtIzJ-mTy_po2yOHSDQ"

def fetch_sheet_csv(sheet_name):
    """Fetches Google Sheet tab data as CSV rows using public gviz export."""
    url = f"https://docs.google.com/spreadsheets/d/{SPREADSHEET_ID}/gviz/tq?tqx=out:csv&sheet={sheet_name}"
    try:
        r = requests.get(url, timeout=15)
        if r.status_code == 200:
            lines = r.text.strip().split("\n")
            rows = []
            for line in lines:
                cols = [c.strip('"').strip() for c in line.split('","')]
                rows.append(cols)
            return rows
    except Exception as e:
        print(f"Error fetching sheet {sheet_name}: {e}")
    return []


# ---------------------------------------------------------
# 4. Arabic Text Normalization & Anti-Duplication Check
# ---------------------------------------------------------
def normalize_arabic(text):
    """Normalizes Arabic text for accurate similarity comparison."""
    if not text:
        return ""
    text = re.sub(r'[إأآا]', 'ا', text)
    text = re.sub(r'ى', 'ي', text)
    text = re.sub(r'ؤ', 'ء', text)
    text = re.sub(r'ئ', 'ء', text)
    text = re.sub(r'ة', 'ه', text)
    text = re.sub(r'[\u064B-\u0652]', '', text) # remove tashkeel
    text = re.sub(r'[^\w\s]', '', text)
    return text.lower().strip()

def is_duplicate_topic(topic, existing_titles, threshold=0.60):
    """Checks string similarity ratio. Returns True if similarity >= 60%."""
    norm_topic = normalize_arabic(topic)
    for title in existing_titles:
        norm_title = normalize_arabic(title)
        if not norm_title:
            continue
        ratio = difflib.SequenceMatcher(None, norm_topic, norm_title).ratio()
        if ratio >= threshold:
            return True, title, ratio
    return False, "", 0.0


# ---------------------------------------------------------
# 5. Professional Auto SEO Article Generator & Publisher
# ---------------------------------------------------------
def pro_publish_article(topic):
    """
    Reads Google Sheets, prevents duplication, uses 2-3 REAL links from Old_Posts,
    generates structured HTML (#0f172a / #1e293b / #22c55e), publishes to Blogger,
    and logs the result.
    """
    try:
        # Step A: Fetch sheets data
        published_rows = fetch_sheet_csv("Published")
        old_posts_rows = fetch_sheet_csv("Old_Posts")
        
        # Extract titles from Published to check duplication
        published_titles = []
        for r in published_rows:
            if r and len(r) > 0:
                published_titles.append(r[0])
                if len(r) > 1:
                    published_titles.append(r[1])
                    
        # Duplicate check
        is_dup, matched_title, ratio = is_duplicate_topic(topic, published_titles, threshold=0.60)
        if is_dup:
            return {
                "status": "rejected",
                "reason": f"الموضوع مكرر بنسبة {int(ratio*100)}% مقارنة بالمقال الموجود: '{matched_title}'"
            }

        # Step B: Extract 2-3 REAL links from Old_Posts
        real_links = []
        for r in old_posts_rows:
            if len(r) >= 2 and r[0].startswith("http"):
                real_links.append((r[1] if len(r) > 1 else "مقال مرتبط", r[0]))
            elif len(r) >= 2 and r[1].startswith("http"):
                real_links.append((r[0], r[1]))

        selected_links = []
        if real_links:
            selected_links = random.sample(real_links, min(3, len(real_links)))
            
        links_context = "\n".join([f"- [{title}]({url})" for title, url in selected_links]) if selected_links else "لا توجد روابط قديمة متاحة."

        # Step C: Generate HTML Article via Gemini
        system_instruction = """أنت كاتب مقالات خبير جداً في السيو (SEO) والتسويق الرقمي بأسلوب بشري عملي وواضح.
يجب أن ترجع مقال HTML مكتمل فقط ومدرج داخل حاوية سوداء/داكنة راقية.
الألوان الإجبارية للتصميم:
- الخلفية العامة للمحتوى: #0f172a
- خلفيات الصناديق والبطاقات: #1e293b
- ألوان التمييز والأزرار والنصوص البارزة: #22c55e (الترميز الأخضر الأنيق)
- ألوان النصوص: #f8fafc

القواعد الصارمة للهيكل:
1. البداية فوراً بصندوق بارز خلفيته #1e293b وحدوده #22c55e يحتوي على 📌 "الخلاصة السريعة" في أول 3 أسطر تصف المشكلة والحل مباشرة.
2. الشرح أسلوب بشري عملي مبتكر، بعيد تماماً عن القوالب الآلية المكررة.
3. التنسيق يحتوي على عناوين H2 و H3 بأيقونات معبرة، وخطوات عملية مرقمة.
4. جدول مقارنة HTML أنيق ومترتب.
5. تضمين الروابط الداخلية الحقيقية المرفقة لك حصرياً في نص المقال كروابط hyper-links دون اختلاق أي رابط وهمي من عندك.
6. قسم ❓ "الأسئلة الشائعة" يتضمن 3 أسئلة وإجابات دقيقة.
7. قائمة تحقق (Checklist) تفاعلية أنيقة باستخدام عنصر HTML `<details>` و `<summary>`.
8. وصف بحث (Meta Search Description) في آخر المقال في سطر مستقل بصيغة: `[SEARCH_DESC: ...]` بحيث لا يتجاوز 145 حرفاً.
"""

        prompt = f"""اكتب مقالاً تقنياً احترافياً ومفصلاً وشاملاً عن الموضوع التالي:
الموضوع: {topic}

الروابط الداخلية الحقيقية المتاحة لاستخدامها في المقال (استخدم 2 إلى 3 منها فقط ولا تختلق غيرها):
{links_context}

اكتب المقال مباشرة بلغة HTML داخل حاوية `<div style="background-color: #0f172a; color: #f8fafc; padding: 25px; border-radius: 12px; font-family: system-ui, sans-serif; line-height: 1.8;">` مع تفعيل كافة القواعد والأسئلة الشائعة وقائمة التحقق details.
"""

        article_html = gemini_generate_with_search(prompt, system_instruction)

        # Extract search description if provided
        search_desc = topic
        match_desc = re.search(r'\[SEARCH_DESC:\s*(.*?)\]', article_html)
        if match_desc:
            search_desc = match_desc.group(1).strip()[:145]
            article_html = re.sub(r'\[SEARCH_DESC:\s*.*?\]', '', article_html).strip()

        # Step D: Publish to Blogger using tools
        from tools import blogger_manager, gsc_inspector

        post_res = blogger_manager(
            action="create",
            title=topic,
            content=article_html,
            labels="تقنية, شروحات, 2026",
            searchDescription=search_desc
        )

        # Try indexing in Google Search Console if URL returned
        url_match = re.search(r'https?://[^\s"]+', str(post_res))
        if url_match:
            published_url = url_match.group(0)
            try:
                gsc_inspector("inspect", published_url)
            except Exception:
                pass

        return {
            "status": "success",
            "topic": topic,
            "result": str(post_res),
            "search_description": search_desc
        }

    except Exception as e:
        return {
            "status": "error",
            "message": f"حدث خطأ أثناء إعداد أو نشر المقال: {str(e)}"
        }
