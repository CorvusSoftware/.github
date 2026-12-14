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
    "home": ("guide", "news", "help"),
    "resource": ("guide", "news", "help"),
    "legal": ("guide", "news", "help"),
    "project": ("guide", "news", "help"),
}
MOBILE = ("projects", "guide", "news", "help")
ANCHORS = {"projects": "#projects", "ecosystem": "#ecosystem", "resources": "#contribute"}
GITHUB_ORG = "https://github.com/CorvusSoftware"
SITE_SOURCE = GITHUB_ORG + "/.github"
GITHUB_ICON = (
    '<svg class="icon" width="18" height="18" viewBox="0 0 16 16" aria-hidden="true" focusable="false"><path fill="currentColor" '
    'd="M8 0c4.42 0 8 3.58 8 8a8.01 8.01 0 0 1-5.45 7.59c-.4.08-.55-.17-.55-.38 0-.27.01-1.13.01-2.2 0-.75-.25-1.23-.54-1.48 '
    '1.78-.2 3.65-.88 3.65-3.95 0-.88-.31-1.59-.82-2.15.08-.2.36-1.02-.08-2.12 0 0-.67-.22-2.2.82a7.6 7.6 0 0 0-4 0C3.49 '
    '2.1 2.82 2.32 2.82 2.32c-.44 1.1-.16 1.92-.08 2.12-.51.56-.82 1.28-.82 2.15 0 3.06 1.86 3.75 3.64 3.95-.23.2-.44.55-.51 '
    '1.07-.46.21-1.61.55-2.33-.66-.15-.24-.6-.83-1.23-.82-.67.01-.27.38.01.53.34.19.73.9.82 1.13.16.45.68 1.31 2.69.94 0 '
    '.67.01 1.3.01 1.49 0 .21-.15.45-.55.38A8 8 0 0 1 0 8c0-4.42 3.58-8 8-8Z"/></svg>'
)
RSS_ICON = (
    '<svg class="icon" width="18" height="18" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.5" '
    'stroke-linecap="round" aria-hidden="true" focusable="false"><path d="M3 3a10 10 0 0 1 10 10M3 7.5A5.5 5.5 0 0 1 8.5 13"/>'
    '<circle cx="3.75" cy="12.25" r="1" fill="currentColor" stroke="none"/></svg>'
)
EXTERNAL_ICON = (
    '<svg class="arrow" width="12" height="12" viewBox="0 0 16 16" aria-hidden="true" focusable="false"><path d="M4 12 12 4M5 4h7v7" '
    'fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/></svg>'
)
CHEVRON_ICON = (
    '<svg class="chevron" width="12" height="12" viewBox="0 0 16 16" aria-hidden="true" focusable="false"><path d="m4 6 4 4 4-4" '
    'fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/></svg>'
)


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


def load_projects(manifest: dict) -> dict:
    data = json.loads(read(SITE / "projects.json"))
    listed = [name for pole in data["poles"] for name in pole["projects"]]
    if sorted(listed) != sorted(data["projects"]) or len(set(listed)) != len(listed):
        raise ValueError("Each project in site/projects.json must belong to exactly one pole")
    for name, info in data["projects"].items():
        if info["page"] is not None and info["page"] not in manifest["pages"]:
            raise ValueError(f"Unknown page for {name}: {info['page']}")
        if set(info["summary"]) != set(manifest["locales"]):
            raise ValueError(f"Missing summary translation for {name}")
    return data


def project_entries(manifest: dict, projects: dict, key: str, lang: str, route: str):
    """Yield (pole, [(name, href, summary, current, external)]) for menus and footers."""
    pages = manifest["pages"]
    for pole in projects["poles"]:
        items = []
        for name in pole["projects"]:
            info = projects["projects"][name]
            page = info["page"]
            if page:
                href, external = rel(route, pages[page]["translations"][lang]["route"]), False
            else:
                href, external = f"{GITHUB_ORG}/{info['repo']}", True
            items.append((name, href, info["summary"][lang], page == key, external))
        yield pole, items


def project_link(copy: dict, name: str, href: str, summary: str, current: bool, external: bool, detailed: bool) -> str:
    aria = ' aria-current="page"' if current else ""
    extra = f'<span class="sr-only"> {escape(copy["external"])}</span>{EXTERNAL_ICON}' if external else ""
    if detailed:
        inner = f'<strong>{escape(name)}{extra}</strong><span>{escape(summary)}</span>'
    else:
        inner = f"{escape(name)}{extra}"
    return f'<a href="{escape(href)}"{aria}>{inner}</a>'


ARROW_ICON = (
    '<svg class="arrow" width="14" height="14" viewBox="0 0 16 16" aria-hidden="true" focusable="false"><path d="M4 12 12 4M5 4h7v7" '
    'fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/></svg>'
)
VERSION_LABELS = {
    "fr": {"release": "Version", "prerelease": "Préversion", "unreleased": "Version {version}, non publiée"},
    "en": {"release": "Release", "prerelease": "Prerelease", "unreleased": "Version {version}, unreleased"},
}


