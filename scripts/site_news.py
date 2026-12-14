"""Render the published releases from one bilingual source for the journal page."""

from datetime import datetime
from html import escape
import json
from pathlib import Path
import re
from string import Template
from urllib.parse import urlsplit

LABELS = {
    "fr": {"note": "À savoir :", "link": "Voir la version"},
    "en": {"note": "What to know:", "link": "View release"},
}


def releases(site: Path) -> list:
    data = json.loads((site / "releases.json").read_text(encoding="utf-8"))
    seen = set()
    for entry in data:
        if not re.fullmatch(r"[a-z0-9][a-z0-9.-]*", entry["id"]) or entry["id"] in seen:
            raise ValueError(f'Invalid or duplicate release ID: {entry["id"]}')
        seen.add(entry["id"])
        target = urlsplit(entry["url"])
        if target.scheme != "https" or target.netloc != "github.com" or not re.fullmatch(
            r"/CorvusSoftware/[A-Za-z0-9._-]+/releases/tag/[A-Za-z0-9._-]+", target.path
        ):
            raise ValueError(f'Release does not link to an official GitHub tag: {entry["id"]}')
        if set(entry["translations"]) != set(LABELS) or not entry["published_at"].endswith("Z"):
            raise ValueError(f'Missing locale or UTC publication date: {entry["id"]}')
        for translation in entry["translations"].values():
            if any(not translation[key].strip() for key in ("date_label", "kind", "title", "summary", "note")):
                raise ValueError(f'Missing release description: {entry["id"]}')
    return sorted(data, key=lambda x: datetime.fromisoformat(x["published_at"]), reverse=True)


def release_items(site, entries, lang):
    template = Template((site / "templates" / "release-item.html").read_text(encoding="utf-8").rstrip())
    return "\n".join(
        template.substitute(**{key: escape(value) for key, value in {
            **entry["translations"][lang],
            "id": entry["id"], "release": entry["release"], "url": entry["url"],
            "date": entry["published_at"][:10],
            "note_label": LABELS[lang]["note"], "link_label": LABELS[lang]["link"],
        }.items()})
        for entry in entries
    )

