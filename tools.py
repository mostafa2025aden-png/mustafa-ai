import os, time, urllib.parse, requests, subprocess, re
from pypdf import PdfReader

H = {"User-Agent": "Mozilla/5.0 (Linux; Android 13) AppleWebKit/537.36 Chrome/120.0.0.0 Mobile Safari/537.36"}

def read_pdf(file_stream):
    try:
        reader = PdfReader(file_stream)
        text = "\n".join([p.extract_text() or "" for p in reader.pages[:15]])
        return text[:6000] if text.strip() else "ملف PDF فارغ أو عبارة عن صور ممسوحة."
    except Exception as e:
        return f"خطأ في قراءة PDF: {e}"

def read_url(u):
    try:
        r = requests.get(u, headers=H, timeout=15)
        t = re.sub(r"<(script|style).*?>.*?</\1>", "", r.text, flags=re.S)
        return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", t)).strip()[:4500]
    except Exception as e:
        return f"تعذر فتح الرابط: {e}"

def web_search(q):
    try:
        d = "lite." + "duckduckgo." + "com/lite/"
        r = requests.post(f"https://{d}", data={"q": q}, headers=H, timeout=15)
        sn = re.findall(r"result-snippet'>(.*?)</td>", r.text, re.S)
        lk = re.findall(r"result-link' href='(.*?)'", r.text)
        out = [re.sub(r"<[^>]+>", "", s).strip() for s in sn[:4]]
        if lk and lk[0].startswith("http"):
            out.append("محتوى المصدر الأول:\n" + read_url(lk[0])[:1500])
        return "\n".join(out) or "لم تتوفر نتائج بحث حية."
    except Exception as e:
        return str(e)

def make_tts(text):
    clean = re.sub(r"\s+", " ", re.sub(r"[^\u0600-\u06FF0-9\s،؟.]", " ", text)).strip()[:450]
    fn = f"tts_{int(time.time())}.mp3"
    fp = os.path.join("static", "outputs", fn)
    subprocess.run(["edge-tts", "--voice", "ar-SA-HamedNeural", "--text", clean, "--write-media", fp], check=True)
    return f"/static/outputs/{fn}"

def make_image(prompt):
    fn = f"img_{int(time.time())}.jpg"
    fp = os.path.join("static", "outputs", fn)
    p = "image." + "pollinations." + "ai/prompt"
    r = requests.get(f"https://{p}/{urllib.parse.quote(prompt[:70])}?width=1024&height=1024&nologo=true", headers=H, timeout=60)
    if r.status_code == 200:
        open(fp, "wb").write(r.content)
        return f"/static/outputs/{fn}"
    return None

def make_video(script, prompt):
    ts = int(time.time())
    clean = re.sub(r"\s+", " ", re.sub(r"[^\u0600-\u06FF0-9\s،؟.]", " ", script)).strip()
    aud = os.path.join("static", "outputs", f"tmp_a_{ts}.mp3")
    vname = f"vid_{ts}.mp4"
    vpath = os.path.join("static", "outputs", vname)
    p = "image." + "pollinations." + "ai/prompt"
    subprocess.run(["edge-tts", "--voice", "ar-SA-HamedNeural", "--text", clean, "--write-media", aud], check=True)
    clips, temps = [], [aud]
    angles = ["wide cinematic shot", "close up dynamic action", "dramatic angle"]
    for i, ang in enumerate(angles):
        ip = os.path.join("static", "outputs", f"tmp_i_{ts}_{i}.jpg")
        cp = os.path.join("static", "outputs", f"tmp_c_{ts}_{i}.mp4")
        temps.extend([ip, cp])
        r = requests.get(f"https://{p}/{urllib.parse.quote(prompt[:45])}%20{urllib.parse.quote(ang)}?width=720&height=1280&nologo=true&seed={ts+i*5}", headers=H, timeout=60)
        open(ip, "wb").write(r.content)
        subprocess.run(["ffmpeg", "-y", "-loop", "1", "-i", ip, "-vf", "scale=720:1280:force_original_aspect_ratio=decrease,pad=720:1280:(ow-iw)/2:(oh-ih)/2", "-t", "2.5", "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", cp], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        clips.append(cp)
    lf = os.path.join("static", "outputs", f"tmp_l_{ts}.txt")
    temps.append(lf)
    open(lf, "w").writelines([f"file '{os.path.abspath(c)}'\n" for c in clips])
    subprocess.run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", lf, "-i", aud, "-c:v", "copy", "-c:a", "aac", "-shortest", vpath], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for f in temps:
        if os.path.exists(f): os.remove(f)
    return f"/static/outputs/{vname}"
