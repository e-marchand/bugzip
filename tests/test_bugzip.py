#!/usr/bin/env python3
"""Unit tests on a synthetic fixture (no real bug data in this repo).

  python3 -m unittest discover tests            run
  BUGZIP_UPDATE=1 python3 -m unittest discover tests   regenerate sample.expected.md
"""
import os
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
import bugzip  # noqa: E402

FIX = os.path.join(HERE, "fixtures", "sample.md")
EXPECTED = os.path.join(HERE, "fixtures", "sample.expected.md")


class BugzipTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(prefix="bugzip-test-")
        bugzip.OUT_DIR = cls.tmp
        with open(FIX, encoding="utf-8") as f:
            cls.src = f.read()
        cls.out = bugzip.compress(cls.src)

    def test_expected_output(self):
        got = self.out.replace(self.tmp, "<OUT>")
        if os.environ.get("BUGZIP_UPDATE"):
            with open(EXPECTED, "w", encoding="utf-8") as f:
                f.write(got)
        with open(EXPECTED, encoding="utf-8") as f:
            self.assertEqual(got, f.read())

    def test_smaller(self):
        self.assertLess(len(self.out), len(self.src) * 0.5)

    def test_title_once_and_unescaped(self):
        self.assertEqual(self.out.count("menu error with Windows path"), 1)
        self.assertIn('Open arrow: "recent" menu', self.out)

    def test_front_matter_empty_fields_dropped(self):
        self.assertNotIn("_not available_", self.out)
        self.assertNotIn("feature", self.out)

    def test_boilerplate_removed(self):
        for s in ("Thank you for your report", "CAUTION:", "This mail is sent by",
                  "--Follow--", "||", "Product:"):
            self.assertNotIn(s, self.out)

    def test_status_subjects_shortened(self):
        self.assertIn("bug manager -> Bob Durand", self.out)
        self.assertIn("Bug Manager Status: To qualify -> Queued", self.out)
        self.assertIn("duplicate of ACI0000002", self.out)

    def test_names_without_addresses(self):
        self.assertNotIn("@example.com", self.out)
        self.assertNotIn("from BugBase", self.out)

    def test_quoted_reply_cut(self):
        self.assertNotIn("must be cut", self.out)

    def test_call_chain_compacted(self):
        self.assertIn("Call chain: env_RECENT:71 < Toolbar.open:4 [development]", self.out)

    def test_stack_externalized(self):
        self.assertIn("[stack, 9 lines -> ", self.out)
        path = os.path.join(self.tmp, "ACI0000001", "01-stack.txt")
        with open(path, encoding="utf-8") as f:
            self.assertIn("VFile::Open + 19", f.read())

    def test_original_report_duplicate_dropped(self):
        self.assertNotIn("Original", self.out)

    def test_windows_line_endings(self):
        self.assertEqual(bugzip.compress(self.src.replace("\n", "\r\n")), self.out)

    def test_batch_in_place_keeps_attachments_and_is_idempotent(self):
        import contextlib
        import io
        import shutil
        d = tempfile.mkdtemp(prefix="bugzip-batch-")
        md = os.path.join(d, "ACI0000001.md")
        shutil.copy(FIX, md)
        os.makedirs(os.path.join(d, "ACI0000001"))
        att = os.path.join(d, "ACI0000001", "attachment.zip")
        open(att, "w").close()
        with contextlib.redirect_stdout(io.StringIO()):
            bugzip.batch([d])
            with open(md, encoding="utf-8") as f:
                first = f.read()
            bugzip.batch([d])                      # second run: skipped, nothing changes
        with open(md, encoding="utf-8") as f:
            self.assertEqual(f.read(), first)
        self.assertIn("[stack, 9 lines -> ACI0000001/bugzip-01-stack.txt]", first)
        self.assertTrue(os.path.exists(att))
        self.assertTrue(os.path.exists(os.path.join(d, "ACI0000001", "bugzip-01-stack.txt")))

    def test_batch_out_dir_mirrors_folders(self):
        import contextlib
        import io
        src, out = tempfile.mkdtemp(), tempfile.mkdtemp()
        os.makedirs(os.path.join(src, "team"))
        with open(FIX, encoding="utf-8") as f, \
                open(os.path.join(src, "team", "x.md"), "w", encoding="utf-8") as g:
            g.write(f.read())
        with contextlib.redirect_stdout(io.StringIO()):
            bugzip.batch([src], out)
        self.assertTrue(os.path.exists(os.path.join(out, "team", "x.md")))
        self.assertTrue(os.path.exists(os.path.join(out, "team", "x", "bugzip-01-stack.txt")))
        with open(os.path.join(src, "team", "x.md"), encoding="utf-8") as f:
            self.assertTrue(f.read().startswith("---"))   # source untouched

    def test_not_a_bug(self):
        self.assertIsNone(bugzip.compress("just some text\n"))


if __name__ == "__main__":
    unittest.main()
