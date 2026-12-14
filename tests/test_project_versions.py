#!/usr/bin/env python3
"""Offline tests for the project version cache and its rendering."""

import json
from pathlib import Path
import sys
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import build_site  # noqa: E402
import update_project_versions as updater  # noqa: E402


def release(tag, published, draft=False, prerelease=False, repo="CorvusCore"):
    return {"tag_name": tag, "published_at": published, "draft": draft, "prerelease": prerelease,
            "html_url": f"https://github.com/CorvusSoftware/{repo}/releases/tag/{tag}"}


class LatestRelease(unittest.TestCase):
    def test_picks_most_recent_public_release(self):
        data = [release("v0.2.0", "2026-12-01T00:00:00Z", draft=True),
                release("v0.1.1", "2026-11-02T00:00:00Z", prerelease=True),
                release("v0.1.0", "2026-10-01T00:00:00Z")]
        with mock.patch.object(updater, "fetch", return_value=json.dumps(data).encode()):
            latest = updater.latest_release("CorvusCore")
        self.assertEqual(latest["tag"], "v0.1.1")
        self.assertTrue(latest["prerelease"])

    def test_no_release(self):
        with mock.patch.object(updater, "fetch", return_value=b"[]"):
            self.assertIsNone(updater.latest_release("CorvusCore"))

    def test_rejects_foreign_url(self):
        data = [release("v1.0.0", "2026-10-01T00:00:00Z", repo="Other")]
        with mock.patch.object(updater, "fetch", return_value=json.dumps(data).encode()):
            with self.assertRaises(ValueError):
                updater.latest_release("CorvusCore")

    def test_declared_version(self):
        source = {"path": "CMakeLists.txt", "pattern": r"^project\(CorvusCore VERSION ([0-9.]+)"}
        text = b"cmake_minimum_required(VERSION 3.22)\nproject(CorvusCore VERSION 0.16.0 LANGUAGES CXX)\n"
        with mock.patch.object(updater, "fetch", return_value=text):
            self.assertEqual(updater.declared_version("CorvusCore", source)["version"], "0.16.0")


class Rendering(unittest.TestCase):
    def test_cache_matches_projects(self):
        projects = json.loads((ROOT / "site" / "projects.json").read_text(encoding="utf-8"))
        build_site.load_versions(projects)

    def test_fact_variants(self):
        versions = {
            "A": {"release": {"tag": "v1.2.0", "prerelease": True, "published_at": "x",
                              "url": "https://github.com/CorvusSoftware/A/releases/tag/v1.2.0"}, "declared": None},
            "B": {"release": None, "declared": {"version": "0.3.0", "file": "f", "ref": "main"}},
            "C": {"release": None, "declared": None},
        }
        self.assertIn("Préversion v1.2.0", build_site.version_fact(versions, "A", "fr"))
        self.assertIn("Version 0.3.0, unreleased", build_site.version_fact(versions, "B", "en"))
        self.assertEqual(build_site.version_fact(versions, "C", "fr"), "")


if __name__ == "__main__":
    unittest.main()
