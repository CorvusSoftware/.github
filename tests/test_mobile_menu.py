#!/usr/bin/env python3
"""Smoke-test the real static site using a local Chromium browser."""

from contextlib import contextmanager
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
import os
import re
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
from threading import Thread
from urllib.parse import parse_qs, urlsplit

from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
CONFIG = json.loads((ROOT / "site" / "site.json").read_text(encoding="utf-8"))
PROJECTS = json.loads((ROOT / "site" / "projects.json").read_text(encoding="utf-8"))


MOUNT = urlsplit(CONFIG["base_url"]).path.strip("/")


class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, format, *args):
        pass

    def send_error(self, code, message=None, explain=None):
        if code != 404 or not urlsplit(self.path).path.startswith(f"/{MOUNT}/"):
            return super().send_error(code, message, explain)
        content = (DOCS / "404.html").read_bytes()
        self.send_response(404)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(content)))
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(content)

    def copyfile(self, source, outputfile):
        try:
            super().copyfile(source, outputfile)
        except (BrokenPipeError, ConnectionResetError):
            pass


@contextmanager
def serve():
    with TemporaryDirectory() as tmp:
        shutil.copytree(DOCS, Path(tmp) / MOUNT)
        handler = partial(QuietHandler, directory=tmp)
        with ThreadingHTTPServer(("127.0.0.1", 0), handler) as server:
            thread = Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                yield f"http://127.0.0.1:{server.server_port}/{MOUNT}/"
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
        projects = page.locator(".nav-projects")
        expect(projects.locator("summary")).to_have_text("Projects")
        expect(projects.locator(".nav-panel")).not_to_be_visible()
        projects.locator("summary").click()
        panel_links = projects.locator(".nav-panel a")
        expect(panel_links).to_have_count(len(PROJECTS["projects"]) + 1)
        expect(projects.get_by_role("link", name="All projects", exact=True)).to_be_visible()
        page.keyboard.press("Escape")
        expect(projects.locator(".nav-panel")).not_to_be_visible()
        expect(projects.locator("summary")).to_be_focused()
        projects.locator("summary").click()
        projects.get_by_role("link", name="All projects", exact=True).click()
        page.wait_for_url(href(base, "home", "en") + "#projects")
        expect(projects.locator(".nav-panel")).not_to_be_visible()
        expect(page.locator(".site-footer .footer-col a")).to_have_count(len(PROJECTS["projects"]) + 6)
        expect(page.locator(".resources-home .resource-tile a")).to_have_count(3)
    finally:
        page.close()


def check_download_and_skip(browser, base):
    urls = []
    for width, lang in ((360, "fr"), (1280, "en")):
        page = browser.new_page(viewport={"width": width, "height": 800}, reduced_motion="reduce")
        route(page, base)
        try:
            page.goto(href(base, "home", lang))
            page.keyboard.press("Tab")
            skip = page.get_by_role("link", name=CONFIG["locales"][lang]["skip"], exact=True)
            expect(skip).to_be_focused()
            expect(skip).to_be_in_viewport()
            expect(skip).to_have_css("outline-width", "3px")
            page.keyboard.press("Enter")
            expect(page.locator("main")).to_be_focused()
            page.keyboard.press("Tab")
            expect(page.locator("main a").first).to_be_focused()

            anchor = page.locator(".retro-intro").get_by_role(
                "link", name="Téléchargement Android" if lang == "fr" else "Android download"
            )
            anchor.click()
            page.wait_for_url(href(base, "guide", lang) + "#download")
            panel = page.locator("#download")
            expect(panel).to_be_in_viewport()
            expect(panel).to_contain_text("Préversion" if lang == "fr" else "Prerelease")
            expect(panel).to_contain_text("Android 8.0")
            asset = panel.get_by_role("link", name=re.compile(r"APK"))
            url = asset.get_attribute("href")
            assert url, f"{lang}: missing APK URL"
            prefix = "https://github.com/CorvusSoftware/CorvusRetro/releases/"
            match = re.fullmatch(re.escape(prefix) + r"download/v(\d+\.\d+\.\d+)/CorvusRetro-\1-base-release\.apk", url)
            assert match, f"{lang}: APK is not a versioned CorvusRetro release asset"
            version = match[1]
            expect(panel).to_contain_text(f"CorvusRetro {version}")
            expect(panel.locator(".download-actions a").last).to_have_attribute("href", prefix + "tag/v" + version)
            urls.append(url)
        finally:
            page.close()
    assert len(set(urls)) == 1, "The two languages must offer the same APK"


