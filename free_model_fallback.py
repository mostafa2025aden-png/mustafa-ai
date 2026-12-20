"""Strictly free-only text fallback providers for Mustafa AI.

The OpenRouter integration uses the openrouter/free router, which selects only
zero-priced model variants. It is opt-in through OPENROUTER_API_KEY and never
falls back to a paid model or endpoint.
"""
import os
import requests


def run_free_text_fallback(prompt, mems="", hist="", user="مصطفى", source="unknown"):
    api_key = (os.environ.get("OPENROUTER_API_KEY") or "").strip()
    if not api_key:
        return {"error": "OPENROUTER_API_KEY is not configured."}

    system = (
        "أنت Mustafa AI، مساعد شخصي عربي. أجب بوضوح وصدق وباللغة العربية. "
        "لا تدّع تنفيذ أي إجراء أو استخدام أداة أو البحث المباشر ما لم تحصل على نتيجة فعلية. "
        "إذا طُلب إجراء يحتاج أدوات خارجية فاشرح أن هذا المسار الاحتياطي نصّي فقط. "
        "استخدم المعلومات المحفوظة والسياق أدناه عند الحاجة، ولا تكشف الأسرار."
    )
    if mems:
        system += "\n\nذاكرة المستخدم:\n" + str(mems)[:3000]
    if hist:
        system += "\n\nسياق المحادثة الأخيرة:\n" + str(hist)[:2500]

    try:
        response = requests.post(
            "https://openrouter.ai/api/v1/chat/completions",
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
                "HTTP-Referer": "https://mustafa-ai-7w7r.onrender.com",
                "X-Title": "Mustafa AI",
            },
            json={
                "model": "openrouter/free",
                "messages": [
                    {"role": "system", "content": system},
                    {"role": "user", "content": f"المستخدم: {user}\n\n{prompt}"},
                ],
                "temperature": 0.5,
                "max_tokens": 2048,
            },
            timeout=(10, 45),
        )
        if response.status_code != 200:
            print(
                f"[MODEL_FALLBACK] source={source} provider=openrouter_free "
                f"status={response.status_code}"
            )
            return {"error": f"OpenRouter free router returned HTTP {response.status_code}."}
        data = response.json()
        choices = data.get("choices") or []
        content = ((choices[0].get("message") or {}).get("content") or "").strip() if choices else ""
        if not content:
            return {"error": "OpenRouter free router returned an empty response."}
        model = (data.get("model") or "openrouter/free").replace("\n", "")[:100]
        print(f"[MODEL_FALLBACK] source={source} provider=openrouter_free model={model} outcome=success")
        return {"reply": content, "provider": "openrouter_free", "model": model}
    except requests.RequestException as exc:
        print(f"[MODEL_FALLBACK] source={source} provider=openrouter_free error={type(exc).__name__}")
        return {"error": f"OpenRouter free router request failed: {type(exc).__name__}."}
    except (ValueError, KeyError, TypeError) as exc:
        print(f"[MODEL_FALLBACK] source={source} provider=openrouter_free error={type(exc).__name__}")
        return {"error": "OpenRouter free router returned an invalid response."}
