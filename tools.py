from python_tool import run_python
import os, time, urllib.parse, requests, subprocess, re, io, contextlib, imageio_ffmpeg, xml.etree.ElementTree as ET, base64, json as _json
from html.parser import HTMLParser
from pypdf import PdfReader
from PIL import Image, ImageDraw, ImageFont, features as _pil_features
import arabic_reshaper
from bidi.algorithm import get_display

FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()
H = {"User-Agent": "Mozilla/5.0 (Linux; Android 13) AppleWebKit/537.36 Chrome/120.0.0.0 Mobile Safari/537.36"}

def read_pdf(file_stream):
    try:
        reader = PdfReader(file_stream)
        text = "\n".join([p.extract_text() or "" for p in reader.pages[:15]])
        return text[:6000] if text.strip() else "ملف PDF فارغ أو عبارة عن صور ممسوحة."
    except Exception as e:
        return f"خطأ في قراءة PDF: {e}"

def read_url(u):
    from url_safety import safe_public_get

    try:
        r = safe_public_get(u, headers=H, timeout=7, max_redirects=4)
        if r.status_code != 200:
            return f"تعذر فتح الرابط: HTTP {r.status_code}"
        t = re.sub(r"<(script|style).*?>.*?</\1>", "", r.text, flags=re.S)
        clean = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", t)).strip()
        return clean[:5000] if len(clean) >= 400 else "تعذر استخراج محتوى نصي كافٍ من الرابط."
    except ValueError as e:
        return f"رفض فتح الرابط لأسباب أمنية: {e}"
    except Exception as e:
        return f"تعذر فتح الرابط: {type(e).__name__}"

def web_search(q):
    results = []
    seen_links = set()

    try:
        rss_url = f"https://news.google.com/rss/search?q={urllib.parse.quote(q)}&hl=ar&gl=YE&ceid=YE:ar"
        r_rss = requests.get(rss_url, headers=H, timeout=5)
        if r_rss.status_code == 200:
            root = ET.fromstring(r_rss.content)
            for item in root.findall(".//item")[:6]:
                title_elem = item.find("title")
                link_elem = item.find("link")
                pub_date = item.find("pubDate")
                title_text = title_elem.text if title_elem is not None and title_elem.text else "بدون عنوان"
                link_text = link_elem.text if link_elem is not None and link_elem.text else ""
                date_text = pub_date.text if pub_date is not None and pub_date.text else ""
                if link_text and link_text not in seen_links:
                    seen_links.add(link_text)
                    results.append(f"📌 العنوان: {title_text}\n📝 تاريخ النشر: {date_text}\n🔗 الرابط: {link_text}")
    except Exception:
        pass

    try:
        url = "https://html.duckduckgo.com/html/"
        params = {"q": q}
        headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36"}
        r = requests.get(url, params=params, headers=headers, timeout=4)
        if r.status_code == 200:
            snippets = re.findall(r'<a[^>]*class="result__snippet"[^>]*>(.*?)</a>', r.text, re.S)
            titles = re.findall(r'<a[^>]*class="result__url"[^>]*>(.*?)</a>', r.text, re.S)
            hrefs = re.findall(r'<a[^>]*class="result__url"[^>]*href="([^"]+)"', r.text, re.S)
            
            for i in range(min(6, len(snippets))):
                clean_title = re.sub(r'<[^>]+>', '', titles[i]).strip() if i < len(titles) else "بدون عنوان"
                clean_snippet = re.sub(r'<[^>]+>', '', snippets[i]).strip()
                link = hrefs[i] if i < len(hrefs) else ""
                if link.startswith("//duckduckgo.com/l/?uddg="):
                    parsed_url = urllib.parse.urlparse(link)
                    qs = urllib.parse.parse_qs(parsed_url.query)
                    if "uddg" in qs:
                        link = qs["uddg"][0]
                
                if link and link not in seen_links:
                    seen_links.add(link)
                    results.append(f"📌 العنوان: {clean_title}\n📝 المقتطف: {clean_snippet}\n🔗 الرابط: {link}")
    except Exception:
        pass

    if results:
        return "\n---\n".join(results[:8])

    try:
        url = "https://r.jina.ai/https://www.google.com/search?q=" + urllib.parse.quote(q)
        r = requests.get(url, headers=H, timeout=7)
        txt = (r.text or "").strip()
        bad_markers = ["unusual traffic", "sorry/index", "captcha", "enable javascript"]
        if r.status_code == 200 and txt and not any(b in txt.lower() for b in bad_markers):
            return txt[:6000]
    except Exception:
        pass

    return "تعذر جلب نتائج بحث نصية مباشرة."

def make_tts(text):
    from gemini_keys import get_gemini_api_keys
    clean = re.sub(r"\s+", " ", re.sub(r"[^\u0600-\u06FF0-9\s،؟.]", " ", text)).strip()[:450]
    os.makedirs("static/outputs", exist_ok=True)
    fn = f"tts_{int(time.time())}.mp3"
    fp = os.path.join("static", "outputs", fn)
    
    success = False
    payload = {
        "contents": [{"parts": [{"text": clean}]}],
        "audioConfig": {"audioEncoding": "MP3"}
    }
    for api_key in get_gemini_api_keys():
        try:
            url = "https://generativelanguage.googleapis.com/v1beta/models/gemini-3.8-flash-tts:generateAudio"
            headers = {"Content-Type": "application/json", "x-goog-api-key": api_key}
            res = requests.post(url, json=payload, headers=headers, timeout=20)
            if res.status_code == 200:
                data = res.json()
                audio_content = None
                try:
                    candidate = data.get("candidates", [])[0]
                    part = candidate.get("content", {}).get("parts", [])[0]
                    if "inlineData" in part:
                        audio_content = base64.b64decode(part["inlineData"]["data"])
                    elif "audioBytes" in part:
                        audio_content = base64.b64decode(part["audioBytes"])
                except Exception:
                    pass
                if audio_content:
                    with open(fp, "wb") as f:
                        f.write(audio_content)
                    success = True
                    break
        except Exception:
            continue

    if not success:
        try:
            from gtts import gTTS
            tts = gTTS(text=clean, lang='ar')
            tts.save(fp)
            success = True
        except Exception:
            pass

    if not success:
        subprocess.run(["edge-tts", "--voice", "ar-SA-HamedNeural", "--text", clean, "--write-media", fp], check=True)

    return f"/static/outputs/{fn}"