def load_versions(projects: dict) -> dict:
    """Cache written by scripts/update_project_versions.py; the build itself never calls GitHub."""
    versions = json.loads(read(SITE / "project-versions.json"))
    if set(versions) != set(projects["projects"]):
        raise ValueError("site/project-versions.json must list exactly the projects of site/projects.json")
    for name, entry in versions.items():
        release = entry.get("release")
        if release and not release["url"].startswith(f"{GITHUB_ORG}/{projects['projects'][name]['repo']}/releases/tag/"):
            raise ValueError(f"Unexpected release URL for {name}")
    return versions


def version_fact(versions: dict, name: str, lang: str) -> str:
    """One <li> for .project-facts: latest public release, else the version declared in the repository."""
    if name not in versions:
        raise ValueError(f"Unknown project in version marker: {name}")
    entry, labels = versions[name], VERSION_LABELS[lang]
    if entry["release"]:
        release = entry["release"]
        label = labels["prerelease" if release["prerelease"] else "release"]
        return f'<li class="project-version"><a href="{escape(release["url"])}">{label} {escape(release["tag"])}</a></li>'
    if entry["declared"]:
        return f'<li class="project-version">{escape(labels["unreleased"].format(version=entry["declared"]["version"]))}</li>'
    return ""


POLE_NAV_LABELS = {
    "fr": {"title": "Dans le même pôle", "others": "Les autres pôles", "nav": "Autres projets CorvusSoftware"},
    "en": {"title": "In the same area", "others": "Other areas", "nav": "Other CorvusSoftware projects"},
}


def pole_nav(manifest: dict, projects: dict, name: str, key: str, lang: str, route: str) -> str:
    """Related projects at the end of a project page: same pole first, then the other poles."""
    if name not in projects["projects"]:
        raise ValueError(f"Unknown project in pole_nav marker: {name}")
    copy, labels = manifest["locales"][lang], POLE_NAV_LABELS[lang]
    same, others = [], []
    for pole, items in project_entries(manifest, projects, key, lang, route):
        cards = [
            f'<li class="{pole["id"]}">{project_link(copy, *item, detailed=True)}</li>'
            for item in items if item[0] != name
        ]
        (same if name in pole["projects"] else others).extend(cards)
    parts = [f'<nav class="pole-nav" aria-label="{escape(labels["nav"])}">']
    if same:
        parts.append(f'<h2>{escape(labels["title"])}</h2><ul class="pole-cards">{"".join(same)}</ul>')
    parts.append(f'<h2>{escape(labels["others"])}</h2><ul class="pole-cards">{"".join(others)}</ul></nav>')
    return "\n    ".join(parts)


def latest_news(manifest: dict, entries: list, lang: str, route: str, limit: int = 3) -> str:
    """Most recent releases for the home page, linking to their entry in the bilingual journal."""
    news_route = rel(route, manifest["pages"]["news"]["translations"][lang]["route"])
    items = []
    for entry in entries[:limit]:
        text = entry["translations"][lang]
        items.append(
            f'<li><a href="{escape(news_route)}#{escape(entry["id"])}">'
            f'<span class="news-home-meta"><time datetime="{entry["published_at"][:10]}">{escape(text["date_label"])}</time>'
            f'<span class="project-state">{escape(text["kind"])}</span></span>'
            f'<strong>{escape(text["title"])}</strong><span>{escape(entry["release"])}</span></a></li>'
        )
    return '<ol class="news-home-list">' + "".join(items) + "</ol>"


