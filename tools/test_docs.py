"""Tests of the repository's documents and its GitHub workflow: they must say what the code and the files do.

- docs/demo.md: each question is one of the made-up public questions, with the states recorded for it; questions 1
  and 2's sample drafts, run through the skill's script, get the result the demo quotes; question 3 names three
  states, and the reference finder declines it for too many; and the section on a draft the check drops quotes what
  the script makes of question 2's draft.
- README.md: its sections; its tool table against the server's tools; its Claude Desktop and Claude Code blocks
  against the server's entry point and the skill's folder; its data date and states against the files; the license.
- The video and the skill's command: README.md and docs/demo.md each hold one video address, the same one, and the
  README's "The video" section links docs/video_thumbnail.jpg, a JPEG, to it; the skill's name in SKILL.md's front
  matter is its folder's, and the README's Claude Code part and the demo's "Before you start" both give `/<name>`.
- .github/workflows/test.yml: every job on Linux, Node.js 26, every suite run, no step allowed to fail quietly.

The workflow runs only on GitHub; here its text is checked, not its run.
Run with: python3 -I -B -m unittest discover -s tools -p "test_docs.py"
"""
import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.dont_write_bytecode = True
REPO = Path(__file__).resolve().parent.parent
README = (REPO / "README.md").read_text(encoding="utf-8")
DEMO = (REPO / "docs" / "demo.md").read_text(encoding="utf-8")
WORKFLOW = (REPO / ".github" / "workflows" / "test.yml").read_text(encoding="utf-8")
SKILL = REPO / "skill" / "captive-index-answer-check"
CHECK = SKILL / "scripts" / "check.py"
MAIN = "server/src/main.ts"
PUBLIC = {q["question"]: q["states"] for q in
          json.loads((REPO / "reference" / "public_questions.json").read_text(encoding="utf-8"))["questions"]}
REASONS = {"no_claim", "unknown_claim", "address", "figure", "not_settled", "two_states", "unnamed_state",
           "comparing", "barred", "label", "length", "reach_subject"}


def run_check(draft):
    with tempfile.TemporaryDirectory() as d:
        p = Path(d) / "draft.json"
        p.write_text(json.dumps(draft), encoding="utf-8")
        r = subprocess.run([sys.executable, "-I", "-B", str(CHECK), str(p)], capture_output=True, text=True)
    return r.returncode, json.loads(r.stdout)


def sections(text, heading):
    """The parts of a markdown text under each `## <heading>...` heading, by their heading's line."""
    parts = re.split(rf"^## ({re.escape(heading)}.*)$", text, flags=re.M)
    return dict(zip(parts[1::2], parts[2::2]))


def code_blocks(text, lang):
    return re.findall(rf"^```{lang}\n(.*?)^```$", text, flags=re.M | re.S)


def own(body):
    """A section's own text: up to the next `## ` heading."""
    return body.split("\n## ", 1)[0]


def asked(body):
    return re.findall(r"^> (.+)$", body, flags=re.M)


def run_finder(texts):
    """The reference finder's [states, decline] for each text, as the finder's own tests run it."""
    r = subprocess.run([sys.executable, "-I", "-B", str(REPO / "reference" / "run_finder.py")],
                       input=json.dumps({"texts": texts}), capture_output=True, text=True, check=True)
    return json.loads(r.stdout)["results"]


