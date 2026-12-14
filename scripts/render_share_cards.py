#!/usr/bin/env python3
"""Regenerate the optional static social JPEGs using the existing Chromium dev dependency."""

from base64 import b64encode
from html import escape
import json
import os
from pathlib import Path
import re
from string import Template

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "docs" / "assets"
SITE = ROOT / "site"


def asset_url(name, mime):
    contents = b64encode((ASSETS / name).read_bytes()).decode("ascii")
    return f"data:{mime};base64,{contents}"


def main():
    cards = json.loads((SITE / "cards.json").read_text(encoding="utf-8"))
    template = Template((SITE / "templates" / "share-card.html").read_text(encoding="utf-8"))
    jobs = [
        ("corvussoftware-share.jpg", "en", "CorvusSoftware",
         "corvussoftware.github.io/.github", "#bbdef9", "generic", "Open source")
    ]
    for card in cards.values():
        slug = card["slug"]
        accent = card["accent"]
        if not re.fullmatch(r"[a-z0-9-]+", slug) or not re.fullmatch(r"#[a-fA-F0-9]{6}", accent):
            raise ValueError(f"Invalid slug or color: {slug}")
        for lang, label in card["labels"].items():
            if lang not in {"fr", "en"}:
                raise ValueError(f"Unknown card language: {lang}")
            jobs.append((f"share-{slug}-{lang}.jpg", lang, card["name"], label,
                         accent, "project", "CorvusSoftware"))
    logo = asset_url("corvus-mark.svg", "image/svg+xml")
    raven = asset_url("raven-night.jpg", "image/jpeg")
    executable = os.getenv("CHROMIUM_EXECUTABLE")
    options = {"executable_path": executable} if executable else {}
    with sync_playwright() as pw:
        browser = pw.chromium.launch(**options)
        try:
            page = browser.new_page(viewport={"width": 1200, "height": 630}, device_scale_factor=1)
            for filename, lang, name, label, accent, layout, brand_label in jobs:
                page.set_content(template.substitute(
                    lang=lang, project=escape(name), label=escape(label), accent=accent,
                    layout=layout, brand_label=escape(brand_label), logo=logo, raven=raven,
                ), wait_until="load")
                page.evaluate("document.fonts.ready.then(() => true)")
                fits = page.evaluate("""() => [...document.querySelectorAll('h1, p, img')].every(e => {
                    const box = e.getBoundingClientRect();
                    return e.scrollWidth <= e.clientWidth && box.right <= innerWidth && box.bottom <= innerHeight
                        && (!(e instanceof HTMLImageElement) || e.naturalWidth > 0);
                })""")
                if not fits:
                    raise ValueError(f"Share card overflows or has a missing image: {filename}")
                page.screenshot(path=ASSETS / filename, type="jpeg", quality=89)
        finally:
            browser.close()


if __name__ == "__main__":
    main()
