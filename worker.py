import fcntl
import os
import threading
import time
import traceback
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

from article import fetch_article_text
from llm import cached_exercise, generate_exercise, is_ready
from prompts_loader import load_prompts
from rss import fetch_news
import store

INTERVAL = 60
NEWS_LIMIT = 20
LOCK_PATH = Path(__file__).parent / "data" / "worker.lock"

_started = False
_lock_fh = None


def ready_news(limit=NEWS_LIMIT):
    specs = load_prompts()
    ready = []
    for item in store.latest_news(max(limit * 4, 20)):
        if is_ready(item, specs):
            ready.append(item)
        if len(ready) >= limit:
            break
    return ready


def ensure_body(item):
    if (item.get("body") or "").strip():
        return item
    print("worker: fetch article", item["id"], flush=True)
    try:
        body = fetch_article_text(item.get("link") or "")
    except Exception:
        traceback.print_exc()
        return item
    if not body:
        print("worker: empty article", item["id"], flush=True)
        return item
    store.save_body(item["id"], body)
    item = dict(item)
    item["body"] = body
    print("worker: article", item["id"], len(body), "chars", flush=True)
    return item


def _fill_item(item, specs):
    missing = [spec for spec in specs if cached_exercise(item, spec) is None]
    if not missing:
        return
    print("worker: generating", item["id"], [s["id"] for s in missing], flush=True)

    def run(spec):
        generate_exercise(item, spec, save=True)
        return spec["id"]

    with ThreadPoolExecutor(max_workers=max(1, len(missing))) as pool:
        futs = [pool.submit(run, spec) for spec in missing]
        for fut in as_completed(futs):
            try:
                print("worker: ok", item["id"], fut.result(), flush=True)
            except Exception:
                print("worker: fail", item["id"], flush=True)
                traceback.print_exc()


def tick(rss_url):
    specs = load_prompts()
    if not specs:
        return
    items = fetch_news(rss_url, NEWS_LIMIT, force=True)
    if items:
        store.upsert_news(items)
    for item in items:
        item = store.get_news(item["id"]) or item
        item = ensure_body(item)
        if not (item.get("body") or "").strip():
            continue
        if not is_ready(item, specs):
            _fill_item(item, specs)


def loop(rss_url):
    print("worker: rss loop every", INTERVAL, "s", flush=True)
    while True:
        started = time.time()
        try:
            tick(rss_url)
        except Exception:
            traceback.print_exc()
        delay = INTERVAL - (time.time() - started)
        if delay > 0:
            time.sleep(delay)


def worker_enabled():
    return os.environ.get("YLEEX_WORKER", "1").strip().lower() not in (
        "0",
        "false",
        "off",
        "no",
    )


def start(rss_url):
    global _started, _lock_fh
    if _started:
        return
    if not worker_enabled():
        print("worker: off (cache only, no RSS / no new LLM calls)", flush=True)
        return
    LOCK_PATH.parent.mkdir(parents=True, exist_ok=True)
    _lock_fh = open(LOCK_PATH, "w")
    try:
        fcntl.flock(_lock_fh, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        print("worker: skip, already running", flush=True)
        return
    _started = True
    thread = threading.Thread(target=loop, args=(rss_url,), daemon=True, name="rss-worker")
    thread.start()
