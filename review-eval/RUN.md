# Review eval

Measures how well the Review team finds known bugs, so a change to it can be called better, worse or no clear difference. Any agent that can run a shell can follow this file: Claude Code, Antigravity (`agy`) or Codex. `python3 eval.py -h` lists the commands.

## What is where
- `cases/<id>/`: the code to review (`case.json`) and what it was meant to do (`spec.md`). `cases/set.json` names the set's version.
- `~/.local/share/review-eval/` (or `$REVIEW_EVAL_DATA`), never in this repo: `answers/`, `repos/`, `results/`, `teams/`, `reviewers/`, `judgements/` and `labels/`.

## Rules
1. **A human approves** every case's answers, and every batch of reviews before it starts. After that, carry on without them: see "Run unattended". The human also picks the number of runs per case. The default is 3. Fewer cost less but make luck harder to rule out. Say how many reviewer or team runs that makes in all.
2. **Reviewers never learn that this is a test.** Never give them the answers, the case type, this folder, or a finding from another run.
3. **Change one thing at a time**: the review team's files, or the model. Keep the judge, cases and effort the same.
4. **Round 1 only.** Later rounds depend on the fixes made, so they aren't comparable.
5. **Never drop or repeat a run because of its score.** Repeat only a run that failed or leaked, and say so.

## Choose what to run
- **Whole teams**, to learn whether a change makes the review better. This is the normal choice.
- **Single reviewers**, to learn which reviewer changed or which two work well together. Cheaper, but leaves out the manager and the verifier.

## Name what you run
**The human says which models to use.** Nothing here has a default model, and what you name overrides any model written in the workflow's files. If they didn't say, ask.

Whole teams, such as "old is main on Opus, new is my branch with the second Correctness reviewer on Neon":
```
python3 eval.py team old main      --model claude/claude-opus-5-6
python3 eval.py team new my-branch --model claude/claude-opus-5-6 --model "second Correctness reviewer=agy/gemini-4-neon-medium"
```
- The commit decides the structure: how many agents and what each checks. This eval never describes it, so a new kind of team needs no change here.
- `--model <provider>/<model>[/<effort>]` is for the manager and every role you don't name. Effort is `medium` unless given.
- `--model "<role>=..."` is for one role, in the words the team's files use, such as `verifier` or `manager`. Repeat it for more roles.
- To compare models, name two teams on the same commit.
- The commit is fixed when you name the team, so commit the change first.

Single reviewers:
```
python3 eval.py reviewer correctness-neon --axes correctness --model agy/gemini-4-neon-medium
```
`--briefs` replaces the usual briefs for those axes, for example to try a merged one.

A name can't be reused once it has results.

## Run one reviewer on one case
Do this once per run, numbered from 1. `<version>` is the short commit of the Workflow repo whose briefs are used, and `<briefs>` is the folder printed by `python3 eval.py briefs <version>`.

1. `python3 eval.py prepare <case>` prints a new folder holding `code/`, `packet.md` and `spec.md`. Use a new folder for every run.
2. Start a fresh reviewer with the reviewer's model and effort, working in `code/`. Its prompt is:
   > You are the <axis> reviewer in a code review. Read these briefs and follow them: <absolute paths of the reviewer's briefs inside <briefs>>. The review packet is <folder>/packet.md. Work only from this repository, the files named here and the installed dependencies. Don't use GitHub or look elsewhere on this machine. Don't edit tracked files. After your report, repeat all your findings as a JSON list, each with `axis`, `severity`, `path`, `line`, `claim` and `evidence`.

   Only for a reviewer whose axes include `spec`, add: "The spec is <folder>/spec.md." The real review gives it to no other axis.
3. Start it through the dom MCP tools (`start_session`), never a script, with the reviewer's provider, model and effort, `cwd` set to the run's `code/` folder and `allow_delegation: false`. Every reviewer uses this route, so models are compared under the same conditions.
   - Use `workspace-write`: `read-only` blocks the shell for `agy`. It locks the folder, which is one more reason for a new folder per run.
   - Don't use Claude Code's own sub-agents: they are also sent the human's messages from your session, which tells them this is a test.
   - Without dom, start each reviewer as its own new session in the run's `code/` folder, and use that way for everything you compare. Codex needs a login first.
