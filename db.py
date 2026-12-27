import os
import sqlite3
import threading
import requests

DB_PATH = (os.environ.get("DB_PATH") or "mustafa.db").strip() or "mustafa.db"
_INIT_LOCK = threading.Lock()
_INITIALIZED = False


def _connect_db(db_path=None):
    """Open SQLite consistently and create a configured file's parent directory."""
    path = DB_PATH if db_path is None else str(db_path)
    if not path:
        raise ValueError("DB_PATH must not be empty")
    is_uri = path.startswith("file:")
    if path != ":memory:" and not is_uri:
        parent = os.path.dirname(os.path.abspath(path))
        if parent:
            os.makedirs(parent, exist_ok=True)
    conn = sqlite3.connect(
        path,
        timeout=30,
        check_same_thread=False,
        uri=is_uri,
    )
    try:
        conn.execute("PRAGMA busy_timeout=30000")
        conn.execute("PRAGMA foreign_keys=ON")
        return conn
    except Exception:
        conn.close()
        raise


def _sheet_url():
    return (os.environ.get("MEMORY_SHEET_URL") or "").strip()


def _push_fact_to_sheet(username, fact):
    url = _sheet_url()
    if not url or not fact:
        return
    try:
        requests.post(
            url,
            json={"username": str(username or "مصطفى"), "fact": str(fact)},
            timeout=10,
            allow_redirects=True,
        )
    except Exception:
        pass


def _restore_from_sheet(conn):
    url = _sheet_url()
    if not url:
        return
    try:
        cnt = conn.execute("SELECT COUNT(*) FROM mems").fetchone()[0]
        if cnt > 0:
            return
        r = requests.get(url, timeout=5, allow_redirects=True)
        if r.status_code != 200:
            return
        rows = r.json()
        if not isinstance(rows, list):
            return
        seen = set()
        for row in rows:
            if isinstance(row, list) and len(row) >= 3:
                u = str(row[1] or "").strip()
                f = str(row[2] or "").strip()
                if u and f and (u, f) not in seen:
                    seen.add((u, f))
                    conn.execute("INSERT INTO mems(username, fact) VALUES(?,?)", (u, f))
        conn.commit()
    except Exception:
        pass



def _restore_from_sheet_background():
    """Restore legacy memories without blocking the first web request."""
    conn = None
    try:
        conn = _connect_db()
        _restore_from_sheet(conn)
    except Exception as exc:
        # Startup must remain available even if the external sheet is unavailable.
        print(f"Google Sheets background restore skipped: {type(exc).__name__}")
    finally:
        if conn is not None:
            conn.close()

def _init_db_once():
    global _INITIALIZED
    if _INITIALIZED:
        return
    with _INIT_LOCK:
        if _INITIALIZED:
            return
        conn = _connect_db()
        try:
            conn.execute(
                "CREATE TABLE IF NOT EXISTS users("
                "id INTEGER PRIMARY KEY AUTOINCREMENT, "
                "username TEXT UNIQUE, "
                "password TEXT)"
            )
            conn.execute(
                "CREATE TABLE IF NOT EXISTS rooms("
                "id INTEGER PRIMARY KEY AUTOINCREMENT, "
                "username TEXT, "
                "title TEXT)"
            )
            conn.execute(
                "CREATE TABLE IF NOT EXISTS msgs("
                "id INTEGER PRIMARY KEY AUTOINCREMENT, "
                "room_id INTEGER, "
                "sender TEXT, "
                "text TEXT, "
                "mtype TEXT, "
                "murl TEXT)"
            )
            conn.execute(
                "CREATE TABLE IF NOT EXISTS mems("
                "id INTEGER PRIMARY KEY AUTOINCREMENT, "
                "username TEXT, "
                "fact TEXT)"
            )
            if conn.execute("SELECT COUNT(*) FROM rooms").fetchone()[0] == 0:
                conn.execute("INSERT INTO rooms(username, title) VALUES(?,?)", ("مصطفى", "الرئيسية"))
            conn.commit()
        finally:
            conn.close()
        _INITIALIZED = True
        # Never make application startup wait for the external Google Sheets bridge.
        # The worker opens its own SQLite connection; the request thread returns immediately.
        if _sheet_url():
            threading.Thread(
                target=_restore_from_sheet_background,
                name="google-sheets-restore",
                daemon=True,
            ).start()


class PersistentDB:
    def __init__(self, conn):
        self._conn = conn
        self._pending_mems = []

    def execute(self, sql, params=()):
        low = " ".join((sql or "").strip().lower().split())
        cursor = self._conn.execute(sql, params)
        if "insert into mems" in low and isinstance(params, (tuple, list)) and len(params) >= 2:
            self._pending_mems.append((params[0], params[1]))
        return cursor

    def executemany(self, sql, seq_of_params):
        low = " ".join((sql or "").strip().lower().split())
        params = list(seq_of_params)
        cursor = self._conn.executemany(sql, params)
        if "insert into mems" in low:
            for item in params:
                if isinstance(item, (tuple, list)) and len(item) >= 2:
                    self._pending_mems.append((item[0], item[1]))
        return cursor

    def cursor(self):
        return self._conn.cursor()

    def commit(self):
        self._conn.commit()
        if self._pending_mems:
            items = list(self._pending_mems)
            self._pending_mems.clear()
            for u, f in items:
                threading.Thread(target=_push_fact_to_sheet, args=(u, f), daemon=True).start()

    def rollback(self):
        self._pending_mems.clear()
        self._conn.rollback()

    def close(self):
        self._conn.close()

    def __getattr__(self, name):
        return getattr(self._conn, name)


def get_db():
    _init_db_once()
    return PersistentDB(_connect_db())


# SaaS tenant storage uses PostgreSQL when DATABASE_URL is configured.
# The legacy chat/memory store above intentionally retains SQLite compatibility.
def get_tenant_db():
    from tenant_store import _connect
    return _connect()


def init_tenant_db():
    from tenant_store import init_tenant_schema
    return init_tenant_schema()
