"""Tenant persistence for the SaaS onboarding flow.

Uses DATABASE_URL (PostgreSQL via psycopg) in hosted deployments and SQLite
for local development. Legacy Mustafa AI chat tables remain on get_db().
"""
from __future__ import annotations

import os
import re
import sqlite3
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone

try:
    import psycopg
except ImportError:  # SQLite-only local development
    psycopg = None

try:
    from cryptography.fernet import Fernet
except ImportError:  # fail closed when encryption is requested
    Fernet = None


def _database_url():
    return (os.getenv("DATABASE_URL") or "").strip()


def _connect():
    url = _database_url()
    if not url and (os.getenv("RENDER") or os.getenv("FLASK_ENV") == "production"):
        raise RuntimeError("DATABASE_URL is required in production; SQLite is local-development fallback only.")
    if url.startswith(("postgres://", "postgresql://")):
        if psycopg is None:
            raise RuntimeError("Install psycopg[binary] to use PostgreSQL.")
        return psycopg.connect(url)
    # Keep the tenant schema isolated from the legacy SQLite users table.
    path = (os.getenv("TENANT_DB_PATH") or "mustafa_tenants.db").strip()
    conn = sqlite3.connect(path, timeout=30, check_same_thread=False)
    conn.execute("PRAGMA foreign_keys=ON")
    conn.row_factory = sqlite3.Row
    return conn


def _execute(conn, sql, params=()):
    if isinstance(conn, sqlite3.Connection):
        return conn.execute(sql, params)
    return conn.execute(sql.replace("?", "%s"), params)


def init_tenant_schema():
    statements = [
        """CREATE TABLE IF NOT EXISTS tenants (
            id TEXT PRIMARY KEY, name TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'active',
            created_at TEXT NOT NULL)""",
        """CREATE TABLE IF NOT EXISTS users (
            id TEXT PRIMARY KEY, email TEXT NOT NULL UNIQUE, password_hash TEXT NOT NULL,
            created_at TEXT NOT NULL)""",
        """CREATE TABLE IF NOT EXISTS tenant_members (
            tenant_id TEXT NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
            user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            role TEXT NOT NULL DEFAULT 'CLIENT_BASIC', status TEXT NOT NULL DEFAULT 'active',
            created_at TEXT NOT NULL, PRIMARY KEY (tenant_id, user_id))""",
        """CREATE TABLE IF NOT EXISTS blog_connections (
            id TEXT PRIMARY KEY, tenant_id TEXT NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
            google_subject TEXT, blog_id TEXT NOT NULL, blog_name TEXT NOT NULL,
            blog_url TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'active',
            created_at TEXT NOT NULL, UNIQUE(tenant_id, blog_id))""",
        """CREATE TABLE IF NOT EXISTS oauth_credentials (
            id TEXT PRIMARY KEY, tenant_id TEXT NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
            provider TEXT NOT NULL, google_subject TEXT, refresh_token_encrypted TEXT NOT NULL,
            scopes TEXT NOT NULL, created_at TEXT NOT NULL, updated_at TEXT NOT NULL,
            UNIQUE(tenant_id, provider))""",
        """CREATE TABLE IF NOT EXISTS plans (
            id TEXT PRIMARY KEY, tenant_id TEXT NOT NULL UNIQUE REFERENCES tenants(id) ON DELETE CASCADE,
            plan_code TEXT NOT NULL DEFAULT 'CLIENT_BASIC', status TEXT NOT NULL DEFAULT 'trial',
            publish_enabled INTEGER NOT NULL DEFAULT 0, created_at TEXT NOT NULL)""",
        """CREATE TABLE IF NOT EXISTS audit_logs (
            id TEXT PRIMARY KEY, tenant_id TEXT REFERENCES tenants(id) ON DELETE SET NULL,
            actor_user_id TEXT, action TEXT NOT NULL, resource_type TEXT,
            resource_id TEXT, metadata TEXT NOT NULL DEFAULT '{}', created_at TEXT NOT NULL)""",
    ]
    conn = _connect()
    try:
        for statement in statements:
            _execute(conn, statement)
        conn.commit()
    finally:
        conn.close()


def _now():
    return datetime.now(timezone.utc).isoformat()


def _password_hash(password):
    from werkzeug.security import generate_password_hash
    return generate_password_hash(password, method="scrypt")


