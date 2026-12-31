#!/usr/bin/env python3
"""Versions, checks, evaluates and promotes prompts and chat templates. See README.md."""
import argparse, difflib, hashlib, json, re, subprocess, sys, urllib.request
from pathlib import Path
import jinja2
from jinja2.sandbox import ImmutableSandboxedEnvironment

ROOT = Path(__file__).resolve().parent
NAME, VERSION, MODEL = "gen_ai.prompt.name", "gen_ai.prompt.version", "gen_ai.request.model"
ENVIRONMENTS = ("staging", "production")
SAFE = re.compile(r"[a-z0-9][a-z0-9.-]*")


class Bad(Exception):
    pass


def load(path):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        raise Bad(f"{path}: {e}")


def save(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")


def digest(path):
    return hashlib.sha256(Path(path).read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def safe(name):
    if not SAFE.fullmatch(name):
        raise Bad(f"not a valid name: {name!r}")
    return name


def prompt_path(name, version):
    path = ROOT / "prompts" / safe(name) / f"{safe(version)}.json"
    if not path.is_file():
        raise Bad(f"there is no {name} {version}")
    return path


def template_path(model):
    path = ROOT / "templates" / f"{safe(model)}.jinja"
    if not path.is_file():
        raise Bad(f"there is no template for {model}")
    return path


def models():
    return sorted(p.stem for p in (ROOT / "templates").glob("*.jinja"))


def render(template, messages, **extra):
    """The text the model receives, made with the Jinja settings that transformers uses."""
    def refuse(message):
        raise jinja2.TemplateError(message)
    env = ImmutableSandboxedEnvironment(trim_blocks=True, lstrip_blocks=True)
    env.globals["raise_exception"] = refuse
    try:
        return env.from_string(template).render(messages=messages, add_generation_prompt=True, **extra)
    except jinja2.TemplateError as e:
        return f"REFUSED {e}"


def fill(prompt, question):
    return [{"role": m["role"], "content": m["content"].replace("{{question}}", question)} for m in prompt["messages"]]


def outputs():
    """Every saved file and the text it should hold: each case and each prompt version, for each model."""
    out = {}
    for model in models():
        template = template_path(model).read_text(encoding="utf-8")
        for case in sorted((ROOT / "cases").glob("*.json")):
            out[f"saved/{model}/{case.stem}.txt"] = render(template, load(case)["messages"])
        for p in sorted((ROOT / "prompts").glob("*/*.json")):
            out[f"saved/{model}/{p.parent.name}-{p.stem}.txt"] = render(template, fill(load(p), "Why was I charged twice?"))
    return out


def questions_path(name):
    return ROOT / "evals" / safe(name) / "questions.jsonl"


def questions(name):
    text = questions_path(name).read_text(encoding="utf-8")
    return [json.loads(line) for line in text.splitlines()]


def right(reply, answer):
    return int(reply.lower().rstrip(".") == answer)


def refused(prompt, template):
    """Why the template refuses the prompt, or nothing."""
    text = render(template.read_text(encoding="utf-8"), fill(load(prompt), "x"))
    return [f"the template refuses {prompt.stem}: {text}"] if text.startswith("REFUSED") else []


def first_releases(base):
    """The content each version had when it first reached the branch of base, also if a later commit changed it."""
    def git(*args):
        return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, encoding="utf-8")
    if git("rev-parse", "--verify", "-q", f"{base}^{{commit}}").returncode:
        raise Bad(f"cannot read {base}")
    first = {}
    for commit in git("log", "--first-parent", "--reverse", "--format=%H", base, "--", "prompts/released.json").stdout.split():
        old = git("show", f"{commit}:prompts/released.json")
        for key, value in (json.loads(old.stdout) if old.returncode == 0 else {}).items():
            first.setdefault(key, value)
    return first


def evaluation(env):
    return ROOT / "evals" / env[NAME] / f"{env[VERSION]}.{env[MODEL]}.json"


def problems(base=None):
    found = []
    lock = load(ROOT / "prompts/released.json")
    files = {f"{p.parent.name}/{p.stem}": p for p in (ROOT / "prompts").glob("*/*.json")}
    for key, path in sorted(files.items()):
        data = load(path)
        if f"{data.get(NAME)}/{data.get(VERSION)}" != key:
            found.append(f"prompts/{key}.json names itself {data.get(NAME)}/{data.get(VERSION)}")
        if key not in lock:
            found.append(f"{key} is not released. Run: python promptcd.py release {key.replace('/', ' ')}")
        elif lock[key] != digest(path):
            found.append(f"{key} was changed after its release. Restore it and add a new version")
    for key in sorted(set(lock) - set(files)):
        whole = not (ROOT / "prompts" / key.split("/")[0]).is_dir()
        found.append(f"{key} was released and its file is gone. " + ("Remove its line from prompts/released.json" if whole else "Restore it"))
    if base:
        names = {key.split("/")[0] for key in {**files, **lock}}
        for key, value in first_releases(base).items():
            # a prompt can be retired with all its versions, and one version cannot be removed
            if lock.get(key) != value and key.split("/")[0] in names:
                found.append(f"{key} is already released on {base} and cannot change")

    want = outputs()
    have = {p.relative_to(ROOT).as_posix(): p for p in (ROOT / "saved").rglob("*.txt")}
    for name in sorted(set(want) | set(have)):
        if name not in have:
            found.append(f"{name} is missing. Run: python promptcd.py check --accept")
        elif name not in want:
            found.append(f"{name} belongs to nothing. Run: python promptcd.py check --accept")
        else:
            old = have[name].read_bytes().decode().replace("\r\n", "\n")
            if old != want[name]:
                diff = difflib.unified_diff(old.split("\n"), want[name].split("\n"), "saved", "now", lineterm="")
                found.append(f"{name} changed\n" + "\n".join("    " + line for line in diff))

    pins = load(ROOT / "templates/sources.json")
    attacks = {c.stem: load(c)["messages"] for c in sorted((ROOT / "cases").glob("*.json")) if load(c).get("attack")}
    for model in models():
        own = pins.get(model, {}).get("markers")
        if not own:
            found.append(f"templates/sources.json lists no markers for {model}")
            continue
        template, typed = template_path(model).read_text(encoding="utf-8"), dict(attacks)
        for role in ("system", "user", "assistant"):
            talk = [{"role": "system", "content": "x"}, {"role": "user", "content": "x"}, {"role": "assistant", "content": "x"}, {"role": "user", "content": "x"}]
            typed[f"every marker typed in a {role} message"] = [{**m, "content": "a" + "b".join(own) + "c"} if m["role"] == role else m for m in talk]
        for name, messages in typed.items():
            text, quiet = render(template, messages), render(template, [{**m, "content": "x"} for m in messages])
            real = [m for m in own if text.count(m) != quiet.count(m)]
            if real or text.startswith("REFUSED"):
                found.append(f"{model}, {name}: {' '.join(real) or text} reaches the prompt")

    for name in ENVIRONMENTS:
        env = load(ROOT / f"environments/{name}.json")
        try:
            prompt, template = prompt_path(env[NAME], env[VERSION]), template_path(env[MODEL])
        except Bad as e:
            found.append(f"{name}: {e}")
            continue
        found += [f"{name}: {p}" for p in refused(prompt, template)]
        if name == "production":
            found += [f"production: {p}" for p in unproven(env, prompt, template)]
    return found


def unproven(env, prompt, template):
    path = evaluation(env)
    if not path.is_file():
        return [f"{env[NAME]} {env[VERSION]} has no evaluation on {env[MODEL]}"]
    record = load(path)
    asked = {q["id"]: q["answer"] for q in questions(env[NAME])}
    replies = record.get("replies") or {}
    if not asked or set(replies) != set(asked) or record.get("scores") != {i: right(replies[i], a) for i, a in asked.items()}:
        return [f"the evaluation of {env[VERSION]} does not score every question"]
    return [f"the evaluation of {env[VERSION]} used other {what}" if what == "questions" else f"the evaluation of {env[VERSION]} used another {what}" for what, file in (("prompt", prompt), ("template", template), ("questions", questions_path(env[NAME])))
            if record.get(f"{what}_sha256") != digest(file)]


def check(args):
    if args.accept:
        want = outputs()
        for p in (ROOT / "saved").rglob("*.txt"):
            if p.relative_to(ROOT).as_posix() not in want:
                p.unlink()
        for name, text in want.items():
            (ROOT / name).parent.mkdir(parents=True, exist_ok=True)
            (ROOT / name).write_bytes(text.encode())
        print(f"saved {len(want)} prompts. Stage them and review them with git diff --staged before you commit")
    found = problems(args.base)
    for p in found:
        print("FAIL", p)
    if not found:
        print(f"ok: {len(outputs())} saved prompts match, released versions are unchanged, typed markers stay text")
    return 1 if found else 0


def release(args):
    lock, key = load(ROOT / "prompts/released.json"), f"{args.name}/{args.version}"
    value = digest(prompt_path(args.name, args.version))
    if lock.get(key, value) != value:
        raise Bad(f"{key} is already released with other content. Add a new version")
    kept = {k: v for k, v in lock.items() if (ROOT / "prompts" / k.split("/")[0]).is_dir()}  # without retired prompts
    save(ROOT / "prompts/released.json", dict(sorted({**kept, key: value}.items())))
    print(f"released {key}")


def promote(args):
    path = ROOT / f"environments/{args.environment}.json"
    env = load(path)
    new = {**env, NAME: args.name or env[NAME], VERSION: args.version}
    prompt, template = prompt_path(new[NAME], new[VERSION]), template_path(new[MODEL])
    if load(ROOT / "prompts/released.json").get(f"{new[NAME]}/{new[VERSION]}") != digest(prompt):
        raise Bad(f"{new[NAME]} {new[VERSION]} is not released")
    missing = refused(prompt, template) + (unproven(new, prompt, template) if args.environment == "production" else [])
    if missing:
        raise Bad("; ".join(missing))
    save(path, new)
    print(f"{args.environment}: {env[VERSION]} -> {args.version}. Commit it and open a pull request")


def ask(server, path, body):
    request = urllib.request.Request(server.rstrip("/") + path, json.dumps(body).encode(), {"Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=120) as r:
        return json.load(r)


def evaluate(args):
    """Asks a llama.cpp server each question once, with the prompt rendered here and not by the server."""
    prompt, template = prompt_path(args.name, args.version), template_path(args.model)
    rows = questions(args.name)
    data, scores, replies = load(prompt), {}, {}
    for row in rows:
        text = render(template.read_text(encoding="utf-8"), fill(data, row["question"]))
        if text.startswith("REFUSED"):
            raise Bad(f"the template of {args.model} refuses {args.name} {args.version}: {text}")
        # token numbers, so the server adds no second start marker
        tokens = ask(args.server, "/tokenize", {"content": text, "add_special": False, "parse_special": True})["tokens"]
        reply = ask(args.server, "/completion", {"prompt": tokens, "temperature": 0, "n_predict": 12, "cache_prompt": False})["content"].strip()
        replies[row["id"]], scores[row["id"]] = reply, right(reply, row["answer"])
    save(ROOT / "evals" / args.name / f"{args.version}.{args.model}.json",
         {"run": f"{args.name} {args.version}", "model_file": args.model_file, "prompt_sha256": digest(prompt),
          "template_sha256": digest(template), "questions_sha256": digest(questions_path(args.name)), "scores": scores, "replies": replies})
    print(f"{args.name} {args.version} on {args.model}: {sum(scores.values())} of {len(scores)} right")


def fetch(url):
    with urllib.request.urlopen(url, timeout=60) as r:
        return json.load(r)


def upstream(args):
    """Compares each template here with the model's own, at the pinned revision and, with --latest, at the newest one."""
    bad, pins = 0, load(ROOT / "templates/sources.json")
    if sorted(pins) != models():
        raise Bad("templates/sources.json does not list the same models as templates/")
    for model, pin in sorted(pins.items()):
        def source(revision):
            config = fetch(f"https://huggingface.co/{pin['repo']}/resolve/{revision}/tokenizer_config.json")
            own = config["chat_template"]
            if isinstance(own, list):
                own = next(t["template"] for t in own if t["name"] == "default")
            token = lambda key: (config.get(key) or {}).get("content", "") if isinstance(config.get(key), dict) else config.get(key) or ""
            return own, {"bos_token": token("bos_token"), "eos_token": token("eos_token")}
        own, tokens = source(pin["revision"])
        if hashlib.sha256(own.encode()).hexdigest() != pin["chat_template_sha256"]:
            bad += 1
            print(f"FAIL {model}: the model's template at the pinned revision is not the one recorded")
        mine, different = template_path(model).read_text(encoding="utf-8"), []
        for case in sorted((ROOT / "cases").glob("*.json")):
            data = load(case)
            if data.get("attack") or case.stem in pin.get("differs", {}):
                continue
            a, b = render(mine, data["messages"]), render(own, data["messages"], **tokens)
            if a != b and not (a.startswith("REFUSED") and b.startswith("REFUSED")):
                different.append(case.stem)
        bad += bool(different)
        print(f"{'FAIL' if different else 'ok'} {model}: " + (f"differs from the model's own template in {', '.join(different)}" if different else "same prompts as the model's own template"))
        if args.latest:
            newest = fetch(f"https://huggingface.co/api/models/{pin['repo']}")["sha"]
            if newest != pin["revision"] and hashlib.sha256(source(newest)[0].encode()).hexdigest() != pin["chat_template_sha256"]:
                bad += 1
                print(f"FAIL {model}: the model has a new template at {newest}")
    return 1 if bad else 0


def build(args):
    """Writes the data of the page: the templates and what each environment runs."""
    deployed = []
    for name in ENVIRONMENTS:
        env = load(ROOT / f"environments/{name}.json")
        deployed.append({"environment": name, "version": env[VERSION], "name": env[NAME], "model": env[MODEL],
                         "messages": fill(load(prompt_path(env[NAME], env[VERSION])), "Why was I charged twice?")})
    data = {"templates": {m: template_path(m).read_text(encoding="utf-8").strip() for m in models()}, "deployed": deployed}
    text = "// Written by promptcd.py build. Do not edit.\nexport default " + json.dumps(data, indent=2, ensure_ascii=False) + ";\n"
    (ROOT / "space/data.mjs").write_text(text, encoding="utf-8", newline="\n")
    print("built space/data.mjs: " + ", ".join(f"{d['environment']} {d['version']}" for d in deployed))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("check", help="compare every rendered prompt with its saved copy and test the rules")
    p.add_argument("--accept", action="store_true", help="save the prompts as they are now")
    p.add_argument("--base", metavar="COMMIT", help="also refuse changes to versions released on its branch")
    p = sub.add_parser("release", help="fix the content of a new prompt version")
    p.add_argument("name"), p.add_argument("version")
    p = sub.add_parser("evaluate", help="score a prompt version on a running llama.cpp server")
    p.add_argument("name"), p.add_argument("version")
    p.add_argument("--model", required=True), p.add_argument("--model-file", required=True, help="recorded with the scores")
    p.add_argument("--server", default="http://127.0.0.1:8080")
    p = sub.add_parser("promote", help="point an environment at a version, newer or older")
    p.add_argument("environment", choices=ENVIRONMENTS), p.add_argument("version")
    p.add_argument("--name", help="run another prompt there")
    p = sub.add_parser("upstream", help="compare the templates with the models' own on Hugging Face")
    p.add_argument("--latest", action="store_true", help="also report a template the model changed since")
    sub.add_parser("build", help="write the data of the page in space/")
    args = parser.parse_args(argv)
    try:
        return globals()[args.command](args) or 0
    except (Bad, OSError, KeyError) as e:
        print("error:", e, file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
