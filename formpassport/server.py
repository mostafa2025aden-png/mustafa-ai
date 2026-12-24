import asyncio, ipaddress, socket, re, time
from urllib.parse import urlparse
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, HttpUrl
from playwright.async_api import async_playwright, TimeoutError as PlaywrightTimeout

app = FastAPI(title="FormPassport", version="0.1.0")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["GET","POST"], allow_headers=["*"])
RATE_LOGS = {}
RATE_WINDOW = 600
RATE_LIMIT = 5

class ScanRequest(BaseModel):
    url: str
    countries: list[str] = ["US", "GB", "SA", "YE"]
    authorized: bool = False

PROFILES = {
 "US": {"name":"Alex Morgan-Smith", "email":"alex.morgan@example.test", "phone":"+1 202 555 0147", "address":"1234 Long Meadow Avenue, Apt 12", "city":"Washington", "postal":"20001"},
 "GB": {"name":"Aisha O’Connor", "email":"aisha.oconnor@example.test", "phone":"+44 7700 900123", "address":"Flat 8, 14 Long Street", "city":"London", "postal":"SW1A 1AA"},
 "SA": {"name":"عبدالله محمد العتيبي", "email":"abdullah.test@example.test", "phone":"+966 50 123 4567", "address":"شارع الملك فهد، مبنى ١٢، شقة ٤", "city":"الرياض", "postal":"12345"},
 "YE": {"name":"مصطفى عبدالله", "email":"mustafa.test@example.test", "phone":"+967 712 345 678", "address":"شارع جمال، جوار السوق، منزل ١٢", "city":"عدن", "postal":""}
}

def public_target(url: str):
    p = urlparse(url)
    if p.scheme not in ("http", "https") or not p.hostname or p.username or p.password:
        raise HTTPException(400, "أدخل رابط HTTP أو HTTPS صالحًا دون بيانات دخول.")
    try:
        records = socket.getaddrinfo(p.hostname, p.port or (443 if p.scheme == "https" else 80), type=socket.SOCK_STREAM)
        ips = {ipaddress.ip_address(x[4][0]) for x in records}
        if not ips or any(not ip.is_global for ip in ips):
            raise ValueError("private address")
    except Exception:
        raise HTTPException(400, "تعذر التحقق من عنوان الموقع أو أنه ليس عنوانًا عامًا آمنًا.")
    return p.hostname.lower()

async def request_is_public(request):
    try:
        p=urlparse(request.url)
        if p.scheme not in ("http","https") or not p.hostname: return False
        records=socket.getaddrinfo(p.hostname, p.port or (443 if p.scheme=="https" else 80), type=socket.SOCK_STREAM)
        return bool(records) and all(ipaddress.ip_address(x[4][0]).is_global for x in records)
    except Exception: return False

@app.get("/", response_class=HTMLResponse)
async def home():
    with open("index.html", encoding="utf-8") as f: return f.read()

@app.get("/healthz")
async def health(): return {"status":"ok","service":"FormPassport"}

