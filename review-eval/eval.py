#!/usr/bin/env python3
"""Review eval helper. Standard library only. See RUN.md for when to use each command."""
import argparse, hashlib, itertools, json, os, re, statistics, subprocess, sys, tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
DATA = Path(os.environ.get("REVIEW_EVAL_DATA", Path.home() / ".local/share/review-eval"))
AXES = ("correctness", "spec", "standards")
SEVERITIES = ("Blocker", "Major", "Minor", "Nit")
PROVIDERS = ("claude", "agy", "codex")
EFFORTS = ("low", "medium", "high", "max")
LABELS = ("wrong", "real", "unsure")  # for findings that match no answer
# Places an answer could leak from. A hit voids the run until someone has looked at it.
LEAKS = [r"review-eval/(answers|results|judgements|labels)", r"workflow-runs", r"(clink|dom)-reviews",
         r"/reviews/(ledger|round-)", r"\bgh\s+(pr|issue|api)\b", r"api\.github\.com",
         r"/data/workspace/(Clink|dom)\b", r"\.gemini/antigravity-cli/brain",
         r'"name":"mcp__dom__list_sessions"', r"\.local/share/dom/sessions"]


def die(msg):
    sys.exit(f"error: {msg}")


def load(path):
    try:
        return json.loads(Path(path).read_text())
    except FileNotFoundError:
        die(f"missing file: {path}")
    except json.JSONDecodeError as e:
        die(f"{path} is not valid JSON: {e}")


def save(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n")


def git(*args, cwd=None):
    r = subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True)
    if r.returncode:
        die(f"git {' '.join(args)}: {r.stderr.strip()}")
    return r.stdout.rstrip("\n")


def case_of(cid):
    return load(HERE / "cases" / cid / "case.json")


def answers_of(cid):
    return load(DATA / "answers" / f"{cid}.json")


# --- cases -----------------------------------------------------------------

def cmd_bundle(a):
    """Save the case's code as one file whose history stops at the reviewed commit."""
    c = case_of(a.case)
    out = DATA / "repos" / f"{a.case}.bundle"
    out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as t:
        git("init", "-q", t)
        git("fetch", "-q", "--no-tags", str(Path(a.repo).resolve()), c["head"], cwd=t)
        git("branch", "review", c["head"], cwd=t)
        git("branch", "base", c["base"], cwd=t)
        git("bundle", "create", "-q", str(out), "review", "base", cwd=t)
    print(out)


def model_of(text):
    """Read <provider>/<model>[/<effort>]."""
    parts = text.split("/")
    if len(parts) not in (2, 3) or parts[0] not in PROVIDERS or not parts[1] or (parts[2:] and parts[2] not in EFFORTS):
        die(f"'{text}' is not <provider>/<model>[/<effort>], with provider {PROVIDERS} and effort {EFFORTS}")
    return dict(zip(("provider", "model", "effort"), [*parts, "medium"]))


def new_name(name, version="*"):
    if not re.fullmatch(r"[\w.-]+", name):
        die("use only letters, digits, '.', '_' and '-' in a name")
    if results(version, name):
        die(f"{name} already has results: pick a new name")


def cmd_team(a):
    """Name a whole team to test: the commit that defines its structure, and the models it runs on."""
    new_name(a.name, "team")
    commit = git("rev-parse", "--verify", f"{a.commit}^{{commit}}", cwd=HERE.parent)
    base, roles = None, {}
    for text in a.model:
        role, eq, value = text.rpartition("=")
        if eq and not role.strip() or role.strip() in roles or (not eq and base):
            die(f"'{text}': give one model for everyone and at most one per role")
        if eq:
            roles[role.strip()] = model_of(value)
        else:
            base = model_of(value)
    if not base:
        die("give one --model without a role: it is used by the manager and by every role you don't name")
    manager = roles.pop("manager", base)
    say = lambda m: f"{m['provider']} {m['model']} on {m['effort']} effort"
    others = [(r, m) for r, m in roles.items()] + [("every other agent", base)]
    prompt = "Use exactly these models, whatever the files say: " + "; ".join(f"{r}: {say(m)}" for r, m in others) + "."
    if any(m != manager for _, m in others):
        prompt += (f" You run on {say(manager)}. Start agents with that same model and effort as your own sub-agents."
                   " Start each of the others through dom's start_session, with that provider, model and effort, permissions"
                   " workspace-write, allow_delegation false, and its own full copy of the repository folder (cp -r) as cwd.")
    else:
        prompt += " That is the model you run on, so start them as your own sub-agents and don't pick another model."
    if roles:
        prompt += " If a role named here matches no agent in the files, stop and say so."
    save(DATA / "teams" / f"{a.name}.json", {"commit": commit, "manager": manager, "default": base, "roles": roles,
                                             "allow_delegation": any(m != manager for _, m in others), "models_prompt": prompt})
    print(f"{a.name}: {commit[:12]}\n  manager: {say(manager)}")
    for r, m in others:
        print(f"  {r}: {say(m)}")


