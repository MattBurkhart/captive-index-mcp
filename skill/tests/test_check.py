"""Tests of the skill's script (skill/captive-index-answer-check/scripts/check.py).

- agreement: every fixture's two sentences, through the skill's script and through the copied check directly,
  give the same verdict, and both equal expected.json (what Ask's own files make of them);
- the no-list rule: without a list the output says the public-text check had no list; with a made-up list, a
  planted word is withheld;
- the pinned files: the copied check and the state files are held by SHA-256, and the script refuses to run if any
  differs;
- the draft: states that aren't the question's, a malformed draft or a broken list, and the script refuses.

fixtures.json and expected.json are the baseline's, copied byte for byte. The barred fixture's word is made up.
Run with: python3 -I -B -m unittest discover -s skill/tests -p "test_*.py"
"""
import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.dont_write_bytecode = True
TESTS = Path(__file__).resolve().parent
REPO = TESTS.parent.parent
SKILL = REPO / "skill" / "captive-index-answer-check"
SCRIPT = SKILL / "scripts" / "check.py"
sys.path.insert(0, str(SKILL / "scripts"))
from ask import checks, retrieve, states, wording  # noqa: E402  the copied check, run directly

FIXTURES = json.loads((TESTS / "fixtures.json").read_text(encoding="utf-8"))
EXPECTED = json.loads((TESTS / "expected.json").read_text(encoding="utf-8"))
STATES = SKILL / "assets" / "states"
MADE_UP = json.loads((REPO / "tools" / "barred_example.json").read_text(encoding="utf-8"))
PLANTED = "Quill" + "feather"           # a word on the made-up list, built from parts


def run_script(draft, barred=None, script=SCRIPT):
    """(exit code, output) of the skill's script on a draft."""
    with tempfile.TemporaryDirectory() as d:
        p = Path(d) / "draft.json"
        p.write_text(json.dumps(draft), encoding="utf-8")
        cmd = [sys.executable, "-I", "-B", str(script), str(p)] + (["--barred", str(barred)] if barred else [])
        r = subprocess.run(cmd, capture_output=True, text=True)
    return r.returncode, json.loads(r.stdout) if r.stdout.strip() else {"stderr": r.stderr}


def list_file(words, folder):
    """A barred list in Ask's form, made from words: their hashes only."""
    hs = sorted({hashlib.sha256(w.encode("utf-8")).hexdigest() for w in words})
    p = Path(folder) / "list.json"
    p.write_text(json.dumps({"sha256": hs, "count": len(hs),
                             "list_sha256": hashlib.sha256("\n".join(hs).encode()).hexdigest()}), encoding="utf-8")
    return p


def question_for(codes):
    """A question naming exactly these states, by name."""
    q = "What does " + " and ".join(states.NAMES[c] for c in codes) + " hold?"
    assert states.states_in(q) == sorted(codes), q
    return q


def direct(fixture, which):
    """The copied check, run directly on one fixture sentence, as the baseline's self-test runs it."""
    slices = retrieve.retrieve(fixture["states"], STATES)
    if fixture["retrieved"] is not None:
        keep = set(fixture["retrieved"])
        slices = {c: dict(d, page=dict(d["page"], lines={i: l for i, l in d["page"]["lines"].items() if i in keep}))
                  for c, d in slices.items()}
    barred = frozenset(hashlib.sha256(w.encode("utf-8")).hexdigest() for w in fixture["barred_words"])
    ctx = checks.Context(slices, fixture["visitor_states"], barred, wording.load(SKILL / "scripts" / "ask" / "wordings.json"))
    return json.loads(json.dumps(checks.check_sentence(fixture[which], fixture["position"][which], ctx, checks.LIVE_ONLY)))


def through_skill(fixture, which, folder):
    """The skill's script on the same sentence: the sentence placed at its position, after twins that pass."""
    pos = fixture["position"][which]
    sentences = [fixture["passes"]] * pos + [fixture[which]]
    draft = {"question": question_for(fixture["states"]), "states": fixture["states"], "sentences": sentences}
    if fixture["retrieved"] is not None:
        draft["retrieved"] = fixture["retrieved"]
    barred = list_file(fixture["barred_words"], folder) if fixture["barred_words"] else None
    code, out = run_script(draft, barred)
    assert code == 0, out
    for d in out["dropped"]:
        if d["position"] == pos:
            return d["detail"]
    assert any(s["position"] == pos for s in out["shown"]), out
    return {}