def create_account(email, password, tenant_name):
    email = (email or "").strip().lower()
    tenant_name = (tenant_name or "").strip()
    if not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", email):
        raise ValueError("أدخل بريداً إلكترونياً صحيحاً.")
    if len(password or "") < 12:
        raise ValueError("كلمة المرور يجب أن تكون 12 حرفاً على الأقل.")
    if not tenant_name or len(tenant_name) > 100:
        raise ValueError("اسم النشاط مطلوب وبحد أقصى 100 حرف.")
    user_id, tenant_id, now = str(uuid.uuid4()), str(uuid.uuid4()), _now()
    conn = _connect()
    try:
        _execute(conn, "INSERT INTO users(id,email,password_hash,created_at) VALUES(?,?,?,?)",
                 (user_id, email, _password_hash(password), now))
        _execute(conn, "INSERT INTO tenants(id,name,status,created_at) VALUES(?,?,?,?)",
                 (tenant_id, tenant_name, "active", now))
        _execute(conn, "INSERT INTO tenant_members(tenant_id,user_id,role,status,created_at) VALUES(?,?,?,?,?)",
                 (tenant_id, user_id, "CLIENT_BASIC", "active", now))
        _execute(conn, "INSERT INTO plans(id,tenant_id,plan_code,status,publish_enabled,created_at) VALUES(?,?,?,?,?,?)",
                 (str(uuid.uuid4()), tenant_id, "CLIENT_BASIC", "trial", 0, now))
        _execute(conn, "INSERT INTO audit_logs(id,tenant_id,actor_user_id,action,metadata,created_at) VALUES(?,?,?,?,?,?)",
                 (str(uuid.uuid4()), tenant_id, user_id, "tenant.registered", "{}", now))
        conn.commit()
        return {"user_id": user_id, "tenant_id": tenant_id, "email": email}
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def authenticate(email, password):
    from werkzeug.security import check_password_hash
    email = (email or "").strip().lower()
    conn = _connect()
    try:
        row = _execute(conn,
            """SELECT u.id,u.email,u.password_hash,m.tenant_id,m.role,m.status,t.status
               FROM users u JOIN tenant_members m ON m.user_id=u.id
               JOIN tenants t ON t.id=m.tenant_id WHERE u.email=?""", (email,)).fetchone()
        if not row or not check_password_hash(row[2], password or ""):
            return None
        if row[5] != "active" or row[6] != "active":
            return None
        return {"user_id": row[0], "email": row[1], "tenant_id": row[3], "role": row[4]}
    finally:
        conn.close()


def _cipher():
    key = (os.getenv("TENANT_TOKEN_ENCRYPTION_KEY") or "").strip()
    if not key or Fernet is None:
        raise RuntimeError("TENANT_TOKEN_ENCRYPTION_KEY and cryptography are required before storing OAuth tokens.")
    try:
        return Fernet(key.encode())
    except Exception:
        raise RuntimeError("TENANT_TOKEN_ENCRYPTION_KEY must be a valid Fernet key.") from None