def cmd_reviewer(a):
    """Name a single reviewer to test: what it checks and the model it runs on."""
    new_name(a.name)
    briefs = a.briefs
    if not briefs:
        briefs = [f"skills/review/references/{b}.md" for b in
                  ("tools-and-severity", "reviewer-rules", *(f"axis-{x}" for x in a.axes))]
        briefs += ["skills/review/references/smell-baseline.md"] * ("standards" in a.axes)
    save(DATA / "reviewers" / f"{a.name}.json", {"axes": a.axes, "briefs": briefs, **model_of(a.model)})
    print(DATA / "reviewers" / f"{a.name}.json")


def cmd_briefs(a):
    """Copy the workflow files of a team or commit to a new folder that doesn't show this eval, and print it."""
    team = DATA / "teams" / f"{a.of}.json"
    commit = load(team)["commit"] if team.exists() else a.of
    out = Path(tempfile.mkdtemp(prefix="workflow-"))
    tar = subprocess.run(["git", "archive", commit, "--", ".", ":(exclude)review-eval", ":(exclude)README.md"],
                         cwd=HERE.parent, capture_output=True)
    if tar.returncode:
        die(tar.stderr.decode().strip())
    subprocess.run(["tar", "-x", "-C", str(out)], input=tar.stdout, check=True)
    print(out)


def cmd_prepare(a):
    """Make a clean checkout, spec and packet for one review run, and print its folder."""
    c = case_of(a.case)
    if not answers_of(a.case).get("approved") and not a.allow_draft:
        die(f"{a.case} is a draft: a human must approve its answers first")
    work = Path(tempfile.mkdtemp(prefix="rev-"))
    code = work / "code"
    git("clone", "-q", "-b", "review", str(DATA / "repos" / f"{a.case}.bundle"), str(code))
    git("branch", "base", "origin/base", cwd=code)
    git("remote", "remove", "origin", cwd=code)
    if git("rev-parse", "HEAD", cwd=code) != c["head"]:
        die("the checkout is not at the case's head commit")
    if git("merge-base", "base", "HEAD", cwd=code) != c["base"]:
        die("the case's base is not the merge base")
    (work / "spec.md").write_text((HERE / "cases" / a.case / "spec.md").read_text())
    if a.team:  # the review manager writes its own packet
        (work / "dependencies.md").write_text("# Installed dependencies\n\n" + "\n".join(f"- {x}" for x in c["dependencies"]) + "\n")
        print(work)
        return
    bullets = lambda xs: "\n".join(f"- {x}" for x in xs) or "- none found"
    (work / "packet.md").write_text(f"""# Review packet

Repo: {code}
Fixed point: base ({c['base']})
Merge base: {c['base']}
Head: {c['head']}

Run these inside the repo:

    git rev-parse HEAD
    git diff --merge-base base --stat
    git diff --merge-base base
    git ls-files --others --exclude-standard
    git log base..HEAD --oneline

## Dependencies
{bullets(c['dependencies'])}

## Repo standards files
{bullets(c['standards'])}

## Rules tooling already enforces (skip)
{bullets(c['tool_enforced'])}

## Excluded as generated or vendored
{bullets(c['excluded'])}

## Changed files
{git('diff', '--merge-base', 'base', '--stat', cwd=code)}

## Commits
{git('log', 'base..HEAD', '--oneline', cwd=code)}

Untracked files: none
""")
    print(work)


# --- results ---------------------------------------------------------------