class Agreement(unittest.TestCase):
    def test_every_fixture_the_same_verdict_three_ways(self):
        self.assertEqual(len(FIXTURES["fixtures"]), FIXTURES["count"])
        self.assertEqual({f["id"] for f in FIXTURES["fixtures"]}, set(EXPECTED["results"]))
        n, wrong = 0, []
        with tempfile.TemporaryDirectory() as folder:
            for f in FIXTURES["fixtures"]:
                for which in ("fails", "passes"):
                    want = EXPECTED["results"][f["id"]][which]
                    got_direct = direct(f, which)
                    got_skill = through_skill(f, which, folder)
                    if got_skill != got_direct:
                        wrong.append(f"{f['id']} {which}: the skill gives {got_skill}; the check directly gives {got_direct}")
                    if got_direct != want:
                        wrong.append(f"{f['id']} {which}: not the expected verdict {want}: {got_direct}")
                    n += 1
                if list(direct(f, "fails")) != [f["reason"]]:
                    wrong.append(f"{f['id']}: does not fail for {f['reason']} alone")
        self.assertEqual(wrong, [], f"{len(wrong)} differences:\n" + "\n".join(wrong))
        print(f"\n  agreement: {n} sentences from {len(FIXTURES['fixtures'])} fixtures, the same verdict three ways",
              file=sys.stderr)


class TheNoListRule(unittest.TestCase):
    SENTENCE = {"text": f"Vermont law allows a captive to be formed in the state, says {PLANTED}.", "claims": ["VT-DOM"]}
    DRAFT = {"question": question_for(["VT"]), "states": ["VT"], "sentences": [SENTENCE]}

    def test_without_a_list_the_output_says_so(self):
        code, out = run_script(self.DRAFT)
        self.assertEqual(code, 0, out)
        self.assertIsNone(out["public_text_check"]["list"], "the output names a list though none was given")
        self.assertIn("ran with no list", out["public_text_check"]["note"],
                      "the output does not say the public-text check had no list")
        self.assertEqual(len(out["shown"]), 1, "with no list, a sentence was withheld as barred")

    def test_with_a_made_up_list_a_planted_word_is_withheld(self):
        code, out = run_script(self.DRAFT, REPO / "tools" / "barred_example.json")
        self.assertEqual(code, 0, out)
        self.assertEqual(out["public_text_check"]["list"], "barred_example.json")
        self.assertEqual(out["public_text_check"]["hashes"], MADE_UP["count"])
        self.assertEqual(out["shown"], [], "the planted word was not withheld as barred")
        self.assertEqual(out["dropped"][0]["reasons"], ["barred"], "the planted word was not withheld as barred")
        self.assertEqual(out["dropped"][0]["detail"]["barred"], [hashlib.sha256(PLANTED.encode()).hexdigest()[:12]])
        self.assertNotIn(PLANTED, json.dumps(out["dropped"][0]["detail"]))

    def test_a_broken_list_is_refused(self):
        with tempfile.TemporaryDirectory() as d:
            p = list_file([PLANTED], d)
            doc = json.loads(p.read_text())
            doc["count"] += 1
            p.write_text(json.dumps(doc))
            code, out = run_script(self.DRAFT, p)
        self.assertEqual(code, 2, out)
        self.assertIn("list", out["refused"])


class TheDraft(unittest.TestCase):
    def test_states_that_are_not_the_questions_are_refused(self):
        draft = {"question": question_for(["VT"]), "states": ["VT", "NH"],
                 "sentences": [{"text": "Vermont law allows a captive to be formed in the state.", "claims": ["VT-DOM"]}]}
        code, out = run_script(draft)
        self.assertEqual(code, 2, f"the script accepted a draft whose states are not the question's states: {out}")
        self.assertIn("states", out["refused"])

    def test_three_states_are_declined_and_nothing_is_shown(self):
        draft = {"question": question_for(["NH", "VT", "OH"]), "states": ["NH", "OH", "VT"],
                 "sentences": [{"text": "Vermont law allows a captive to be formed in the state.", "claims": ["VT-DOM"]}]}
        code, out = run_script(draft)
        self.assertEqual((code, out["decline"], out["shown"]), (0, "too_many_states", []))

    def test_a_malformed_draft_is_refused(self):
        base = {"question": question_for(["VT"]), "states": ["VT"],
                "sentences": [{"text": "Vermont law allows a captive to be formed in the state.", "claims": ["VT-DOM"]}]}
        bad = [dict(base, extra=1), {k: v for k, v in base.items() if k != "states"},
               dict(base, sentences=[{"text": "x"}]), dict(base, sentences=[{"text": " ", "claims": []}]),
               dict(base, retrieved="VT-DOM")]
        for d in bad:
            code, out = run_script(d)
            self.assertEqual(code, 2, f"accepted {d}")

    def test_a_retrieved_claim_outside_the_states_is_refused(self):
        draft = {"question": question_for(["VT"]), "states": ["VT"], "retrieved": ["NH-DOM"],
                 "sentences": [{"text": "Vermont law allows a captive to be formed in the state.", "claims": ["VT-DOM"]}]}
        self.assertEqual(run_script(draft)[0], 2)


