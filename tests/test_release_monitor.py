"""Deterministic tests of the read-only release monitor, without GitHub calls."""

from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from check_retro_release import inspect_release


APK = "CorvusRetro-base-release.apk"


def release(tag, day, *, draft=False, prerelease=True, asset=APK, state="uploaded", size=860956):
    return {
        "tag_name": tag, "published_at": f"2026-12-{day:02d}T12:00:00Z",
        "draft": draft, "prerelease": prerelease,
        "assets": [{"name": asset, "state": state, "size": size}],
    }


class MonitorTest(unittest.TestCase):
    def setUp(self):
        self.pinned = release("v1.0", 10)

    def test_exact_public_apk_available(self):
        self.assertEqual(inspect_release("v1.0", APK, self.pinned, [self.pinned])[0], "current")

    def test_missing_asset_or_release(self):
        for item in (None, release("v1.0", 10, asset="modules.zip"),
                     release("v1.0", 10, size=0), release("v1.0", 10, draft=True)):
            with self.subTest(item=item):
                self.assertEqual(inspect_release("v1.0", APK, item, [])[0], "missing")

    def test_ignores_drafts_old_versions_and_modules(self):
        candidates = [
            release("v1.1", 11, draft=True), release("v1.2", 12, asset="modules.zip"),
            release("v1.3", 13, state="new"), release("v0.9", 9),
        ]
        self.assertEqual(inspect_release("v1.0", APK, self.pinned, candidates)[0], "current")

    def test_reports_most_recent_public_android_candidate(self):
        candidates = [release("v1.1", 11, prerelease=False), release("v1.2", 12)]
        status, message, url = inspect_release("v1.0", APK, self.pinned, candidates)
        self.assertEqual(status, "new")
        self.assertIn("Préversion Android v1.2", message)
        self.assertTrue(url.endswith("/tag/v1.2"))


if __name__ == "__main__":
    unittest.main()
