from pathlib import Path

import yaml

PROMPTS_DIR = Path(__file__).parent / "prompts"


def load_prompts():
    specs = []
    for path in sorted(PROMPTS_DIR.glob("*.yaml")):
        with path.open(encoding="utf-8") as f:
            data = yaml.safe_load(f) or {}
        if not data.get("id"):
            continue
        data["_path"] = str(path)
        data.setdefault("name", data["id"])
        data.setdefault("name_en", data["name"])
        data.setdefault("blurb", "")
        data.setdefault("ui", "qa")
        data.setdefault("temperature", 0.4)
        data.setdefault("system", "Reply with JSON only.")
        data.setdefault("user", "Title: {{title}}\nLead: {{summary}}")
        specs.append(data)
    return specs


def get_prompt(exercise_id):
    for spec in load_prompts():
        if spec["id"] == exercise_id:
            return spec
    return None


def render_user_prompt(spec, news):
    mapping = {
        "title": news.get("title") or "",
        "summary": news.get("summary") or "",
        "categories": ", ".join(news.get("categories") or []),
        "link": news.get("link") or "",
        "published": news.get("published") or "",
        "article": news.get("body") or "",
    }
    text = spec["user"]
    for key, value in mapping.items():
        text = text.replace("{{" + key + "}}", value)
    return text


def public_specs():
    return [
        {
            "id": s["id"],
            "name": s["name"],
            "name_en": s["name_en"],
            "blurb": s["blurb"],
            "ui": s["ui"],
            "file": Path(s["_path"]).name,
        }
        for s in load_prompts()
    ]


def prompt_docs():
    return [
        {
            "id": s["id"],
            "name": s["name"],
            "name_en": s["name_en"],
            "blurb": s["blurb"],
            "ui": s["ui"],
            "file": Path(s["_path"]).name,
            "system": s.get("system") or "",
            "user": s.get("user") or "",
        }
        for s in load_prompts()
    ]
