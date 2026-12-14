#!/usr/bin/env python3
"""Smoke-test the real static site using a local Chromium browser."""

from contextlib import contextmanager
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
from threading import Thread
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
CONFIG = json.loads((ROOT / "site" / "site.json").read_text(encoding="utf-8"))


class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, format, *args):
        pass

    def copyfile(self, source, outputfile):
        try:
            super().copyfile(source, outputfile)
        except (BrokenPipeError, ConnectionResetError):
            pass


@contextmanager
def serve():
    mount = urlsplit(CONFIG["base_url"]).path.strip("/")
    with TemporaryDirectory() as tmp:
        shutil.copytree(DOCS, Path(tmp) / mount)
        handler = partial(QuietHandler, directory=tmp)
        with ThreadingHTTPServer(("127.0.0.1", 0), handler) as server:
            thread = Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                yield f"http://127.0.0.1:{server.server_port}/{mount}/"
            finally:
                server.shutdown()
                thread.join()


def route(page, base):
    origin = urlsplit(base).netloc

    def handle(req):
        url = urlsplit(req.request.url)
        if url.netloc == origin:
            req.continue_()
        elif url.netloc == "github.com" and url.path == "/CorvusSoftware.png":
            req.fulfill(path=DOCS / "assets" / "corvus-mark.svg", content_type="image/svg+xml")
        else:
            req.abort()

    page.route("**/*", handle)


def href(base, key, lang):
    return base + CONFIG["pages"][key]["translations"][lang]["route"]


def check_touch(browser, base):
    page = browser.new_page(viewport={"width": 360, "height": 800}, has_touch=True, is_mobile=True, reduced_motion="reduce")
    route(page, base)
    try:
        for lang, labels in CONFIG["locales"].items():
            page.goto(href(base, "home", lang))
            menu = page.locator(".mobile-nav")
            summary = menu.locator("summary")
            expect(summary).to_be_visible()
            expect(menu.locator(".mobile-links")).not_to_be_visible()
            summary.tap()
            expect(menu.locator(".mobile-links a")).to_have_count(4)
            assert menu.locator(".mobile-links").evaluate(
                "(e) => e.getBoundingClientRect().left >= 0 && e.getBoundingClientRect().right <= innerWidth"
            ), f"{lang}: mobile popup overflows"
            menu.get_by_role("link", name=labels["projects"], exact=True).tap()
            page.wait_for_url(href(base, "home", lang) + "#projects")
            expect(menu.locator(".mobile-links")).not_to_be_visible()
            # Return to the top before tapping the header again.
            page.goto(href(base, "home", lang))
            summary.tap()
            menu.get_by_role("link", name=labels["guide"], exact=True).tap()
            page.wait_for_url(href(base, "guide", lang), wait_until="domcontentloaded")
            expect(page.locator(".guide-steps li")).to_have_count(3)
            faq = page.locator(".faq-item").first
            faq.locator("summary").tap()
            expect(faq).to_have_attribute("open", "")
    finally:
        page.close()


def check_keyboard_and_desktop(browser, base):
    page = browser.new_page(viewport={"width": 320, "height": 720}, reduced_motion="reduce")
    route(page, base)
    try:
        for key in ("home", "guide", "privacy", "defender"):
            page.goto(href(base, key, "fr"))
            summary = page.locator(".mobile-nav summary")
            summary.focus()
            page.keyboard.press("Enter")
            expect(page.locator(".mobile-links")).to_be_visible()
            page.keyboard.press("Escape")
            expect(page.locator(".mobile-links")).not_to_be_visible()
            expect(summary).to_be_focused()
        page.set_viewport_size({"width": 1280, "height": 820})
        page.goto(href(base, "home", "en"))
        expect(page.locator(".mobile-nav summary")).not_to_be_visible()
        expect(page.locator(".menu").get_by_role("link", name="Projects", exact=True)).to_be_visible()
        expect(page.locator(".resources-home .resource-tile a")).to_have_count(3)
    finally:
        page.close()


def main():
    executable = os.getenv("CHROMIUM_EXECUTABLE")
    options = {"executable_path": executable} if executable else {}
    with serve() as base, sync_playwright() as playwright:
        browser = playwright.chromium.launch(**options)
        try:
            check_touch(browser, base)
            check_keyboard_and_desktop(browser, base)
        finally:
            browser.close()
    print("Mobile menu verified in both languages: touch, keyboard, navigation and FAQ")


if __name__ == "__main__":
    main()
