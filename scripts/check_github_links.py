#!/usr/bin/env python3
"""Check public CorvusSoftware GitHub links without following application actions."""

from concurrent.futures import ThreadPoolExecutor
from html.parser import HTMLParser
import os
from pathlib import Path
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit, urlunsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

DOCS = Path(__file__).resolve().parents[1] / "docs"
MISSING = {404, 410}
TIMEOUT = 8


def site_link(url):
    link = urlsplit(url)
    parts = link.path.strip("/").split("/")
    if link.scheme != "https" or link.netloc != "github.com":
        return None
    owned = parts[0].lower() == "corvussoftware" or (
        len(parts) == 3 and parts[:2] == ["orgs", "CorvusSoftware"] and parts[-1] == "repositories"
    )
    if not owned:
        return None
    # Another workflow checks the featured APK through the release API.
    if parts[2:4] == ["releases", "download"]:
        return None
    if "new" in parts[2:] or "edit" in parts[2:]:
        return None
    return urlunsplit((link.scheme, link.netloc, link.path, "", ""))


class PublicLinks(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links = set()

    def handle_starttag(self, name, pairs):
        if name != "a":
            return
        href = dict(pairs).get("href", "")
        if url := site_link(href):
            self.links.add(url)


def collect(docs=DOCS):
    parser = PublicLinks()
    for path in sorted(docs.rglob("*.html")):
        parser.feed(path.read_text(encoding="utf-8"))
    parser.close()
    return sorted(parser.links)


class GitHubOnly(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, message, headers, new_url):
        target = urlsplit(new_url)
        if target.scheme != "https" or target.netloc != "github.com" or target.path in {"/login", "/signup"}:
            raise URLError("Unexpected redirect")
        redirect = super().redirect_request(req, fp, code, message, headers, new_url)
        if redirect and req.get_method() == "HEAD":
            redirect.method = "HEAD"
        return redirect


def status(url, method):
    req = Request(url, method=method, headers={"User-Agent": "CorvusSoftware-site-link-check"})
    try:
        # No tokens or cookies, and never read or execute the response body.
        with build_opener(GitHubOnly()).open(req, timeout=TIMEOUT) as response:
            return response.status
    except HTTPError as exc:
        return exc.code
    except (OSError, URLError):
        return None


def inspect(url, fetch=status, sleep=time.sleep):
    def probe():
        result = fetch(url, "HEAD")
        return fetch(url, "GET") if result in {405, 501} else result

    first = probe()
    if first in MISSING:
        # Confirm potential removals; a transient HTTP error does not become a broken link.
        sleep(2)
        second = probe()
        if second in MISSING:
            return "broken", second
        first = second
    if first is not None and 200 <= first < 300:
        return "ok", first
    return "inconclusive", first


def main():
    urls = collect()
    if not urls:
        raise SystemExit("No public CorvusSoftware links found; run the site build first.")
    with ThreadPoolExecutor(max_workers=3) as pool:
        results = list(zip(urls, pool.map(inspect, urls)))
    ok = [url for url, (state, _) in results if state == "ok"]
    broken = [(url, code) for url, (state, code) in results if state == "broken"]
    pending = [(url, code) for url, (state, code) in results if state == "inconclusive"]
    summary = [
        "### Liens publics GitHub de CorvusSoftware",
        "",
        f"{len(ok)} vérifiés · {len(broken)} introuvables · {len(pending)} non conclusifs",
    ]
    if broken:
        summary += ["", "**Liens introuvables après deux vérifications :**"]
        summary += [f"- HTTP {code} : {url}" for url, code in broken]
    if pending:
        summary += ["", "**Non conclusifs (pas d’alerte de lien cassé) :**"]
        summary += [f"- {code or 'Pas de réponse'} : {url}" for url, code in pending]
    report = "\n".join(summary) + "\n"
    print(report, end="")
    if output := os.getenv("GITHUB_STEP_SUMMARY"):
        with open(output, "a", encoding="utf-8") as file:
            file.write(report)
    return 1 if broken else 0


if __name__ == "__main__":
    raise SystemExit(main())
