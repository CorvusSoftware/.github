#!/usr/bin/env python3
"""Build the versioned static HTML and multilingual sitemap for GitHub Pages."""

import argparse
from hashlib import sha256
from html import escape
import json
from pathlib import Path
import posixpath
import re
from string import Template
from urllib.parse import urlencode, urlsplit
import xml.etree.ElementTree as ET

from check_retro_release import WEB as RETRO_RELEASES, featured_download
from site_news import FEED_PATHS, LABELS, release_items, releases, rss

ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / "site"
DOCS = ROOT / "docs"
SITEMAP_NS = "http://www.sitemaps.org/schemas/sitemap/0.9"
XHTML_NS = "http://www.w3.org/1999/xhtml"
ET.register_namespace("", SITEMAP_NS)
ET.register_namespace("xhtml", XHTML_NS)

DESKTOP = {
    "home": ("projects", "ecosystem", "news", "help"),
    "resource": ("projects", "resources"),
    "status": ("projects", "news"),
    "legal": ("projects",),
}
MOBILE = ("projects", "guide", "news", "help")
ANCHORS = {"projects": "#projects", "ecosystem": "#ecosystem", "resources": "#contribute"}


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def load_manifest() -> dict:
    manifest = json.loads(read(SITE / "site.json"))
    base = urlsplit(manifest["base_url"])
    if base.scheme != "https" or not base.netloc or not base.path.endswith("/") or base.query or base.fragment:
        raise ValueError("base_url must be an absolute HTTPS directory URL")
    languages = set(manifest["locales"])
    if languages != {"fr", "en"}:
        raise ValueError("The site must have French and English locales")
    seen = set()
    for name, page in manifest["pages"].items():
        if not re.fullmatch(r"[a-z][a-z0-9-]*", name) or page["layout"] not in DESKTOP:
            raise ValueError(f"Unknown page or layout: {name}")
        if set(page["translations"]) != languages:
            raise ValueError(f"Missing locale for {name}")
        for language, info in page["translations"].items():
            route = info["route"]
            if not re.fullmatch(r"(?:[a-z0-9-]+/)*", route) or route in seen:
                raise ValueError(f"Invalid or duplicate route: {route}")
            if (language == "en") != route.startswith("en/"):
                raise ValueError(f"Wrong locale directory: {route}")
            if not info["title"].strip() or not info["description"].strip():
                raise ValueError(f"Missing title or description: {name}/{language}")
            seen.add(route)
    return manifest


def rel(from_route: str, target: str) -> str:
    position = posixpath.relpath(target or ".", from_route or ".")
    if target.endswith("/") or not target or position in {".", ".."}:
        position += "/"
    return position


def tag(name: str, url: str, label: str, page: str, css: str = "") -> str:
    current = ' aria-current="page"' if name == page else ""
    class_attr = f' class="{css}"' if css else ""
    return f'<a{class_attr} href="{escape(url)}"{current}>{escape(label)}</a>'


def nav_links(manifest: dict, key: str, lang: str, route: str) -> dict:
    pages, locales = manifest["pages"], manifest["locales"]
    copy = locales[lang]
    home = rel(route, pages["home"]["translations"][lang]["route"])

    def nav_tag(name: str, desktop: bool = False) -> str:
        css = {"ecosystem": "ecosystem-nav", "news": "resources-nav-link"}.get(name, "") if desktop and key == "home" else ""
        href = home + ANCHORS[name] if name in ANCHORS else rel(route, pages[name]["translations"][lang]["route"])
        return tag(name, href, copy[name], "" if desktop else key, css)

    desktop = "\n".join(f"        {nav_tag(name, True)}" for name in DESKTOP[pages[key]["layout"]])
    mobile = "\n".join(f"            <li>{nav_tag(name)}</li>" for name in MOBILE)
    lang_anchors = []
    for code, labels in locales.items():
        href = rel(route, pages[key]["translations"][code]["route"])
        current = ' aria-current="page"' if code == lang else ""
        lang_anchors.append(
            f'          <a href="{escape(href)}" hreflang="{code}" lang="{code}" '
            f'aria-label="{escape(labels["language_name"])}"{current}>{code.upper()}</a>'
        )
    legal = "\n".join(f"          {nav_tag(name)}" for name in ("privacy", "legal"))
    return {"home": home, "desktop": desktop, "mobile": mobile, "language_links": "\n".join(lang_anchors), "legal_links": legal}


