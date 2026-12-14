#!/usr/bin/env python3
"""Check generated routes, internal links, fragments and language pairs."""

from collections import Counter
from email.utils import parsedate_to_datetime
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urljoin, urlsplit
import xml.etree.ElementTree as ET

from build_site import DOCS, SITE, SITEMAP_NS, XHTML_NS, load_manifest, read
from site_news import ATOM, FEED_PATHS, releases


class Page(HTMLParser):
    def __init__(self, path: Path):
        super().__init__()
        self.ids = Counter()
        self.references = []
        self.alternates = []
        self.feeds = []
        self.canonicals = []
        self.language = ""
        self.robots = []
        self.feed(read(path))

    def handle_starttag(self, name, pairs):
        attrs = dict(pairs)
        if name == "html":
            self.language = attrs.get("lang", "")
        if name == "meta" and attrs.get("name") == "robots":
            self.robots.append(attrs.get("content"))
        if attrs.get("id"):
            self.ids[attrs["id"]] += 1
        for attribute in ("href", "src"):
            if attrs.get(attribute):
                self.references.append(attrs[attribute])
        if name == "source" and attrs.get("type") == "image/webp" and attrs.get("srcset"):
            self.references.extend(part.strip().split()[0] for part in attrs["srcset"].split(",") if part.strip())
        if name == "link" and attrs.get("rel") == "alternate":
            if attrs.get("type") == "application/rss+xml":
                self.feeds.append(attrs.get("href"))
            else:
                self.alternates.append((attrs.get("hreflang"), attrs.get("href")))
        if name == "meta" and attrs.get("property") == "og:image":
            self.references.append(attrs["content"])
        if name == "link" and attrs.get("rel") == "canonical":
            self.canonicals.append(attrs.get("href"))


def local_file(raw, page_url, base):
    target = urlsplit(urljoin(page_url, raw))
    if target.scheme not in {"https", "http"} or target.netloc != base.netloc:
        return None, None
    if target.scheme != base.scheme or not target.path.startswith(base.path):
        raise ValueError(f"Outside the HTTPS Pages site: {raw}")
    relative = unquote(target.path.removeprefix(base.path))
    parts = relative.split("/")
    if any(part in {".", ".."} for part in parts) or "\\" in relative:
        raise ValueError(f"Invalid local path: {raw}")
    path = DOCS / relative
    if not relative or relative.endswith("/") or path.is_dir():
        path /= "index.html"
    if not path.is_file():
        raise ValueError(f"Missing file: {raw}")
    return path, unquote(target.fragment)


def check_sitemap(expected):
    ns = {"s": SITEMAP_NS, "xhtml": XHTML_NS}
    root = ET.parse(DOCS / "sitemap.xml").getroot()
    if root.tag != f"{{{SITEMAP_NS}}}urlset":
        raise ValueError("Invalid sitemap root")
    entries = {}
    for entry in root.findall("s:url", ns):
        location = entry.findtext("s:loc", namespaces=ns)
        if location in entries:
            raise ValueError(f"Duplicate sitemap URL: {location}")
        links = entry.findall("xhtml:link", ns)
        if any(link.get("rel") != "alternate" for link in links):
            raise ValueError(f"Invalid sitemap alternate: {location}")
        entries[location] = [(link.get("hreflang"), link.get("href")) for link in links]
    if entries != expected:
        raise ValueError("Sitemap URLs or reciprocal language links do not match the pages")


def check_feed(path, base, news_route, lang, news, entries):
    root = ET.parse(DOCS / path).getroot()
    channel = root.find("channel")
    link = base + news_route
    if root.tag != "rss" or root.get("version") != "2.0" or channel is None:
        raise ValueError(f"{path}: invalid RSS 2.0 channel")
    self_link = channel.find(f"{{{ATOM}}}link")
    if self_link is None or self_link.attrib != {
        "href": base + path, "rel": "self", "type": "application/rss+xml"
    } or channel.findtext("language") != lang or channel.findtext("link") != link:
        raise ValueError(f"{path}: invalid locale, channel home or self link")
    items = channel.findall("item")
    if len(items) != len(entries):
        raise ValueError(f"{path}: RSS does not match the journal release count")
    for item, entry in zip(items, entries):
        identifier = entry["id"]
        target = f"{link}#{identifier}"
        if item.findtext("link") != target or item.findtext("guid") != target or news.ids[identifier] != 1:
            raise ValueError(f"{path}: invalid item anchor {identifier}")
        if not item.findtext("title") or not item.findtext("description"):
            raise ValueError(f"{path}: missing item content")
        parsedate_to_datetime(item.findtext("pubDate", ""))


def main():
    manifest = load_manifest()
    home = manifest["base_url"]
    base = urlsplit(home)
    parsed = {}
    expected = {}
    problems = []
    internal_links = 0

    def load_page(path):
        if path not in parsed:
            parsed[path] = Page(path)
        return parsed[path]

    def check_references(doc, url):
        nonlocal internal_links
        for identifier, count in doc.ids.items():
            if count != 1:
                problems.append(f"{url}: duplicate ID {identifier}")
        for ref in doc.references:
            try:
                target, fragment = local_file(ref, url, base)
                if target:
                    internal_links += 1
                if fragment and target.suffix == ".html" and fragment not in load_page(target).ids:
                    raise ValueError(f"Missing fragment: {ref}")
            except ValueError as exc:
                problems.append(f"{url}: {exc}")

    for page in manifest["pages"].values():
        translations = page["translations"]
        pair = [(lang, home + info["route"]) for lang, info in translations.items()]
        for lang, info in translations.items():
            path = DOCS / info["route"] / "index.html"
            url = home + info["route"]
            doc = load_page(path)
            expected[url] = pair
            if doc.language != lang or doc.alternates != pair or doc.canonicals != [url]:
                problems.append(f"{url}: inconsistent locale, alternate links or canonical URL")
            if doc.feeds != [home + FEED_PATHS[lang]]:
                problems.append(f"{url}: RSS discovery does not match its locale")
            check_references(doc, url)
    error_path = DOCS / "404.html"
    if not error_path.is_file():
        problems.append("docs/404.html is missing")
    else:
        error = load_page(error_path)
        if error.robots != ["noindex"] or error.canonicals or error.alternates:
            problems.append("404 must be marked noindex without a canonical or alternates")
        # GitHub Pages serves this document at the missing URL, not at /404.html.
        check_references(error, home + "en/missing/nested/page/")
    for lang, path in FEED_PATHS.items():
        route = manifest["pages"]["news"]["translations"][lang]["route"]
        try:
            check_feed(path, home, route, lang, load_page(DOCS / route / "index.html"), releases(SITE))
        except (ValueError, ET.ParseError, OSError) as exc:
            problems.append(str(exc))
    try:
        check_sitemap(expected)
    except (ValueError, ET.ParseError) as exc:
        problems.append(str(exc))
    if not (DOCS / ".nojekyll").is_file():
        problems.append("docs/.nojekyll is missing")
    if problems:
        print("\n".join(problems))
        return 1
    print(f"{len(expected)} pages, 404, {internal_links} internal links, bilingual sitemap and RSS verified")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