def check_error_page(browser, base):
    for width, lang, label in ((320, "fr", "Accueil"), (1280, "en", "Home")):
        page = browser.new_page(viewport={"width": width, "height": 800}, java_script_enabled=False)
        route(page, base)
        try:
            response = page.goto(base + "en/unknown/deep/path/")
            assert response and response.status == 404
            expect(page.get_by_role("heading", name="404")).to_be_visible()
            expect(page.get_by_role("heading", name="Le corbeau a perdu la piste.")).to_be_visible()
            expect(page.get_by_role("heading", name="The raven lost the trail.")).to_be_visible()
            expect(page.locator(".error-art img")).to_have_attribute("src", f"/{MOUNT}/assets/raven-night.jpg")
            assert page.locator(".error-art img").evaluate("(e) => e.complete && e.naturalWidth > 0")
            assert page.locator("body").evaluate("(e) => e.scrollWidth <= innerWidth")
            page.get_by_role("link", name=label, exact=True).click()
            page.wait_for_url(href(base, "home", lang))
        finally:
            page.close()


def check_share_cards_and_news(browser, base):
    page = browser.new_page(viewport={"width": 390, "height": 800})
    route(page, base)
    try:
        cards = {key: card["slug"] for key, card in json.loads((ROOT / "site" / "cards.json").read_text(encoding="utf-8")).items()}
        assert {info["page"] for info in PROJECTS["projects"].values()} <= set(cards), "Every project page needs a share card"
        origin = CONFIG["base_url"]
        for lang, label in (("fr", "S’abonner aux sorties (RSS)"), ("en", "Subscribe to releases (RSS)")):
            page.goto(href(base, "news", lang))
            feed = "rss.xml" if lang == "fr" else "en/rss.xml"
            link = page.get_by_role("link", name=label)
            expect(link).to_be_visible()
            assert link.evaluate("(a) => a.href") == base + feed
            for key, project in cards.items():
                page.goto(href(base, key, lang))
                image = page.locator('meta[property="og:image"]').get_attribute("content")
                target = f"assets/share-{project}-{lang}.jpg"
                assert image == origin + target, (key, lang, image)
                expect(page.locator('meta[name="twitter:card"]')).to_have_attribute("content", "summary_large_image")
                response = page.goto(base + target)
                assert response and response.ok and response.headers["content-type"] == "image/jpeg"
                assert page.locator("img").evaluate("(e) => [e.naturalWidth, e.naturalHeight]") == [1200, 630]
    finally:
        page.close()


def check_screenshot_tour(browser, base):
    assets = DOCS / "assets"
    original = (assets / "corvusretro-android.jpg").stat().st_size
    for pixels in (480, 768):
        assert (assets / f"corvusretro-android-{pixels}.webp").stat().st_size < original * .4
    for width, ratio, lang, expected, label in (
        (360, 2, "fr", "480.webp", "Voir les repères sur la capture"),
        (390, 3, "en", "768.webp", "See the screenshot guide"),
    ):
        page = browser.new_page(viewport={"width": width, "height": 780},
                                device_scale_factor=ratio, java_script_enabled=False)
        route(page, base)
        try:
            page.goto(href(base, "home", lang))
            capture = page.locator(".retro-shot img")
            capture.scroll_into_view_if_needed()
            page.wait_for_load_state("load")
            assert capture.evaluate("(e) => e.currentSrc").endswith(expected)
            page.get_by_role("link", name=label, exact=True).click()
            page.wait_for_url(href(base, "guide", lang) + "#tour")
            tour = page.locator(".guide-tour")
            expect(tour).to_be_in_viewport()
            expect(tour.get_by_role("listitem")).to_have_count(3)
            expect(tour.locator(".tour-markers")).to_have_attribute("aria-hidden", "true")
            expect(tour.locator(".tour-marker")).to_have_count(3)
            page.wait_for_load_state("load")
            assert tour.locator("img").evaluate(
                "(e) => e.complete && e.naturalWidth > 0 && e.currentSrc.endsWith('.webp')"
            )
            assert page.locator("body").evaluate("(e) => e.scrollWidth <= innerWidth")
        finally:
            page.close()


