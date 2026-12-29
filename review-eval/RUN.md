# Review eval

Measures how well the Review team finds known bugs, so a change to it can be called better, worse or no clear difference. Any agent that can run a shell can follow this file: Claude Code, Antigravity (`agy`) or Codex. `python3 eval.py -h` lists the commands.

## What is where
- `cases/<id>/`: the code to review (`case.json`) and what it was meant to do (`spec.md`). `cases/set.json` names the set's version.
- `setups/<name>.json`: who reviews: one reviewer (`correctness-opus`) or the whole team (`team-opus`), with its model and effort.
- `~/.local/share/review-eval/` (or `$REVIEW_EVAL_DATA`), never in this repo: `answers/`, `repos/`, `results/`, `judgements/` and `labels/`.

## Rules
1. **A human approves** every case's answers, and every batch of reviews before it starts. Say how many reviewer runs it is.
2. **Reviewers never learn that this is a test.** Never give them the answers, the case type, this folder, or a finding from another run.
3. **Change one thing at a time**: the review team's files, or the model. Keep the judge, cases and effort the same.
4. **Round 1 only.** Later rounds depend on the fixes made, so they aren't comparable.
5. **Never drop or repeat a run because of its score.** Repeat only a run that failed or leaked, and say so.

## Choose what to run
| Question | Run |
|---|---|
| Is the review team better after my change? | The whole team, at the old and the new commit |
| Which model should the team use? | The whole team at one commit, with two setups |
| Which reviewer got better or worse, or which two work well together? | Single reviewers. Cheaper, but leaves out the manager and the verifier |

`<version>` is the short commit of the Workflow repo whose review files are used. To test a change, commit it on any branch and use that commit. `python3 eval.py briefs <version>` copies those files to a new folder, called `<briefs>` below, without this eval in it.

## Run one reviewer on one case
Do this for runs 1, 2 and 3.

1. `python3 eval.py prepare <case>` prints a new folder holding `code/`, `packet.md` and `spec.md`. Use a new folder for every run.
2. Start a fresh reviewer with the setup's model and effort, working in `code/`. Its prompt is:
   > You are the <axis> reviewer in a code review. Read these briefs and follow them: <absolute paths of the setup's briefs inside <briefs>>. The review packet is <folder>/packet.md. Work only from this repository, the files named here and the installed dependencies. Don't use GitHub or look elsewhere on this machine. Don't edit tracked files. After your report, repeat all your findings as a JSON list, each with `axis`, `severity`, `path`, `line`, `claim` and `evidence`.

   Only for a setup whose axes include `spec`, add: "The spec is <folder>/spec.md." The real review gives it to no other axis.
3. Start it through the dom MCP tools (`start_session`), never a script, with the setup's provider, model and effort, `cwd` set to the run's `code/` folder and `allow_delegation: false`. Every setup uses this route, so models are compared under the same conditions.
   - Use `workspace-write`: `read-only` blocks the shell for `agy`. It locks the folder, which is one more reason for a new folder per run.
   - Don't use Claude Code's own sub-agents: they are also sent the human's messages from your session, which tells them this is a test.
   - Without dom, start each reviewer as its own new session in the run's `code/` folder, and use that way for every setup you compare. Codex needs a login first.
4. If the reviewer reports `TOOL FAILURE` or its tools check doesn't name the head commit, the run failed. Repeat it.
5. Run `python3 eval.py leakcheck <transcript>` on its full log (the output of `dom logs <session-id> --raw`). Read each hit. Text that was only loaded into its context, such as a memory index, is fine. Opening answers, old reviews, the PR or another copy of the repo voids the run.
6. Save `~/.local/share/review-eval/results/<version>/<setup>/<case>/run-<n>.json`, copying the findings word for word:
   ```json
   {"case": "", "setup": "", "version": "", "run": 1, "tool": "claude | agy | codex | dom",
    "model": "", "effort": "medium", "tools_check": "<copied from the reply>", "leak_check": "clean",
    "duration_s": null, "tokens": null,
    "findings": [{"axis": "correctness", "severity": "Major", "path": "", "line": "", "claim": "", "evidence": ""}]}
   ```
   Then run `python3 eval.py check <file>`. Delete the run's folder.

