"""No real credentials or personal identifiers are used in these fixtures."""
import unittest

from tools.check_public import inspect


class PublicFilesTests(unittest.TestCase):
    def test_reject_local_archives_and_environment(self):
        for path in ("拆书文档/导读.md", ".env.local", "shelf.sqlite3", "正文/片段.md"):
            self.assertTrue(inspect(path, b"fixture"), path)

    def test_sensitive_examples_are_redacted(self):
        samples = ("user" + "@example.org", "/".join(("C:", "Users", "sample")),
                   "github_pat_" + "X" * 32, "https://" + "demo:demo" + "@example.org")
        for value in samples:
            messages = inspect("examples/note.md", value.encode())
            self.assertTrue(messages)
            self.assertNotIn(value, str(messages))

    def test_personal_notes_in_image_metadata_are_rejected(self):
        data = b"\x89PNG\r\n\x1a\n\x00\x00\x00\x04tEXtnote0000"
        self.assertTrue(inspect("examples/preview.png", data))

    def test_public_reference(self):
        self.assertFalse(inspect("examples/note.md", b"[demo](https://example.org/test)"))
