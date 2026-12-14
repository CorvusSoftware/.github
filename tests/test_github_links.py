"""Exercise the allowlist and confirmation rules without a network dependency."""

from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from check_github_links import inspect, site_link

DOC = "https://github.com/CorvusSoftware/CorvusRetro/blob/main/docs/navigation.md"


class LinkCheckTest(unittest.TestCase):
    def verify(self, *statuses):
        statuses = iter(statuses)
        return inspect(DOC, fetch=lambda url, method: next(statuses), sleep=lambda _: None)

    def test_scope_and_normalization(self):
        self.assertEqual(site_link(DOC + "?plain=1#heading"), DOC)
        self.assertIsNone(site_link("https://github.com/not-corvus/project"))
        self.assertIsNone(site_link("https://github.com/CorvusSoftware/p/releases/download/v1/test.apk"))
        self.assertIsNone(site_link("https://github.com/CorvusSoftware/p/issues/new"))
        self.assertIsNone(site_link("https://github.com@outside.example/CorvusSoftware/p"))

    def test_missing_is_confirmed(self):
        self.assertEqual(self.verify(404, 410), ("broken", 410))
        self.assertEqual(self.verify(404, 200), ("ok", 200))
        self.assertEqual(self.verify(404, 503), ("inconclusive", 503))

    def test_outages_are_not_broken_links(self):
        for code in (None, 429, 403, 502):
            with self.subTest(code=code):
                self.assertEqual(self.verify(code), ("inconclusive", code))

    def test_read_only_request_fallback(self):
        self.assertEqual(self.verify(405, 200), ("ok", 200))


if __name__ == "__main__":
    unittest.main()