def check_raven_home_and_draft(browser, base):
    statuses = {
        "fr": ("Préversion", "Prototype", "En développement"),
        "en": ("Prerelease", "Prototype", "In development"),
    }
    for lang in CONFIG["locales"]:
        page = browser.new_page(viewport={"width": 320, "height": 800}, reduced_motion="reduce",
                                java_script_enabled=False)
        route(page, base)
        try:
            home = href(base, "home", lang)
            page.goto(home)
            hero = page.locator(".raven-home")
            raven = hero.get_by_role("img")
            expect(raven).to_be_visible()
            assert raven.evaluate("(img) => img.complete && img.naturalWidth > 0")
            assert raven.evaluate("(img) => img.currentSrc").endswith("/assets/raven-night-480.webp")
            expect(hero.locator("figure figcaption")).to_have_count(0)
            for width in (320, 390, 768, 769, 1024, 1440):
                page.set_viewport_size({"width": width, "height": 800})
                bounds = page.evaluate("""() => ({
                    viewport: innerWidth, actual: document.body.scrollWidth,
                    outliers: [...document.querySelectorAll('body *')]
                        .filter(e => e.getBoundingClientRect().right > innerWidth + 1)
                        .slice(0, 8).map(e => [e.localName, e.getAttribute('class'), e.getBoundingClientRect().right])
                })""")
                assert bounds["actual"] <= bounds["viewport"], f"{lang}/{width}: horizontal overflow {bounds}"
            paths = hero.locator(".raven-cards").get_by_role("link")
            expect(paths).to_have_count(3)
            for idx, (key, fragment) in enumerate((("guide", "#download"), ("llm", ""), ("defender", ""))):
                assert paths.nth(idx).evaluate("(a) => a.href") == href(base, key, lang) + fragment
                expect(paths.nth(idx)).to_contain_text(statuses[lang][idx])
            page.set_viewport_size({"width": 390 if lang == "fr" else 1440, "height": 800})
            # Reload at the final width: rapid viewport changes can leave Chromium's
            # fragment scroll target out of date in headless runs.
            page.goto(home)
            hero.locator(".raven-primary").click()
            page.wait_for_url(home + "#projects")
            expect(page.locator("#catalog")).to_be_in_viewport()
            paths.first.click()
            page.wait_for_url(href(base, "guide", lang) + "#download")
            shortcuts = page.locator(".guide-shortcuts").get_by_role("link")
            expect(shortcuts).to_have_count(3)
            for idx, section in enumerate(("#download", "#tour", "#faq")):
                assert shortcuts.nth(idx).get_attribute("href") == section
                shortcuts.nth(idx).click()
                page.wait_for_url(href(base, "guide", lang) + section)
                expect(page.locator(section)).to_be_in_viewport()
            draft = page.locator(".guide-report .issue-draft").get_attribute("href")
            assert draft
            url = urlsplit(draft)
            assert (url.scheme, url.netloc, url.path) == (
                "https", "github.com", "/CorvusSoftware/CorvusRetro/issues/new"
            )
            params = parse_qs(url.query)
            assert list(params) == ["body"] and len(params["body"]) == 1
            body = params["body"][0]
            markers = {
                "fr": ("Version de CorvusRetro", "Appareil et version", "Étapes pour reproduire", "Résultat obtenu"),
                "en": ("CorvusRetro version", "Device and Android version", "Steps to reproduce", "Actual result"),
            }[lang]
            assert all(f"### {marker}" in body for marker in markers)
            assert body == (ROOT / "site" / "feedback" / f"corvusretro-{lang}.md").read_text(encoding="utf-8")
            page.goto(href(base, "help", lang))
            expect(page.locator(".issue-draft")).to_have_attribute("href", draft)
        finally:
            page.close()