def social_tags(manifest: dict, lang: str, page: dict, url: str, card: dict | None) -> str:
    locales, brand = manifest["locales"], manifest["brand"]
    image = "assets/corvussoftware-share.jpg"
    image_alt = locales[lang]["social_alt"]
    if card:
        image = f'assets/share-{card["slug"]}-{lang}.jpg'
        if not (DOCS / image).is_file():
            raise ValueError(f"Missing share card: {image}")
        image_alt = f'{card["name"]}: {card["labels"][lang]}'
    tags = {
        "og:type": "website",
        "og:site_name": brand,
        "og:title": page.get("social_title", f'{page["title"]} | {brand}'),
        "og:description": page["description"],
        "og:url": url,
        "og:locale": locales[lang]["locale"],
        "og:locale:alternate": next(copy["locale"] for code, copy in locales.items() if code != lang),
        "og:image": manifest["base_url"] + image,
        "og:image:type": "image/jpeg",
        "og:image:width": "1200",
        "og:image:height": "630",
        "og:image:alt": image_alt,
    }
    return "\n".join(
        [f'  <meta property="{name}" content="{escape(value)}">' for name, value in tags.items()]
        + ['  <meta name="twitter:card" content="summary_large_image">']
    )


def asset_versions() -> dict:
    names = ("site.css", "resources.css", "navigation.css", "menu.js")
    return {f"assets/{name}": sha256((DOCS / "assets" / name).read_bytes()).hexdigest()[:10] for name in names}


def sitemap(manifest: dict) -> str:
    root = ET.Element(f"{{{SITEMAP_NS}}}urlset")
    base = manifest["base_url"]
    for page in manifest["pages"].values():
        translations = page["translations"]
        for info in translations.values():
            entry = ET.SubElement(root, f"{{{SITEMAP_NS}}}url")
            ET.SubElement(entry, f"{{{SITEMAP_NS}}}loc").text = base + info["route"]
            for lang, peer in translations.items():
                ET.SubElement(entry, f"{{{XHTML_NS}}}link", rel="alternate", hreflang=lang, href=base + peer["route"])
    ET.indent(root, space="  ")
    return "<?xml version=\"1.0\" encoding=\"UTF-8\"?>\n" + ET.tostring(root, encoding="unicode") + "\n"


def project_license(licenses: dict, repo: str, lang: str) -> str:
    entry = licenses[repo]
    if entry is None:
        text = "Licence non indiquée" if lang == "fr" else "License not listed"
    else:
        prefix = "Licence" if lang == "fr" else "License"
        url = escape(f'https://github.com/CorvusSoftware/{repo}/blob/{entry["path"]}')
        label = escape(entry["label"])
        separator = " : " if lang == "fr" else ": "
        text = f'{prefix}{separator}<a href="{url}" aria-label="{prefix} {repo}: {label}">{label}</a>'
    return f'<p class="project-license">{text}</p>'


def guide_doc_note(tag: str | None, lang: str) -> str:
    if tag:
        text = f"Documentation CorvusRetro : {tag}." if lang == "fr" else f"CorvusRetro documentation: {tag}."
    elif lang == "fr":
        text = "Documentation de développement : elle peut différer de l’APK."
    else:
        text = "Development documentation: it may differ from the APK."
    return f'<p class="guide-doc-version">{escape(text)}</p>'


