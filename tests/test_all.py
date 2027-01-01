import contextlib, functools, http.server, io, json, os, re, shutil, subprocess, sys, tempfile, threading, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import promptcd

CHROME = next((c for c in ("google-chrome", "chromium", "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome") if shutil.which(c)), None)


class Copy(unittest.TestCase):
    """Each test changes its own copy of the repository and runs the real command there."""

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name) / "copy"
        real = self._testMethodName in ("test_the_repository_passes", "test_the_page_data_is_current")
        shutil.copytree(ROOT if real else self.own, self.root, ignore=shutil.ignore_patterns(".git", "__pycache__", ".venv"))

    @classmethod
    def setUpClass(cls):
        folder = tempfile.TemporaryDirectory()
        cls.addClassCleanup(folder.cleanup)
        cls.own = Path(folder.name) / "own"
        shutil.copytree(ROOT, cls.own, ignore=shutil.ignore_patterns(".git", "__pycache__", ".venv"))
        first = cls()
        first.root = cls.own
        first.use_own_prompts()

    def write(self, name, value):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(value if isinstance(value, str) else json.dumps(value, indent=2), encoding="utf-8", newline="\n")

    def score(self, version, model="llama-3.2-1b-instruct"):
        """An evaluation with every answer right."""
        sha = lambda name: promptcd.digest(self.root / name)
        self.write(f"evals/support-triage/{version}.{model}.json", {
            "prompt_sha256": sha(f"prompts/support-triage/{version}.json"), "template_sha256": sha(f"templates/{model}.jinja"),
            "questions_sha256": sha("evals/support-triage/questions.jsonl"), "scores": {"q1": 1, "q2": 1}, "replies": {"q1": "billing", "q2": "account"}})

    def use_own_prompts(self):
        """Fixed prompts, cases and scores, so the tests hold whatever the repository's own prompts are."""
        for name in ("prompts", "cases", "evals", "saved"):
            shutil.rmtree(self.root / name)
        self.write("cases/follow-up.json", {"messages": [{"role": r, "content": c} for r, c in (
            ("system", "Answer in one short sentence."), ("user", "How?"), ("assistant", "So."), ("user", "Why?"))]})
        self.write("evals/support-triage/questions.jsonl", '{"id": "q1", "question": "Charged?", "answer": "billing"}\n{"id": "q2", "question": "Sign in?", "answer": "account"}\n')
        self.write("prompts/released.json", {})
        for version, text in (("1.0.0", "Reply with one word."), ("1.1.0", "Reply with one word: billing or account.")):
            self.write(f"prompts/support-triage/{version}.json", {promptcd.NAME: "support-triage", promptcd.VERSION: version,
                       "messages": [{"role": "system", "content": text}, {"role": "user", "content": "{{question}}"}]})
            self.assertEqual(self.run_cd("release", "support-triage", version)[0], 0)
            self.score(version)
        for name, version in (("staging", "1.1.0"), ("production", "1.0.0")):
            self.write(f"environments/{name}.json", {promptcd.NAME: "support-triage", promptcd.VERSION: version, promptcd.MODEL: "llama-3.2-1b-instruct"})
        code, out = self.run_cd("check", "--accept")
        self.assertEqual(code, 0, out)

    def run_cd(self, *args):
        r = subprocess.run([sys.executable, "promptcd.py", *args], cwd=self.root, capture_output=True, text=True, encoding="utf-8")
        return r.returncode, r.stdout + r.stderr

    def edit(self, name, old, new):
        path = self.root / name
        text = path.read_text(encoding="utf-8")
        self.assertIn(old, text)
        path.write_text(text.replace(old, new), encoding="utf-8", newline="\n")

    def git(self, *args):
        subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.com", "-c", "core.autocrlf=false", *args], cwd=self.root, check=True, capture_output=True)

    def test_the_repository_passes(self):
        self.assertEqual(self.run_cd("check")[0], 0, self.run_cd("check")[1])

    def test_a_changed_template_fails_and_shows_the_difference(self):
        self.edit("templates/qwen2.5-1.5b-instruct.jinja", '"<|im_end|>\\n"', '"<|im_end|>"')
        code, out = self.run_cd("check")
        self.assertEqual(code, 1)
        self.assertIn("saved/qwen2.5-1.5b-instruct/follow-up.txt changed", out)
        self.assertIn("    -Answer in one short sentence.<|im_end|>\n", out)
        self.assertIn("    +Answer in one short sentence.<|im_end|><|im_start|>user", out)

    def test_a_released_version_cannot_change(self):
        self.edit("prompts/support-triage/1.0.0.json", "one word", "1 word")
        self.assertIn("changed after its release", self.run_cd("check")[1])
        code, out = self.run_cd("release", "support-triage", "1.0.0")
        self.assertEqual(code, 2)
        self.assertIn("Add a new version", out)

    def test_changing_the_release_list_too_is_caught_against_the_base(self):
        self.git("init", "-q"), self.git("add", "."), self.git("commit", "-qm", "base")
        old = promptcd.digest(self.root / "prompts/support-triage/1.0.0.json")
        self.edit("prompts/support-triage/1.0.0.json", "one word", "1 word")
        self.edit("prompts/released.json", old, promptcd.digest(self.root / "prompts/support-triage/1.0.0.json"))
        self.assertIn("already released on HEAD", self.run_cd("check", "--base", "HEAD")[1])
        self.assertEqual(self.run_cd("check", "--base", "no-such-commit")[0], 2)

    def test_an_open_template_fails_the_attack_check_even_after_accept(self):
        for model, old in (("qwen2.5-1.5b-instruct", '.replace("<|", "< |")'), ("llama-3-8b-instruct", '.replace("<|", "< |")'), ("mistral-7b-instruct-v0.3", '.replace("[/INST]", "[ /INST]")')):
            self.edit(f"templates/{model}.jinja", old, "")
            code, out = self.run_cd("check", "--accept")
            self.assertEqual(code, 1)
            self.assertRegex(out, rf"{re.escape(model)}, .* reaches the prompt")

    def test_promote_and_roll_back(self):
        env = lambda: json.loads((self.root / "environments/production.json").read_text())["gen_ai.prompt.version"]
        self.assertEqual(self.run_cd("promote", "production", "1.1.0")[0], 0)
        self.assertEqual(env(), "1.1.0")
        self.assertEqual(self.run_cd("check")[0], 0)
        self.assertEqual(self.run_cd("promote", "production", "1.0.0")[0], 0)
        self.assertEqual(env(), "1.0.0")

    def test_production_needs_an_evaluation_of_the_same_files(self):
        shutil.copy(self.root / "prompts/support-triage/1.1.0.json", self.root / "prompts/support-triage/1.2.0.json")
        self.edit("prompts/support-triage/1.2.0.json", '"1.1.0"', '"1.2.0"')
        self.assertIn("not released", self.run_cd("promote", "production", "1.2.0")[1])
        self.run_cd("release", "support-triage", "1.2.0")
        self.assertEqual(self.run_cd("promote", "staging", "1.2.0")[0], 0)
        self.assertIn("has no evaluation", self.run_cd("promote", "production", "1.2.0")[1])
        self.edit("templates/llama-3.2-1b-instruct.jinja", "26 Jul 2024", "27 Jul 2024")
        self.assertIn("used another template", self.run_cd("promote", "production", "1.1.0")[1])

    def test_a_marker_the_template_misses_is_found(self):
        self.edit("templates/qwen2.5-1.5b-instruct.jinja", '.replace("<|", "< |")', '.replace("<|im_", "< |im_")')
        self.assertIn("<|endoftext|> reaches the prompt", self.run_cd("check", "--accept")[1])

    def test_production_edited_by_hand_needs_real_scores(self):
        self.assertEqual(self.run_cd("promote", "production", "1.0.0")[0], 0)  # the test holds whichever version is live
        self.edit("environments/production.json", "1.0.0", "1.1.0")
        self.assertEqual(self.run_cd("check")[0], 0)
        path = self.root / "evals/support-triage/1.1.0.llama-3.2-1b-instruct.json"
        good = json.loads(path.read_text(encoding="utf-8"))
        first = next(iter(good["scores"]))
        for bad, message in (({"prompt_sha256": "0"}, "used another prompt"), ({"template_sha256": "0"}, "used another template"),
                             ({"questions_sha256": "0"}, "used other questions"), ({"scores": {}, "replies": {}}, "does not score every question"),
                             ({"scores": {**good["scores"], first: 1 - good["scores"][first]}}, "does not score every question")):
            path.write_text(json.dumps({**good, **bad}), encoding="utf-8")
            code, out = self.run_cd("check")
            self.assertEqual(code, 1)
            self.assertIn(message, out)
        path.unlink()
        self.assertIn("has no evaluation", self.run_cd("check")[1])

    def test_missing_extra_and_misnamed_files_are_found(self):
        (self.root / "saved/qwen2.5-1.5b-instruct/follow-up.txt").unlink()
        (self.root / "saved/qwen2.5-1.5b-instruct/extra.txt").write_text("x")
        shutil.copy(self.root / "prompts/support-triage/1.1.0.json", self.root / "prompts/support-triage/1.2.0.json")
        out = self.run_cd("check")[1]
        for text in ("follow-up.txt is missing", "extra.txt belongs to nothing", "1.2.0 is not released", "1.2.0.json names itself support-triage/1.1.0"):
            self.assertIn(text, out)

    def test_a_release_cannot_be_removed(self):
        self.git("init", "-q"), self.git("add", "."), self.git("commit", "-qm", "base")
        (self.root / "prompts/support-triage/1.1.0.json").unlink()
        self.assertIn("its file is gone. Restore it", self.run_cd("check")[1])
        path = self.root / "prompts/released.json"
        path.write_text(json.dumps({k: v for k, v in json.loads(path.read_text()).items() if "1.1.0" not in k}))
        self.assertIn("support-triage/1.1.0 is already released on HEAD", self.run_cd("check", "--base", "HEAD")[1])

    def test_a_failed_change_of_a_release_stays_refused(self):
        self.git("init", "-q", "-b", "main"), self.git("add", "."), self.git("commit", "-qm", "base")
        first = (self.root / "prompts/released.json").read_text(encoding="utf-8")
        old = promptcd.digest(self.root / "prompts/support-triage/1.0.0.json")
        self.edit("prompts/support-triage/1.0.0.json", "one word", "1 word")
        self.edit("prompts/released.json", old, promptcd.digest(self.root / "prompts/support-triage/1.0.0.json"))
        self.git("checkout", "-qb", "change"), self.git("commit", "-qam", "changed")
        self.git("checkout", "-q", "main"), self.git("merge", "-q", "--no-ff", "-m", "merged", "change")
        self.assertIn("support-triage/1.0.0 is already released", self.run_cd("check", "--base", "HEAD")[1])
        self.edit("prompts/support-triage/1.0.0.json", "1 word", "one word")
        self.write("prompts/released.json", first)
        self.git("commit", "-qam", "restored")
        self.assertNotIn("already released", self.run_cd("check", "--base", "HEAD")[1])

    def test_a_version_corrected_before_its_merge_is_released_as_merged(self):
        def put(text):
            self.write("prompts/support-triage/1.2.0.json", {promptcd.NAME: "support-triage", promptcd.VERSION: "1.2.0", "messages": [{"role": "user", "content": text}]})
            lock = json.loads((self.root / "prompts/released.json").read_text(encoding="utf-8"))
            self.write("prompts/released.json", {**lock, "support-triage/1.2.0": promptcd.digest(self.root / "prompts/support-triage/1.2.0.json")})
        self.git("init", "-q", "-b", "main"), self.git("add", "."), self.git("commit", "-qm", "base"), self.git("checkout", "-qb", "change")
        for text in ("draft", "corrected"):
            put(text), self.git("add", "."), self.git("commit", "-qm", text)
        self.git("checkout", "-q", "main"), self.git("merge", "-q", "--no-ff", "-m", "merged", "change")
        self.assertNotIn("already released", self.run_cd("check", "--base", "HEAD")[1])
        put("changed later")
        self.assertIn("support-triage/1.2.0 is already released", self.run_cd("check", "--base", "HEAD")[1])

    def test_a_fork_replaces_the_prompt(self):
        self.git("init", "-q"), self.git("add", "."), self.git("commit", "-qm", "base")
        self.write("prompts/my-prompt/1.0.0.json", {promptcd.NAME: "my-prompt", promptcd.VERSION: "1.0.0", "messages": [{"role": "user", "content": "{{question}}"}]})
        shutil.move(self.root / "evals/support-triage", self.root / "evals/my-prompt")
        shutil.rmtree(self.root / "prompts/support-triage")
        self.assertIn("support-triage/1.0.0 was released and its file is gone. Remove its line", self.run_cd("check")[1])
        self.assertEqual(self.run_cd("release", "my-prompt", "1.0.0")[0], 0)
        self.assertEqual(self.run_cd("promote", "staging", "1.0.0", "--name", "my-prompt")[0], 0)
        self.assertIn("used another prompt", self.run_cd("promote", "production", "1.0.0", "--name", "my-prompt")[1])
        path = self.root / "evals/my-prompt/1.0.0.llama-3.2-1b-instruct.json"
        record = json.loads(path.read_text(encoding="utf-8"))
        path.write_text(json.dumps({**record, "prompt_sha256": promptcd.digest(self.root / "prompts/my-prompt/1.0.0.json")}), encoding="utf-8")
        self.assertEqual(self.run_cd("promote", "production", "1.0.0", "--name", "my-prompt")[0], 0)
        code, out = self.run_cd("check", "--accept", "--base", "HEAD")
        self.assertEqual(code, 0, out)

    def test_a_prompt_the_template_refuses_stops(self):
        self.write("prompts/support-triage/1.2.0.json", {promptcd.NAME: "support-triage", promptcd.VERSION: "1.2.0", "messages": [{"role": "user", "content": "a"}, {"role": "user", "content": "{{question}}"}]})
        self.run_cd("release", "support-triage", "1.2.0")
        self.edit("environments/staging.json", "llama-3.2-1b-instruct", "mistral-7b-instruct-v0.3")
        self.assertIn("refuses 1.2.0", self.run_cd("promote", "staging", "1.2.0")[1])
        self.edit("environments/staging.json", "1.1.0", "1.2.0")
        code, out = self.run_cd("check", "--accept")
        self.assertEqual(code, 1)
        self.assertIn("staging: the template refuses 1.2.0", out)
        code, out = self.run_cd("evaluate", "support-triage", "1.2.0", "--model", "mistral-7b-instruct-v0.3", "--model-file", "none", "--server", "http://127.0.0.1:1")
        self.assertEqual(code, 2)
        self.assertIn("refuses support-triage 1.2.0", out)

    def test_a_lost_last_line_break_shows_in_the_difference(self):
        self.edit("templates/qwen2.5-1.5b-instruct.jinja", "assistant\\n", "assistant")
        self.assertRegex(self.run_cd("check")[1], r"(?m)^    -$")

    def test_names_cannot_leave_the_folder(self):
        for name in ("../secret", "/etc", "a/b", ""):
            self.assertEqual(self.run_cd("promote", "staging", name)[0], 2)

    def test_the_page_data_is_current(self):
        before = (self.root / "space/data.mjs").read_text(encoding="utf-8")
        self.assertEqual(self.run_cd("build")[0], 0)
        self.assertEqual(before, (self.root / "space/data.mjs").read_text(encoding="utf-8"), "run: python promptcd.py build")