def save_google_connection(tenant_id, refresh_token, scopes, blogs, selected_blog_id, google_subject=None):
    if not tenant_id or not refresh_token:
        raise ValueError("Tenant and Google refresh token are required.")
    selected = next((b for b in blogs if str(b.get("id")) == str(selected_blog_id)), None)
    if not selected:
        raise ValueError("المدونة المختارة غير موجودة ضمن مدونات حساب Google المرتبط.")
    encrypted = _cipher().encrypt(refresh_token.encode()).decode()
    now = _now()
    conn = _connect()
    try:
        existing = _execute(conn, "SELECT id FROM oauth_credentials WHERE tenant_id=? AND provider=?",
                             (tenant_id, "google")).fetchone()
        cred_id = existing[0] if existing else str(uuid.uuid4())
        if existing:
            scope_value = " ".join(scopes or [])
            _execute(conn, """UPDATE oauth_credentials SET google_subject=?,refresh_token_encrypted=?,
                       scopes=CASE WHEN ?='' THEN scopes ELSE ? END,updated_at=?
                       WHERE tenant_id=? AND provider=?""",
                     (google_subject, encrypted, scope_value, scope_value, now, tenant_id, "google"))
        else:
            _execute(conn, """INSERT INTO oauth_credentials
                       (id,tenant_id,provider,google_subject,refresh_token_encrypted,scopes,created_at,updated_at)
                       VALUES(?,?,?,?,?,?,?,?)""",
                     (cred_id, tenant_id, "google", google_subject, encrypted,
                      " ".join(scopes or []), now, now))
        blog_id = str(selected["id"])
        _execute(conn, """INSERT INTO blog_connections
                   (id,tenant_id,google_subject,blog_id,blog_name,blog_url,status,created_at)
                   VALUES(?,?,?,?,?,?,?,?)
                   ON CONFLICT(tenant_id,blog_id) DO UPDATE SET
                   google_subject=excluded.google_subject,blog_name=excluded.blog_name,
                   blog_url=excluded.blog_url,status='active'""",
                 (str(uuid.uuid4()), tenant_id, google_subject, blog_id,
                  str(selected.get("name") or "Blogger"), str(selected.get("url") or ""), "active", now))
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def tenant_context(tenant_id):
    conn = _connect()
    try:
        tenant = _execute(conn, """SELECT t.id,t.status,COALESCE(p.plan_code,m.role),p.publish_enabled
            FROM tenants t JOIN tenant_members m ON m.tenant_id=t.id
            LEFT JOIN plans p ON p.tenant_id=t.id
            WHERE t.id=? AND t.status='active' AND m.status='active' LIMIT 1""", (tenant_id,)).fetchone()
        if not tenant:
            return None
        blogs = _execute(conn, "SELECT blog_id FROM blog_connections WHERE tenant_id=? AND status='active'",
                         (tenant_id,)).fetchall()
        return {"tenant_id": tenant[0], "role": tenant[2],
                "publish_enabled": bool(tenant[3]), "allowed_blog_ids": [str(b[0]) for b in blogs]}
    finally:
        conn.close()


def get_tenant_refresh_token(tenant_id):
    conn = _connect()
    try:
        row = _execute(conn, """SELECT refresh_token_encrypted FROM oauth_credentials
                       WHERE tenant_id=? AND provider='google'""", (tenant_id,)).fetchone()
        if not row:
            raise PermissionError("No Google OAuth connection exists for this tenant.")
        return _cipher().decrypt(row[0].encode()).decode()
    finally:
        conn.close()


def write_audit(tenant_id, actor_user_id, action, resource_type=None, resource_id=None, metadata="{}"):
    import json
    conn = _connect()
    try:
        _execute(conn, """INSERT INTO audit_logs
            (id,tenant_id,actor_user_id,action,resource_type,resource_id,metadata,created_at)
            VALUES(?,?,?,?,?,?,?,?)""",
            (str(uuid.uuid4()), tenant_id, actor_user_id, action, resource_type, resource_id,
             json.dumps(metadata if isinstance(metadata, dict) else {}, separators=(",", ":")), _now()))
        conn.commit()
    finally:
        conn.close()


def save_google_token(tenant_id, refresh_token, scopes, google_subject=None):
    if not tenant_id or not refresh_token:
        raise ValueError("Tenant and Google refresh token are required.")
    encrypted = _cipher().encrypt(refresh_token.encode()).decode()
    now = _now()
    conn = _connect()
    try:
        existing = _execute(conn, "SELECT id FROM oauth_credentials WHERE tenant_id=? AND provider=?",
                             (tenant_id, "google")).fetchone()
        if existing:
            scope_value = " ".join(scopes or [])
            _execute(conn, """UPDATE oauth_credentials SET google_subject=?,refresh_token_encrypted=?,
                       scopes=CASE WHEN ?='' THEN scopes ELSE ? END,updated_at=?
                       WHERE tenant_id=? AND provider=?""",
                     (google_subject, encrypted, scope_value, scope_value, now, tenant_id, "google"))
        else:
            _execute(conn, """INSERT INTO oauth_credentials
                       (id,tenant_id,provider,google_subject,refresh_token_encrypted,scopes,created_at,updated_at)
                       VALUES(?,?,?,?,?,?,?,?)""",
                     (str(uuid.uuid4()), tenant_id, "google", google_subject, encrypted,
                      " ".join(scopes or []), now, now))
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def list_tenant_blogs(tenant_id):
    conn = _connect()
    try:
        return [dict(row) if isinstance(row, sqlite3.Row) else
                {"blog_id": row[0], "blog_name": row[1], "blog_url": row[2]}
                for row in _execute(conn, """SELECT blog_id,blog_name,blog_url FROM blog_connections
                    WHERE tenant_id=? AND status='active' ORDER BY created_at""", (tenant_id,)).fetchall()]
    finally:
        conn.close()