def nav_links(manifest: dict, projects: dict, key: str, lang: str, route: str) -> dict:
    pages, locales = manifest["pages"], manifest["locales"]
    copy = locales[lang]
    home = rel(route, pages["home"]["translations"][lang]["route"])

    def nav_tag(name: str, desktop: bool = False) -> str:
        href = home + ANCHORS[name] if name in ANCHORS else rel(route, pages[name]["translations"][lang]["route"])
        return tag(name, href, copy[name], key, "")

    entries = list(project_entries(manifest, projects, key, lang, route))
    poles = []
    for pole, items in entries:
        links = "".join(f"<li>{project_link(copy, *item, detailed=True)}</li>" for item in items)
        poles.append(
            f'            <div class="nav-pole {pole["id"]}"><p class="overline">{escape(pole["labels"][lang])}</p>'
            f"<ul>{links}</ul></div>"
        )
    project_menu = (
        f'        <details class="nav-projects" data-menu>\n'
        f'          <summary>{escape(copy["projects"])}{CHEVRON_ICON}</summary>\n'
        f'          <div class="nav-panel">\n' + "\n".join(poles) + "\n"
        f'            <a class="nav-all" href="{escape(home + ANCHORS["projects"])}">{escape(copy["all_projects"])} '
        f'<span aria-hidden="true">→</span></a>\n'
        f"          </div>\n"
        f"        </details>"
    )
    desktop = "\n".join([project_menu] + [f"        {nav_tag(name, True)}" for name in DESKTOP[pages[key]["layout"]]])
    mobile = "\n".join(f"            <li>{nav_tag(name)}</li>" for name in MOBILE)
    mobile_projects = "\n".join(
        f'            <div class="{pole["id"]}"><p class="overline">{escape(pole["labels"][lang])}</p><ul>'
        + "".join(f"<li>{project_link(copy, *item, detailed=False)}</li>" for item in items)
        + "</ul></div>"
        for pole, items in entries
    )
    lang_anchors = []
    for code, labels in locales.items():
        href = rel(route, pages[key]["translations"][code]["route"])
        current = ' aria-current="page"' if code == lang else ""
        lang_anchors.append(
            f'          <a href="{escape(href)}" hreflang="{code}" lang="{code}" '
            f'aria-label="{escape(labels["language_name"])}"{current}>{code.upper()}</a>'
        )
    footer_poles = "\n".join(
        f'        <div class="footer-col {pole["id"]}"><h2 class="overline">{escape(pole["labels"][lang])}</h2><ul>'
        + "".join(f"<li>{project_link(copy, *item, detailed=False)}</li>" for item in items)
        + "</ul></div>"
        for pole, items in entries
    )
    footer_resources = "".join(f"<li>{nav_tag(name)}</li>" for name in ("guide", "news", "help"))
    feed = rel(route, FEED_PATHS[lang])
    footer_site = (
        "".join(f"<li>{nav_tag(name)}</li>" for name in ("privacy", "legal"))
        + f'<li><a href="{SITE_SOURCE}">{escape(copy["source"])}<span class="sr-only"> {escape(copy["external"])}</span>{EXTERNAL_ICON}</a></li>'
    )
    return {
        "home": home, "desktop": desktop, "mobile": mobile, "mobile_projects": mobile_projects,
        "language_links": "\n".join(lang_anchors), "footer_poles": footer_poles,
        "footer_resources": footer_resources, "footer_site": footer_site, "feed": feed,
    }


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
    names = ("site.css", "resources.css", "navigation.css", "menu.js", "corvus-mark.svg", "apple-touch-icon.png")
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
    projects = load_projects(manifest)
    project_versions = load_versions(projects)
    year = max(item["published_at"][:4] for item in news_items) if news_items else "2026"
    for key, page in manifest["pages"].items():
        for lang, info in page["translations"].items():
            route = info["route"]
            copy = manifest["locales"][lang]
            canonical = manifest["base_url"] + route
            navigation = nav_links(manifest, projects, key, lang, route)
            notes = "".join(f"<p>{escape(line)}</p>" for line in copy["home_notes"])
            favicon = rel(route, "assets/corvus-mark.svg") + "?v=" + versions["assets/corvus-mark.svg"]
            header = header_template.substitute(
                **navigation, favicon=favicon, navigation=escape(copy["navigation"]), languages=escape(copy["languages"]),
                menu=escape(copy["menu"]), github=GITHUB_ORG, github_label=escape(copy["github"]), github_icon=GITHUB_ICON
            ).rstrip()
            footer = footer_template.substitute(
                **navigation, favicon=favicon, footer=escape(copy["footer"]), notes=notes, tagline=escape(copy["tagline"]),
                resources=escape(copy["resources"]), site=escape(copy["site"]), github=GITHUB_ORG, github_icon=GITHUB_ICON,
                rss_icon=RSS_ICON, rss=escape(copy["rss"]), year=year, brand=escape(manifest["brand"]),
            ).rstrip()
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
            if key == "home":
                body = body.replace("{{latest_news}}", latest_news(manifest, news_items, lang, route))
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
            body = re.sub(
                r"\{\{version:([A-Za-z0-9]+)\}\}",
                lambda marker: version_fact(project_versions, marker[1], lang), body
            )
            body = re.sub(
                r"\{\{pole_nav:([A-Za-z0-9]+)\}\}",
                lambda marker: pole_nav(manifest, projects, marker[1], key, lang, route), body
            ).replace("{{arrow}}", ARROW_ICON)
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
                social=social_tags(manifest, lang, info, canonical, cards.get(key)), favicon=favicon, touch_icon=rel(route, "assets/apple-touch-icon.png") + "?v=" + versions["assets/apple-touch-icon.png"], styles=styles, font=rel(route, "assets/fonts/Geist-Variable.woff2"),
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
        base_path=escape(base_path), site_css=versions["assets/site.css"],
        mark=versions["assets/corvus-mark.svg"], touch=versions["assets/apple-touch-icon.png"], **recovery_links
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
