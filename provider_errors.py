"""Provider failure classification with actionable, non-secret messages."""


def gemini_failure_message(errors):
    combined = " ".join(str(item or "") for item in (errors or [])).lower()
    if "resource_exhausted" in combined or "429" in combined or "quota" in combined:
        return (
            "توقفت المحاولة لأن حصة Gemini API المتاحة لهذا المشروع/النموذج مستنفدة "
            "(429 RESOURCE_EXHAUSTED). لم أغيّر الفوترة أو المفاتيح. "
            "يلزم الانتظار حتى تجدد الحصة أو ربط مفتاح من مشروع آخر لديه حصة متاحة."
        )
    if "401" in combined or "403" in combined or "api key" in combined or "permission" in combined:
        return (
            "تعذر استخدام Gemini بسبب مشكلة في صلاحية المفتاح أو الوصول. "
            "تحقق من المفتاح وصلاحيات المشروع دون مشاركة المفتاح في المحادثة."
        )
    if "404" in combined or "not_found" in combined:
        return (
            "نموذج Gemini المطلوب غير متاح لهذا المشروع أو لم يعد مدعوماً. "
            "يلزم اختيار نموذج متاح للمفتاح الحالي."
        )
    return "تعذر الاتصال بنموذج Gemini حالياً. لم يتم تأكيد تنفيذ الطلب؛ حاول لاحقاً."