def problems(r):
    out = [f"missing '{k}'" for k in ("case", "setup", "version", "run", "tool", "model", "effort",
                                      "tools_check", "leak_check", "findings") if k not in r]
    if out:
        return out
    if not re.search(re.escape(case_of(r["case"])["head"][:7]), str(r["tools_check"])):
        out.append("tools_check does not name the case's head commit")
    team = r["version"] == "team"
    named = load(DATA / ("teams" if team else "reviewers") / f"{r['setup']}.json")
    want = named["manager"] if team else named
    if (r["model"], r["effort"]) != (want["model"], want["effort"]):
        out.append(f"ran on {r['model']} {r['effort']}, but should run on {want['model']} {want['effort']}")
    if r["leak_check"] != "clean":
        out.append("leak_check is not 'clean'")
    for i, f in enumerate(r["findings"], 1):
        out += [f"finding {i}: missing '{k}'" for k in ("axis", "severity", "path", "line", "claim", "evidence") if k not in f]
        if f.get("axis") not in AXES:
            out.append(f"finding {i}: axis must be one of {AXES}")
        if f.get("severity") not in SEVERITIES:
            out.append(f"finding {i}: severity must be one of {SEVERITIES}")
    return out


def cmd_check(a):
    bad = False
    for p in a.files:
        r = load(p)
        found = problems(r)
        want = f"{r.get('version')}/{r.get('setup')}/{r.get('case')}/run-{r.get('run')}.json"
        if not str(Path(p).resolve()).endswith(want):
            found.append(f"file should be saved as results/{want}")
        bad |= bool(found)
        print(f"{p}: " + ("; ".join(found) if found else f"ok, {len(r['findings'])} findings"))
    sys.exit(1 if bad else 0)


def plain(text):
    """Letters and digits only, so a quoted line can be compared with its source file."""
    return re.sub(r"[\W_]+", "", re.sub(r"\\u[0-9a-f]{4}|\\[nt]", " ", text))


def cmd_leakcheck(a):
    """Search a run's logs for places an answer could have come from."""
    texts = {p: Path(p).read_text(errors="replace") for p in a.files}
    # agy keeps each agent's own output under brain/<its conversation id>
    own = set(re.findall(r"brain/([0-9a-f-]{36})/", " ".join(texts)))
    for text in texts.values():
        own |= set(re.findall(r'"conversation_id":"([0-9a-f-]+)"', text)[:1])
    given = [p for d in a.briefs or [] for p in Path(d).rglob("*.md")]
    if a.folder:
        given.append(Path(a.folder) / "spec.md")
    known = plain("\n".join(p.read_text() for p in given))
    hits = 0
    for p, text in texts.items():
        for i in own:
            text = text.replace(f".gemini/antigravity-cli/brain/{i}", "<own session>")
        if a.folder:
            text = text.replace(str(a.folder).rstrip("/") + "/", "<own folder> ")
        for n, line in enumerate(text.splitlines(), 1):
            for pat in LEAKS:
                for m in re.finditer(pat, line):
                    # the quoted source line around the hit, without the line number a file viewer adds
                    start = line.rfind("\\n", 0, m.start()) + 2 if "\\n" in line[:m.start()] else 0
                    end = line.find("\\n", m.end())
                    quoted = re.sub(r"^\s*\d+(\\t|→|:)", "", line[start:end if end > 0 else len(line)])
                    if known and len(plain(quoted)) > 15 and plain(quoted) in known:
                        continue
                    hits += 1
                    print(f"{p}:{n}: {line[max(0, m.start() - 60):m.end() + 60]}")
                    break
    print(f"{len(texts)} logs: " + ("clean" if not hits else f"{hits} possible leaks: read them before using this run"))
    sys.exit(1 if hits else 0)


def key(r, i):
    f = r["findings"][i]
    raw = [r["version"], r["setup"], r["case"], r["run"], i, f["path"], f["claim"]]
    return hashlib.sha256(json.dumps(raw).encode()).hexdigest()[:12]


def results(version=None, setup=None, case=None):
    pat = f"{version or '*'}/{setup or '*'}/{case or '*'}/run-*.json"
    return [load(p) for p in sorted((DATA / "results").glob(pat))]