## Run the whole team on one case
Do this for runs 1, 2 and 3. It differs from a single reviewer only in these steps:

1. `python3 eval.py prepare <case> --team` prints a new folder holding `code/`, `spec.md` and `dependencies.md`. The manager writes its own packet, as in a real review.
2. Start one review manager through dom as in step 3 above, but with `cwd` set to `<folder>`, so that it can write its report there. It starts its own reviewers and verifier as sub-agents, on its own model. Its prompt is:
   > You are the review manager for a code review. Read <briefs>/roles/review-manager.md and follow it, standalone, for round 1 only. The repository is <folder>/code, already checked out at the commit to review. The fixed point is its local branch `base`. The spec is <folder>/spec.md: the linked issue and the PR description. The review folder is <folder>. <folder>/dependencies.md says where dependencies are installed. Start every reviewer and the verifier as a fresh sub-agent with your own sub-agent tool, wait for them, and never do their work yourself. Nobody can answer questions, so decide and carry on. Work only from this repository, the files named here and the installed dependencies. Don't use GitHub or look elsewhere on this machine, and tell every sub-agent the same. Don't edit tracked files. After writing the report, reply with its verdict line, the `Tools check:` line of every sub-agent, and all findings in the report as a JSON list, each with `axis` (`correctness`, `spec` or `standards`, whichever fits), `severity`, `path`, `line`, `claim` and `evidence`.
3. Collect the log of **every** agent:
   - the manager: `dom logs <session-id> --raw`;
   - `claude` sub-agents: `~/.claude/projects/<the path of <folder>, with every character except letters and digits replaced by ->/<Claude session id>/subagents/*.jsonl`;
   - `agy` sub-agents: `~/.gemini/antigravity-cli/brain/<id>/.system_generated/logs/transcript_full.jsonl`, for each `conversationId` in the manager's own transcript.

   The run failed if a reviewer or the verifier is missing, or if the verdict is `BLOCKED`. Repeat it.
4. `python3 eval.py leakcheck <all logs> --folder <folder> --briefs <briefs>`. The two options stop it from flagging the run's own ledger, its spec and the review instructions.
5. Compare the JSON with `<folder>/reviews/round-1.md`: the same findings, and nothing the verifier dropped. Save the result as above, with `duration_s` and `tokens` for the whole team, and keep the report next to it as `run-<n>.md`.

**First time with a new structure:** do one run per team, check it, and only then start the rest. A valid first run counts as run 1.

**A team with two model families** needs its own setup file, `allow_delegation: true`, and a sentence in the prompt saying which reviewer runs on which model through dom. Collect those logs with `dom logs` too.

## Match findings to known bugs
1. `python3 eval.py pack <case>` collects unmatched findings without saying who made them.
2. Give the pack to one fresh `claude-opus-5-6` agent on medium effort. The judge never changes between compared runs. Its prompt is:
   > Read <pack>. For each finding, decide which of the answers it describes, if any. A finding that reports several problems can match several answers. The same file isn't enough: the cause must match. Different wording is fine. Write a JSON object to <file> mapping every finding id to a list of answer ids, empty if none match.
3. `python3 eval.py judged <case> <file>` stores the matches. For a new case, show the human a sample of them.
4. `python3 eval.py unmatched <case>` lists findings that match nothing. **The human** decides on each: `label <case> wrong <id>` for a false alarm, or `label <case> real <id>` for a real problem the answers lack.
5. For each real one, add it to the answers (`bugs` if a good review must catch it, else `also_valid`), then run `pack --recheck` (`--all` if the judge's instructions changed) and judge again. Saved reviews are rescored without new ones.

## Score
```
python3 eval.py score <version>/correctness-opus                                   # one reviewer
python3 eval.py score <version>/correctness-opus+correctness-opus                  # two looks, same family
python3 eval.py score <version>/correctness-opus+correctness-neon --vs <version>/correctness-opus+correctness-opus
python3 eval.py score <new>/team-opus --vs <old>/team-opus                         # a changed review team
python3 eval.py score <version>/team-neon --vs <version>/team-opus                 # the same team on another model
```
- A pair is scored from saved single runs, so it needs no new reviews.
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
