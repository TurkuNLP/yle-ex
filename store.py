import hashlib
import json
import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path

DB_PATH = Path(__file__).parent / "data" / "yleex.sqlite"


def connect():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH, timeout=60)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    return conn


def init_db():
    with closing(connect()) as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS news (
                id TEXT PRIMARY KEY,
                title TEXT NOT NULL,
                link TEXT NOT NULL,
                summary TEXT NOT NULL,
                categories TEXT NOT NULL,
                published TEXT,
                fetched_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS exercises (
                news_id TEXT NOT NULL,
                exercise_id TEXT NOT NULL,
                prompt_hash TEXT NOT NULL,
                payload TEXT NOT NULL,
                created_at TEXT NOT NULL,
                PRIMARY KEY (news_id, exercise_id)
            );
            CREATE TABLE IF NOT EXISTS overrides (
                session_id TEXT NOT NULL,
                news_id TEXT NOT NULL,
                exercise_id TEXT NOT NULL,
                payload TEXT NOT NULL,
                created_at TEXT NOT NULL,
                PRIMARY KEY (session_id, news_id, exercise_id)
            );
            """
        )
        cols = {row[1] for row in conn.execute("PRAGMA table_info(news)")}
        if "body" not in cols:
            conn.execute("ALTER TABLE news ADD COLUMN body TEXT NOT NULL DEFAULT ''")
        conn.commit()


def upsert_news(items):
    now = datetime.now(timezone.utc).isoformat()
    with closing(connect()) as conn:
        for item in items:
            conn.execute(
                """
                INSERT INTO news (id, title, link, summary, categories, published, fetched_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                    title=excluded.title,
                    link=excluded.link,
                    summary=excluded.summary,
                    categories=excluded.categories,
                    published=excluded.published,
                    fetched_at=excluded.fetched_at
                """,
                (
                    item["id"],
                    item["title"],
                    item["link"],
                    item["summary"],
                    json.dumps(item["categories"], ensure_ascii=False),
                    item.get("published"),
                    now,
                ),
            )
        conn.commit()


def save_body(news_id, body):
    with closing(connect()) as conn:
        conn.execute("UPDATE news SET body = ? WHERE id = ?", (body or "", news_id))
        conn.commit()


def latest_news(limit=10):
    with closing(connect()) as conn:
        rows = conn.execute(
            "SELECT * FROM news ORDER BY published DESC, fetched_at DESC LIMIT ?",
            (limit,),
        ).fetchall()
    return [_news_row(r) for r in rows]


def get_news(news_id):
    with closing(connect()) as conn:
        row = conn.execute("SELECT * FROM news WHERE id = ?", (news_id,)).fetchone()
    return _news_row(row) if row else None


def get_exercise(news_id, exercise_id, prompt_hash):
    with closing(connect()) as conn:
        row = conn.execute(
            """
            SELECT payload FROM exercises
            WHERE news_id = ? AND exercise_id = ? AND prompt_hash = ?
            """,
            (news_id, exercise_id, prompt_hash),
        ).fetchone()
    if not row:
        return None
    return json.loads(row["payload"])


def save_exercise(news_id, exercise_id, prompt_hash, payload):
    now = datetime.now(timezone.utc).isoformat()
    with closing(connect()) as conn:
        conn.execute(
            """
            INSERT INTO exercises (news_id, exercise_id, prompt_hash, payload, created_at)
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT(news_id, exercise_id) DO UPDATE SET
                prompt_hash=excluded.prompt_hash,
                payload=excluded.payload,
                created_at=excluded.created_at
            """,
            (news_id, exercise_id, prompt_hash, json.dumps(payload, ensure_ascii=False), now),
        )
        conn.commit()


def get_override(session_id, news_id, exercise_id):
    with closing(connect()) as conn:
        row = conn.execute(
            """
            SELECT payload FROM overrides
            WHERE session_id = ? AND news_id = ? AND exercise_id = ?
            """,
            (session_id, news_id, exercise_id),
        ).fetchone()
    if not row:
        return None
    return json.loads(row["payload"])


def save_override(session_id, news_id, exercise_id, payload):
    now = datetime.now(timezone.utc).isoformat()
    with closing(connect()) as conn:
        conn.execute(
            """
            INSERT INTO overrides (session_id, news_id, exercise_id, payload, created_at)
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT(session_id, news_id, exercise_id) DO UPDATE SET
                payload=excluded.payload,
                created_at=excluded.created_at
            """,
            (session_id, news_id, exercise_id, json.dumps(payload, ensure_ascii=False), now),
        )
        conn.commit()


def _news_row(row):
    return {
        "id": row["id"],
        "title": row["title"],
        "link": row["link"],
        "summary": row["summary"],
        "categories": json.loads(row["categories"]),
        "published": row["published"],
        "fetched_at": row["fetched_at"],
        "body": row["body"] if "body" in row.keys() else "",
    }


def hash_text(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]