def render() -> dict:
    manifest = load_manifest()
    template, header_template, footer_template = [
        Template(read(SITE / "templates" / f"{name}.html")) for name in ("page", "header", "footer")
    ]
    outputs = {}
    versions = asset_versions()
    tag_name, apk = featured_download(SITE)
    licenses = json.loads(read(SITE / "project-licenses.json"))
    docs_tag = json.loads(read(SITE / "download.json")).get("docs_tag")
    if docs_tag is not None and docs_tag != tag_name:
        raise ValueError("docs_tag must match the featured APK tag, or be removed if the docs are unverified")
    news_items = releases(SITE)
    cards = json.loads(read(SITE / "cards.json"))
    for key, page in manifest["pages"].items():
        for lang, info in page["translations"].items():
            route = info["route"]
            copy = manifest["locales"][lang]
            canonical = manifest["base_url"] + route
            navigation = nav_links(manifest, key, lang, route)
            notes = ""
            if key == "home":
                notes = '\n      <div class="footer-meta">' + "".join(f"<p>{escape(line)}</p>" for line in copy["home_notes"]) + "</div>"
            favicon = rel(route, "assets/corvus-mark.svg")
            header = header_template.substitute(
                **navigation, favicon=favicon, navigation=escape(copy["navigation"]), languages=escape(copy["languages"]), menu=escape(copy["menu"])
            ).rstrip()
            footer = footer_template.substitute(**navigation, favicon=favicon, footer=escape(copy["footer"]), notes=notes).rstrip()
            alternates = "\n".join(
                f'  <link rel="alternate" hreflang="{code}" href="{escape(manifest["base_url"] + peer["route"])}">'
                for code, peer in page["translations"].items()
            )
            css = ["assets/site.css", "assets/navigation.css"]
            if page["layout"] != "legal":
                css.insert(1, "assets/resources.css")
            styles = "\n".join(
                f'  <link rel="stylesheet" href="{rel(route, path)}?v={versions[path]}">' for path in css
            )
            script = "assets/menu.js"
            body = read(SITE / "pages" / lang / f"{key}.html").rstrip()
            if key == "guide":
                body = body.replace("{{version}}", escape(tag_name[1:])).replace(
                    "{{apk_url}}", escape(f"{RETRO_RELEASES}download/{tag_name}/{apk}")
                ).replace("{{tag_url}}", escape(f"{RETRO_RELEASES}tag/{tag_name}"))
                body = body.replace("{{guide_doc_ref}}", escape(docs_tag or "main")).replace(
                    "{{guide_doc_version}}", guide_doc_note(docs_tag, lang)
                )
            if key == "news":
                body = body.replace("{{release_items}}", release_items(SITE, news_items, lang)).replace(
                    "{{feed_url}}", escape(rel(route, FEED_PATHS[lang]))
                )
            if key in {"guide", "help"}:
                draft = read(SITE / "feedback" / f"corvusretro-{lang}.md")
                issue_url = "https://github.com/CorvusSoftware/CorvusRetro/issues/new?" + urlencode({"body": draft})
                body = body.replace("{{retro_issue_url}}", escape(issue_url))
            body = re.sub(
                r"\{\{license:([A-Za-z0-9]+)\}\}",
                lambda marker: project_license(licenses, marker[1], lang), body
            )
            if "{{" in body:
                raise ValueError(f"Unresolved page template marker: {lang}/{key}")
            main = re.fullmatch(r'(\s*<main\b[^>]*\sid="main"[^>]*)(>[\s\S]*</main>)', body)
            if not main:
                raise ValueError(f'Source must contain a main section with id="main": {lang}/{key}')
            # The skip link moves keyboard focus to main without adding a tab stop.
            body = f'{main[1]} tabindex="-1"{main[2]}'
            outputs[DOCS / route / "index.html"] = template.substitute(
                lang=lang, title=escape(info["title"] if key == "home" else f'{info["title"]} | {manifest["brand"]}'),
                description=escape(info["description"]), canonical=escape(canonical), alternates=alternates,
                rss_link=(
                    f'  <link rel="alternate" type="application/rss+xml" href="{escape(manifest["base_url"] + FEED_PATHS[lang])}" '
                    f'title="{escape(LABELS[lang]["feed"])}">'
                ),
                social=social_tags(manifest, lang, info, canonical, cards.get(key)), favicon=favicon, styles=styles, font=rel(route, "assets/fonts/Geist-Variable.woff2"),
                menu_script=f"{rel(route, script)}?v={versions[script]}", skip=escape(copy["skip"]),
                header=header, body=body, footer=footer
            )
    base_path = urlsplit(manifest["base_url"]).path
    recovery_links = {
        f"{lang}_{key}": escape(base_path + info["route"])
        for key in ("home", "news")
        for lang, info in manifest["pages"][key]["translations"].items()
    }
    outputs[DOCS / "404.html"] = Template(read(SITE / "templates" / "404.html")).substitute(
        base_path=escape(base_path), site_css=versions["assets/site.css"], **recovery_links
    )
    for lang, path in FEED_PATHS.items():
        outputs[DOCS / path] = rss(manifest, news_items, lang)
    outputs[DOCS / "sitemap.xml"] = sitemap(manifest)
    return outputs


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="compare generated files without writing")
    options = parser.parse_args()
    outputs = render()
    if options.check:
        stale = [
            str(path.relative_to(ROOT)) for path, content in outputs.items()
            if not path.is_file() or path.read_bytes() != content.encode("utf-8")
        ]
        unlisted = sorted(
            str(path.relative_to(ROOT)) for path in DOCS.rglob("index.html") if path not in outputs
        )
        if stale or unlisted:
            for name in stale:
                print(f"Out of date: {name}")
            for name in unlisted:
                print(f"Not listed in site/site.json: {name}")
            print("Run python3 scripts/build_site.py and commit the generated files.")
            return 1
        print(f"Generated files verified: {len(outputs) - 4} pages, 404, RSS feeds and sitemap")
        return 0
    for path, content in outputs.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8", newline="\n")
    print(f"Generated {len(outputs) - 4} pages, 404, RSS feeds and sitemap")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
