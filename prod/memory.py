"""List of each user's chats, in SQLite."""
import sqlite3
from contextlib import closing
from .settings import ROOT, env


def _run(sql, args=()):
    with closing(sqlite3.connect(env("MEMORY_DB", str(ROOT / "prod" / "data" / "memory.sqlite3")))) as db, db:
        db.execute("CREATE TABLE IF NOT EXISTS chats(user TEXT, id TEXT, title TEXT, PRIMARY KEY(user,id))")
        db.execute("CREATE TABLE IF NOT EXISTS facts(user TEXT, fact TEXT, UNIQUE(user,fact))")
        return db.execute(sql, args).fetchall()


def save_chat(user, thread, title):
    _run("INSERT OR IGNORE INTO chats VALUES(?,?,?)", (user, thread, title[:60]))


def chats(user):
    return [{"thread_id": i, "title": t} for i, t in _run("SELECT id,title FROM chats WHERE user=?", (user,))]


def owns(user, thread):
    return bool(_run("SELECT 1 FROM chats WHERE user=? AND id=?", (user, thread)))


def save_fact(user, fact):
    _run("INSERT OR IGNORE INTO facts VALUES(?,?)", (user, fact[:200]))


def facts(user):
    return [f for (f,) in _run("SELECT fact FROM facts WHERE user=? ORDER BY rowid DESC LIMIT 10", (user,))]
