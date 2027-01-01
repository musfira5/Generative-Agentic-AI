"""Sign up / log in screen and password hashing.

Passwords are never stored as plain text: each one is salted and hashed with PBKDF2-HMAC-SHA256.
"""
import hashlib
import hmac
import os
import re
import time

import streamlit as st

from utils import db
from utils.ui import hero

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
MIN_PASSWORD = 8
ITERATIONS = 200_000
MAX_FAILED_LOGINS = 5
LOCK_SECONDS = 60


# ---------------------------------------------------------------- passwords
def hash_password(password: str) -> str:
    salt = os.urandom(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, ITERATIONS)
    return f"{salt.hex()}${digest.hex()}"


def verify_password(password: str, stored: str) -> bool:
    try:
        salt_hex, digest_hex = stored.split("$")
        digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), bytes.fromhex(salt_hex), ITERATIONS)
        return hmac.compare_digest(digest.hex(), digest_hex)
    except ValueError:
        return False


# ---------------------------------------------------------------- session helpers
def _sign_in(user_id: int, name: str, email: str):
    st.session_state.user = {"id": user_id, "name": name, "email": email}


def logout():
    """Button callback: forget everything about this browser session."""
    st.session_state.clear()


# ---------------------------------------------------------------- forms
def _signup_form():
    with st.form("signup_form"):
        name = st.text_input("Full name", key="su_name")
        email = st.text_input("Email", key="su_email")
        password = st.text_input(f"Password (at least {MIN_PASSWORD} characters)", type="password", key="su_pw")
        confirm = st.text_input("Confirm password", type="password", key="su_pw2")
        submitted = st.form_submit_button("Create account", type="primary")

    if not submitted:
        return
    name, email = name.strip(), email.strip().lower()
    if not name or not email or not password:
        st.error("Please fill in all the fields.")
    elif not EMAIL_RE.match(email):
        st.error("Please enter a valid email address.")
    elif len(password) < MIN_PASSWORD:
        st.error(f"Your password must be at least {MIN_PASSWORD} characters long.")
    elif password != confirm:
        st.error("The two passwords do not match.")
    else:
        try:
            user_id = db.create_user(name, email, hash_password(password))
        except db.EmailExists:
            st.error("An account with this email already exists. Please use the Log in tab.")
        else:
            _sign_in(user_id, name, email)
            st.rerun()


def _login_form():
    ss = st.session_state
    wait = int(ss.get("locked_until", 0) - time.time())
    if wait > 0:
        st.error(f"Too many failed attempts. Please try again in {wait + 1} seconds.")
        return

    with st.form("login_form"):
        email = st.text_input("Email", key="li_email")
        password = st.text_input("Password", type="password", key="li_pw")
        submitted = st.form_submit_button("Log in", type="primary")

    if not submitted:
        return
    user = db.get_user_by_email(email.strip().lower())
    if user and verify_password(password, user["pw_hash"]):
        ss.failed_logins = 0
        _sign_in(user["id"], user["name"], user["email"])
        st.rerun()
    else:
        if not user:
            hash_password(password)  # spend the same time, so response time doesn't reveal if an email exists
        ss.failed_logins = ss.get("failed_logins", 0) + 1
        if ss.failed_logins >= MAX_FAILED_LOGINS:
            ss.locked_until = time.time() + LOCK_SECONDS
            ss.failed_logins = 0
        st.error("Incorrect email or password.")


def _auth_screen():
    hero(
        "Welcome to your AI Study Assistant",
        "Create a free account to save your conversations, chat with your PDFs and study smarter.",
        badge="🎓 Sign up to get started",
    )
    _, middle, _ = st.columns([1, 2, 1])
    with middle:
        tab_signup, tab_login = st.tabs(["✨ Sign up", "🔑 Log in"])  # sign up is the first tab
        with tab_signup:
            _signup_form()
        with tab_login:
            _login_form()
        st.caption("🔒 Passwords are stored as salted hashes, never as plain text.")


# ---------------------------------------------------------------- gate used by app.py
def require_login() -> dict:
    """Return the signed-in user, or show the sign up / log in screen and stop the app."""
    db.init_db()
    user = st.session_state.get("user")
    if user and db.get_user_by_id(user["id"]):
        return user
    st.session_state.pop("user", None)
    _auth_screen()
    st.stop()
