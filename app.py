import os
import uuid
from datetime import datetime
from pathlib import Path

from dotenv import load_dotenv
from flask import Flask, abort, jsonify, render_template, request, session

import store
import worker
from llm import cached_exercise, generate_exercise, is_ready
from prompts_loader import get_prompt, load_prompts, prompt_docs, public_specs

ROOT = Path(__file__).parent
load_dotenv(ROOT / "secrets.env")

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "yle-ex-dev")
RSS_URL = os.environ.get(
    "RSS_URL",
    "https://feeds.yle.fi/uutiset/v1/majorHeadlines/YLE_UUTISET.rss",
)
NEWS_LIMIT = 20

store.init_db()
worker.start(RSS_URL)


def has_api_key():
    return bool(os.environ.get("OPENAI_API_KEY", "").strip())


def session_id():
    sid = session.get("sid")
    if not sid:
        sid = uuid.uuid4().hex
        session["sid"] = sid
    return sid


@app.template_filter("when")
def format_when(value):
    if not value:
        return ""
    try:
        dt = datetime.fromisoformat(value)
        return dt.strftime("%d.%m. %H:%M")
    except ValueError:
        return value[:16]


@app.context_processor
def inject_globals():
    return {
        "has_api_key": has_api_key(),
        "now": datetime.now(),
        "rss_url": RSS_URL,
        "nav_exercises": public_specs(),
        "cache_only": not worker.worker_enabled(),
    }


@app.route("/")
def dashboard():
    news = worker.ready_news(NEWS_LIMIT)
    return render_template(
        "dashboard.html",
        news=news,
        rss_error=None,
        exercises=public_specs(),
    )


@app.route("/news/<news_id>")
def news_page(news_id):
    item = store.get_news(news_id)
    specs = load_prompts()
    if not item or not is_ready(item, specs):
        abort(404)
    return render_template("news.html", item=item, exercises=public_specs())


@app.route("/tehtavat")
def tehtavat():
    return render_template("prompts.html", docs=prompt_docs())


@app.route("/tehtavat/<exercise_id>")
def tehtava(exercise_id):
    docs = [d for d in prompt_docs() if d["id"] == exercise_id]
    if not docs:
        abort(404)
    return render_template("prompt.html", doc=docs[0], docs=prompt_docs())


@app.route("/api/news")
def api_news():
    return jsonify(worker.ready_news(NEWS_LIMIT))


@app.route("/api/news/<news_id>/exercises/<exercise_id>", methods=["GET", "POST"])
def api_exercise(news_id, exercise_id):
    item = store.get_news(news_id)
    spec = get_prompt(exercise_id)
    if not item or not spec:
        abort(404)

    sid = session_id()
    force = request.args.get("force") == "1"
    if request.method == "POST":
        body = request.get_json(silent=True) or {}
        force = force or bool(body.get("force"))

    if force and request.method == "POST":
        if not worker.worker_enabled():
            return jsonify(
                {"ok": False, "error": "Välimuistitila: uusia tehtäviä ei luoda"}
            ), 403
        try:
            payload = generate_exercise(item, spec, save=False)
        except Exception as exc:
            return jsonify({"ok": False, "error": str(exc)}), 500
        store.save_override(sid, news_id, exercise_id, payload)
        source = "override"
    else:
        payload = store.get_override(sid, news_id, exercise_id)
        source = "override"
        if payload is None:
            payload = cached_exercise(item, spec)
            source = "cache"
        if payload is None:
            return jsonify({"ok": False, "error": "Ei vielä välimuistissa"}), 404

    return jsonify(
        {
            "ok": True,
            "news_id": news_id,
            "exercise_id": exercise_id,
            "ui": spec["ui"],
            "name": spec["name"],
            "source": source,
            "payload": payload,
        }
    )


@app.route("/health")
def health():
    return jsonify({"ok": True})


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=True)