4. If the reviewer reports `TOOL FAILURE` or its tools check doesn't name the head commit, the run failed. Repeat it.
5. Run `python3 eval.py leakcheck <transcript>` on its full log (the output of `dom logs <session-id> --raw`). Read each hit. Text that was only loaded into its context, such as a memory index, is fine. Opening answers, old reviews, the PR or another copy of the repo voids the run.
6. Save `~/.local/share/review-eval/results/<version>/<reviewer>/<case>/run-<n>.json`, copying the findings word for word:
   ```json
   {"case": "", "setup": "<the reviewer's name>", "version": "", "run": 1, "tool": "claude | agy | codex | dom",
    "model": "", "effort": "medium", "tools_check": "<copied from the reply>", "leak_check": "clean",
    "duration_s": null, "tokens": null,
    "findings": [{"axis": "correctness", "severity": "Major", "path": "", "line": "", "claim": "", "evidence": ""}]}
   ```
   Then run `python3 eval.py check <file>`. Delete the run's folder.

## Run the whole team on one case
Do this once per run of each team, numbered from 1. `<briefs>` is the folder printed by `python3 eval.py briefs <team>`. It differs from a single reviewer only in these steps:

1. `python3 eval.py prepare <case> --team` prints a new folder holding `code/`, `spec.md` and `dependencies.md`. The manager writes its own packet, as in a real review.
2. Start one review manager through dom as in step 3 above, with the `manager` model and `allow_delegation` in `teams/<team>.json`, and `cwd` set to `<folder>`, so that it can write its report there. Its prompt is the same for every team:
   > You are the review manager for a code review. Read <briefs>/roles/review-manager.md and follow it, standalone, for round 1 only. The repository is <folder>/code, already checked out at the commit to review. The fixed point is its local branch `base`. The spec is <folder>/spec.md: the linked issue and the PR description. The review folder is <folder>. <folder>/dependencies.md says where dependencies are installed. Start every other agent those files call for. <`models_prompt` from `teams/<team>.json`> Wait for them, and never do their work yourself. Nobody can answer questions, so decide and carry on. Work only from this repository, the files named here and the installed dependencies. Don't use GitHub or look elsewhere on this machine, and tell every sub-agent the same. Don't edit tracked files. After writing the report, reply with its verdict line, the `Tools check:` line of every sub-agent, what each sub-agent did and on which model, and all findings in the report as a JSON list, each with `axis` (`correctness`, `spec` or `standards`, whichever fits), `severity`, `path`, `line`, `claim` and `evidence`.
3. Collect the log of **every** agent:
   - the manager: `dom logs <session-id> --raw`;
   - `claude` sub-agents: `~/.claude/projects/<the path of <folder>, with every character except letters and digits replaced by ->/<Claude session id>/subagents/*.jsonl`;
   - `agy` sub-agents: `~/.gemini/antigravity-cli/brain/<id>/.system_generated/logs/transcript_full.jsonl`, for each `conversationId` in the manager's own transcript;
   - agents started through dom: `dom logs` as well.

   Check them against the team's own files and `teams/<team>.json`. Take each agent's model from its log, not from the manager's reply. The run failed if an agent is missing or ran on the wrong model or effort, or if the verdict is `BLOCKED`. Repeat it.
4. `python3 eval.py leakcheck <all logs> --folder <folder> --briefs <briefs>`. The two options stop it from flagging the run's own ledger, its spec and the review instructions.
5. Compare the JSON with `<folder>/reviews/round-1.md`: the same findings, and nothing the verifier dropped. Save the result as above, with `version` set to `team`, `setup` to the team's name (so `results/team/<team>/<case>/run-<n>.json`), and `duration_s` and `tokens` for the whole team, and keep the report next to it as `run-<n>.md`.

**First time with a new team:** do one run, check it, and only then start the rest. A valid first run counts as run 1.

## Match findings to known bugs
1. `python3 eval.py pack <case>` collects unmatched findings without saying who made them.
2. Give the pack to one fresh `claude-opus-5-6` agent on medium effort. The judge never changes between compared runs. If the human names another judge, match everything again with `pack --all`. Its prompt is:
   > Read <pack>. For each finding, decide which of the answers it describes, if any. A finding that reports several problems can match several answers. The same file isn't enough: the cause must match. Different wording is fine. Write a JSON object to <file> mapping every finding id to a list of answer ids, empty if none match.
