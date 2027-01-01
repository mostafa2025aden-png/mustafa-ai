import re
import uuid
from datetime import datetime, timezone
from tenant_store import _connect, _execute

_ARABIC_MAP = {
    "ا":"a","أ":"a","إ":"e","آ":"aa","ب":"b","ت":"t","ث":"th","ج":"j","ح":"h","خ":"kh",
    "د":"d","ذ":"th","ر":"r","ز":"z","س":"s","ش":"sh","ص":"s","ض":"d","ط":"t","ظ":"z",
    "ع":"a","غ":"gh","ف":"f","ق":"q","ك":"k","ل":"l","م":"m","ن":"n","ه":"h","ة":"h",
    "و":"w","ي":"y","ى":"a","ء":"","ؤ":"w","ئ":"y"
}

def make_permalink(title):
    value = str(title or "").strip().lower()
    value = "".join(_ARABIC_MAP.get(ch, ch) for ch in value)
    value = re.sub(r"[^a-z0-9]+", "-", value).strip("-")
    return re.sub(r"-{2,}", "-", value)[:90].strip("-")

def make_search_description(title, content):
    plain = re.sub(r"<[^>]+>", " ", str(content or ""))
    plain = re.sub(r"\s+", " ", plain).strip()
    plain = re.sub(r"[\x00-\x1f]", " ", plain)
    candidate = (str(title or "").strip() + ": " + plain) if plain else str(title or "").strip()
    return candidate[:155].rstrip(" ,،؛-")

def save_metadata(title, permalink, description, post_id=""):
    title = str(title or "").strip()[:300]
    permalink = str(permalink or "").strip().lower()
    description = str(description or "").strip()
    post_id = str(post_id or "").strip()[:100]
    if not title:
        raise ValueError("عنوان المقال مطلوب.")
    if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", permalink):
        raise ValueError("الرابط الثابت يجب أن يكون إنجليزياً: أحرف صغيرة وأرقام وشرطات فقط.")
    if len(permalink) > 90:
        raise ValueError("الرابط الثابت طويل جداً؛ الحد 90 حرفاً.")
    if not description or len(description) > 160:
        raise ValueError("وصف البحث مطلوب ويجب ألا يتجاوز 160 حرفاً.")
    db = _connect()
    record_id = str(uuid.uuid4())
    try:
        _execute(db, "CREATE TABLE IF NOT EXISTS blogger_seo_metadata (id TEXT PRIMARY KEY, title TEXT NOT NULL, permalink TEXT NOT NULL, search_description TEXT NOT NULL, post_id TEXT DEFAULT '', status TEXT NOT NULL DEFAULT 'local_only', created_at TEXT NOT NULL)", ())
        _execute(db, "INSERT INTO blogger_seo_metadata(id, title, permalink, search_description, post_id, status, created_at) VALUES(?,?,?,?,?,?,?)", (record_id, title, permalink, description, post_id, "pending_blogger_editor", datetime.now(timezone.utc).isoformat()))
        db.commit()
        return record_id
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()