@app.post("/api/scan")
async def scan(req: ScanRequest, request: Request):
    client_ip = request.client.host if request.client else "unknown"
    now = time.monotonic()
    recent = [t for t in RATE_LOGS.get(client_ip, []) if now - t < RATE_WINDOW]
    if len(recent) >= RATE_LIMIT:
        raise HTTPException(429, "وصلت إلى حد الفحوصات المؤقت. انتظر عدة دقائق ثم حاول مجددًا.")
    recent.append(now)
    RATE_LOGS[client_ip] = recent
    if not req.authorized: raise HTTPException(400, "أكد أنك تملك الموقع أو لديك إذن صريح لاختباره.")
    host=public_target(req.url)
    countries=[c for c in req.countries if c in PROFILES][:4]
    if not countries: raise HTTPException(400, "اختر دولة واحدة على الأقل.")
    results=[]
    async with async_playwright() as p:
        browser=await p.chromium.launch(headless=True, args=["--no-sandbox","--disable-dev-shm-usage"])
        context=await browser.new_context(ignore_https_errors=False, locale="en-US")
        page=await context.new_page()
        async def guard(route):
            request=route.request
            if request.method not in ("GET","HEAD","OPTIONS"):
                await route.abort(); return
            if not await request_is_public(request):
                await route.abort(); return
            await route.continue_()
        await page.route("**/*", guard)
        try:
            response=await page.goto(req.url, wait_until="domcontentloaded", timeout=25000)
            await page.wait_for_timeout(1200)
            forms=await page.locator("form").count()
            fields=await page.locator("input, select, textarea").evaluate_all("els => els.map((e,i)=>({i,tag:e.tagName.toLowerCase(),type:(e.type||'').toLowerCase(),name:e.name||'',id:e.id||'',label:(e.labels&&Array.from(e.labels).map(x=>x.innerText).join(' '))||'',aria:e.getAttribute('aria-label')||'',placeholder:e.placeholder||'',required:e.required,minlength:e.minLength,maxlength:e.maxLength,pattern:e.getAttribute('pattern')||'',disabled:e.disabled,readonly:e.readOnly,autocomplete:e.autocomplete||''}))")
            for country in countries:
                profile=PROFILES[country]
                tests=[]
                for field in fields:
                    if field["disabled"] or field["readonly"] or field["type"] in ("hidden","submit","button","reset","image","file","checkbox","radio"):
                        continue
                    hay=" ".join([field["name"],field["id"],field["label"],field["aria"],field["placeholder"],field["autocomplete"]]).lower()
                    if any(k in hay for k in ("email","mail")): value=profile["email"]
                    elif any(k in hay for k in ("phone","mobile","tel")): value=profile["phone"]
                    elif any(k in hay for k in ("postal","zip","postcode")): value=profile["postal"] or ""
                    elif any(k in hay for k in ("address","street","line1","line_1")): value=profile["address"]
                    elif any(k in hay for k in ("city","town")): value=profile["city"]
                    elif any(k in hay for k in ("first","last","surname","family","given","name")): value=profile["name"]
                    else: continue
                    locator=page.locator("input, select, textarea").nth(field["i"])
                    try:
                        if field["tag"]=="select":
                            await locator.select_option(index=1, timeout=700)
                        else:
                            await locator.fill(value, timeout=700)
                        validity=await locator.evaluate("e=>({valid:e.checkValidity(),message:e.validationMessage,valueLength:(e.value||'').length})")
                        if not validity["valid"]:
                            tests.append({"field":field["label"] or field["name"] or field["id"] or field["placeholder"] or f"حقل #{field['i']+1}","kind":field["type"] or field["tag"],"message":validity["message"] or "رفض المتصفح القيمة التجريبية","sample":country})
                    except Exception as ex:
                        tests.append({"field":field["label"] or field["name"] or f"حقل #{field['i']+1}","kind":field["type"] or field["tag"],"message":"تعذر إدخال قيمة الاختبار في هذا الحقل","sample":country})
                results.append({"country":country,"issues":tests,"testedFields":len(fields)})
            title=await page.title()
            final_url=page.url
        except PlaywrightTimeout:
            await browser.close(); raise HTTPException(504,"انتهت مهلة فتح الموقع. جرّب رابطًا أسرع أو صفحة مباشرة.")
        except Exception as e:
            await browser.close(); raise HTTPException(400,"تعذر فحص الصفحة: "+str(e)[:180])
        await browser.close()
    total=sum(len(x["issues"]) for x in results)
    return {"url":final_url,"host":host,"title":title,"forms":forms,"fields":len(fields),"issues":total,"results":results,"notice":"فحص أولي لقيود المتصفح والحقول فقط. لم يتم إرسال أي نموذج أو تنفيذ شراء، ولا يغطي كل قواعد التحقق الموجودة على الخادم."}
