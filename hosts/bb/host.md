### bb
How the workflows run inside bb. Every role is its own bb thread, so each role can use a different model family.

#### Install
Install the plugin as in `hosts/claude-code/host.md`; bb's Claude Code threads load it. Start the session you talk to as a bb thread on Claude Code, then run a workflow with its skill, for example `/workflow:engineering <issue> architect opus, council gpt-6.2-sol, developer sonnet, review team gpt-6.2-sol, all medium`.
Codex threads don't load plugins. They read the role files by the absolute paths in their brief.

#### Run folder
Run in a bb worktree, never the project's main checkout: if `git rev-parse --git-dir` and `git rev-parse --git-common-dir` print the same path, stop and ask the human to start the run in a new worktree thread.
Default to `<workspace>/.workflow-runs/<run-slug>/` unless the human names one, and add `.workflow-runs/` to `.git/info/exclude`. Role threads, including Codex ones, can write only inside the workspace.

#### Role agents
- Start each role as a bb child thread in your own environment, so every role works on the same checkout and branch:
  `bb thread spawn --parent-self --project "$BB_PROJECT_ID" --environment "$BB_ENVIRONMENT_ID" --provider <provider> --model <model> --reasoning-level <effort> --title "<run-slug>: <role>" --prompt-file <brief file>`
  Don't pass `--permission-mode`: each role inherits yours, so it gets no more access than you have.
  The brief is: "You are the <Role> in a workflow run. Read your role file first and follow it, along with the "Common instructions" and "Engineering" sections of workflow.md (for the review manager, only the "Run folder and tool failures" and "Review" sections). Read `<plugin root>/hosts/bb/host.md` for how to start sub-agents." followed by the absolute paths the step gives it.
- Write each role's thread ID, provider, model and effort to `<run folder>/sessions.md` when you start it. Never start a second thread for a role that already has one.
- Message a kept role with `bb thread tell <thread-id> --message-file <file>`. bb wakes you when it replies; don't poll. Read a reply with `bb thread output <thread-id>`.
- Fresh sub-agents (review axes, verifier, codebase lookups) are bb child threads of the role that needs them, started the same way with `--parent-self`, on that role's own provider, model and effort. Don't use the Agent tool, and don't route through another tool to reach a model family.
- Council-arch, the review team and pr-map never edit files.
- When a child thread raises a question or approval, take it to the human. Never answer or approve on the human's behalf.

#### Models
The human may name a model and effort per role ("architect opus, council gpt-6.2-sol, ... all medium"). Use those. For roles the human doesn't name:

| Tier | Provider | Model |
|---|---|---|
| most capable | claude-code | claude-opus-5-5 |
| mid-tier | claude-code | claude-sonnet-5-5 |
| small | claude-code | claude-haiku-5-5 |
| council-arch (other family) | codex | gpt-6.2-sol |

Effort is `medium` unless named. The review team (review manager, axes, verifier) uses one model.
Before starting a role, match its model against `bb provider models <provider> --environment "$BB_ENVIRONMENT_ID"`. A short name ("opus", "sonnet") means the newest listed model of that name. If a named model or version isn't listed, ask the human; never substitute one.

#### Sharing HTML
Give the human the file's absolute path as a Markdown link, and show it inline with bb's inline-vis directive when it is available.
