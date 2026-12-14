#!/usr/bin/env python3
"""Refresh site/project-versions.json from the public CorvusSoftware repositories.

The site build never calls the network: it reads this versioned cache. This script
asks GitHub for the latest public release of each project in site/projects.json and,
when the project declares one, reads the version written in its source tree
(CMakeLists.txt, pyproject.toml…). Only the standard library is used.

    python3 scripts/update_project_versions.py          # write the cache
    python3 scripts/update_project_versions.py --check  # exit 1 if the cache is stale
"""

import argparse
import json
import os
from pathlib import Path
import re
import sys
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import Request, urlopen

SITE = Path(__file__).resolve().parents[1] / "site"
CACHE = SITE / "project-versions.json"
ORG = "CorvusSoftware"
API = "https://api.github.com/repos/{org}/{repo}/releases?per_page=30"
RAW = "https://raw.githubusercontent.com/{org}/{repo}/{ref}/{path}"
TAG = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,79}")
VERSION = re.compile(r"\d+(?:\.\d+){1,3}(?:[-+][0-9A-Za-z.-]+)?")


def fetch(url: str, api: bool) -> bytes:
    headers = {"User-Agent": "CorvusSoftware-site-versions"}
    if api:
        headers |= {"Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28"}
        token = os.getenv("GITHUB_TOKEN")
        if token:
            headers["Authorization"] = f"Bearer {token}"
    with urlopen(Request(url, headers=headers), timeout=20) as response:
        return response.read()


def latest_release(repo: str) -> dict | None:
    """Most recent public release (prereleases included), or None if the repository has none."""
    releases = json.loads(fetch(API.format(org=ORG, repo=quote(repo)), api=True))
    public = [r for r in releases if not r.get("draft") and r.get("published_at") and TAG.fullmatch(r.get("tag_name", ""))]
    if not public:
        return None
    release = max(public, key=lambda r: r["published_at"])
    url = release["html_url"]
    if not url.startswith(f"https://github.com/{ORG}/{repo}/releases/tag/"):
        raise ValueError(f"Unexpected release URL for {repo}: {url}")
    return {
        "tag": release["tag_name"],
        "prerelease": bool(release.get("prerelease")),
        "published_at": release["published_at"],
        "url": url,
    }


def declared_version(repo: str, source: dict) -> dict:
    """Version written in a file of the default branch, e.g. project(CorvusCore VERSION 0.16.0)."""
    ref = source.get("ref", "main")
    text = fetch(RAW.format(org=ORG, repo=quote(repo), ref=quote(ref), path=quote(source["path"])), api=False).decode("utf-8")
    match = re.search(source["pattern"], text, re.MULTILINE)
    if not match or not VERSION.fullmatch(match[1]):
        raise ValueError(f"No version found in {repo}/{source['path']} with {source['pattern']!r}")
    return {"version": match[1], "file": source["path"], "ref": ref}


def collect() -> dict:
    projects = json.loads((SITE / "projects.json").read_text(encoding="utf-8"))["projects"]
    result = {}
    for name, info in projects.items():
        entry = {"release": latest_release(info["repo"]), "declared": None}
        if info.get("declared_version"):
            entry["declared"] = declared_version(info["repo"], info["declared_version"])
        result[name] = entry
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--check", action="store_true", help="report a stale cache without writing it")
    options = parser.parse_args()
    try:
        fresh = collect()
    except (HTTPError, URLError, TimeoutError) as error:
        print(f"::warning::GitHub n’a pas pu être consulté : {error}")
        return 2
    current = json.loads(CACHE.read_text(encoding="utf-8")) if CACHE.is_file() else {}
    if fresh == current:
        print("Versions des projets à jour.")
        return 0
    for name in sorted(set(fresh) | set(current)):
        if fresh.get(name) != current.get(name):
            print(f"{name} : {json.dumps(current.get(name), ensure_ascii=False)} → {json.dumps(fresh.get(name), ensure_ascii=False)}")
    if options.check:
        print("::warning::site/project-versions.json n’est plus à jour.")
        return 1
    CACHE.write_text(json.dumps(fresh, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("site/project-versions.json mis à jour ; régénérer le site avec scripts/build_site.py.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
