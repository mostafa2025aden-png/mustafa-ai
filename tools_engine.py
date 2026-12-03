import os, time, urllib.parse, requests, subprocess, re
H = {"User-Agent": "Mozilla/5.0"}
def read_url(u):
    try:
        r = requests.get(u, headers=H, timeout=15)
        return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", re.sub(r"<(script|style).*?>.*?</\1>", "", r.text, flags=re.S))).strip()[:4000]
    except Exception as e: return str(e)
def web_search(q):
    try:
        d = "lite." + "duckduckgo." + "com/lite/"
        r = requests.post(f"https://{d}", data={"q": q}, headers=H, timeout=15)
        sn = [re.sub(r"<[^>]+>", "", s).strip() for s in re.findall(r"result-snippet'>(.*?)</td>", r.text, re.S)[:4]]
        return "\n".join(sn) or "لا نتائج"
    except Exception as e: return str(e)
def generate_image(p):
    fn = f"img_{int(time.time())}.jpg"; fp = os.path.join("static", "outputs", fn); os.makedirs("static/outputs", exist_ok=True)
    u = "image." + "pollinations." + "ai/prompt"
    r = requests.get(f"https://{u}/{urllib.parse.quote(p[:70])}?width=1024&height=1024&nologo=true", headers=H, timeout=60)
    if r.status_code == 200: open(fp, "wb").write(r.content); return f"/static/outputs/{fn}", None
    return None, "فشل التحميل"
def generate_video(sc, p):
    return generate_image(p)
