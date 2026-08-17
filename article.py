import html
import re
import urllib.request
from urllib.parse import urlparse, urlunparse

from bs4 import BeautifulSoup

MAX_CHARS = 12000
USER_AGENT = "YleEx/0.1 (academic language-learning prototype; local research use)"


def canonical_url(url):
    parsed = urlparse(url or "")
    return urlunparse((parsed.scheme, parsed.netloc, parsed.path, "", "", ""))


def fetch_article_text(url):
    url = canonical_url(url)
    if not url:
        return ""
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "text/html"})
    with urllib.request.urlopen(req, timeout=25) as resp:
        raw = resp.read()
    html_text = raw.decode("utf-8", "replace")
    return _extract(html_text)


def _extract(html_text):
    soup = BeautifulSoup(html_text, "html.parser")
    root = soup.select_one(".yle__article__content") or soup.select_one("article")
    if not root:
        return ""
    for junk in root.select(
        "aside, script, style, figure, .yle__article__aside, "
        ".yle__article__figure, .yle__article__links, .yle__article__footer"
    ):
        junk.decompose()
    parts = []
    for el in root.select(
        "p.yle__article__paragraph, h2.yle__article__heading, h3.yle__article__heading"
    ):
        text = html.unescape(el.get_text(" ", strip=True))
        text = re.sub(r"\s+", " ", text).strip()
        if text:
            parts.append(text)
    body = "\n\n".join(parts).strip()
    if len(body) > MAX_CHARS:
        body = body[:MAX_CHARS].rsplit(" ", 1)[0] + "…"
    return body