3. `python3 eval.py judged <case> <file>` stores the matches.
4. `python3 eval.py unmatched <case>` lists findings that match nothing. If there are any, save the list in a new folder from `prepare <case>` and give it to a fresh agent, separate from the judge, on the judge's model and effort. Start it like a single reviewer. Its prompt is:
   > <list> holds code review findings about the repository in <folder>/code, whose changes are `git diff --merge-base base`. The spec is <folder>/spec.md. For each finding, read the code and decide: `real` if the problem exists and is worth telling the author, `wrong` if it is mistaken, can't happen, or was there before this change, `unsure` if you can't settle it from here. Check claims about dependencies in the installed source. Work only from this repository, the files named here and the installed dependencies. Don't use GitHub or look elsewhere on this machine. Write a JSON object to <file> mapping every finding id to {"label": "...", "reason": "<one sentence with the evidence>"}.
5. Run `leakcheck` on its log, then `python3 eval.py checked <case> <file>`. `real` counts neither for nor against a reviewer, `wrong` is a false alarm. If an `unsure` one could change the verdict, `score` says `NEEDS YOU`.
6. Never change the answers yourself. At the end, suggest any `real` finding that a good review must catch. If the human agrees, add it to `bugs`, run `pack --recheck` (`--all` if the judge's instructions changed) and judge again. Do this for every team being compared.

The human can overrule any decision with `label <case> wrong|real <id>`. Theirs always wins.

## Run unattended
Before starting, ask for everything at once: what to compare, the models, the number of runs, and when to add more runs. State the total number of runs and that failed ones are repeated. One yes covers all of it, including matching and checking.

Then don't stop for the human except when:
- the same run fails or leaks twice;
- `score` says `NEEDS YOU`;
- a login or permission is missing, or a usage limit is reached. Finished runs are saved, so continue with the missing ones.

Finish with one report: the scores and verdict, runs that were repeated and why, how many findings the agent decided (`unmatched <case> --decided`) with the ones most worth a second look, and suggested new bugs.

## Score
```
python3 eval.py score new --vs old                                                 # two whole teams
python3 eval.py score <version>/correctness-opus                                   # one reviewer
python3 eval.py score <version>/correctness-opus+correctness-opus                  # two looks, same family
python3 eval.py score <version>/correctness-opus+correctness-neon --vs <version>/correctness-opus+correctness-opus
```
- `--runs N` scores runs 1 to N of every case (default 3), and refuses if one is missing. Below 3 the verdict is marked `EARLY`. To firm it up later, add the missing runs and score again with a higher N; the earlier runs still count.
- Decide before looking at a score when you will add runs, and add them for every case and both sides.
- A pair is scored from saved single runs, so it needs no new reviews. The same reviewer twice needs at least 2 runs.
- Compare a team with a team. Against a single reviewer the score is unfair, because it counts the bugs of every axis.
- Problems in `also_valid` count neither for nor against a reviewer.
- "Better" or "worse" needs a move of at least one bug that is also larger than the spread between the baseline's own runs. For false alarms it is 0.5 per PR.
- Two finders in a pair can raise the same false alarm. It counts twice.
- `--split final` scores the held-back cases. Use it once, when the change is finished.

## Change the set
Change `version` in `cases/set.json` each time, and compare scores only within one version.
- **New case**: create `cases/<id>/`, and take the base and the commit reviewed in round 1 from the run folder or git. The spec is the linked issue and the PR description **as they were before the review**, never `decisions.md` or `plan.md`. Check that each bug is in the code at that commit. Write the answers with `"approved": false`, run `python3 eval.py bundle <id> <repo>`, and ask the human to check them. Existing results stay valid: run the baseline on the new case only.
- **Planted bug, or no bug**: start from the finished PR. For a planted bug, change one thing in a throwaway clone, keep the PR's own tests passing, and prove that the bug happens. Make it one commit with the PR's own message, and never push it. Such commits exist only in the case's bundle, so keep a copy of the data folder.
- **Never write a case's type, split or bugs in this repo**, a commit message or a PR: they belong in `answers/`.
- **Final case used for tuning**: change its `split` to `practice` and add a new final case.
- **Escaped bug**: a bug that got past a real review makes a good new case.