def verdicts(cid):
    p = DATA / "judgements" / f"{cid}.json"
    return load(p) if p.exists() else {}


def agent_labels(cid):
    p = DATA / "labels" / f"{cid}.agent.json"
    return load(p) if p.exists() else {}


def human_labels(cid):
    p = DATA / "labels" / f"{cid}.json"
    return load(p) if p.exists() else {}


def labels(cid):
    """Every decision so far. The human's wins over the checking agent's."""
    return {**{k: x["label"] for k, x in agent_labels(cid).items()}, **human_labels(cid)}


# --- judging ---------------------------------------------------------------

def cmd_pack(a):
    """Write the findings that still need matching, without saying who made them."""
    ans, seen = answers_of(a.case), verdicts(a.case)
    todo = []
    for r in results(case=a.case):
        for i, f in enumerate(r["findings"]):
            k = key(r, i)
            if a.all or k not in seen or (a.recheck and not seen[k]):
                todo.append({"id": k, **{x: f[x] for x in ("path", "line", "claim", "evidence")}})
    todo.sort(key=lambda f: f["id"])  # ids are hashes, so this also shuffles the reviewers
    keep = ("id", "path", "line", "what", "when")
    pack = {"case": a.case,
            "answers": [{k: b[k] for k in keep if k in b} for b in ans["bugs"] + ans["also_valid"]],
            "findings": todo}
    out = DATA / "judgements" / f"{a.case}.pack.json"
    save(out, pack)
    print(f"{out}: {len(todo)} findings to match")


def cmd_judged(a):
    """Store a judge's {finding id: [answer ids]} file. An empty list means no match."""
    ans = answers_of(a.case)
    ok = {b["id"] for b in ans["bugs"] + ans["also_valid"]}
    asked = {f["id"] for f in load(DATA / "judgements" / f"{a.case}.pack.json")["findings"]}
    new = load(a.file)
    if set(new) != asked:
        die(f"the judge skipped {sorted(asked - set(new))} and invented {sorted(set(new) - asked)}")
    wrong = {k: v for k, v in new.items() if not isinstance(v, list) or not set(v) <= ok}
    if wrong:
        die(f"unknown answer ids: {wrong}")
    save(DATA / "judgements" / f"{a.case}.json", {**verdicts(a.case), **new})
    print(f"stored {len(new)} matches")


def loose_findings(cid):
    """Findings that match no answer, by id."""
    v = verdicts(cid)
    return {key(r, i): f for r in results(case=cid) for i, f in enumerate(r["findings"]) if v.get(key(r, i)) == []}


def cmd_unmatched(a):
    """List findings that match no answer and have no decision, or with --decided, the checking agent's decisions."""
    l, agent, human = labels(a.case), agent_labels(a.case), human_labels(a.case)
    for k, f in sorted(loose_findings(a.case).items()):
        if (k in agent and k not in human) if a.decided else k not in l:
            print(f"{k}  {f['severity']}  {f['path']}:{f['line']}\n    {f['claim']}\n    {f['evidence']}")
            print(f"    -> {agent[k]['label']}: {agent[k]['reason']}\n" if a.decided else "")


def cmd_checked(a):
    """Store the checking agent's {finding id: {"label": ..., "reason": ...}} file."""
    new, asked = load(a.file), set(loose_findings(a.case)) - set(labels(a.case))
    if set(new) != asked:
        die(f"the agent skipped {sorted(asked - set(new))} and invented {sorted(set(new) - asked)}")
    bad = [k for k, x in new.items() if not isinstance(x, dict) or x.get("label") not in LABELS or not x.get("reason")]
    if bad:
        die(f"needs a label {LABELS} and a reason: {bad}")
    save(DATA / "labels" / f"{a.case}.agent.json", {**agent_labels(a.case), **new})
    print(f"stored {len(new)} decisions")


def cmd_label(a):
    """Store the human's decision on findings that match no answer."""
    for i in a.ids:
        if i not in loose_findings(a.case):
            die(f"{i} is not an unmatched finding of {a.case}")
    save(DATA / "labels" / f"{a.case}.json", {**human_labels(a.case), **{i: a.label for i in a.ids}})
    if a.label == "real":
        print("If a good review must catch it, add it to the answers, then run pack --recheck and judge again.")


