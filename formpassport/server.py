import asyncio
import ipaddress
import socket
import time
from urllib.parse import urlparse

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field
from playwright.async_api import async_playwright, TimeoutError as PlaywrightTimeout

app = FastAPI(title="FormPassport", version="0.2.1")

RATE_LOGS = {}
RATE_WINDOW = 600
RATE_LIMIT = 5
MAX_BROWSER_REQUESTS = 100
MAX_FIELDS = 120

PROFILES = {
    "US": {
        "name": "Alex Morgan-Smith", "email": "alex.morgan@example.test",
        "phone": "+1 202 555 0147", "address": "1234 Long Meadow Avenue, Apt 12",
        "city": "Washington", "postal": "20001"
    },
    "GB": {
        "name": "Aisha O’Connor", "email": "aisha.oconnor@example.test",
        "phone": "+44 7700 900123", "address": "Flat 8, 14 Long Street",
        "city": "London", "postal": "SW1A 1AA"
    },
    "SA": {
        "name": "عبدالله محمد العتيبي", "email": "abdullah.test@example.test",
        "phone": "+966 50 123 4567", "address": "شارع الملك فهد، مبنى ١٢، شقة ٤",
        "city": "الرياض", "postal": "12345"
    },
    "YE": {
        "name": "مصطفى عبدالله", "email": "mustafa.test@example.test",
        "phone": "+967 712 345 678", "address": "شارع جمال، جوار السوق، منزل ١٢",
        "city": "عدن", "postal": ""
    }
}

class ScanRequest(BaseModel):
    url: str = Field(min_length=8, max_length=2048)
    countries: list[str] = Field(default_factory=lambda: ["US", "GB", "SA", "YE"], max_length=4)
    authorized: bool = False

def resolve_public_host(hostname: str, port: int):
    if port not in (80, 443):
        raise ValueError("Only standard web ports are allowed")
    records = socket.getaddrinfo(hostname, port, type=socket.SOCK_STREAM)
    addresses = {ipaddress.ip_address(record[4][0]) for record in records}
    if not addresses or any(not address.is_global for address in addresses):
        raise ValueError("Non-public address")
    return addresses

def validate_target(url: str):
    parsed = urlparse(url)
    if (parsed.scheme not in ("http", "https") or not parsed.hostname
            or parsed.username or parsed.password):
        raise HTTPException(400, "أدخل رابط HTTP أو HTTPS صالحًا دون بيانات دخول.")
    try:
        port = parsed.port or (443 if parsed.scheme == "https" else 80)
        resolve_public_host(parsed.hostname, port)
    except Exception:
        raise HTTPException(400, "تعذر التحقق من عنوان الموقع أو أنه ليس عنوانًا عامًا آمنًا.")
    return parsed.hostname.lower()

async def request_is_public(request):
    try:
        parsed = urlparse(request.url)
        if parsed.scheme not in ("http", "https") or not parsed.hostname:
            return False
        port = parsed.port or (443 if parsed.scheme == "https" else 80)
        resolve_public_host(parsed.hostname, port)
        return True
    except Exception:
        return False

def field_label(field):
    return (field.get("label") or field.get("name") or field.get("id")
            or field.get("placeholder") or f"حقل #{field['index'] + 1}")

def value_for_field(field, profile):
    haystack = " ".join([
        field.get("name", ""), field.get("id", ""), field.get("label", ""),
        field.get("aria", ""), field.get("placeholder", ""),
        field.get("autocomplete", "")
    ]).lower()
    if any(key in haystack for key in ("email", "mail")) or field.get("type") == "email":
        return "email", profile["email"]
    if any(key in haystack for key in ("phone", "mobile", "tel")) or field.get("type") == "tel":
        return "phone", profile["phone"]
    if any(key in haystack for key in ("postal", "zip", "postcode")):
        return "postal", profile["postal"]
    if any(key in haystack for key in ("address", "street", "line1", "line_1")):
        return "address", profile["address"]
    if any(key in haystack for key in ("city", "town")):
        return "city", profile["city"]
    if any(key in haystack for key in ("first", "last", "surname", "family", "given", "name")):
        return "name", profile["name"]
    return None, None

