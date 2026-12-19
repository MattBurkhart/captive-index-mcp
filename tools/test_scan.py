"""Tests of the scan (tools/scan.py), with its controls: a copy of the repository is clean, and one plant of each
kind is found, by file and kind. Every planted text is built here from parts, so this file holds none of them.

Run with: python3 -I -B -m unittest discover -s tools -p "test_*.py"
"""
import hashlib
import io
import json
import shutil
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import scan  # noqa: E402

LABEL = "D" + "-SITE-" + "999"
QUESTION_LABEL = "J" + "Q-" + "12"
BARRED_WORD = "Quill" + "feather"
EMAIL = "someone" + "@" + "example" + ".org"
HOME = "/" + "Users" + "/someone/notes.txt"
BRIEF = "Build" + "_Brief_" + "x_v1.md"
STOP = "St" + "op 2"
TOKEN = "gh" + "p_" + "a" * 36


class TheScan(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp(prefix="captive-index-scan-"))
        cls.copy = cls.tmp / "repo"
        shutil.copytree(scan.ROOT, cls.copy, ignore=shutil.ignore_patterns(".git", "node_modules", "__pycache__"))
        cls.barred = scan.load_barred(scan.BARRED)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def plant(self, rel, text):
        """Plant a text in a file of the copy, scan, then take it out. The hits, as (file, kind)."""
        p = self.copy / rel
        old = p.read_bytes() if p.exists() else None
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text((old.decode() if old else "") + "\n" + text + "\n", encoding="utf-8")
        try:
            return scan.scan(self.copy, self.barred)
        finally:
            if old is None:
                p.unlink()
            else:
                p.write_bytes(old)

    def test_the_repository_is_clean(self):
        self.assertEqual(scan.scan(self.copy, self.barred), [])

    def test_a_record_label_is_found(self):
        self.assertEqual(self.plant("README.md", f"As {LABEL} rules."), [("README.md", "record label")])
        self.assertEqual(self.plant("README.md", f"See {QUESTION_LABEL}."), [("README.md", "record label")])

    def test_a_barred_name_is_found_as_a_whole_word_only(self):
        self.assertEqual(self.plant("notes.txt", f"Written by {BARRED_WORD}, Inc."), [("notes.txt", "barred name")])
        self.assertEqual(self.plant("notes.txt", f"{BARRED_WORD}s and x{BARRED_WORD}"), [])
        self.assertEqual(self.plant("notes.txt", BARRED_WORD.lower()), [])

    def test_an_account_identifier_is_found(self):
        self.assertEqual(self.plant("server/src/x.ts", f"// {EMAIL}"), [("server/src/x.ts", "account identifier")])
        self.assertEqual(self.plant("reference/x.txt", f"open {HOME}"), [("reference/x.txt", "account identifier")])
        self.assertEqual(self.plant("x.txt", TOKEN), [("x.txt", "account identifier")])

    def test_an_address_with_a_home_folder_in_its_path_is_not_an_account(self):
        self.assertEqual(self.plant("x.txt", "https://www.example.gov/home/showdocument/1"), [])

    def test_a_working_paper_name_is_found(self):
        self.assertEqual(self.plant("README.md", f"From {BRIEF}."), [("README.md", "working paper name")])
        self.assertEqual(self.plant("README.md", f"Done at {STOP}."), [("README.md", "working paper name")])

    def test_a_file_name_is_scanned_too(self):
        self.assertEqual(self.plant(BRIEF, "plain words"), [(BRIEF, "working paper name")])

    def test_the_output_names_the_file_and_kind_never_the_text(self):
        p = self.copy / "README.md"
        old = p.read_bytes() if p.exists() else b""
        p.write_text(old.decode() + f"\n{LABEL} {EMAIL} {BARRED_WORD}\n", encoding="utf-8")
        try:
            out = io.StringIO()
            with redirect_stdout(out):
                code = scan.main(["--root", str(self.copy)])
        finally:
            p.write_bytes(old)
        self.assertEqual(code, 1)
        text = out.getvalue()
        for found in (LABEL, EMAIL, BARRED_WORD):
            self.assertNotIn(found, text)
        self.assertIn("README.md: record label", text)
        self.assertIn("README.md: account identifier", text)
        self.assertIn("README.md: barred name", text)

    def test_a_broken_list_stops_the_scan(self):
        good = json.loads(scan.BARRED.read_text())
        broken = [
            {**good, "sha256": []},
            {**good, "count": good["count"] + 1},
            {**good, "list_sha256": "0" * 64},
            {**good, "sha256": list(reversed(good["sha256"]))},
        ]
        for doc in broken:
            p = self.tmp / "list.json"
            p.write_text(json.dumps(doc))
            with self.assertRaises(scan.ListError):
                scan.load_barred(p)
        with self.assertRaises(scan.ListError):
            scan.load_barred(self.tmp / "missing.json")

    def test_the_made_up_list_holds_the_made_up_word(self):
        self.assertIn(hashlib.sha256(BARRED_WORD.encode()).hexdigest(), self.barred)


if __name__ == "__main__":
    unittest.main()