# --- scoring ---------------------------------------------------------------

def team_score(version, team, axes, split, n_runs):
    """Score a team (one setup, or several joined with +) on every combination of runs 1 to n_runs."""
    members = team.split("+")
    cases = [c for c in load(HERE / "cases" / "set.json")["cases"]
             if answers_of(c).get("approved") and answers_of(c)["split"] == split]
    if not cases:
        die(f"no approved {split} cases")
    runs, waiting = {}, 0
    for s in sorted(set(members)):
        for c in cases:
            v, l = verdicts(c), labels(c)
            saved = [r for r in results(version, s, c) if r.get("run") in range(1, n_runs + 1)]
            if len(saved) < n_runs:
                die(f"{version}/{s} has {len(saved)} of runs 1-{n_runs} for {c}: run the rest, or lower --runs")
            for r in saved:
                if problems(r):
                    die(f"{version}/{s}/{c}/run-{r.get('run')}: {'; '.join(problems(r))}")
                ks = [key(r, i) for i in range(len(r["findings"]))]
                missing = [k for k in ks if k not in v]
                if missing:
                    die(f"{version}/{s}/{c}/run-{r['run']} has {len(missing)} findings not matched yet: run pack")
                loose = [k for k in ks if not v[k]]
                waiting += sum(k not in l for k in loose)
                runs[s, r["run"], c] = ({b for k in ks for b in v[k]}, sum(l.get(k) == "wrong" for k in loose),
                                        sum(l.get(k) == "unsure" for k in loose))
    numbers = {s: range(1, n_runs + 1) for s in members}
    if len(set(members)) == 1:
        combos = [[(members[0], n) for n in ns] for ns in itertools.combinations(numbers[members[0]], len(members))]
    elif len(set(members)) == len(members):
        combos = [list(zip(members, ns)) for ns in itertools.product(*(numbers[s] for s in members))]
    else:
        die("a team is one setup repeated, or all different setups")
    if not combos:
        die(f"{version}/{team} pairs a reviewer with itself, so it needs --runs {len(members)} or more")
    bugs = [(c, b) for c in cases for b in answers_of(c)["bugs"] if set(b["kinds"]) & set(axes)]
    caught = [{(c, b["id"]) for c, b in bugs if any(b["id"] in runs[s, n, c][0] for s, n in combo)} for combo in combos]
    alarms = [sum(runs[s, n, c][1] for s, n in combo for c in cases) / len(cases) for combo in combos]
    unsure = [sum(runs[s, n, c][2] for s, n in combo for c in cases) / len(cases) for combo in combos]
    return {"name": f"{version}/{team}", "unsure": unsure, "cases": len(cases), "bugs": bugs, "samples": len(combos),
            "caught": [len(x) for x in caught], "alarms": alarms, "waiting": waiting,
            "rate": {(c, b["id"]): sum((c, b["id"]) in x for x in caught) / len(caught) for c, b in bugs}}


def axes_of(team):
    return {x for s in team.split("+") for x in load(DATA / "reviewers" / f"{s}.json")["axes"]}


def show(s):
    m = statistics.mean
    print(f"{s['name']}  ({s['cases']} PRs, {s['samples']} samples)")
    print(f"  Bugs caught:         {m(s['caught']):.1f} of {len(s['bugs'])}  (range {min(s['caught'])}-{max(s['caught'])})")
    print(f"  False alarms per PR: {m(s['alarms']):.1f}  (range {min(s['alarms']):.1f}-{max(s['alarms']):.1f})")
    if any(s["unsure"]):
        print(f"  Uncertain per PR:    {m(s['unsure']):.1f}  (would be extra false alarms if they are wrong)")
    if s["waiting"]:
        print(f"  Not final: {s['waiting']} unmatched findings have no decision yet")