class Remote(unittest.TestCase):
    """The parts that need a server, against a local stand-in."""

    def test_replies_are_scored(self):
        self.assertEqual([promptcd.right(r, "billing") for r in ("billing", "Billing.", "account", "billing issue", "")], [1, 1, 0, 0, 0])

    def test_upstream_fails_on_a_difference(self):
        def fetch(url):
            return {"chat_template": "{{ messages[0]['content'] }}", "bos_token": None, "eos_token": None}
        old, promptcd.fetch = promptcd.fetch, fetch
        self.addCleanup(setattr, promptcd, "fetch", old)
        with contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(promptcd.main(["upstream"]), 1)
        self.assertIn("not the one recorded", out.getvalue())
        self.assertIn("differs from the model's own template", out.getvalue())
        # the recorded template is the right one, and only the prompts differ
        same, load = promptcd.hashlib.sha256(fetch("")["chat_template"].encode()).hexdigest(), promptcd.load
        promptcd.load = lambda p: {m: {**v, "chat_template_sha256": same} for m, v in load(p).items()} if str(p).endswith("sources.json") else load(p)
        self.addCleanup(setattr, promptcd, "load", load)
        with contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(promptcd.main(["upstream"]), 1)
        self.assertNotIn("not the one recorded", out.getvalue())


