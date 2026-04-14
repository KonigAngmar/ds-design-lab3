from flask import Flask, request, jsonify
import psycopg2
import os

app = Flask(__name__)

DB_HOST = os.environ.get("DB_HOST", "db")
DB_USER = os.environ.get("DB_USER", "postgres")
DB_PASS = os.environ.get("DB_PASS", "postgres")
DB_NAME = os.environ.get("DB_NAME", "counter_db")


def get_db_connection():
    conn = psycopg2.connect(
        host=DB_HOST, user=DB_USER, password=DB_PASS, dbname=DB_NAME
    )
    return conn


def init_db():
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS balances (
            user_id VARCHAR(255) PRIMARY KEY,
            balance BIGINT NOT NULL
        )
    """
    )
    conn.commit()
    cur.close()
    conn.close()


try:
    init_db()
except Exception as e:
    print(f"Initial DB connection failed, will retry on request: {e}")


@app.post("/transaction")
def apply_transaction():
    data = request.get_json(force=True)
    user_id = str(data["user_id"])
    amount = int(data["amount"])

    conn = get_db_connection()
    cur = conn.cursor()

    cur.execute("SELECT balance FROM balances WHERE user_id = %s", (user_id,))
    row = cur.fetchone()

    if row is None:
        cur_balance = amount
        cur.execute(
            "INSERT INTO balances (user_id, balance) VALUES (%s, %s)",
            (user_id, cur_balance),
        )
    else:
        cur_balance = row[0] + amount
        cur.execute(
            "UPDATE balances SET balance = %s WHERE user_id = %s",
            (cur_balance, user_id),
        )

    conn.commit()
    cur.close()
    conn.close()

    print(f"[COUNTER] User {user_id} balance: {cur_balance} ({amount:+d})")
    return jsonify({"balance": cur_balance})


@app.get("/balance/<user_id>")
def get_balance(user_id: str):
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute("SELECT balance FROM balances WHERE user_id = %s", (user_id,))
    row = cur.fetchone()
    cur.close()
    conn.close()

    balance = row[0] if row else 0
    return jsonify({"balance": balance})


@app.get("/balances")
def get_all_balances():
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute("SELECT user_id, balance FROM balances")
    rows = cur.fetchall()
    cur.close()
    conn.close()

    balances = {row[0]: row[1] for row in rows}
    return jsonify({"balances": balances})


@app.post("/reset")
def reset_data():
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute("DELETE FROM balances")
    conn.commit()
    cur.close()
    conn.close()
    return jsonify({"ok": True})
