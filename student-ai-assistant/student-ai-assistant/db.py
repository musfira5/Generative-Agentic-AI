"""SQLite storage for users, conversations and messages.

IMPORTANT: on Streamlit Community Cloud the local disk is temporary, so this data can be
erased when the app restarts, sleeps or is redeployed. For permanent storage, switch to an
external database (for example Supabase or Neon) - only this file would need to change.
"""
import datetime as dt
import os
import sqlite3
from contextlib import contextmanager

import streamlit as st

DB_PATH = os.getenv("APP_DB_PATH", os.path.join("data", "app.db"))


class EmailExists(Exception):
    """Raised when signing up with an email that is already registered."""


def _now() -> str:
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")


@contextmanager
def _conn():
    folder = os.path.dirname(DB_PATH)
    if folder:
        os.makedirs(folder, exist_ok=True)
    con = sqlite3.connect(DB_PATH)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys = ON")
    try:
        yield con
        con.commit()  # only reached if nothing failed
    finally:
        con.close()


@st.cache_resource(show_spinner=False)
def init_db() -> bool:
    """Create the tables once per server process."""
    with _conn() as con:
        con.executescript(
            """
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                email TEXT NOT NULL UNIQUE,
                pw_hash TEXT NOT NULL,
                created_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS conversations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                title TEXT NOT NULL,
                pdf_name TEXT,
                pdf_text TEXT,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                conv_id INTEGER NOT NULL REFERENCES conversations(id) ON DELETE CASCADE,
                role TEXT NOT NULL,
                content TEXT NOT NULL,
                created_at TEXT NOT NULL
            );
            """
        )
    return True


# ---------------------------------------------------------------- users
def create_user(name: str, email: str, pw_hash: str) -> int:
    try:
        with _conn() as con:
            cur = con.execute(
                "INSERT INTO users (name, email, pw_hash, created_at) VALUES (?, ?, ?, ?)",
                (name, email, pw_hash, _now()),
            )
            return cur.lastrowid
    except sqlite3.IntegrityError as e:
        raise EmailExists from e


def get_user_by_email(email: str):
    with _conn() as con:
        row = con.execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()
    return dict(row) if row else None


def get_user_by_id(user_id: int):
    with _conn() as con:
        row = con.execute("SELECT id, name, email FROM users WHERE id = ?", (user_id,)).fetchone()
    return dict(row) if row else None


# ---------------------------------------------------------------- conversations
# Every query below also checks user_id, so one user can never read another user's chats.
def create_conversation(user_id: int, title: str, pdf_name=None, pdf_text=None) -> int:
    now = _now()
    with _conn() as con:
        cur = con.execute(
            "INSERT INTO conversations (user_id, title, pdf_name, pdf_text, created_at, updated_at) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (user_id, title, pdf_name, pdf_text, now, now),
        )
        return cur.lastrowid


def list_conversations(user_id: int, limit: int = 100):
    with _conn() as con:
        rows = con.execute(
            "SELECT id, title, updated_at FROM conversations WHERE user_id = ? "
            "ORDER BY updated_at DESC, id DESC LIMIT ?",
            (user_id, limit),
        ).fetchall()
    return [dict(r) for r in rows]


def count_conversations(user_id: int) -> int:
    with _conn() as con:
        return con.execute("SELECT COUNT(*) FROM conversations WHERE user_id = ?", (user_id,)).fetchone()[0]


def get_conversation(conv_id: int, user_id: int):
    with _conn() as con:
        row = con.execute(
            "SELECT * FROM conversations WHERE id = ? AND user_id = ?", (conv_id, user_id)
        ).fetchone()
    return dict(row) if row else None


def set_pdf(conv_id: int, user_id: int, pdf_name, pdf_text) -> None:
    with _conn() as con:
        con.execute(
            "UPDATE conversations SET pdf_name = ?, pdf_text = ? WHERE id = ? AND user_id = ?",
            (pdf_name, pdf_text, conv_id, user_id),
        )


def delete_conversation(conv_id: int, user_id: int) -> None:
    with _conn() as con:
        con.execute("DELETE FROM conversations WHERE id = ? AND user_id = ?", (conv_id, user_id))


# ---------------------------------------------------------------- messages
def get_messages(conv_id: int, user_id: int):
    with _conn() as con:
        rows = con.execute(
            "SELECT m.role, m.content FROM messages m "
            "JOIN conversations c ON c.id = m.conv_id "
            "WHERE m.conv_id = ? AND c.user_id = ? ORDER BY m.id",
            (conv_id, user_id),
        ).fetchall()
    return [dict(r) for r in rows]


def add_message(conv_id: int, user_id: int, role: str, content: str) -> None:
    with _conn() as con:
        owner = con.execute(
            "SELECT 1 FROM conversations WHERE id = ? AND user_id = ?", (conv_id, user_id)
        ).fetchone()
        if not owner:
            raise PermissionError("This conversation does not belong to you.")
        now = _now()
        con.execute(
            "INSERT INTO messages (conv_id, role, content, created_at) VALUES (?, ?, ?, ?)",
            (conv_id, role, content, now),
        )
        con.execute("UPDATE conversations SET updated_at = ? WHERE id = ?", (now, conv_id))