def get_ar_font(size=46):
    fp = "/tmp/ar_font.ttf"
    if not os.path.exists(fp):
        u = "raw." + "githubusercontent." + "com/google/fonts/main/ofl/cairo/Cairo%5Bslnt%2Cwght%5D.ttf"
        r = requests.get(f"https://{u}", timeout=20)
        if r.status_code == 200: open(fp, "wb").write(r.content)
    return ImageFont.truetype(fp, size) if os.path.exists(fp) else ImageFont.load_default()

def _upload_image_to_github(img_bytes, filename):
    gh_tok = (os.environ.get("GITHUB_TOKEN") or "").strip()
    if not gh_tok:
        return ""
    repo = "mostafa2025aden-png/mustafa-ai"
    path = f"images/{filename}"
    url = f"https://api.github.com/repos/{repo}/contents/{path}"
    headers = {"Authorization": f"token {gh_tok}", "Accept": "application/vnd.github.v3+json"}
    payload = {
        "message": f"Add blog image {filename}",
        "content": base64.b64encode(img_bytes).decode("utf-8")
    }
    try:
        r = requests.put(url, headers=headers, json=payload, timeout=25)
        if r.status_code in (200, 201):
            return f"https://cdn.jsdelivr.net/gh/{repo}@main/{path}"
    except Exception:
        pass
    return ""

