"""Render the published releases from one bilingual source for HTML and RSS."""

from datetime import datetime
from email.utils import format_datetime
from html import escape
import json
from pathlib import Path
import re
from string import Template
from urllib.parse import urlsplit
import xml.etree.ElementTree as ET

ATOM = "http://www.w3.org/2005/Atom"
ET.register_namespace("atom", ATOM)
FEED_PATHS = {"fr": "rss.xml", "en": "en/rss.xml"}
LABELS = {
    "fr": {"feed": "CorvusSoftware : sorties publiées", "note": "À savoir :", "link": "Voir la version"},
    "en": {"feed": "CorvusSoftware: published releases", "note": "What to know:", "link": "View release"},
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


def rss(manifest, entries, lang):
    base = manifest["base_url"]
    news = manifest["pages"]["news"]["translations"][lang]
    root = ET.Element("rss", version="2.0")
    channel = ET.SubElement(root, "channel")
    link = base + news["route"]
    for name, value in {
        "title": LABELS[lang]["feed"], "link": link, "description": news["description"], "language": lang
    }.items():
        ET.SubElement(channel, name).text = value
    ET.SubElement(channel, f"{{{ATOM}}}link", href=base + FEED_PATHS[lang],
                  rel="self", type="application/rss+xml")
    for entry in entries:
        item = ET.SubElement(channel, "item")
        tr = entry["translations"][lang]
        url = f'{link}#{entry["id"]}'
        ET.SubElement(item, "title").text = f'{entry["release"]}: {tr["title"]}'
        ET.SubElement(item, "description").text = f'{tr["kind"]}. {tr["summary"]} {LABELS[lang]["note"]} {tr["note"]}'
        ET.SubElement(item, "link").text = url
        ET.SubElement(item, "guid", isPermaLink="true").text = url
        ET.SubElement(item, "pubDate").text = format_datetime(
            datetime.fromisoformat(entry["published_at"]), usegmt=True
        )
    ET.indent(root, space="  ")
    return '<?xml version="1.0" encoding="UTF-8"?>\n' + ET.tostring(root, encoding="unicode") + "\n"
