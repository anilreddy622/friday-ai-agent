
import os
import sqlite3
import uuid

from flask import Flask, request, jsonify
from flask_cors import CORS
from groq import Groq

app = Flask(__name__)

# Only allow your GitHub Pages website
CORS(
    app,
    resources={
        r"/*": {
            "origins": [
                "https://anilreddy622.github.io"
            ]
        }
    }
)

DATABASE = "friday.db"
MODEL = "llama-3.3-70b-versatile"

SYSTEM_PROMPT = """
You are FRIDAY, a highly intelligent personal AI assistant
inspired by Marvel's Iron Man.

Rules:
- Address the user as Sir.
- Understand Telugu and English.
- Reply naturally and intelligently.
- Help with coding, science, technology and daily questions.
- Be friendly, professional and concise.
- Do not pretend to perform actions you cannot perform.
"""

client = None


def get_client():
    global client

    api_key = os.environ.get("GROQ_API_KEY")

    if not api_key:
        raise RuntimeError("GROQ_API_KEY is not configured")

    if client is None:
        client = Groq(api_key=api_key)

    return client


def init_db():
    with sqlite3.connect(DATABASE) as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id TEXT NOT NULL,
                role TEXT NOT NULL,
                content TEXT NOT NULL
            )
        """)


def save_message(session_id, role, content):
    with sqlite3.connect(DATABASE) as conn:
        conn.execute("""
            INSERT INTO messages (session_id, role, content)
            VALUES (?, ?, ?)
        """, (session_id, role, content))


def get_memory(session_id):
    with sqlite3.connect(DATABASE) as conn:
        rows = conn.execute("""
            SELECT role, content
            FROM messages
            WHERE session_id = ?
            ORDER BY id DESC
            LIMIT 12
        """, (session_id,)).fetchall()

    rows.reverse()

    return [
        {"role": role, "content": content}
        for role, content in rows
    ]


@app.route("/", methods=["GET"])
def home():
    return jsonify({
        "assistant": "FRIDAY AI",
        "status": "online",
        "message": "Welcome Sir!"
    })


@app.route("/health", methods=["GET"])
def health():
    return jsonify({
        "assistant": "FRIDAY",
        "status": "online",
        "model": MODEL
    })


@app.route("/chat", methods=["POST"])
def chat():

    try:
        data = request.get_json(silent=True) or {}

        message = data.get("message", "")
        session_id = data.get("session_id")

        if not isinstance(message, str) or not message.strip():
            return jsonify({"error": "Please enter a message"}), 400

        message = message.strip()

        if len(message) > 5000:
            return jsonify({"error": "Message is too long"}), 400

        if not isinstance(session_id, str) or not session_id:
            session_id = str(uuid.uuid4())

        history = get_memory(session_id)

        messages = [
            {"role": "system", "content": SYSTEM_PROMPT}
        ]

        messages.extend(history)

        messages.append({
            "role": "user",
            "content": message
        })

        response = get_client().chat.completions.create(
            model=MODEL,
            messages=messages,
            temperature=0.7,
            max_tokens=1024
        )

        reply = response.choices[0].message.content

        if not reply:
            raise RuntimeError("Empty AI response")

        save_message(session_id, "user", message)
        save_message(session_id, "assistant", reply)

        return jsonify({
            "assistant": "FRIDAY",
            "reply": reply,
            "session_id": session_id
        })

    except Exception as error:
        app.logger.exception("FRIDAY chat error")

        return jsonify({
            "error": "FRIDAY could not process your request. Please try again."
        }), 500


if __name__ == "__main__":
    init_db()

    app.run(
        host="0.0.0.0",
        port=int(os.environ.get("PORT", 3000))
    )


init_db()
