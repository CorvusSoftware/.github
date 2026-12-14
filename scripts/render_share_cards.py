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
    projects = json.loads((SITE / "projects.json").read_text(encoding="utf-8"))
    pages = {info["page"]: name for name, info in projects["projects"].items()}
    poles = {name: pole for pole in projects["poles"] for name in pole["projects"]}
    jobs = [
        ("corvussoftware-share.jpg", "en", "CorvusSoftware",
         "corvussoftware.github.io/.github", "#dfe7f3", "generic", "Open source")
    ]
    for key, card in cards.items():
        slug = card["slug"]
        accent = card["accent"]
        if not re.fullmatch(r"[a-z0-9-]+", slug) or not re.fullmatch(r"#[a-fA-F0-9]{6}", accent):
            raise ValueError(f"Invalid slug or color: {slug}")
        for lang, label in card["labels"].items():
            if lang not in {"fr", "en"}:
                raise ValueError(f"Unknown card language: {lang}")
            pole = poles[pages[key]]["labels"][lang]
            layout = "project long" if len(card["name"]) > 12 else "project"
            jobs.append((f"share-{slug}-{lang}.jpg", lang, card["name"], label, accent, layout, pole))
    logo = asset_url("corvus-mark.svg", "image/svg+xml")
    raven = asset_url("raven-night.jpg", "image/jpeg")
    font_sans = asset_url("fonts/Geist-Variable.woff2", "font/woff2")
    font_mono = asset_url("fonts/GeistMono-Variable.woff2", "font/woff2")
    executable = os.getenv("CHROMIUM_EXECUTABLE")
    options = {"executable_path": executable} if executable else {}
    with sync_playwright() as pw:
        browser = pw.chromium.launch(**options)
        try:
            page = browser.new_page(viewport={"width": 1200, "height": 630}, device_scale_factor=1)
            for filename, lang, name, label, accent, layout, pole in jobs:
                page.set_content(template.substitute(
                    lang=lang, project=escape(name), label=escape(label), accent=accent,
                    layout=layout, pole=escape(pole), logo=logo, raven=raven,
                    font_sans=font_sans, font_mono=font_mono,
                ), wait_until="load")
                page.evaluate("document.fonts.ready.then(() => true)")
                if not page.evaluate("document.fonts.check('640 80px Geist') && document.fonts.check('500 18px \"Geist Mono\"')"):
                    raise ValueError(f"Share card fonts did not load: {filename}")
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
