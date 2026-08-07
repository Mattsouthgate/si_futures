# ============ DATABASE ============

import sqlite3

import config

def init_db():
    """Initialize SQLite database for pattern storage"""
    conn = sqlite3.connect(config.DB_PATH)
    c = conn.cursor()
    c.execute('''CREATE TABLE IF NOT EXISTS patterns
                 (id INTEGER PRIMARY KEY AUTOINCREMENT,
                  timestamp TEXT,
                  pattern_type TEXT,
                  price REAL,
                  status TEXT,
                  confirmation_time INTEGER,
                  price_change REAL,
                  timeframe TEXT)''')
    conn.commit()
    conn.close()
    print("✓ Database initialized")