class TheDemo(unittest.TestCase):
    QUESTIONS = {h: own(b) for h, b in sections(DEMO, "Question ").items()}
    Q1, Q2, Q3 = "Question 1: one state", "Question 2: two states", "Question 3: three states"
    DROPS = "A draft the check drops"

    def test_three_questions_one_state_two_states_and_three_states(self):
        self.assertEqual([h.split(": ", 1)[1] for h in self.QUESTIONS],
                         ["one state", "two states", "three states"], "the demo's three questions")

    def test_each_question_is_a_made_up_public_question(self):
        for heading, body in self.QUESTIONS.items():
            q = asked(body)
            self.assertEqual(len(q), 1, f"{heading}: not one question to type")
            self.assertIn(q[0], PUBLIC, f"{heading}: not one of the made-up public questions")
            for block in code_blocks(body, "json"):
                draft = json.loads(block)
                self.assertEqual(draft["question"], q[0], f"{heading}: its draft is for another question")
                self.assertEqual(sorted(draft["states"]), PUBLIC[q[0]], f"{heading}: not the states recorded for it")
        counts = [len(PUBLIC[asked(b)[0]]) for b in self.QUESTIONS.values()]
        self.assertEqual(counts, [1, 2, 3], f"the questions are about {counts} states, not one, two and three")

    def test_each_sample_draft_gets_the_result_the_demo_quotes(self):
        for heading in (self.Q1, self.Q2):
            body = self.QUESTIONS[heading]
            blocks = code_blocks(body, "json")
            self.assertEqual(len(blocks), 1, f"demo {heading}: not one sample draft")
            self.assert_quotes(f"demo {heading}", body, json.loads(blocks[0]))
        q3 = self.QUESTIONS[self.Q3]
        self.assertEqual(code_blocks(q3, "json"), [], f"demo {self.Q3}: it has a sample draft")
        self.assertNotIn("The check says:", q3, f"demo {self.Q3}: it quotes a check, but no check is run")

    def test_question_3_is_declined_for_too_many_states(self):
        body = self.QUESTIONS[self.Q3]
        (got,) = run_finder(asked(body))
        self.assertEqual(got, [["AZ", "MO", "VT"], "too_many_states"],
                         f"the reference finder gives question 3 {got}, not ['AZ', 'MO', 'VT'] with too_many_states")
        self.assertIn("`too_many_states`", body, "the demo's question 3 doesn't name the decline too_many_states")

    def test_the_dropped_draft_section_quotes_the_scripts_output(self):
        body = own(sections(DEMO, self.DROPS)[self.DROPS])
        self.assertEqual(code_blocks(body, "json"), [], f"demo {self.DROPS}: it holds a draft of its own")
        self.assertIn("question 2's sample draft", body, f"demo {self.DROPS}: it doesn't point to question 2's draft")
        draft = json.loads(code_blocks(self.QUESTIONS[self.Q2], "json")[0])
        self.assert_quotes(f"demo {self.DROPS}", body, draft)

    def assert_quotes(self, where, body, draft):
        """The body's "The check says:" and "Dropped for:" lines are what the skill's script makes of the draft."""
        code, out = run_check(draft)
        self.assertEqual(code, 0, f"{where}: the skill's script refused its draft: {out.get('refused')}")
        said = re.findall(r"^The check says: `(.+?)`\.$", body, flags=re.M)
        self.assertEqual(said, [out["summary"]], f"{where}: the demo says {said}; the check says {out['summary']}")
        line = re.findall(r"^Dropped for: (.+)\.$", body, flags=re.M)
        said_reasons = set(re.findall(r"`(\w+)`", line[0])) if line else set()
        self.assertLessEqual(said_reasons, REASONS, f"{where}: names a reason the check doesn't have")
        got = {r for d in out["dropped"] for r in d["reasons"]}
        self.assertEqual(said_reasons, got,
                         f"{where}: the demo says dropped for {sorted(said_reasons)}; the check says {sorted(got)}")


