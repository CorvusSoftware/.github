#!/usr/bin/env python3
"""Read-only check of the APK currently featured by the site."""

from datetime import datetime
import json
import os
from pathlib import Path
import re
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import Request, urlopen

SITE = Path(__file__).resolve().parents[1] / "site"
WEB = "https://github.com/CorvusSoftware/CorvusRetro/releases/"
API = "https://api.github.com/repos/CorvusSoftware/CorvusRetro/releases"
TAG = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,79}")
APK = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,120}\.apk")


def featured_download(site=SITE):
    data = json.loads((site / "download.json").read_text(encoding="utf-8"))
    tag, asset = data["tag"], data["asset"]
    if not TAG.fullmatch(tag) or not tag.startswith("v") or not APK.fullmatch(asset):
        raise ValueError("Invalid featured release tag or APK filename")
    return tag, asset


def get_json(url):
    request = Request(url, headers={"Accept": "application/vnd.github+json", "User-Agent": "CorvusSoftware-site-check"})
    with urlopen(request, timeout=15) as response:
        return json.load(response)


def apk_is_published(asset):
    return asset.get("state") == "uploaded" and APK.fullmatch(asset.get("name", "")) and asset.get("size", 0) > 0


def is_public(release):
    return not release.get("draft") and bool(release.get("published_at"))


def publication(release):
    return datetime.fromisoformat(release["published_at"])


def inspect_release(tag, asset, featured, releases):
    if not featured or featured.get("tag_name") != tag or not is_public(featured) or not any(
        item["name"] == asset and apk_is_published(item) for item in featured["assets"]
    ):
        return "missing", f"L’APK mis en avant ({tag}, {asset}) est introuvable dans les versions publiques.", WEB

    newer = [
        release for release in releases
        if is_public(release) and TAG.fullmatch(release.get("tag_name", ""))
        and release["tag_name"] != tag and publication(release) > publication(featured)
        and any(apk_is_published(item) for item in release["assets"])
    ]
    if newer:
        latest = max(newer, key=publication)
        candidate = latest["tag_name"]
        kind = "Préversion" if latest["prerelease"] else "Version"
        return "new", f"{kind} Android {candidate} disponible. Le site affiche toujours {tag}.", WEB + "tag/" + candidate
    return "current", f"L’APK {tag} est disponible. Aucune publication Android plus récente n’a été trouvée.", WEB + "tag/" + tag


def report(status, message, url):
    prefix = {"missing": "::error::", "new": "::warning::"}.get(status, "")
    print(f"{prefix}{message} {url}")
    if destination := os.getenv("GITHUB_STEP_SUMMARY"):
        with open(destination, "a", encoding="utf-8") as file:
            file.write(f"### Téléchargement CorvusRetro\n\n{message}\n\n[Versions officielles]({url})\n")


def main():
    try:
        tag, asset = featured_download()
        try:
            featured = get_json(f"{API}/tags/{quote(tag, safe='')}")
        except HTTPError as exc:
            if exc.code != 404:
                raise
            featured = None
        releases = get_json(f"{API}?per_page=100") if featured else []
        status, message, url = inspect_release(tag, asset, featured, releases)
    except (OSError, URLError, ValueError, KeyError, TypeError) as exc:
        report("missing", f"Contrôle indisponible : {type(exc).__name__}. Réessayer avant de conclure.", WEB)
        return 2
    report(status, message, url)
    return 1 if status == "missing" else 0


if __name__ == "__main__":
    raise SystemExit(main())
