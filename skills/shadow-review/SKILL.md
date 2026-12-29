---
name: shadow-review
description: "After an Engineering run's PR has been peer-reviewed, run bb Pipeline's pair-review on the code the workflow shipped, then judge what it and the human peer reviewers found against the workflow's review ledger. Use when the human asks for a shadow review or to check how well a workflow run's PR held up. Runs only inside bb."
---

# Shadow review: did the workflow ship a quality PR?

You run this in a bb thread on the human's request, after an Engineering run. It answers one question: did the workflow's own review catch, before the PR, the issues worth fixing? It uses two sources: a fresh Pipeline pair-review of the shipped code, and the human peer reviewers' comments on the PR.

The plugin root is two folders up from this skill's folder. Inputs: the run folder and the PR number. Ask for whichever is missing. Run in the same bb environment as the run, since the run folder lives in its workspace; if the run folder isn't inside your workspace, ask the human to start this in that environment. Write everything to `<run folder>/shadow/`. Never edit code, push, or post to the PR. Don't pass `--permission-mode` to any thread you start.

## 1. Pin the shipped commit

The shipped commit is the one the first human peer reviewer reviewed:

```
gh pr view <n> --json author,baseRefName,headRefOid
gh api repos/{owner}/{repo}/pulls/<n>/reviews --paginate
```

Take the earliest review whose author is neither the PR author nor a bot, and use its `commit_id`. If there is no such review, ask the human which commit to use. Then:

```
git fetch origin <baseRefName> <commit_id>
base=$(git merge-base origin/<baseRefName> <commit_id>)
git worktree add --detach <run folder>/shadow/worktree <commit_id>
```

Write the PR number, base SHA and shipped SHA at the top of `shadow/pins.md`.

## 2. Pair-review the shipped commit

- **Models:** read Reviewer 1 and Reviewer 2 from `bb pipeline models --json` (`models.review.first` and `models.review.second`). If that fails, ask the human. Check each with `bb provider models <provider> --environment "$BB_ENVIRONMENT_ID"`. If a model isn't listed, ask; never substitute one.
- **Prompt:** use the `pair-review` skill bb lists for this thread. If it isn't listed, use the newest `find ~/.bb -path '*pair-review/render-review-prompt'`. Write `none` to `shadow/settled.txt`, then render:
  `bash <pair-review dir>/render-review-prompt 'git diff <base>...<shipped SHA>, in <run folder>/shadow/worktree' --settled <run folder>/shadow/settled.txt > <run folder>/shadow/prompt.txt`
  The reviewers get this prompt and nothing else: no issue, ledger, plan or peer comments.
- **Run:** start both passes at once, each as a fresh thread:
  `bb thread spawn --parent-self --project "$BB_PROJECT_ID" --environment <run folder>/shadow/worktree --provider <provider> --model <model> --reasoning-level <level> [--service-tier <tier>] --title "shadow PR <n>: reviewer <1|2>" --prompt-file <run folder>/shadow/prompt.txt`
  bb wakes you when each one ends. Don't poll. Save each reply verbatim (`bb thread output <id>`) to `shadow/reviewer-1.md` and `shadow/reviewer-2.md`. If a pass fails or returns no findings list, say so in `pins.md` and stop; never report it as clean.

## 3. Collect the peer review

Save every human (not bot, not author) review body, inline comment and PR comment to `shadow/peer-review.md`, each with its author, file and line where present, and the commit it was made on:

```
gh api repos/{owner}/{repo}/pulls/<n>/reviews --paginate
gh api repos/{owner}/{repo}/pulls/<n>/comments --paginate
gh api repos/{owner}/{repo}/issues/<n>/comments --paginate
```

## 4. Judge

Start one fresh judge thread on `claude-code` / `claude-opus-5-5`, effort `high`, in `<run folder>/shadow/worktree`, with `--parent-self`. Give it the absolute paths of:
- `shadow/pins.md`, `shadow/reviewer-1.md`, `shadow/reviewer-2.md`, `shadow/peer-review.md`
- `<run folder>/requirements.md`, `decisions.md`, `reviews/ledger.md`, every `reviews/round-<n>.md` and `round-<n>-response.md`
- `<plugin root>/skills/review/references/tools-and-severity.md` for the severity scale

and this task:

1. Merge duplicate findings from the two reviewers. Check every finding against the code at the shipped SHA, and give each one a single outcome:
   - `NOT REAL`: the scenario can't happen. Give the evidence.
   - `ALREADY RAISED`: the ledger has it. Give its ID, its status and, if it was declined or countered, the reason or decision-log entry. Then say whether that reason holds at this commit.
   - `MISSED`: real and not in the ledger. Give a severity (Blocker, Major, Minor, Nit) and the scenario.
2. Sort every substantive peer-review comment the same way: `ALREADY RAISED`, `MISSED`, or `NOT A DEFECT` (a question, preference or out-of-scope ask). For each `MISSED`, also say whether the shadow reviewers found it.
3. Write `shadow/comparison.md` with:
   - one table per source
   - counts of `MISSED` by severity, across both sources with duplicates merged
   - the count of `ALREADY RAISED` items whose reason doesn't hold
   - a final line: `VERDICT: SHIPPED CLEAN` (no `MISSED` Blocker or Major, and no failed reason behind a Blocker or Major) or `VERDICT: ESCAPES (<n> Blocker, <n> Major)`.
4. Append one row to `~/.bb/thread-storage/workflow-scorecard/scorecard.md`, adding the header if the file is new, and copy `comparison.md` there as `<run-slug>.md`. That folder outlives the worktree:
   `| run | PR | shipped SHA | shadow missed B/M/m/n | peer missed B/M/m/n | weak reasons | review rounds | verdict |`
5. Never edit code. If a tool fails, write `TOOL FAILURE: ...` at the top instead of a verdict.

## 5. Finish

Remove the worktree (`git worktree remove <run folder>/shadow/worktree`). Give the human:
- the verdict line
- the `MISSED` Blocker and Major items, one line each
- links to the copied comparison and `scorecard.md`
