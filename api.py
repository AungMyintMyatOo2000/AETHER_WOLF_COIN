import os
import time
import json
import hmac
import hashlib
import sqlite3
from urllib.parse import parse_qsl
from flask import Flask, request, jsonify

app = Flask(__name__)

TOKEN = os.getenv("BOT_TOKEN", "").strip()
DB = os.getenv("DB_PATH", "awc_database.db")

MINING_REWARD = 10
DAILY_REWARD = 5
MINING_COOLDOWN = 24 * 60 * 60

def connect():
    db = sqlite3.connect(DB, timeout=30)
    db.row_factory = sqlite3.Row
    return db

def verify_telegram(init_data):
    if not TOKEN or not init_data:
        return None

    try:
        data = dict(parse_qsl(init_data, keep_blank_values=True))
        received_hash = data.pop("hash", None)
        if not received_hash:
            return None

        check_string = "\n".join(
            f"{key}={value}" for key, value in sorted(data.items())
        )

        secret = hmac.new(
            b"WebAppData", TOKEN.encode(), hashlib.sha256
        ).digest()

        calculated = hmac.new(
            secret, check_string.encode(), hashlib.sha256
        ).hexdigest()

        if not hmac.compare_digest(calculated, received_hash):
            return None

        auth_date = int(data.get("auth_date", "0"))
        if time.time() - auth_date > 86400 or auth_date > time.time() + 60:
            return None

        user = json.loads(data.get("user", "{}"))
        return user if user.get("id") else None

    except Exception:
        return None

def get_user():
    init_data = request.headers.get("X-Telegram-Init-Data", "")
    user = verify_telegram(init_data)
    if not user:
        return None
    return user

@app.get("/")
def home():
    return jsonify({
        "project": "AETHER WOLF COIN",
        "symbol": "AWC",
        "status": "API running"
    })

@app.get("/api/me")
def me():
    user = get_user()
    if not user:
        return jsonify({"error": "Telegram authentication failed"}), 401

    uid = int(user["id"])
    db = connect()
    row = db.execute(
        "SELECT user_id, username, balance, last_mining, last_daily, referrals "
        "FROM users WHERE user_id=?", (uid,)
    ).fetchone()
    db.close()

    if not row:
        return jsonify({"error": "User not found. Open the Telegram bot first."}), 404

    return jsonify(dict(row))

@app.post("/api/mine")
def mine():
    user = get_user()
    if not user:
        return jsonify({"error": "Telegram authentication failed"}), 401

    uid = int(user["id"])
    now = int(time.time())
    db = connect()

    try:
        db.execute("BEGIN IMMEDIATE")
        row = db.execute(
            "SELECT balance, last_mining FROM users WHERE user_id=?",
            (uid,)
        ).fetchone()

        if not row:
            db.rollback()
            return jsonify({"error": "User not found"}), 404

        remaining = MINING_COOLDOWN - (now - row["last_mining"])
        if remaining > 0:
            db.rollback()
            return jsonify({
                "error": "Mining is on cooldown",
                "remaining": remaining
            }), 429

        db.execute(
            "UPDATE users SET balance=balance+?, last_mining=? WHERE user_id=?",
            (MINING_REWARD, now, uid)
        )
        db.commit()
        return jsonify({"success": True, "reward": MINING_REWARD})

    except Exception:
        db.rollback()
        return jsonify({"error": "Database error"}), 500
    finally:
        db.close()

@app.post("/api/daily")
def daily():
    user = get_user()
    if not user:
        return jsonify({"error": "Telegram authentication failed"}), 401

    uid = int(user["id"])
    now = int(time.time())
    today = now // 86400
    db = connect()

    try:
        db.execute("BEGIN IMMEDIATE")
        row = db.execute(
            "SELECT last_daily FROM users WHERE user_id=?", (uid,)
        ).fetchone()

        if not row:
            db.rollback()
            return jsonify({"error": "User not found"}), 404

        if row["last_daily"] // 86400 == today and row["last_daily"] != 0:
            db.rollback()
            return jsonify({"error": "Daily bonus already claimed"}), 429

        db.execute(
            "UPDATE users SET balance=balance+?, last_daily=? WHERE user_id=?",
            (DAILY_REWARD, now, uid)
        )
        db.commit()
        return jsonify({"success": True, "reward": DAILY_REWARD})

    except Exception:
        db.rollback()
        return jsonify({"error": "Database error"}), 500
    finally:
        db.close()

@app.get("/api/leaderboard")
def leaderboard():
    user = get_user()
    if not user:
        return jsonify({"error": "Telegram authentication failed"}), 401

    db = connect()
    rows = db.execute(
        "SELECT username, balance FROM users ORDER BY balance DESC LIMIT 10"
    ).fetchall()
    db.close()

    return jsonify({"leaderboard": [dict(row) for row in rows]})

# GitHub Pages Dashboard အတွက် CORS
@app.after_request
def add_cors_headers(response):
    response.headers["Access-Control-Allow-Origin"] = (
        "https://aungmyintmyatoo2000.github.io"
    )
    response.headers["Access-Control-Allow-Headers"] = (
        "Content-Type, X-Telegram-Init-Data"
    )
    response.headers["Access-Control-Allow-Methods"] = (
        "GET, POST, OPTIONS"
    )
    return response

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.getenv("PORT", "5000")))
