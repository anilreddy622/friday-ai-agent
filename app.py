
from flask import Flask, request, jsonify
from flask_cors import CORS
import ollama
import sqlite3
import uuid

app = Flask(__name__)
CORS(app)

MODEL = "qwen3:8b"
DATABASE = "friday_memory.db"

SYSTEM_PROMPT = """
You are FRIDAY, an advanced AI assistant inspired by
Marvel's Iron Man.

You are intelligent, friendly and professional.
Address the user as Sir.
Understand Telugu and English.
Respond naturally and accurately.
You are a personal AI assistant.
"""


# DATABASE SETUP
def initialize_database():
    conn = sqlite3.connect(DATABASE)

    conn.execute("""
        CREATE TABLE IF NOT EXISTS conversations (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            session_id TEXT,
            role TEXT,
            content TEXT
        )
    """)

    conn.commit()
    conn.close()


# SAVE CHAT MEMORY
def save_message(session_id, role, content):
    conn = sqlite3.connect(DATABASE)

    conn.execute(
        "INSERT INTO conversations (session_id, role, content) VALUES (?, ?, ?)",
        (session_id, role, content)
    )

    conn.commit()
    conn.close()


# LOAD CHAT MEMORY
def load_memory(session_id):
    conn = sqlite3.connect(DATABASE)

    rows = conn.execute("""
        SELECT role, content
        FROM conversations
        WHERE session_id = ?
        ORDER BY id DESC
        LIMIT 12
    """, (session_id,)).fetchall()

    conn.close()

    rows.reverse()

    return [
        {"role": role, "content": content}
        for role, content in rows
    ]


# HEALTH CHECK
@app.route("/health", methods=["GET"])
def health():

    return jsonify({
        "status": "online",
        "assistant": "FRIDAY",
        "model": MODEL
    })


# AI CHAT API
@app.route("/chat", methods=["POST"])
def chat():

    try:
        data = request.get_json(silent=True) or {}

        message = data.get("message", "").strip()

        session_id = data.get("session_id")

        if not message:
            return jsonify({
                "error": "Message cannot be empty"
            }), 400

        if not isinstance(message, str) or len(message) > 10000:
            return jsonify({
                "error": "Invalid message"
            }), 400

        if not isinstance(session_id, str) or not session_id:
            session_id = str(uuid.uuid4())

        history = load_memory(session_id)

        messages = [
            {
                "role": "system",
                "content": SYSTEM_PROMPT
            }
        ]

        messages.extend(history)

        messages.append({
            "role": "user",
            "content": message
        })

        # CONNECT TO OLLAMA AI
        response = ollama.chat(
            model=MODEL,
            messages=messages,
            think=False
        )

        reply = response["message"]["content"].strip()

        if not reply:
            raise RuntimeError("AI returned an empty response")

        # SAVE CONVERSATION
        save_message(session_id, "user", message)

        save_message(session_id, "assistant", reply)

        return jsonify({
            "reply": reply,
            "session_id": session_id,
            "assistant": "FRIDAY"
        })

    except Exception as error:

        print("FRIDAY ERROR:", error)

        return jsonify({
            "error": "FRIDAY AI is unavailable. Check Ollama.",
            "details": str(error)
        }), 500


# START SERVER
if __name__ == "__main__":

    initialize_database()

    print("==============================")
    print("   FRIDAY AI BACKEND ONLINE")
    print("==============================")

    app.run(
        host="127.0.0.1",
        port=3000,
        debug=False
    )
