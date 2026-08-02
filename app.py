"""
app.py
------
Flask backend exposing:
  POST /api/chat      -> { message, state } -> { reply, state, complaint_id, analysis }
  GET  /api/complaints -> list of all complaints (admin)
  GET  /api/stats      -> aggregated stats for admin dashboard
  POST /api/status     -> update complaint status (admin)
  GET  /            -> citizen chat UI (static/index.html)
  GET  /admin       -> admin dashboard UI (static/admin.html)
"""

import os
from flask import Flask, request, jsonify, send_from_directory
import database as db
import chatbot

app = Flask(__name__, static_folder="static")
# In production, DEBUG must stay False (set via env var, defaults safe).
app.config["DEBUG"] = os.environ.get("FLASK_DEBUG", "0") == "1"
db.init_db()


@app.route("/")
def index():
    return send_from_directory("static", "index.html")


@app.route("/admin")
def admin():
    return send_from_directory("static", "admin.html")


@app.route("/api/chat", methods=["POST"])
def chat():
    payload = request.get_json(force=True) or {}
    message = payload.get("message", "")
    state = payload.get("state") or {"stage": "start", "pending": None}
    result = chatbot.handle_message(message, state)
    return jsonify(result)


@app.route("/api/complaints")
def complaints():
    return jsonify(db.all_complaints())


@app.route("/api/stats")
def api_stats():
    return jsonify(db.stats())


@app.route("/api/status", methods=["POST"])
def set_status():
    payload = request.get_json(force=True) or {}
    complaint_id = payload.get("id")
    status = payload.get("status")
    if not complaint_id or not status:
        return jsonify({"error": "id and status required"}), 400
    db.update_status(complaint_id, status)
    return jsonify({"ok": True})


if __name__ == "__main__":
    # Dev server only. In production this file is imported by gunicorn
    # (see Procfile / systemd unit) which never calls app.run().
    port = int(os.environ.get("PORT", 5050))
    app.run(host="0.0.0.0", port=port, debug=app.config["DEBUG"])
