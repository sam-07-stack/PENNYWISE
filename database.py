from pathlib import Path
import sqlite3
from flask import current_app, g

SCHEMA = """
CREATE TABLE IF NOT EXISTS users(id TEXT PRIMARY KEY,name TEXT NOT NULL,email TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS categories(user TEXT REFERENCES users(id), name TEXT,
 PRIMARY KEY(user,name));
CREATE TABLE IF NOT EXISTS accounts(id INTEGER PRIMARY KEY,user TEXT REFERENCES users(id),
 name TEXT, balance INTEGER, active INTEGER DEFAULT 1, UNIQUE(user,name));
CREATE TABLE IF NOT EXISTS transactions(id INTEGER PRIMARY KEY,user TEXT REFERENCES users(id),
 amount INTEGER NOT NULL CHECK(amount > 0), kind TEXT, name TEXT, category TEXT, date TEXT,
 method TEXT, notes TEXT, intent TEXT, source TEXT, UNIQUE(user,source));
CREATE TABLE IF NOT EXISTS budgets(id INTEGER PRIMARY KEY,user TEXT REFERENCES users(id),
 amount INTEGER, date TEXT, category TEXT, UNIQUE(user,date,category));
CREATE TABLE IF NOT EXISTS savings_goals(id INTEGER PRIMARY KEY,user TEXT REFERENCES users(id),
 name TEXT, amount INTEGER, date TEXT, saved INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS bills(id INTEGER PRIMARY KEY,user TEXT REFERENCES users(id),
 name TEXT, amount INTEGER, date TEXT, frequency TEXT, kind TEXT, paid INTEGER DEFAULT 0);
CREATE INDEX IF NOT EXISTS tx_user_date ON transactions(user,date);
"""

def db():
    if 'db' not in g:
        path = Path(current_app.config['DATABASE'])
        path.parent.mkdir(parents=True, exist_ok=True)
        g.db = sqlite3.connect(path)
        g.db.row_factory = sqlite3.Row
        g.db.execute('PRAGMA foreign_keys=ON')
    return g.db

def close_db(_error=None):
    connection = g.pop('db', None)
    if connection is not None:
        connection.close()

def init_db():
    db().executescript(SCHEMA)
