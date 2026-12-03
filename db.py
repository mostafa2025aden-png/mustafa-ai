import sqlite3
DB = "mustafa_cloud.db"

def init():
    c = sqlite3.connect(DB)
    c.executescript("""
    CREATE TABLE IF NOT EXISTS users(username TEXT PRIMARY KEY, password TEXT, points INT DEFAULT 10, is_owner INT DEFAULT 0);
    CREATE TABLE IF NOT EXISTS rooms(id INTEGER PRIMARY KEY AUTOINCREMENT, username TEXT, title TEXT);
    CREATE TABLE IF NOT EXISTS msgs(id INTEGER PRIMARY KEY AUTOINCREMENT, room_id INT, sender TEXT, text TEXT, mtype TEXT, murl TEXT);
    CREATE TABLE IF NOT EXISTS mems(id INTEGER PRIMARY KEY AUTOINCREMENT, username TEXT, fact TEXT);
    CREATE TABLE IF NOT EXISTS codes(code TEXT PRIMARY KEY, points INT, used INT DEFAULT 0);
    """)
    c.commit(); c.close()

def get_db():
    return sqlite3.connect(DB)

init()