def _get_arabic_font(size=46):
    candidates = [
        "static/fonts/Cairo-Bold.ttf",
        "static/fonts/Tajawal-Bold.ttf",
        "/tmp/Tajawal-Bold.ttf",
        "/usr/share/fonts/truetype/noto/NotoKufiArabic-Bold.ttf",
        "/usr/share/fonts/truetype/noto/NotoSansArabic-Bold.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    ]
    for path in candidates:
        if os.path.exists(path) and os.path.getsize(path) > 10000:
            try:
                return ImageFont.truetype(path, size)
            except Exception:
                continue
    try:
        font_url = "https://raw.githubusercontent.com/google/fonts/main/ofl/tajawal/Tajawal-Bold.ttf"
        r = requests.get(font_url, timeout=15)
        if r.status_code == 200 and len(r.content) > 20000:
            with open("/tmp/Tajawal-Bold.ttf", "wb") as f:
                f.write(r.content)
            return ImageFont.truetype("/tmp/Tajawal-Bold.ttf", size)
    except Exception:
        pass
    return ImageFont.load_default()


def _has_raqm():
    try:
        return bool(_pil_features.check("raqm"))
    except Exception:
        return False


def _ar_text(text):
    s = str(text)
    if _has_raqm():
        return s
    try:
        return get_display(arabic_reshaper.reshape(s))
    except Exception:
        return s


def _draw_ar(draw, xy, text, font, fill):
    shaped = _ar_text(text)
    if _has_raqm():
        try:
            draw.text(xy, shaped, font=font, fill=fill, direction="rtl")
            return
        except Exception:
            pass
    draw.text(xy, shaped, font=font, fill=fill)


def _wrap_ar_lines(draw, text, font, max_width, max_lines=4):
    words = [w for w in str(text).strip().split() if w]
    if not words:
        return []
    lines = []
    cur = words[0]
    for w in words[1:]:
        test = f"{cur} {w}"
        bbox = draw.textbbox((0, 0), _ar_text(test), font=font, direction="rtl") if _has_raqm() else draw.textbbox((0, 0), _ar_text(test), font=font)
        if (bbox[2] - bbox[0]) <= max_width:
            cur = test
        else:
            lines.append(cur)
            cur = w
            if len(lines) >= max_lines - 1:
                break
    remaining = " ".join(words[len(" ".join(lines).split()) + 1:]) if lines else ""
    if remaining and len(lines) >= max_lines - 1:
        cur = f"{cur} {remaining}"
    if cur:
        lines.append(cur)
    return lines[:max_lines]


def _apply_arabic_card(img_bytes, overlay_text, target_w=1200, target_h=675):
    try:
        base = Image.open(io.BytesIO(img_bytes)).convert("RGBA")
        # Crop/fit nicely to 16:9 target size without distortion
        bw, bh = base.size
        target_ratio = target_w / target_h
        cur_ratio = bw / bh
        if cur_ratio > target_ratio:
            new_w = int(bh * target_ratio)
            left = (bw - new_w) // 2
            base = base.crop((left, 0, left + new_w, bh))
        else:
            new_h = int(bw / target_ratio)
            top = (bh - new_h) // 2
            base = base.crop((0, top, bw, top + new_h))
        base = base.resize((target_w, target_h), Image.LANCZOS)

        # Smooth dark navy gradient scrim on the right side for crisp Arabic text
        overlay = Image.new("RGBA", (target_w, target_h), (0, 0, 0, 0))
        odraw = ImageDraw.Draw(overlay)
        fade_start = int(target_w * 0.18)
        for x in range(fade_start, target_w):
            t = (x - fade_start) / max(1, (target_w - fade_start))
            alpha = int(min(248, (t ** 1.15) * 255))
            odraw.line([(x, 0), (x, target_h)], fill=(5, 16, 38, alpha))
        # Soft top & bottom vignette
        for y in range(60):
            a = int((1 - y / 60) * 90)
            odraw.line([(0, y), (target_w, y)], fill=(4, 12, 28, a))
            odraw.line([(0, target_h - 1 - y), (target_w, target_h - 1 - y)], fill=(4, 12, 28, a))

        composed = Image.alpha_composite(base, overlay)
        draw = ImageDraw.Draw(composed)

        # Right accent bar + subtle frame
        draw.rounded_rectangle([18, 18, target_w - 18, target_h - 18], radius=24, outline=(56, 189, 248, 110), width=2)
        draw.rounded_rectangle([target_w - 34, 86, target_w - 26, target_h - 86], radius=4, fill=(34, 211, 238, 230))

        right_x = target_w - 64
        max_text_w = int(target_w * 0.56)

        # Top badge pill
        badge_font = _get_arabic_font(24)
        badge_txt = _ar_text("مدونة مصطفى  •  2026")
        bb = draw.textbbox((0, 0), badge_txt, font=badge_font, direction="rtl") if _has_raqm() else draw.textbbox((0, 0), badge_txt, font=badge_font)
        b_w = (bb[2] - bb[0]) + 40
        b_h = (bb[3] - bb[1]) + 20
        bx2, by1 = right_x, 86
        bx1, by2 = bx2 - b_w, by1 + b_h
        draw.rounded_rectangle([bx1, by1, bx2, by2], radius=20, fill=(14, 116, 144, 215), outline=(56, 189, 248, 200), width=2)
        _draw_ar(draw, (bx1 + 20, by1 + 7), "مدونة مصطفى  •  2026", badge_font, (240, 249, 255, 255))

        # Auto-sized headline
        clean_title = re.sub(r"\s+", " ", (overlay_text or "")).strip()[:95]
        font_size = 54 if len(clean_title) <= 32 else (46 if len(clean_title) <= 55 else 40)
        title_font = _get_arabic_font(font_size)
        lines = _wrap_ar_lines(draw, clean_title, title_font, max_text_w, max_lines=4)
        line_h = int(font_size * 1.45)
        y = max(by2 + 44, int(target_h * 0.50 - (len(lines) * line_h) / 2))

        for idx, line in enumerate(lines):
            shaped = _ar_text(line)
            lb = draw.textbbox((0, 0), shaped, font=title_font, direction="rtl") if _has_raqm() else draw.textbbox((0, 0), shaped, font=title_font)
            lw = lb[2] - lb[0]
            lx = right_x - lw
            color = (56, 224, 195, 255) if (idx == 1 and len(lines) >= 2) else (255, 255, 255, 255)
            # Soft shadow for readability
            _draw_ar(draw, (lx + 2, y + 3), line, title_font, (0, 0, 0, 170))
            _draw_ar(draw, (lx, y), line, title_font, color)
            y += line_h

        # Footer line & caption
        foot_y = target_h - 110
        draw.line([(target_w - 64 - max_text_w, foot_y), (right_x, foot_y)], fill=(56, 189, 248, 120), width=2)
        foot_font = _get_arabic_font(22)
        foot_txt = _ar_text("شروحات تقنية  |  أمن وحماية  |  تحديثات مستمرة")
        fb = draw.textbbox((0, 0), foot_txt, font=foot_font, direction="rtl") if _has_raqm() else draw.textbbox((0, 0), foot_txt, font=foot_font)
        _draw_ar(draw, (right_x - (fb[2] - fb[0]), foot_y + 16), "شروحات تقنية  |  أمن وحماية  |  تحديثات مستمرة", foot_font, (203, 213, 225, 235))

        out = io.BytesIO()
        composed.convert("RGB").save(out, format="JPEG", quality=92, optimize=True)
        return out.getvalue()
    except Exception:
        return img_bytes


def make_image(prompt, overlay_text="", width=1200, height=675):
    from gemini_keys import get_gemini_api_keys
    os.makedirs("static/outputs", exist_ok=True)
    ts = int(time.time())
    fn = f"img_{ts}.jpg"
    fp = os.path.join("static", "outputs", fn)

    lower_prompt = (prompt or "").lower()
    is_blog = "for_blog_article" in lower_prompt or bool((overlay_text or "").strip())
    clean_prompt = (prompt or "").replace("FOR_BLOG_ARTICLE", "").replace("for_blog_article", "").strip()
    if is_blog:
        enhanced_prompt = (
            f"{clean_prompt}, dark navy blue futuristic tech background, glowing cyan and blue elements on the left side, "
            "clean dark minimal negative space on the right side for text overlay, modern digital illustration, ultra sharp, no text, no letters, no watermark, no people"
        )
    else:
        enhanced_prompt = f"{clean_prompt}, highly detailed, professional photography, cinematic composition, ultra sharp focus, 8k resolution, photorealistic masterwork, dramatic lighting, no text, no watermark"

    img_bytes = None

    cf_acc = (os.environ.get("CLOUDFLARE_ACCOUNT_ID") or "").strip()
    cf_tok = (os.environ.get("CLOUDFLARE_API_TOKEN") or "").strip()
    if cf_acc and cf_tok:
        try:
            cf_url = f"https://api.cloudflare.com/client/v4/accounts/{cf_acc}/ai/run/@cf/black-forest-labs/flux-1-schnell"
            cf_res = requests.post(
                cf_url,
                headers={"Authorization": f"Bearer {cf_tok}", "Content-Type": "application/json"},
                json={"prompt": enhanced_prompt[:2000], "steps": 4},
                timeout=35
            )
            if cf_res.status_code == 200:
                cf_data = cf_res.json()
                b64_img = (cf_data.get("result") or {}).get("image") or cf_data.get("image")
                if b64_img:
                    raw = base64.b64decode(b64_img)
                    if len(raw) > 10 * 1024:
                        img_bytes = raw
        except Exception:
            pass

    for api_key in get_gemini_api_keys():
        if img_bytes:
            break
        for img_model in ["gemini-2.5-flash-image", "gemini-3.1-flash-image"]:
            try:
                url = f"https://generativelanguage.googleapis.com/v1beta/models/{img_model}:generateContent"
                payload = {
                    "contents": [{"role": "user", "parts": [{"text": enhanced_prompt}]}],
                    "generationConfig": {"responseModalities": ["IMAGE"]}
                }
                res = requests.post(url, headers={"x-goog-api-key": api_key, "Content-Type": "application/json"}, json=payload, timeout=45)
                if res.status_code == 200:
                    data = res.json()
                    for cand in data.get("candidates", []):
                        for part in (cand.get("content") or {}).get("parts", []):
                            inline = part.get("inlineData") or part.get("inline_data")
                            if inline and inline.get("data"):
                                raw = base64.b64decode(inline["data"])
                                if len(raw) > 10 * 1024:
                                    img_bytes = raw
                                    break
                        if img_bytes:
                            break
                if img_bytes:
                    break
            except Exception:
                continue

    if not img_bytes:
        for model in ["flux", "turbo"]:
            try:
                encoded_prompt = urllib.parse.quote(enhanced_prompt[:500])
                direct_url = f"https://image.pollinations.ai/prompt/{encoded_prompt}?width={width}&height={height}&model={model}&nologo=true&seed={ts}"
                r = requests.get(direct_url, headers=H, timeout=30)
                if r.status_code == 200 and len(r.content) > 15 * 1024:
                    try:
                        _im = Image.open(io.BytesIO(r.content)).convert("RGB")
                        _w, _h = _im.size
                        _im = _im.crop((0, 0, _w, int(_h * 0.92)))
                        _buf = io.BytesIO()
                        _im.save(_buf, format="JPEG", quality=92)
                        img_bytes = _buf.getvalue()
                    except Exception:
                        img_bytes = r.content
                    break
            except Exception:
                continue

    if img_bytes:
        if (overlay_text or "").strip():
            img_bytes = _apply_arabic_card(img_bytes, overlay_text, target_w=width, target_h=height)
        with open(fp, "wb") as f:
            f.write(img_bytes)
        cdn_url = _upload_image_to_github(img_bytes, fn)
        return cdn_url if cdn_url else f"/static/outputs/{fn}"

    return f"https://image.pollinations.ai/prompt/{urllib.parse.quote(enhanced_prompt[:300])}?width={width}&height={height}&model=flux&nologo=true"


def make_video(script, prompt):
    # Paid real-video generation is opt-in; no provider call occurs unless enabled.
    if (os.environ.get("ENABLE_CLOUDFLARE_VIDEO") or "").strip().lower() in ("1", "true", "yes", "on"):
        account_id = (os.environ.get("CLOUDFLARE_ACCOUNT_ID") or "").strip()
        api_token = (os.environ.get("CLOUDFLARE_API_TOKEN") or "").strip()
        if not account_id or not api_token:
            print("Cloudflare video is enabled but provider credentials are missing.")
            return ""
        try:
            from video_provider import generate_cloudflare_video
            resolution = (os.environ.get("CLOUDFLARE_VIDEO_RESOLUTION") or "720p").strip().lower()
            return generate_cloudflare_video(script, prompt, account_id, api_token, resolution=resolution)
        except Exception as exc:
            print(f"Cloudflare real-video generation failed: {type(exc).__name__}")
            return ""

    # Honest compatibility fallback: this is a still-image slideshow, not AI-generated motion.
    os.makedirs("static/outputs", exist_ok=True)
    ts = int(time.time())
    clean = re.sub(r"\s+", " ", re.sub(r"[^\u0600-\u06FF0-9\s،؟.]", " ", script)).strip()
    aud = os.path.join("static", "outputs", f"tmp_a_{ts}.mp3")
    vname = f"vid_{ts}.mp4"
    vpath = os.path.join("static", "outputs", vname)
    p = "image." + "pollinations." + "ai/prompt"
    subprocess.run(["edge-tts", "--voice", "ar-SA-HamedNeural", "--text", clean, "--write-media", aud], check=True)
    clips, temps = [], [aud]
    angles = ["cinematic wide shot", "dynamic close up", "dramatic lighting angle"]
    for i, ang in enumerate(angles):
        ip = os.path.join("static", "outputs", f"tmp_i_{ts}_{i}.jpg")
        cp = os.path.join("static", "outputs", f"tmp_c_{ts}_{i}.mp4")
        temps.extend([ip, cp])
        r = requests.get(f"https://{p}/{urllib.parse.quote(prompt[:45])}%20{urllib.parse.quote(ang)}?width=1024&height=1024&nologo=true&seed={ts+i*7}", headers=H, timeout=60)
        if r.status_code != 200 or len(r.content) < 1024:
            raise RuntimeError(f"فشل إنشاء صورة المشهد رقم {i + 1}.")
        with open(ip, "wb") as image_file:
            image_file.write(r.content)
        vf = "scale=1024:1024,zoompan=z='min(zoom+0.0015,1.15)':d=75:x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s=1024x1024"
        subprocess.run([FFMPEG, "-y", "-i", ip, "-vf", vf, "-t", "2.5", "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", cp], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        clips.append(cp)
    lf = os.path.join("static", "outputs", f"tmp_l_{ts}.txt")
    temps.append(lf)
    with open(lf, "w", encoding="utf-8") as list_file:
        list_file.writelines([f"file '{os.path.abspath(c)}'\n" for c in clips])
    subprocess.run([FFMPEG, "-y", "-f", "concat", "-safe", "0", "-i", lf, "-i", aud, "-c:v", "copy", "-c:a", "aac", "-shortest", vpath], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for path in temps:
        if os.path.exists(path):
            os.remove(path)
    return f"/static/outputs/{vname}"

def _get_blogger_token():
    client_id = (os.environ.get("BLOGGER_CLIENT_ID") or "").strip()
    client_secret = (os.environ.get("BLOGGER_CLIENT_SECRET") or "").strip()
    refresh_token = (os.environ.get("BLOGGER_REFRESH_TOKEN") or "").strip()
    if not all([client_id, client_secret, refresh_token]):
        return None, "خطأ: متغيرات البيئة الخاصة بـ Blogger غير مكتملة (BLOGGER_CLIENT_ID, BLOGGER_CLIENT_SECRET, BLOGGER_REFRESH_TOKEN)."
    token_url = "https://oauth2.googleapis.com/token"
    token_data = {
        "client_id": client_id,
        "client_secret": client_secret,
        "refresh_token": refresh_token,
        "grant_type": "refresh_token"
    }
    try:
        tr = requests.post(token_url, data=token_data, timeout=15)
        if tr.status_code != 200:
            return None, f"فشل تجديد توكن البلوجر: {tr.text}"
        access_token = tr.json().get("access_token")
        if not access_token:
            return None, f"فشل الحصول على access_token من استجابة جوجل: {tr.text}"
        return access_token, None
    except Exception as e:
        return None, f"خطأ أثناء الاتصال بمزود التوكن: {e}"

def blogger_manager(action, title="", content="", labels="", post_id="", image_url="", image_b64=""):
    blog_id = (os.environ.get("BLOG_ID") or "").strip()
    if not blog_id:
        return "خطأ: متغير البيئة BLOG_ID غير معرف."

    access_token, err = _get_blogger_token()
    if err:
        return err

    headers = {
        "Authorization": f"Bearer {access_token}",
        "Content-Type": "application/json"
    }
    api_base = f"https://www.googleapis.com/blogger/v3/blogs/{blog_id}/posts"

    final_image_src = ""
    if image_url:
        final_image_src = image_url.strip()
    elif image_b64:
        final_image_src = image_b64.strip()

    image_html = ""
    if final_image_src:
        alt_text = title.strip() if title else "صورة المقال"
        caption_text = title.strip() if title else "صورة توضيحية"
        image_html = f'<figure style="margin:0 0 20px 0;text-align:center;"><img src="{final_image_src}" alt="{alt_text}" style="width:100%;max-width:720px;border-radius:12px;"><figcaption style="color:#666;font-size:14px;margin-top:6px;">{caption_text}</figcaption></figure>\n'

    try:
        if action == "post":
            full_content = image_html + content
            payload = {
                "title": title,
                "content": full_content,
                "labels": [l.strip() for l in labels.split(",") if l.strip()] if labels else []
            }
            res = requests.post(api_base, headers=headers, json=payload, timeout=20)
            if res.status_code in (200, 201):
                data = res.json()
                return f"تم نشر المقال بنجاح! الرابط: {data.get('url', 'غير متوفر')}"
            return f"فشل نشر المقال: {res.text}"

        elif action == "list":
            all_posts = []
            page_token = None
            while True:
                params = {"maxResults": 100}
                if page_token:
                    params["pageToken"] = page_token
                res = requests.get(api_base, headers=headers, params=params, timeout=20)
                if res.status_code != 200:
                    return f"فشل جلب المقالات: {res.text}"
                data = res.json()
                items = data.get("items", [])
                all_posts.extend(items)
                page_token = data.get("nextPageToken")
                if not page_token or not items:
                    break
            
            total_count = len(all_posts)
            if total_count == 0:
                return "لا توجد مقالات منشورة في المدونة."
            
            out = [f"العدد الكلي الدقيق للمقالات: {total_count}\nقائمة المقالات:"]
            for idx, p in enumerate(all_posts, 1):
                out.append(f"{idx}. الرقم (ID): {p.get('id')} | العنوان: {p.get('title')} | الرابط: {p.get('url')}")
            return "\n".join(out)

        elif action == "get":
            if not post_id:
                return "خطأ: يجب تحديد معرف المقال (post_id) لجلب تفاصيله."
            res = requests.get(f"{api_base}/{post_id}", headers=headers, timeout=20)
            if res.status_code == 200:
                p = res.json()
                t = p.get('title', '')
                c = p.get('content', '')
                lbls = ", ".join(p.get('labels', []))
                return f"العنوان: {t}\nالتصنيفات: {lbls}\nمحتوى المقال:\n{c}"
            return f"فشل جلب تفاصيل المقال: {res.text}"

        elif action == "update":
            if not post_id:
                return "خطأ: يجب تحديد معرف المقال (post_id) لتعديله."
            payload = {}
            if title: payload["title"] = title
            if content:
                full_content = image_html + content if image_html else content
                payload["content"] = full_content
            elif image_html:
                get_res = requests.get(f"{api_base}/{post_id}", headers=headers, timeout=20)
                if get_res.status_code == 200:
                    old_content = get_res.json().get('content', '')
                    payload["content"] = image_html + old_content
            if labels: payload["labels"] = [l.strip() for l in labels.split(",") if l.strip()]
            
            res = requests.patch(f"{api_base}/{post_id}", headers=headers, json=payload, timeout=20)
            if res.status_code == 200:
                data = res.json()
                return f"تم تعديل المقال بنجاح! الرابط: {data.get('url', 'غير متوفر')}"
            return f"فشل تعديل المقال: {res.text}"
        else:
            return "عملية بلوجر غير معروفة (اختر: post, list, get, update)."
    except Exception as e:
        return f"خطأ في تنفيذ عملية Blogger API: {e}"

def gsc_inspector(action, page_url=""):
    access_token, err = _get_blogger_token()
    if err:
        return err

    headers = {
        "Authorization": f"Bearer {access_token}",
        "Content-Type": "application/json"
    }

    site_candidates = ["https://mustafa-guides.blogspot.com/", "sc-domain:mustafa-guides.blogspot.com"]

    def _try_gsc_request(site_url):
        encoded_site = urllib.parse.quote(site_url, safe='')
        if action == "inspect":
            if not page_url:
                return False, "خطأ: يجب تحديد رابط الصفحة (page_url) لفحصها."
            inspect_url = "https://searchconsole.googleapis.com/v1/urlInspection/index:inspect"
            payload = {
                "inspectionUrl": page_url,
                "siteUrl": site_url
            }
            res = requests.post(inspect_url, headers=headers, json=payload, timeout=20)
            if res.status_code == 200:
                data = res.json().get("inspectionResult", {})
                status = data.get("indexStatusResult", {})
                verdict = status.get("verdict", "غير معروف")
                coverage = status.get("coverageState", "غير معروف")
                last_crawl = status.get("lastCrawlTime", "غير متوفر")
                return True, f"نتيجة فحص الرابط ({page_url}) بالنطاق ({site_url}):\n- الحالة العامة (Verdict): {verdict}\n- حالة الفهرسة (Coverage): {coverage}\n- آخر زحف (Last Crawl): {last_crawl}"
            return False, res.text

        elif action == "sitemap":
            sitemap_target = page_url if page_url else f"https://mustafa-guides.blogspot.com/sitemap.xml"
            sitemaps_api = f"https://www.googleapis.com/webmasters/v3/sites/{encoded_site}/sitemaps/{urllib.parse.quote(sitemap_target, safe='')}"
            res = requests.put(sitemaps_api, headers=headers, timeout=20)
            if res.status_code in (200, 204):
                return True, f"تم إرسال خريطة الموقع بنجاح للنطاق ({site_url}): {sitemap_target}"
            return False, res.text

        elif action == "analytics":
            query_api = f"https://www.googleapis.com/webmasters/v3/sites/{encoded_site}/searchAnalytics/query"
            from datetime import datetime, timedelta
            now = datetime.utcnow()
            end_date = (now - timedelta(days=3)).strftime("%Y-%m-%d")
            start_date = (now - timedelta(days=30)).strftime("%Y-%m-%d")
            payload = {
                "startDate": start_date,
                "endDate": end_date,
                "dimensions": ["query"],
                "rowLimit": 15
            }
            res = requests.post(query_api, headers=headers, json=payload, timeout=20)
            if res.status_code == 200:
                rows = res.json().get("rows", [])
                if not rows:
                    return True, f"لا توجد بيانات أداء أو كلمات مفتاحية مسجلة بالنطاق ({site_url}) لهذه الفترة."
                out = [f"أبرز الكلمات المفتاحية وأداء البحث (آخر 30 يوماً) بالنطاق ({site_url}):"]
                for r in rows:
                    q = r.get("keys", [""])[0]
                    clicks = r.get("clicks", 0)
                    impressions = r.get("impressions", 0)
                    ctr = round(r.get("ctr", 0) * 100, 2)
                    position = round(r.get("position", 0), 1)
                    out.append(f"- الكلمة: {q} | النقرات: {clicks} | الظهور: {impressions} | نسبة النقر (CTR): {ctr}% | الترتيب: {position}")
                return True, "\n".join(out)
            return False, res.text
        else:
            return True, "عملية Search Console غير معروفة (اختر: inspect, sitemap, analytics)."

    last_error = ""
    for site_url in site_candidates:
        try:
            success, result = _try_gsc_request(site_url)
            if success:
                return result
            else:
                last_error = result
        except Exception as e:
            last_error = str(e)

    return f"فشل تنفيذ طلب Search Console عبر جميع النطاقات المحتملة. آخر خطأ: {last_error}"


def _find_render_service_id(headers):
    sid = (os.environ.get("RENDER_SERVICE_ID") or "").strip()
    if sid:
        return sid, None
    try:
        r = requests.get("https://api.render.com/v1/services?limit=20", headers=headers, timeout=15)
        if r.status_code != 200:
            return None, f"فشل جلب خدمات Render: {r.text[:200]}"
        items = r.json()
        for item in items:
            svc = item.get("service", item)
            name = (svc.get("name") or "").lower()
            if "mustafa" in name:
                return svc.get("id"), None
        if items:
            svc = items[0].get("service", items[0])
            return svc.get("id"), None
        return None, "لم يتم العثور على أي خدمة في حساب Render."
    except Exception as e:
        return None, f"خطأ أثناء البحث عن خدمة Render: {e}"

def render_manager(action="list", key="", value=""):
    api_key = (os.environ.get("RENDER_API_KEY") or "").strip()
    if not api_key:
        return "خطأ: متغير البيئة RENDER_API_KEY غير معرف في Render."
    headers = {"Authorization": f"Bearer {api_key}", "Accept": "application/json", "Content-Type": "application/json"}
    sid, err = _find_render_service_id(headers)
    if err or not sid:
        return err or "تعذر تحديد معرف خدمة Render."
    try:
        if action == "list":
            r = requests.get(f"https://api.render.com/v1/services/{sid}/env-vars", headers=headers, timeout=15)
            if r.status_code != 200:
                return f"فشل جلب المتغيرات: {r.text[:200]}"
            keys = [(item.get("envVar") or item).get("key", "") for item in r.json()]
            return "المتغيرات المعرفة حالياً في Render:\n- " + "\n- ".join([k for k in keys if k])
        elif action == "set":
            k = (key or "").strip()
            v = (value or "").strip()
            if not k or not v:
                return "خطأ: يجب تحديد اسم المفتاح (key) وقيمته (value)."
            r = requests.put(f"https://api.render.com/v1/services/{sid}/env-vars/{urllib.parse.quote(k, safe='')}", headers=headers, json={"value": v}, timeout=15)
            if r.status_code in (200, 201):
                requests.post(f"https://api.render.com/v1/services/{sid}/deploys", headers=headers, json={"clearCache": "do_not_clear"}, timeout=15)
                return f"تم حفظ المتغير {k} في Render وإعادة تشغيل السيرفر بنجاح ✅"
            return f"فشل حفظ المتغير {k}: {r.text[:200]}"
        elif action == "deploy":
            r = requests.post(f"https://api.render.com/v1/services/{sid}/deploys", headers=headers, json={"clearCache": "do_not_clear"}, timeout=15)
            if r.status_code in (200, 201):
                return "تم إرسال أمر إعادة النشر (Deploy) إلى Render بنجاح ✅"
            return f"فشل إعادة النشر: {r.text[:200]}"
        return "عملية Render غير معروفة (اختر: list, set, deploy)."
    except Exception as e:
        return f"خطأ في Render API: {e}"

def phone_bridge(action_type, target="", text=""):
    act_l = (action_type or "").strip().lower()
    if os.environ.get("NTFY_TOPIC", "").strip() and act_l not in ("notify", "notification", "alert", "reminder", "tg", "telegram"):
        goal = (text or target or "").strip()
        if not goal:
            return "خطأ: لم يتم تحديد الأمر المطلوب تنفيذه على الجوال."
        try:
            qfile = "/tmp/phone_queue.json"
            items = []
            if os.path.exists(qfile):
                try:
                    with open(qfile, "r", encoding="utf-8") as f:
                        items = _json.load(f)
                except Exception:
                    items = []
            items.append({"goal": goal})
            with open(qfile, "w", encoding="utf-8") as f:
                _json.dump(items, f, ensure_ascii=False)
            return f"تم وضع أمر الجوال في الطابور المباشر بنجاح ✅\nالأمر: {goal}"
        except Exception as e:
            return f"خطأ في طابور الجوال: {e}"
    tg_tok = (os.environ.get("TELEGRAM_BOT_TOKEN") or "").strip()
    tg_chat = (os.environ.get("TELEGRAM_CHAT_ID") or "").strip()
    if tg_tok and tg_chat:
        msg = f"🔔 <b>Mustafa AI ({action_type})</b>"
        if target:
            msg += f"\n🎯 الهدف: {target}"
        if text:
            msg += f"\n💬 {text}"
        try:
            r = requests.post(
                f"https://api.telegram.org/bot{tg_tok}/sendMessage",
                json={"chat_id": tg_chat, "text": msg, "parse_mode": "HTML"},
                timeout=12
            )
            if r.status_code == 200:
                return f"تم إرسال الإشعار ({action_type}) إلى تيليجرام جوالك بنجاح ✅"
            return f"فشل إرسال إشعار تيليجرام: {r.text[:150]}"
        except Exception as e:
            return f"خطأ في إرسال إشعار تيليجرام: {e}"
    return "خطأ: يرجى إضافة TELEGRAM_BOT_TOKEN و TELEGRAM_CHAT_ID (أو NTFY_TOPIC) في Render أولاً."



def facebook_manager(action="list", message="", link="", image_url="", post_id="", limit=5):
    page_id = (os.environ.get("FB_PAGE_ID") or "").strip()
    tok = (os.environ.get("FB_PAGE_TOKEN") or "").strip()
    if not page_id or not tok:
        return "خطأ: متغيرات FB_PAGE_ID أو FB_PAGE_TOKEN غير مضافة في Render."
    base = "https://graph.facebook.com/v21.0"
    act = (action or "list").strip().lower()
    try:
        if act == "post":
            if image_url:
                data = {"url": image_url.strip(), "caption": message or "", "access_token": tok}
                r = requests.post(f"{base}/{page_id}/photos", data=data, timeout=20)
            else:
                if not message and not link:
                    return "خطأ: يرجى كتابة نص المنشور أو الرابط."
                data = {"message": message or "", "access_token": tok}
                if link:
                    data["link"] = link.strip()
                r = requests.post(f"{base}/{page_id}/feed", data=data, timeout=20)
            res = r.json()
            if r.status_code in (200, 201) and res.get("id"):
                pid = res["id"]
                return f"تم النشر على صفحة فيسبوك بنجاح ✅\nالمعرّف: {pid}\nالرابط: https://www.facebook.com/{pid}"
            return f"فشل النشر على فيسبوك: {res.get('error', {}).get('message', r.text[:200])}"
        elif act in ("list", "get_posts"):
            lim = max(1, min(int(limit or 5), 20))
            r = requests.get(
                f"{base}/{page_id}/posts",
                params={"fields": "id,message,created_time,permalink_url", "limit": lim, "access_token": tok},
                timeout=15,
            )
            res = r.json()
            if r.status_code != 200:
                return f"خطأ في جلب المنشورات: {res.get('error', {}).get('message', r.text[:200])}"
            items = res.get("data") or []
            if not items:
                return "لا توجد منشورات حديثة على الصفحة."
            out = []
            for p in items:
                txt = (p.get("message") or "(بدون نص)").replace("\n", " ")[:120]
                out.append(f"- [{p.get('id')}] {txt} | {p.get('permalink_url', '')}")
            return "\n".join(out)
        elif act == "comments":
            if not post_id:
                return "خطأ: يرجى تحديد post_id لجلب التعليقات."
            r = requests.get(
                f"{base}/{post_id}/comments",
                params={"fields": "id,from,message,created_time", "limit": int(limit or 10), "access_token": tok},
                timeout=15,
            )
            res = r.json()
            if r.status_code != 200:
                return f"خطأ في جلب التعليقات: {res.get('error', {}).get('message', r.text[:200])}"
            items = res.get("data") or []
            if not items:
                return "لا توجد تعليقات على هذا المنشور."
            return "\n".join([f"- {(c.get('from') or {}).get('name', 'مستخدم')}: {c.get('message', '')}" for c in items])
        elif act == "delete":
            if not post_id:
                return "خطأ: يرجى تحديد post_id للحذف."
            r = requests.delete(f"{base}/{post_id}", params={"access_token": tok}, timeout=15)
            res = r.json()
            if r.status_code == 200 and res.get("success"):
                return f"تم حذف المنشور {post_id} من فيسبوك بنجاح ✅"
            return f"فشل حذف المنشور: {res.get('error', {}).get('message', r.text[:200])}"
        return f"أمر غير معروف: {act} (استخدم: post, list, comments, delete)"
    except Exception as e:
        return f"خطأ في الاتصال بفيسبوك: {e}"


def google_bridge(action="gmail_list", query="", id="", to="", subject="", body="", title="", name="", content="", file_id="", limit=10):
    url = (os.environ.get("GOOGLE_BRIDGE_URL") or "").strip()
    secret = (os.environ.get("GOOGLE_BRIDGE_SECRET") or "").strip()
    if not url:
        return "خطأ: متغير GOOGLE_BRIDGE_URL غير مضاف في Render."
    if not secret:
        return "خطأ: متغير GOOGLE_BRIDGE_SECRET غير مضاف في Render."
    act = (action or "gmail_list").strip()
    payload = {
        "secret": secret,
        "action": act,
        "query": query or "",
        "id": id or "",
        "to": to or "",
        "subject": subject or "",
        "body": body or "",
        "title": title or "",
        "name": name or "",
        "content": content or "",
        "file_id": file_id or "",
        "limit": int(limit or 10),
    }
    try:
        r = requests.post(url, json=payload, timeout=30)
        res = r.json()
        if not res.get("ok"):
            return f"خطأ من جسر جوجل: {res.get('error', r.text[:200])}"
        if act == "gmail_list":
            msgs = res.get("messages") or []
            if not msgs:
                return "لا توجد رسائل مطابقة في Gmail."
            return "\n".join([f"- [{m.get('id')}] {m.get('subject', '(بدون عنوان)')} | من: {m.get('from', '')} | {m.get('snippet', '')}" for m in msgs])
        elif act == "gmail_read":
            return f"العنوان: {res.get('subject', '')}\nمن: {res.get('from', '')}\nالتاريخ: {res.get('date', '')}\n\n{res.get('body', '')}"
        elif act == "gmail_send":
            return f"تم إرسال البريد الإلكتروني إلى {res.get('to', '')} بنجاح ✅"
        elif act == "gmail_draft":
            return f"تم حفظ المسودة في Gmail بنجاح ✅ (ID: {res.get('id', '')})"
        elif act == "drive_list":
            files = res.get("files") or []
            if not files:
                return "لا توجد ملفات مطابقة في Google Drive."
            return "\n".join([f"- [{fl.get('id')}] {fl.get('name', '')} ({fl.get('mimeType', '')}) | {fl.get('url', '')}" for fl in files])
        elif act == "drive_read":
            return f"اسم الملف: {res.get('name', '')}\n\n{res.get('content', '')}"
        elif act in ("drive_create_doc", "drive_create_file"):
            return f"تم الإنشاء في Google Drive بنجاح ✅\nالمعرّف: {res.get('id', '')}\nالرابط: {res.get('url', '')}"
        return str(res)
    except Exception as e:
        return f"خطأ في الاتصال بجسر Google Drive/Gmail: {e}"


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
        normalized = re.sub(r"\\s+", " ", title).casefold()
        if normalized:
            titles.setdefault(normalized, []).append(display)
        parser = _BlogAuditHTMLParser()
        try:
            parser.feed(str(post.get("content") or ""))
            parser.close()
        except Exception:
            pass
        words = len(re.findall(r"\\w+", " ".join(parser.parts), flags=re.UNICODE))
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
    return "\\n".join(lines)


def blogger_audit():
    """Fetch all live Blogger posts page-by-page and audit them read-only."""
    blog_id = (os.environ.get("BLOG_ID") or "").strip()
    if not blog_id:
        return "خطأ: متغير البيئة BLOG_ID غير معرف."
    access_token, err = _get_blogger_token()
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
