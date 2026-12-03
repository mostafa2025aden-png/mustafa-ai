import sqlite3
DB = "mustafa_ai.db"
def save_memory(r, t):
    c = sqlite3.connect(DB); c.execute("CREATE TABLE IF NOT EXISTS mem(id INTEGER PRIMARY KEY,r TEXT,t TEXT)"); c.execute("INSERT INTO mem(r,t)VALUES(?,?)", (r, t)); c.commit(); c.close()
def get_memories(r):
    c = sqlite3.connect(DB); c.execute("CREATE TABLE IF NOT EXISTS mem(id INTEGER PRIMARY KEY,r TEXT,t TEXT)"); rows = [x[0] for x in c.execute("SELECT t FROM mem WHERE r=? ORDER BY id DESC LIMIT 20", (r,)).fetchall()]; c.close(); return "\n".join(rows)
def check_and_increment_usage(ip, lim):
    return True
def save_msg(r, s, t, mt="", mu=""):
    c = sqlite3.connect(DB); c.execute("CREATE TABLE IF NOT EXISTS msg(id INTEGER PRIMARY KEY,r TEXT,s TEXT,t TEXT,mt TEXT,mu TEXT)"); c.execute("INSERT INTO msg(r,s,t,mt,mu)VALUES(?,?,?,?,?)", (r, s, t, mt, mu)); c.commit(); c.close()
def get_msgs(r):
    c = sqlite3.connect(DB); c.execute("CREATE TABLE IF NOT EXISTS msg(id INTEGER PRIMARY KEY,r TEXT,s TEXT,t TEXT,mt TEXT,mu TEXT)"); rows = c.execute("SELECT s,t,mt,mu FROM msg WHERE r=? ORDER BY id DESC LIMIT 40", (r,)).fetchall()[::-1]; c.close(); return rows
      