def verdict(old, new, n_runs):
    """Better or worse only if the move is at least one bug and bigger than the baseline's own spread."""
    spread = lambda xs: max(xs) - min(xs)
    d = statistics.mean(new["caught"]) - statistics.mean(old["caught"])
    f = statistics.mean(new["alarms"]) - statistics.mean(old["alarms"])
    up = lambda x: x >= 1 and x > spread(old["caught"])
    louder = lambda x: x >= 0.5 and x > spread(old["alarms"])
    if old["waiting"] or new["waiting"]:
        return "NOT FINAL: some unmatched findings have no decision yet"
    early = "" if n_runs >= 3 else f"EARLY ({n_runs} run{'s' * (n_runs > 1)} per PR, so this may be luck) - "
    if up(-d):
        return early + "WORSE: it catches fewer bugs"
    if up(d):
        return early + ("MIXED: it catches more bugs but raises more false alarms" if louder(f) else "BETTER: it catches more bugs")
    if louder(f):
        return early + "WORSE: about the same bugs, more false alarms"
    return early + ("BETTER: about the same bugs, fewer false alarms" if louder(-f) else "NO CLEAR DIFFERENCE")


def safe_verdict(old, new, n_runs):
    """The verdict, unless it changes with how the uncertain findings turn out."""
    worst = lambda s: {**s, "alarms": [x + y for x, y in zip(s["alarms"], s["unsure"])]}
    found = {verdict(o, n, n_runs) for o in (old, worst(old)) for n in (new, worst(new))}
    if len(found) > 1:
        return "NEEDS YOU: the uncertain findings decide this. It could be:\n  " + "\n  ".join(sorted(found))
    return found.pop()


def cmd_score(a):
    split_name = lambda x: x.split("/", 1) if "/" in x else ("team", x)
    teams = [split_name(t) for t in [a.team] + ([a.vs] if a.vs else [])]
    axes = set().union(*(AXES if v == "team" else axes_of(t) for v, t in teams))
    scores = [team_score(v, t, axes, a.split, a.runs) for v, t in teams]
    for s in scores:
        show(s)
    print("\nHow often each bug was caught:")
    for c, b in scores[0]["bugs"]:
        print(f"  {c} {b['id']}: " + "  vs  ".join(f"{s['rate'][c, b['id']]:.0%}" for s in scores) + f"  {b['title']}")
    if a.vs:
        print(f"\n{scores[0]['name']} against {scores[1]['name']}: {safe_verdict(scores[1], scores[0], a.runs)}")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(required=True)

    def add(name, fn, *args):
        s = sub.add_parser(name, help=fn.__doc__)
        s.set_defaults(fn=fn)
        for names, kw in args:
            s.add_argument(*names, **kw)

    case = (["case"], {})
    add("bundle", cmd_bundle, case, (["repo"], {}))
    add("team", cmd_team, (["name"], {}), (["commit"], {}),
        (["--model"], {"action": "append", "required": True, "metavar": "[ROLE=]PROVIDER/MODEL[/EFFORT]"}))
    add("reviewer", cmd_reviewer, (["name"], {}), (["--axes"], {"nargs": "+", "choices": AXES, "required": True}),
        (["--model"], {"required": True, "metavar": "PROVIDER/MODEL[/EFFORT]"}), (["--briefs"], {"nargs": "+"}))
    add("briefs", cmd_briefs, (["of"], {}))
    add("prepare", cmd_prepare, case, (["--team"], {"action": "store_true"}), (["--allow-draft"], {"action": "store_true"}))
    add("check", cmd_check, (["files"], {"nargs": "+"}))
    add("leakcheck", cmd_leakcheck, (["files"], {"nargs": "+"}), (["--folder"], {}), (["--briefs"], {"action": "append"}))
    add("pack", cmd_pack, case, (["--recheck"], {"action": "store_true"}), (["--all"], {"action": "store_true"}))
    add("judged", cmd_judged, case, (["file"], {}))
    add("unmatched", cmd_unmatched, case, (["--decided"], {"action": "store_true"}))
    add("checked", cmd_checked, case, (["file"], {}))
    add("label", cmd_label, case, (["label"], {"choices": LABELS}), (["ids"], {"nargs": "+"}))
    add("score", cmd_score, (["team"], {}), (["--vs"], {}),
        (["--split"], {"choices": ("practice", "final"), "default": "practice"}),
        (["--runs"], {"type": int, "default": 3, "choices": range(1, 10), "metavar": "N", "help": "runs per PR to score (default 3)"}))
    a = p.parse_args()
    a.fn(a)


if __name__ == "__main__":
    main()