def variants(kind, value, profile):
    if kind == "name":
        return [
            ("قيمة الدولة", value),
            ("اسم من كلمة واحدة", "نور"),
            ("اسم عربي", "مريم عبدالله"),
            ("اسم طويل", "Alexandria Christopher Montgomery-Smith"),
            ("أحرف خاصة", "O’Connor-Smith")
        ]
    if kind == "address":
        return [
            ("قيمة الدولة", value),
            ("عنوان عربي", "شارع الملك فهد، مبنى ١٢، شقة ٤"),
            ("عنوان طويل", "Apartment 1204, Building 88, International Commerce Avenue, District 7"),
            ("عنوان متعدد الأسطر", "Building 12\\nStreet 4\\nDistrict 9")
        ]
    if kind == "phone":
        return [("صيغة الدولة", value), ("صيغة دولية", value.replace(" ", ""))]
    if kind == "postal":
        return [("رمز الدولة", value), ("بدون رمز بريدي", "")]
    return [("قيمة الدولة", value)]

@app.get("/", response_class=HTMLResponse)
async def home():
    with open("index.html", encoding="utf-8") as file:
        return file.read()

@app.get("/healthz")
async def health():
    return {"status": "ok", "service": "FormPassport", "version": "0.2.1"}

@app.post("/api/scan")
async def scan(req: ScanRequest, request: Request):
    if not req.authorized:
        raise HTTPException(400, "أكد أنك تملك الموقع أو لديك إذن صريح لاختباره.")
    host = validate_target(req.url)
    countries = list(dict.fromkeys(country for country in req.countries if country in PROFILES))
    if not countries:
        raise HTTPException(400, "اختر دولة واحدة على الأقل.")

    client_ip = request.client.host if request.client else "unknown"
    now = time.monotonic()
    recent = [stamp for stamp in RATE_LOGS.get(client_ip, []) if now - stamp < RATE_WINDOW]
    if len(recent) >= RATE_LIMIT:
        raise HTTPException(429, "وصلت إلى حد الفحوصات المؤقت. انتظر عدة دقائق ثم حاول مجددًا.")
    recent.append(now)
    RATE_LOGS[client_ip] = recent

    results = []
    request_count = 0
    async with async_playwright() as playwright:
        browser = await playwright.chromium.launch(
            headless=True, args=["--no-sandbox", "--disable-dev-shm-usage"]
        )
        context = await browser.new_context(
            ignore_https_errors=False, locale="en-US", service_workers="block"
        )
        page = await context.new_page()

        async def guard(route):
            nonlocal request_count
            browser_request = route.request
            request_count += 1
            if (request_count > MAX_BROWSER_REQUESTS
                    or browser_request.method not in ("GET", "HEAD", "OPTIONS")
                    or not await request_is_public(browser_request)):
                await route.abort()
                return
            await route.continue_()

        await page.route("**/*", guard)
        try:
            await page.goto(req.url, wait_until="domcontentloaded", timeout=25000)
            await page.wait_for_timeout(1000)
            forms = await page.locator("form").count()
            raw_fields = await page.locator("input, select, textarea").evaluate_all(
                """els => els.slice(0, 120).map((e,i) => ({
                    index:i, tag:e.tagName.toLowerCase(), type:(e.type||'').toLowerCase(),
                    name:e.name||'', id:e.id||'',
                    label:(e.labels&&Array.from(e.labels).map(x=>x.innerText).join(' '))||'',
                    aria:e.getAttribute('aria-label')||'', placeholder:e.placeholder||'',
                    required:e.required, minLength:e.minLength, maxLength:e.maxLength,
                    pattern:e.getAttribute('pattern')||'', disabled:e.disabled,
                    readonly:e.readOnly, autocomplete:e.autocomplete||'',
                    options:e.tagName==='SELECT' ? e.options.length : 0
                }))"""
            )
            fields = raw_fields[:MAX_FIELDS]
            inventory = []
            for field in fields:
                kind, sample = value_for_field(field, PROFILES[countries[0]])
                ignored = field["disabled"] or field["readonly"] or field["type"] in (
                    "hidden", "submit", "button", "reset", "image", "file",
                    "checkbox", "radio", "password"
                )
                if ignored:
                    status = "مستثنى من الفحص"
                elif kind:
                    status = "قابل للاختبار"
                elif field["tag"] == "select":
                    status = "قائمة اختيار — لا تُختبر بقيم الهوية"
                elif field["type"] == "search" or field.get("name", "").lower() == "q":
                    status = "حقل بحث — لا يمثل بيانات هوية"
                else:
                    status = "لم يُتعرف على نوع الحقل"
                inventory.append({
                    "field": field_label(field), "tag": field["tag"],
                    "type": field["type"] or field["tag"], "kind": kind,
                    "status": status, "required": field["required"],
                    "minLength": field["minLength"], "maxLength": field["maxLength"],
                    "pattern": field["pattern"]
                })

            for country in countries:
                profile = PROFILES[country]
                issues = []
                tested = 0
                for field in fields:
                    if (field["disabled"] or field["readonly"] or field["type"] in (
                        "hidden", "submit", "button", "reset", "image", "file",
                        "checkbox", "radio", "password"
                    )):
                        continue
                    kind, base_value = value_for_field(field, profile)
                    if not kind:
                        continue
                    tested += 1
                    locator = page.locator("input, select, textarea").nth(field["index"])
                    for variant_name, value in variants(kind, base_value, profile):
                        try:
                            await locator.fill(value, timeout=800)
                            validity = await locator.evaluate(
                                "e => ({valid:e.checkValidity(), message:e.validationMessage})"
                            )
                            if not validity["valid"]:
                                issues.append({
                                    "field": field_label(field), "kind": kind,
                                    "test": variant_name,
                                    "message": validity["message"] or "رفض المتصفح القيمة التجريبية",
                                    "country": country
                                })
                        except Exception:
                            issues.append({
                                "field": field_label(field), "kind": kind,
                                "test": variant_name,
                                "message": "تعذر إدخال قيمة الاختبار في هذا الحقل",
                                "country": country
                            })
                results.append({
                    "country": country, "issues": issues,
                    "testedFields": tested
                })

            title = await page.title()
            final_url = page.url
        except PlaywrightTimeout:
            await browser.close()
            raise HTTPException(504, "انتهت مهلة فتح الموقع. جرّب رابطًا أسرع أو صفحة مباشرة.")
        except Exception:
            await browser.close()
            raise HTTPException(400, "تعذر فحص الصفحة. تحقق من الرابط وحاول مرة أخرى.")
        await browser.close()

    total_issues = sum(len(result["issues"]) for result in results)
    recognized_fields = sum(
        1 for field in inventory if field["status"] == "قابل للاختبار"
    )
    return {
        "url": final_url, "host": host, "title": title,
        "forms": forms, "fields": len(fields),
        "recognizedFields": recognized_fields,
        "unrecognizedFields": sum(1 for field in inventory if field["status"] == "لم يُتعرف على نوع الحقل"),
        "scanStatus": "no_supported_fields" if recognized_fields == 0 else "completed",
        "issues": total_issues, "results": results, "inventory": inventory,
        "requestCount": request_count,
        "notice": "فحص أولي لقيود المتصفح فقط باستخدام قيم اصطناعية. لم يتم إرسال أي نموذج أو تنفيذ شراء. قد لا تظهر قواعد التحقق الموجودة على الخادم أو داخل مكونات مخصصة."
    }