class ThePinnedFiles(unittest.TestCase):
    def test_every_pinned_file_matches_SHA256SUMS(self):
        lines = (SKILL / "SHA256SUMS").read_text(encoding="utf-8").splitlines()
        for line in lines:
            h, _, rel = line.partition("  ")
            got = hashlib.sha256((SKILL / rel).read_bytes()).hexdigest()
            self.assertEqual(got, h, f"{rel}: its SHA-256 is {got[:12]}, not the one in SHA256SUMS")
        listed = {line.partition("  ")[2] for line in lines}
        on_disk = {p.relative_to(SKILL).as_posix() for d in (SKILL / "scripts" / "ask", STATES) for p in d.iterdir()}
        self.assertEqual(on_disk, listed, "the pinned folders and SHA256SUMS don't list the same files")

    def test_the_copies_are_the_ones_SOURCES_json_records(self):
        sources = {f["path"]: f["sha256"] for f in json.loads((REPO / "SOURCES.json").read_text())["files"]}
        for p in sorted((SKILL / "scripts" / "ask").iterdir()) + sorted(STATES.iterdir()) + [TESTS / "fixtures.json", TESTS / "expected.json"]:
            rel = p.relative_to(REPO).as_posix()
            self.assertIn(rel, sources, f"{rel} is not in SOURCES.json")
            self.assertEqual(hashlib.sha256(p.read_bytes()).hexdigest(), sources[rel], f"{rel}: its SHA-256 is not the one SOURCES.json holds")

    def test_the_skills_state_files_are_the_servers(self):
        for p in sorted((REPO / "data").glob("*.json")):
            self.assertEqual((STATES / p.name).read_bytes(), p.read_bytes(), f"{p.name}: the skill's copy differs from data/")

    def test_the_script_refuses_if_a_pinned_file_differs(self):
        with tempfile.TemporaryDirectory() as d:
            copy = Path(d) / "skill"
            shutil.copytree(SKILL, copy)
            p = copy / "scripts" / "ask" / "figures.py"
            p.write_text(p.read_text() + "\n# changed\n")
            code, out = run_script({"question": question_for(["VT"]), "states": ["VT"], "sentences": []},
                                   script=copy / "scripts" / "check.py")
        self.assertEqual(code, 2, out)
        self.assertIn("figures.py differs", out["refused"])


class TheSkillFile(unittest.TestCase):
    def test_the_frontmatter_has_a_name_and_a_description(self):
        text = (SKILL / "SKILL.md").read_text(encoding="utf-8")
        self.assertTrue(text.startswith("---\n"))
        front = text.split("---\n")[1]
        fields = dict(line.split(": ", 1) for line in front.strip().splitlines())
        self.assertEqual(fields.get("name"), SKILL.name)
        self.assertTrue(0 < len(fields.get("description", "")) <= 1024)

    def test_the_limits_it_states_are_the_checks_own(self):
        from ask import contract
        text = (SKILL / "SKILL.md").read_text(encoding="utf-8")
        words = {2: "two", 3: "three"}
        self.assertIn(f"Keep each sentence to {contract.MAX_SENTENCE_CHARS} characters, and the answer to "
                      f"{contract.MAX_SENTENCES} sentences.", text, "SKILL.md's limits are not the check's")
        self.assertIn(f"about {words[states.MAX_STATES]} states at most", text, "SKILL.md's state limit is not the finder's")

    def test_section_5_says_to_write_nothing_of_its_own_about_the_law(self):
        text = (SKILL / "SKILL.md").read_text(encoding="utf-8")
        heading = "## 5. Show only what passes\n"
        self.assertIn(heading, text, "SKILL.md has no section 5")
        section = text.split(heading, 1)[1].split("\n## ", 1)[0]
        rule = "Write no sentence of your own about the law, anywhere in the answer"
        self.assertIn(rule, section, f'section 5 of SKILL.md lacks the rule: "{rule}"')


if __name__ == "__main__":
    unittest.main()
