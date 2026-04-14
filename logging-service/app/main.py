from flask import Flask, request, jsonify
import hazelcast
import os
import json

app = Flask(__name__)

HAZELCAST_URLS = os.environ.get("HAZELCAST_URLS", "127.0.0.1:5701").split(",")

# Connect to Hazelcast cluster
client = hazelcast.HazelcastClient(
    cluster_name="dev",
    cluster_members=HAZELCAST_URLS
)

# Get or create distributed maps
_by_id = client.get_map("transactions_by_id").blocking()
_by_user = client.get_map("transactions_by_user").blocking()

@app.post("/transaction")
def add_transaction():
    data = request.get_json(force=True)
    tx = {
        "transaction_id": str(data["transaction_id"]),
        "user_id": str(data["user_id"]),
        "amount": int(data.get("amount", 0)),
        "timestamp": int(data["timestamp"]),
        "msg": str(data.get("msg", ""))
    }
    
    tx_json = json.dumps(tx)
    _by_id.put(tx["transaction_id"], tx_json)
    
    # Store list of transactions per user. 
    # To handle concurrency in distributed map safely we fetch, append, replace (or just store JSON array).
    # Assuming Hazelcast map, we need to deserialize, append, serialize.
    user_txs_json = _by_user.get(tx["user_id"])
    if user_txs_json:
        user_txs = json.loads(user_txs_json)
    else:
        user_txs = []
    user_txs.append(tx)
    _by_user.put(tx["user_id"], json.dumps(user_txs))
    
    print(f"[LOG] Received transaction: {tx}", flush=True)
    return jsonify({"ok": True})

@app.get("/transactions/<user_id>")
def get_user_transactions(user_id: str):
    user_txs_json = _by_user.get(user_id)
    if user_txs_json:
        return jsonify({"transactions": json.loads(user_txs_json)})
    return jsonify({"transactions": []})

@app.get("/transactions")
def get_all_transactions():
    keys = _by_id.key_set()
    txs = []
    for k in keys:
        txs.append(json.loads(_by_id.get(k)))
    return jsonify({"transactions": txs})

@app.post("/reset")
def reset_data():
    _by_id.clear()
    _by_user.clear()
    return jsonify({"ok": True})
