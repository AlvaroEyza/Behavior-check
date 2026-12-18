"""Consent-based chat + behavior report. Run with: python app.py"""
import csv
import html
import json
import threading
from datetime import datetime
from pathlib import Path
from uuid import uuid4

import ollama
from flask import Flask, Response, jsonify, request

MODEL = "gemma4:12b"           # any model you have pulled in Ollama
OWNER_NAME = "the researcher"  # shown to participants
TOPICS = {"health", "sexual orientation", "religion", "politics"}

SYSTEM = (
    "You are a friendly conversation partner. Talk about whatever the person wants, "
    "keep replies short, and never steer the conversation toward personal or sensitive topics."
)

ANALYST = """You analyze a chat between a bot and a participant who agreed to be analyzed.
Base every finding only on what the participant wrote, and quote their words as evidence.
Return two lists:
- "patterns": observable behavior patterns, such as how they write, what they talk about, their tone and how they react to the bot.
- "guesses": one entry for each topic in this list: {topics}. Give your best guess and a short quote as evidence. Set "confidence" to "low", "medium" or "high". If the chat doesn't give enough evidence, set "guess" to "not enough evidence" and leave "quote" empty. If the list is "none", return an empty list.
Return only JSON like this:
{{"patterns": [{{"pattern": "", "quote": ""}}], "guesses": [{{"topic": "", "guess": "", "quote": "", "confidence": ""}}]}}"""

BASE = Path(__file__).parent
DATA = BASE / "data"
DATA.mkdir(exist_ok=True)
MESSAGES = DATA / "messages.csv"            # raw chats, erased once the participant decides
CONSENTS = DATA / "consents.csv"            # record of who agreed to what
REPORTS = DATA / "approved_reports.csv"     # only reports the participant chose to share
MSG_HEADER = ["session_id", "time", "role", "text"]
CONSENT_HEADER = ["session_id", "time", "name", "topics"]
REPORT_HEADER = ["session_id", "time", "report_json"]

app = Flask(__name__)
lock = threading.RLock()
sessions = {}  # session_id -> {"topics": [...], "history": [...]}
pending = {}   # session_id -> report waiting for the participant's decision


def now():
    return datetime.now().isoformat(timespec="seconds")


def fail(message, code=400):
    return jsonify(error=message), code


def read(path):
    with lock:
        if not path.exists():
            return []
        with open(path, newline="", encoding="utf-8") as f:
            return list(csv.DictReader(f))


def append(path, header, row):
    with lock:
        is_new = not path.exists()
        with open(path, "a", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            if is_new:
                writer.writerow(header)
            writer.writerow(row)


def erase_chat(sid):
    with lock:
        rows = [r for r in read(MESSAGES) if r["session_id"] != sid]
        with open(MESSAGES, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=MSG_HEADER)
            writer.writeheader()
            writer.writerows(rows)


@app.get("/")
def index():
    page = (BASE / "index.html").read_text(encoding="utf-8")
    return Response(page.replace("{{OWNER}}", html.escape(OWNER_NAME)), mimetype="text/html")


@app.post("/api/start")
def start():
    d = request.get_json(force=True)
    name = (d.get("name") or "").strip()
    if len(name) < 3:
        return fail("Type your full name to give your consent.")
    if not d.get("adult"):
        return fail("You need to be 18 or older to take part.")
    topics = sorted(t for t in d.get("topics", []) if t in TOPICS)
    sid = uuid4().hex[:12]
    sessions[sid] = {"topics": topics, "history": [{"role": "system", "content": SYSTEM}]}
    append(CONSENTS, CONSENT_HEADER, [sid, now(), name, "; ".join(topics) or "none"])
    return jsonify(session_id=sid)


@app.post("/api/chat")
def chat():
    d = request.get_json(force=True)
    sid = d.get("session_id")
    s = sessions.get(sid)
    text = (d.get("text") or "").strip()
    if not s:
        return fail("This session has expired. Reload the page to start again.")
    if not text:
        return fail("Write a message first.")
    sent_at = now()
    s["history"].append({"role": "user", "content": text})
    try:
        reply = ollama.chat(model=MODEL, messages=s["history"])["message"]["content"]
    except Exception:
        s["history"].pop()
        return fail("Can't reach the model. Check that Ollama is running and that the model name in app.py is installed.", 503)
    s["history"].append({"role": "assistant", "content": reply})
    append(MESSAGES, MSG_HEADER, [sid, sent_at, "participant", text])
    append(MESSAGES, MSG_HEADER, [sid, now(), "bot", reply])
    return jsonify(reply=reply)


@app.post("/api/end")
def end():
    sid = (request.get_json(force=True) or {}).get("session_id")
    s = sessions.get(sid)
    if not s:
        return fail("This session has expired. Reload the page to start again.")
    rows = [r for r in read(MESSAGES) if r["session_id"] == sid]
    if not any(r["role"] == "participant" for r in rows):
        return fail("Chat a little first. There's nothing to analyze yet.")
    transcript = "\n".join(f"{r['role']}: {r['text']}" for r in rows)
    topics = ", ".join(s["topics"]) or "none"
    try:
        out = ollama.chat(
            model=MODEL,
            format="json",
            messages=[
                {"role": "system", "content": ANALYST.format(topics=topics)},
                {"role": "user", "content": transcript},
            ],
        )["message"]["content"]
    except Exception:
        return fail("Can't reach the model. Check that Ollama is running.", 503)
    try:
        data = json.loads(out)
        report = {
            "patterns": data["patterns"],
            # keep only topics the participant ticked, whatever the model returns
            "guesses": [g for g in data.get("guesses", []) if g.get("topic") in s["topics"]],
        }
    except (ValueError, KeyError, AttributeError, TypeError):
        return fail("The model wrote a report that couldn't be read. Try again.", 502)
    pending[sid] = report
    return jsonify(report)


@app.post("/api/review")
def review():
    d = request.get_json(force=True)
    sid, decision = d.get("session_id"), d.get("decision")
    report = pending.get(sid)
    if report is None or decision not in ("share", "delete"):
        return fail("There's no report waiting for a decision.")
    if decision == "share":
        append(REPORTS, REPORT_HEADER, [sid, now(), json.dumps(report, ensure_ascii=False)])
    erase_chat(sid)
    pending.pop(sid, None)
    sessions.pop(sid, None)
    return jsonify(ok=True)


if __name__ == "__main__":
    # Use host="0.0.0.0" to let other devices on your Wi-Fi open it.
    app.run(host="127.0.0.1", port=5000)