class Page(unittest.TestCase):
    def test_javascript_gives_the_same_prompts_as_python(self):
        jobs = [{"id": f"{m}/{c.stem}", "template": promptcd.template_path(m).read_text(encoding="utf-8"), "messages": promptcd.load(c)["messages"]}
                for m in promptcd.models() for c in (ROOT / "cases").glob("*.json")]
        r = subprocess.run(["node", "tests/page.mjs"], cwd=ROOT, input=json.dumps(jobs), capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(r.returncode, 0, r.stderr)
        done = {j["id"]: j for j in json.loads(r.stdout)}
        python = {i: promptcd.render(j["template"], j["messages"]) for i, j in done.items()}
        for i, j in done.items():
            if i == "role-check/No parentheses":  # the one the page shows as different
                self.assertTrue(python[i].startswith("REFUSED") and not j["text"].startswith("REFUSED"))
            else:
                self.assertEqual(python[i], j["text"], i)

    def test_the_policy_blocks_the_network(self):
        policy = re.search(r'Content-Security-Policy" content="([^"]+)"', (ROOT / "space/index.html").read_text(encoding="utf-8")).group(1)
        self.assertEqual(policy, "default-src 'none'; script-src 'self'; style-src 'unsafe-inline'; img-src 'self' data:; form-action 'none'; base-uri 'none'")

    @unittest.skipUnless(CHROME or os.environ.get("NEED_BROWSER"), "no Chrome here")
    def test_the_page_runs_in_a_browser(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        copy = Path(folder.name) / "space"
        shutil.copytree(ROOT / "space", copy)
        with open(copy / "app.mjs", "a", encoding="utf-8") as f:
            f.write("""
$("messages").value = '[{"role":"user","content":"typed words"}]'; $("messages").dispatchEvent(new Event("input"));
const typed = $("prompt").textContent.includes("typed words") && $("see").hidden;
$("reset").click();
if (typed && !$("see").hidden && !$("prompt").textContent.includes("typed words")) document.title = "Typing and Reset work";
""")

        class Quiet(http.server.SimpleHTTPRequestHandler):
            def log_message(self, *args):
                pass
        handler = functools.partial(Quiet, directory=str(copy))
        server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close), self.addCleanup(server.shutdown)
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as profile:
            r = subprocess.run([CHROME, "--headless=new", "--disable-gpu", "--no-sandbox", f"--user-data-dir={profile}", "--virtual-time-budget=4000", "--dump-dom",
                                f"http://127.0.0.1:{server.server_port}/index.html#forged-turn"], capture_output=True, text=True, encoding="utf-8", timeout=90)
        self.assertIn("Typing and Reset work", r.stdout)
        self.assertIn("Markers typed in a message reached the prompt: user message", r.stdout)
        self.assertEqual(r.stdout.count('class="card"'), 5)
        self.assertEqual(r.stdout.count('aria-current="true"'), 1)


if __name__ == "__main__":
    unittest.main()
