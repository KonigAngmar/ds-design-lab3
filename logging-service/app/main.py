from flask import Flask, request, jsonify
import hazelcast
import os
import json
from dataclasses import asdict, dataclass

app = Flask(__name__)

HAZELCAST_URLS = os.environ.get("HAZELCAST_URLS", "hz1:5701,hz2:5701,hz3:5701").split(
    ","
)
client = hazelcast.HazelcastClient(
    cluster_name="dev", cluster_members=HAZELCAST_URLS, connect_timeout=30
)

_by_id = client.get_map("transactions_by_id").blocking()
_by_user = client.get_map("transactions_by_user").blocking()


@dataclass
class Transaction:
    transaction_id: str
    user_id: str
    amount: int
    timestamp: int
    msg: str = ""


@app.post("/transaction")
def add_transaction():
    data = request.get_json(force=True)
    tx = Transaction(
        transaction_id=str(data["transaction_id"]),
        user_id=str(data["user_id"]),
        amount=int(data.get("amount", 0)),
        timestamp=int(data["timestamp"]),
        msg=str(data.get("msg", "")),
    )

    tx_dict = asdict(tx)
    tx_json = json.dumps(tx_dict)

    _by_id.put(tx.transaction_id, tx_json)

    user_txs_json = _by_user.get(tx.user_id)
    if user_txs_json:
        user_txs = json.loads(user_txs_json)
    else:
        user_txs = []

    user_txs.append(tx_dict)
    _by_user.put(tx.user_id, json.dumps(user_txs))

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
        tx_json = _by_id.get(k)
        if tx_json:
            txs.append(json.loads(tx_json))
    return jsonify({"transactions": txs})


@app.post("/reset")
def reset_data():
    _by_id.clear()
    _by_user.clear()
    return jsonify({"ok": True})
