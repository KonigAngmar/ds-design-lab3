from flask import Flask, request, jsonify
import psycopg2
import os
import time

app = Flask(__name__)

DB_HOST = os.environ.get("DB_HOST", "db")
DB_USER = os.environ.get("DB_USER", "postgres")
DB_PASS = os.environ.get("DB_PASS", "postgres")
DB_NAME = os.environ.get("DB_NAME", "counter_db")


def get_db_connection():
    return psycopg2.connect(
        host=DB_HOST, user=DB_USER, password=DB_PASS, dbname=DB_NAME
    )


def init_db():
    max_retries = 10
    for i in range(max_retries):
        try:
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
            print("DB initialized successfully", flush=True)
            return True
        except Exception as e:
            print(f"DB init attempt {i+1} failed: {e}", flush=True)
            time.sleep(2)
    return False


init_db()


@app.post("/transaction")
def apply_transaction():
    data = request.get_json(force=True)
    user_id = str(data["user_id"])
    amount = int(data["amount"])

    try:
        conn = get_db_connection()
        cur = conn.cursor()

        cur.execute(
            """
            INSERT INTO balances (user_id, balance)
            VALUES (%s, %s)
            ON CONFLICT (user_id) 
            DO UPDATE SET balance = balances.balance + EXCLUDED.balance
            RETURNING balance
        """,
            (user_id, amount),
        )

        new_balance = cur.fetchone()[0]
        conn.commit()
        cur.close()
        conn.close()

        print(
            f"[COUNTER] User {user_id} balance: {new_balance} ({amount:+d})", flush=True
        )
        return jsonify({"balance": new_balance})
    except Exception as e:
        print(f"[COUNTER] Error in apply_transaction: {e}", flush=True)
        return jsonify({"error": str(e)}), 500


@app.get("/balance/<user_id>")
def get_balance(user_id: str):
    try:
        conn = get_db_connection()
        cur = conn.cursor()
        cur.execute("SELECT balance FROM balances WHERE user_id = %s", (user_id,))
        row = cur.fetchone()
        balance = row[0] if row else 0
        cur.close()
        conn.close()
        return jsonify({"balance": balance})
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.get("/balances")
def get_all_balances():
    try:
        conn = get_db_connection()
        cur = conn.cursor()
        cur.execute("SELECT user_id, balance FROM balances")
        rows = cur.fetchall()
        balances = {row[0]: row[1] for row in rows}
        cur.close()
        conn.close()
        return jsonify({"balances": balances})
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.post("/reset")
def reset_data():
    try:
        conn = get_db_connection()
        cur = conn.cursor()
        cur.execute("DELETE FROM balances")
        conn.commit()
        cur.close()
        conn.close()
        return jsonify({"ok": True})
    except Exception as e:
        return jsonify({"error": str(e)}), 500