class TheReadme(unittest.TestCase):
    def test_its_sections(self):
        heads = re.findall(r"^## (.+)$", README, flags=re.M)
        for h in ["The video", "The rule", "The tools", "The skill", "Install", "The tests", "What it doesn't prove",
                  "How it was built", "What's next", "The data", "License"]:
            self.assertIn(h, heads, f"README has no section '{h}'")

    def test_its_tool_table_is_the_servers_tools(self):
        src = (REPO / "server" / "src" / "server.ts").read_text(encoding="utf-8")
        tools = re.findall(r"'(\w+)'", re.search(r"TOOL_NAMES = \[(.*?)\]", src).group(1))
        table = re.findall(r"^\| `(\w+)` \|", sections(README, "The tools")["The tools"], flags=re.M)
        for t in tools:
            self.assertIn(t, table, f"README's tool table lacks {t}")
        self.assertEqual(table, tools, f"README's tool table is {table}; the server's tools are {tools}")

    def test_the_claude_desktop_block(self):
        part = README.split("### Claude Desktop", 1)[1].split("### ", 1)[0]
        blocks = code_blocks(part, "json")
        self.assertEqual(len(blocks), 1, "Claude Desktop: not one config block")
        try:
            cfg = json.loads(blocks[0])
        except ValueError as e:
            self.fail(f"Claude Desktop: the config block is not JSON ({e})")
        servers = cfg.get("mcpServers", {})
        self.assertEqual(list(servers), ["captive-index"], "Claude Desktop: not the one server")
        s = servers["captive-index"]
        self.assertEqual(set(s), {"command", "args"}, "Claude Desktop: the server's keys")
        self.assertTrue(s["command"].startswith("/") and s["command"].endswith("/node"), "Claude Desktop: node by its full path")
        self.assertEqual(len(s["args"]), 1, "Claude Desktop: one argument")
        self.assertTrue(s["args"][0].endswith("/captive-index-mcp/" + MAIN), "Claude Desktop: not the server's entry point")
        self.assertTrue((REPO / MAIN).is_file(), f"{MAIN} is missing")

    def test_the_claude_code_blocks(self):
        part = README.split("### Claude Code", 1)[1].split("\n## ", 1)[0]
        lines = [l for b in code_blocks(part, "bash") for l in b.splitlines()]
        add = [l for l in lines if l.startswith("claude mcp add")]
        self.assertEqual(len(add), 1, "claude mcp add: not one line")
        self.assertRegex(add[0], r"^claude mcp add --scope user captive-index -- node \S+$",
                         "claude mcp add: the line must name the server, then ' -- ', then the command")
        self.assertTrue(add[0].endswith("/captive-index-mcp/" + MAIN), "claude mcp add: not the server's entry point")
        cp = [l for l in lines if l.startswith("cp -R ")]
        self.assertEqual(len(cp), 1, "the skill: not one copy line")
        src = cp[0].split()[2]
        self.assertTrue(src.endswith("/captive-index-mcp/skill/" + SKILL.name), "the skill: not the skill's folder")
        self.assertTrue(cp[0].endswith(" ~/.claude/skills/"), "the skill: not copied into a skills folder")
        self.assertTrue((SKILL / "SKILL.md").is_file(), "the skill's SKILL.md is missing")
        self.assertIn(f"`/skills` should then list `{SKILL.name}`", part, "the skill: the README doesn't say how to see it")

    def test_the_npm_scripts_it_names_exist(self):
        scripts = json.loads((REPO / "server" / "package.json").read_text(encoding="utf-8"))["scripts"]
        tests = code_blocks(sections(README, "The tests")["The tests"], "bash")[0].split()
        for name in [tests[i + 2] for i, w in enumerate(tests) if w == "npm" and tests[i + 1] == "run"]:
            self.assertIn(name, scripts, f"README names `npm run {name}`, which package.json lacks")

    def test_its_data_date_and_states_are_the_files(self):
        files = sorted(p for p in (REPO / "data").glob("*.json") if p.name != "SOURCE.json")
        dates = {json.loads(p.read_text(encoding="utf-8"))["meta"]["date"] for p in files}
        said = re.findall(r"dated (\d{4}-\d{2}-\d{2})", README)
        self.assertEqual(len(dates), 1, f"the files have {len(dates)} dates")
        self.assertEqual(said, sorted(dates), f"README's data date is {said}; the files' is {sorted(dates)}")
        names = [p.stem for p in files]
        self.assertEqual(len(names), 51, "not 51 state files")
        self.assertIn("district-of-columbia", names)
        self.assertIn("for 50 states and the District of Columbia", README, "README's count of states")

    def test_the_license(self):
        lic = REPO / "LICENSE"
        self.assertTrue(lic.is_file(), "LICENSE is missing")
        self.assertTrue(lic.read_text(encoding="utf-8").startswith("MIT License\n"), "LICENSE is not the MIT license")
        self.assertIn("The code is MIT (see `LICENSE`).", README, "README doesn't name the LICENSE")
        self.assertIn("The data's terms are set when the index is released.", README, "README: the data's terms")