def check_repository_licenses_and_faq_links(browser, base):
    licenses = json.loads((ROOT / "site" / "project-licenses.json").read_text(encoding="utf-8"))
    download = json.loads((ROOT / "site" / "download.json").read_text(encoding="utf-8"))
    ref = download.get("docs_tag") or "main"
    for lang, width in (("fr", 390), ("en", 1280)):
        page = browser.new_page(viewport={"width": width, "height": 800}, reduced_motion="reduce",
                                java_script_enabled=False)
        route(page, base)
        try:
            page.goto(href(base, "home", lang))
            cards = page.locator(".card")
            expect(cards.locator(".project-license")).to_have_count(len(licenses))
            for repo, license in licenses.items():
                card = cards.filter(has=page.get_by_role("heading", name=repo, exact=True))
                row = card.locator(".project-license")
                expect(row).to_have_count(1)
                if license is None:
                    expect(row).to_have_text("Licence non indiquée" if lang == "fr" else "License not listed")
                    expect(row.locator("a")).to_have_count(0)
                else:
                    expect(row.get_by_role("link")).to_have_attribute(
                        "href", f'https://github.com/CorvusSoftware/{repo}/blob/{license["path"]}'
                    )
                    expect(row.get_by_role("link")).to_contain_text(license["label"])

            page.goto(href(base, "defender", lang))
            license_link = page.locator(".project-license").get_by_role("link")
            expect(license_link).to_have_attribute("href", "https://github.com/CorvusSoftware/cDefensor/blob/main/LICENSE")
            expect(license_link).to_have_text("AGPL v3")

            guide = href(base, "guide", lang)
            for anchor in ("faq-no-core", "faq-game-missing", "faq-save-state"):
                # Go through a different document so the next navigation starts with all answers closed.
                page.goto(href(base, "home", lang))
                page.goto(f"{guide}#{anchor}")
                answer = page.locator(f".faq-answer[id='{anchor}']")
                expect(answer).to_be_visible()
                expect(answer).to_be_in_viewport()
                expect(answer.locator("xpath=..")).to_have_attribute("open", "")
                expect(answer.locator(".faq-permalink a")).to_have_attribute("href", f"#{anchor}")
            for doc in ("individual-cores.md", "navigation.md"):
                link = page.locator(f'a[href$="/docs/{doc}"]')
                expect(link).to_have_count(2)
                for anchor in link.all():
                    expect(anchor).to_have_attribute(
                        "href", f"https://github.com/CorvusSoftware/CorvusRetro/blob/{ref}/docs/{doc}"
                    )
        finally:
            page.close()


def check_project_pages(browser, base):
    """Each project sheet keeps the shared template, links its neighbours and fits a 320 px screen."""
    page = browser.new_page(viewport={"width": 320, "height": 800}, reduced_motion="reduce")
    route(page, base)
    try:
        for name, info in PROJECTS["projects"].items():
            key = info["page"]
            if CONFIG["pages"][key]["layout"] != "project":
                continue
            for lang in CONFIG["locales"]:
                page.goto(href(base, key, lang))
                expect(page.get_by_role("heading", level=1)).to_have_text(name)
                for section in ("#usage", "#architecture", "#start", "#contribute"):
                    expect(page.locator(f"main {section} h2")).to_have_count(1)
                expect(page.locator(".pole-nav a")).to_have_count(len(PROJECTS["projects"]) - 1)
                expect(page.locator(".nav-projects a[aria-current='page']")).to_have_count(1)
                assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), f"{lang}/{key}: horizontal overflow"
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
            check_download_and_skip(browser, base)
            check_error_page(browser, base)
            check_share_cards_and_news(browser, base)
            check_screenshot_tour(browser, base)
            check_raven_home_and_draft(browser, base)
            check_repository_licenses_and_faq_links(browser, base)
            check_project_pages(browser, base)
        finally:
            browser.close()
    print("Bilingual site verified: touch menu, keyboard and skip link, FAQ, APK links, 404, RSS, share cards, responsive tour, Grand Corbeau entry paths, issue draft, licenses, FAQ permalinks and project sheets")


if __name__ == "__main__":
    main()
