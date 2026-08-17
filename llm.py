import json
import os
import re

from openai import OpenAI

from prompts_loader import render_user_prompt
from store import get_exercise, hash_text, save_exercise

DEFAULT_MODEL = "gpt-5.6"


def _client():
    key = os.environ.get("OPENAI_API_KEY", "").strip()
    if not key:
        raise RuntimeError("OPENAI_API_KEY missing — put it in secrets.env")
    return OpenAI(api_key=key)


def _parse_json(text):
    text = (text or "").strip()
    fenced = re.search(r"```(?:json)?\s*([\s\S]*?)```", text)
    if fenced:
        text = fenced.group(1).strip()
    return json.loads(text)


def prompt_hash(news, spec):
    user_prompt = render_user_prompt(spec, news)
    return hash_text(spec.get("system", "") + "\n" + user_prompt)


def cached_exercise(news, spec):
    return get_exercise(news["id"], spec["id"], prompt_hash(news, spec))


def is_ready(news, specs):
    if not specs:
        return False
    if not (news.get("body") or "").strip():
        return False
    return all(cached_exercise(news, spec) is not None for spec in specs)


def generate_exercise(news, spec, save=True):
    user_prompt = render_user_prompt(spec, news)
    model = os.environ.get("OPENAI_MODEL", DEFAULT_MODEL).strip() or DEFAULT_MODEL
    effort = os.environ.get("OPENAI_REASONING", "medium").strip() or "medium"
    response = _client().responses.create(
        model=model,
        instructions=spec["system"],
        input=user_prompt,
        reasoning={"effort": effort},
        text={"format": {"type": "json_object"}},
    )
    payload = _parse_json(response.output_text)
    if save:
        save_exercise(news["id"], spec["id"], prompt_hash(news, spec), payload)
    return payload
