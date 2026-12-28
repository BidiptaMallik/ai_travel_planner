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




def _chat_run(sql, args):
    _run("SELECT 1")  # makes sure the database exists
    with closing(sqlite3.connect(env("MEMORY_DB", str(ROOT / "prod" / "data" / "memory.sqlite3")))) as db, db:
        db.execute("CREATE TABLE IF NOT EXISTS messages(user TEXT, chat TEXT, role TEXT, content TEXT)")
        db.execute("CREATE TABLE IF NOT EXISTS waiting(user TEXT, chat TEXT, run TEXT, PRIMARY KEY(user,chat))")
        return db.execute(sql, args).fetchall()


def add_message(user, chat, role, content):
    _chat_run("INSERT INTO messages VALUES(?,?,?,?)", (user, chat, role, content))


def messages(user, chat):
    return _chat_run("SELECT role,content FROM messages WHERE user=? AND chat=? ORDER BY rowid", (user, chat))


def set_waiting(user, chat, run):
    """Remembers which graph run is waiting for approval (None = nothing)."""
    _chat_run("DELETE FROM waiting WHERE user=? AND chat=?", (user, chat))
    if run:
        _chat_run("INSERT INTO waiting VALUES(?,?,?)", (user, chat, run))


def waiting(user, chat):
    rows = _chat_run("SELECT run FROM waiting WHERE user=? AND chat=?", (user, chat))
    return rows[0][0] if rows else None