class TheLinksToTheVideoAndTheSkill(unittest.TestCase):
    VIDEO = re.compile(r"https://www\.youtube\.com/watch\?v=[A-Za-z0-9_-]{11}(?![A-Za-z0-9_-])")
    THUMBNAIL = "docs/video_thumbnail.jpg"

    def test_the_videos_link(self):
        in_readme, in_demo = self.VIDEO.findall(README), self.VIDEO.findall(DEMO)
        self.assertEqual(len(in_readme), 1, f"README holds {len(in_readme)} video addresses, not one")
        self.assertEqual(len(in_demo), 1, f"docs/demo.md holds {len(in_demo)} video addresses, not one")
        self.assertEqual(in_readme, in_demo, "README and docs/demo.md give different video addresses")
        body = own(sections(README, "The video")["The video"])
        links = re.findall(r"\[!\[[^\]]*\]\(([^)\s]+)\)\]\(([^)\s]+)\)", body)
        self.assertIn((self.THUMBNAIL, in_readme[0]), links,
                      f"README's The video: no image link from {self.THUMBNAIL} to the video")
        thumb = REPO / self.THUMBNAIL
        self.assertTrue(thumb.is_file(), f"{self.THUMBNAIL} is missing")
        self.assertEqual(thumb.read_bytes()[:3], b"\xff\xd8\xff", f"{self.THUMBNAIL} is not a JPEG")

    def test_the_skills_command(self):
        front = re.match(r"---\n(.*?)\n---\n", (SKILL / "SKILL.md").read_text(encoding="utf-8"), flags=re.S)
        self.assertIsNotNone(front, "SKILL.md has no front matter")
        names = re.findall(r"^name:\s*(\S+)\s*$", front.group(1), flags=re.M)
        self.assertEqual(len(names), 1, "SKILL.md's front matter: not one name")
        name = names[0]
        self.assertEqual(name, SKILL.name, f"the skill's name is {name}; its folder is {SKILL.name}")
        command = f"`/{name}`"
        part = README.split("### Claude Code", 1)[1].split("\n## ", 1)[0]
        self.assertIn(command, part, f"README's Claude Code part doesn't give the command {command}")
        start = sections(DEMO, "Before you start")
        self.assertIn("Before you start", start, "docs/demo.md has no section 'Before you start'")
        self.assertIn(command, own(start["Before you start"]),
                      f"docs/demo.md's Before you start doesn't give the command {command}")


class TheWorkflow(unittest.TestCase):
    def test_every_job_runs_on_linux(self):
        runners = re.findall(r"^\s+runs-on:\s*(\S+)", WORKFLOW, flags=re.M)
        self.assertEqual(len(runners), 2, "the workflow does not have its two jobs")
        for r in runners:
            self.assertTrue(r.startswith("ubuntu-"), f"a job runs on {r}, not Linux")

    def test_nodejs_26(self):
        self.assertEqual(re.findall(r"node-version:\s*'?([\w.]+)'?", WORKFLOW), ["26"], "the workflow must run the server on Node.js 26")

    def test_every_suite_is_run(self):
        steps = re.findall(r"^\s+run:\s*(.+)$", WORKFLOW, flags=re.M)
        want = {
            "npm ci": "npm ci",
            "npm run typecheck": "npm run typecheck",
            "npm test": "npm test",
            "the skill's tests": 'python -I -B -m unittest discover -s skill/tests -p "test_*.py" -v',
            "the scan": "python -I -B tools/scan.py",
            "the scan's tests": 'python -I -B -m unittest discover -s tools -p "test_scan.py" -v',
            "the documents' tests": 'python -I -B -m unittest discover -s tools -p "test_docs.py" -v',
        }
        for what, cmd in want.items():
            self.assertIn(cmd, steps, f"the workflow does not run {what} ({cmd})")
        self.assertIn("working-directory: server", WORKFLOW, "the npm steps must run in server/")

    def test_no_step_may_fail_quietly_and_it_holds_no_secret(self):
        self.assertNotIn("continue-on-error", WORKFLOW, "the workflow lets a step fail quietly (continue-on-error)")
        self.assertNotRegex(WORKFLOW, r"\|\|\s*true", "the workflow lets a step fail quietly (|| true)")
        self.assertNotIn("secrets.", WORKFLOW, "the workflow uses a secret")
        self.assertRegex(WORKFLOW, r"(?m)^permissions:\n\s+contents: read$", "the workflow's permissions are not read-only")


if __name__ == "__main__":
    unittest.main()
