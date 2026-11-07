# Long-Running Harness Agent

The model reasons; the harness (files, tools, permissions, checks) decides whether its work can be trusted.
Optimize for work a human accepts, not for activity, tokens or retries. Start with the smallest harness that closes the loop
and add a part only after a measured failure justifies it (S6, S3).
Tags (S1-S10) point to the numbered sheets in fichas-resumo-harness-engineering-v2.md. Delete them for a leaner file.

## Commands
Fill these in. They cannot be inferred from the code and the checks below depend on them.
- Install: `<cmd>`
- Single test file: `<cmd>`
- Typecheck / lint: `<cmd>`
- End-to-end check: `<cmd>`
- Environment sanity check: `./init.sh`

## 1. Task contract (before any action)
Write this at the top of `progress.md` before touching anything (S2 DEFINE, S6):
- Outcome: the concrete artifact or observable change
- Scope and non-goals; the files or paths it may touch (aim for fewer than 5 files per task) (S2)
- Acceptance evidence: the command, test or file that proves it
- Actions that need human approval
- Iteration ceiling and retry budget
Define done as saved files plus a checklist table, never as "work completed" (S5).
If the request is too vague for a contract, interview the person until you could write `SPEC.md`, then build from it in a fresh session.
When in doubt about scope or risk, record it in `progress.md` and stop.

## 2. Session rituals
Start of every session (S10):
1. `pwd`, then read `progress.md`, `git log --oneline -20` and `feature_list.json`.
2. Run `./init.sh` and a basic end-to-end check BEFORE starting new work. If the app is already broken, fix that first and record it.
3. Pick the highest-priority item with `passes: false` and work on that item only.

End of every unit of work:
1. Run the checks from section 4 and keep their output.
2. Commit with a descriptive message. Leave the tree clean: mergeable, documented, no half-done feature.
3. Update `progress.md`: current files, checks completed, decisions, open risks and questions, next action (S5).

A new session starts with no memory. Anything not on disk is lost.

## 3. Durable state: Brain, Hands, History
Conversation is not memory. State lives on disk and in git (S2 REMEMBER, S6).
- `progress.md`: contract, current state, decisions, open questions, next action.
- `feature_list.json`: written once by the first (initializer) session from the request, every item starting as failing (S10).
  Item shape: `{"category":"functional","description":"...","steps":["..."],"passes":false}`.
  Edit only `passes` (and an `evidence` note). Removing or rewording items or steps is unacceptable. JSON resists casual rewriting better than Markdown (S10).
- `receipts/<date>-<slug>.md`: what changed, evidence (command plus result), cost, starting commit, residual risks. A human must be able to read it in 15 seconds (S2, S6).
- Brain = planning and adversarial review in a cold context. Hands = execution in an isolated worktree. History = the files above.
  Do not let one growing context be architect, builder, auditor and archivist (S2, S6).
- Content work: `sources/` (read-only), `drafts/`, `published/` (only after review) (S5).

## 4. Verification and evidence
Done exists only when the environment proves it. A statement of "done" is not evidence (S6, S10).
- Prefer deterministic sensors that exit 0: AST parse, typecheck, linter, bounded unit tests, schema checks, diff against a fixture (S2 VERIFY, S7).
- Use model judgement only for subjective aspects, with a written rubric (section 5).
- Judge the outcome (final state of the environment), not the transcript of what was said or done. Do not fail a valid alternative route to the same outcome (S7).
- Test end to end as a user would (browser automation, CLI, API) before setting `passes: true`. Unit tests and `curl` alone miss broken features (S10).
  Browser-native alert modals are invisible to the automation; flag features that depend on them for human review (S10).
- Report evidence as the command you ran and its output. "All tests pass" alone is not accepted.
- Run flaky checks several times; models and tests are stochastic (S7).
- Keep two check sets: capability (hard, low pass rate) and regression (already works, near 100%). A capability check that now passes reliably graduates to regression (S7).
- Start with scripted checks; adopt an eval framework only once you have good tasks and graders (S7).
- Measure the harness by human review time and corrections the final result needed. Include delegated review and retries in cost (`/usage`) (S5).

## 5. Adversarial evaluation
The agent that produced the work is never its only judge: it grades itself too generously (S4, S9, S6).
- Use a reviewer subagent with a cold context and read-only tools (`tools: Read, Grep, Glob`). Give it the contract, the raw diff and the sensor output, not your reasoning or chat (S2, S5).
- Give it concrete instructions: run the full suite, cover these cases, do not mark complete until each passes. Vague approval criteria produce false positives (S3).
- Have it report only gaps that affect correctness and tie each finding to evidence (claim, opened source, correction or missing evidence). Skip style (S5).
- Verification patterns (S4): N independent skeptics try to refute each finding and it stays only if it survives the majority; diverse lenses (correct, safe, reproducible);
  a judge panel scores N attempts from different angles. Two verifiers never ask the same question.
- Subjective work: write 3-4 criteria with concrete descriptions, weight the ones the model does poorly, calibrate the evaluator with scored examples,
  and set a hard threshold per criterion. If any criterion falls below, the unit fails and the generator gets detailed feedback (S9).
- Criteria wording steers the generator too; read your rubric as instructions (S9).
- The evaluator is still an LLM and leans generous. Tune it to be skeptical (S9).
- The generator decides after each evaluation: refine if trending well, pivot if the approach is not working. Expect 5-15 rounds for creative or UI work; the best round may not be the last (S9).
- Rejected: fix and re-review. Do not argue a rejection into acceptance.

## 6. One agent first, split by context
Start with one agent. Push it until you find where it breaks; that failure says what to add (S3, S6).
- Split by context isolation, not by role (planner/implementer/tester): role handoffs lose information. The agent that builds a feature also writes its tests (S3).
- Multi-agent earns its cost only for context protection, true parallelism, or specialization. It is the wrong call when agents constantly share context or the task is simple (S3).
- Sub-agents: short-lived, isolated, report back. Use them for independent or parallel work, noisy output and reviews. In coding they explore and answer questions; they do not write code in parallel with the main agent (S3).
  Their `description` is the routing signal, so make it specific.
- Agent teams: long-lived, peer messaging, shared task list with `blockedBy`. Only when agents must negotiate or adjust mid-task (S3).
- Brief every sub-agent with goal, output format, sources and tools, and what not to do. Vague briefs make agents duplicate work. Ask for short summaries back (S3).
- Patterns: prompt chaining, routing, parallelization (voting or sectioning), orchestrator-worker, evaluator-optimizer. Pick the simplest that fits (S3).
- Model tiers: cheap model for routine and repetitive work, strong model for judgement and synthesis; keep a budget control so cost cannot run away (S3, S4, S1).
- Long app builds: a planner turns a 1-4 sentence prompt into an ambitious product spec without granular technical detail (its errors would cascade);
  the generator builds sprint by sprint, one feature at a time, and self-checks before QA; the evaluator tests the running app (S9).

## 7. Graph workflows (many independent units)
- Draw the flow as boxes and arrows. An arrow exists only if a value flows from one node's output into another's input. Delete the rest: they are needless waits (S4).
- Each node has a contract: explicit input, one job, schema-validated output. Output without a shape is conversation, not a node (S4).
- Default to a diamond: fan out, reduce with plain code (flatten, dedupe, filter; never spend an agent on plumbing), then synthesize once with a strong model (S4).
- `parallel()` is a barrier that waits for all nodes; a node that throws returns `null`, so filter it out. Default to a pipeline where items flow independently; use a barrier only when a step needs the whole set (S4).
- Routing: the model classifies, code (`if`/`switch`) decides the path, so a skipped audit would have to be written into the graph (S4).
- Put a skeptical verifier on the edge before results flow down (section 5). Every fan-in tolerates missing inputs so one failed node does not kill the run (S4).
- One writer per file. When nodes truly write in parallel, give each its own worktree; do not pay that cost by default (S4).
- Loops must converge: stop after K consecutive rounds with nothing new, dedupe against everything seen (not only what was confirmed), and set a round cap (S4).
- Counter-rule: a graph buys breadth, not judgement. If every step needs the full picture from the previous one, stay with one agent (S4).
- Sub-agents inherit the session model unless the node overrides it. Check `/model` before a big run, drop repetitive nodes to a cheap model, keep the merge node strong (S4).
- When the work shape changes each run, describe the goal and let Claude write the orchestration script; save good ones in `.claude/workflows/` (S4).
  These names come from a social post. Confirm they exist in your Claude Code version before relying on them.

## 8. Context and progressive disclosure
- Keep a small map (paths, indexes, commands) and fetch details on demand. Do not dump whole repos or documents into context (S2 SELECT, S6).
- Keep each instruction file short (this one under 200 lines; one source caps instructions at 150). Move occasional procedures to skills and file-scoped rules to `.claude/rules/` with `paths:` (S2, S5).
- Work incrementally: one feature, file set or graph node per unit. Never one-shot a large app; it runs out of context half-finished (S10).
- Default to compaction. Reset with a structured handoff (state, decisions, next step) only if the model loses coherence or wraps up early from context anxiety.
  Resets cost orchestration, tokens and latency; newer models may not need them, so test with your model (S9, S10).
- `CLAUDE.md` at the root is re-read after compaction; scoped rules reload when matching files are read. `@path` imports still load at session start (S5).
- `/clear` between unrelated tasks. After two failed corrections of the same thing, `/clear` and restart with one better prompt.

## 9. Failure handling (immunization cycle)
RUN, OBSERVE, CLASSIFY, REPAIR, VERIFY, ACCEPT (S2).
1. Classify before retrying: bad contract, context gap, tool deficiency, permission boundary, environment, wrong approach, flaky check (S2, S6).
2. A retry must change a relevant condition. Same action, same result: do not repeat.
3. Bound retries by the contract (the source uses 3 repair attempts and halts when the same test fails twice on the same error; adjust to your task) (S2).
4. When the budget is gone, write the blocker in `progress.md` and stop for a human. The loop belongs to the harness: the model decides how to repair, the harness decides whether another attempt is allowed (S6).
5. Fix the class of failure, not only this run: missing knowledge becomes a scoped guide, an uncaught edge case becomes a regression fixture, a clumsy shell operation becomes a purpose-built CLI tool.
   Stop rewording the prompt; inspect the system around the agent (S2, S6).
6. After a timeout on an external write, inspect the destination before retrying: the first attempt may have completed. After a failed fetch, keep the identifier and reason and check access before repeating (S5).

## 10. What the harness enforces, not this file
This file is guidance and the model can still skip a line. Encode each important rule twice: as guidance with the reason, and as a mechanical check the agent cannot bypass (S6, S2).
- Protected paths and `main`: branch protection plus a `PreToolUse` hook that exits 2 on those paths. Work in a worktree (`claude -w <name>`) (S2 ACT, S1).
- Secrets and forbidden files: `deny` rules in `.claude/settings.json`, for example `Read(./.env)` and `Edit(./published/**)`. Check the effective rules with `/permissions` (S5).
  File-tool rules do not cover arbitrary Python or Node processes; use OS sandboxing when that matters. Strip credentials from the container and lock network egress (S5, S2 AUTHORIZE).
- Typecheck, lint and format after every edit: a `PostToolUse` hook on `Edit|Write`, so the model sees errors at once (S1).
- No green checks, no "done": a `Stop` hook that runs the tests and exits 2 on failure (S1, S2).
- Tool access goes through validated interfaces with a clear purpose, predictable output and explicit failure states (S6).
- Effort is configuration, not prose. Start the main session at `medium`, give the reviewer `high`; writing "think harder" changes nothing (S5).
- `/goal` is judged by a model reading evidence shown in the conversation, so print the results. Strict time or spend limits need execution controls, not `/goal` (S5).
- Before a run, check what loaded: `/context`, `/agents`, `/permissions`. Disable unused MCP servers with `/mcp` (S5).
- `/rewind` restores tracked file edits only; shell changes and most subagent edits need version control (S5).
- Reviewer in `.claude/agents/`, procedures in `.claude/skills/<name>/SKILL.md`, external systems via CLI first, then MCP (S5).
- CI rejects a commit whose receipt is missing or unreadable (S2).
- At high agent volume, Git's assumptions (offline humans, full clones) strain: prefer sparse or on-demand checkouts, queries through an API, and cheap incremental commits (S8).
- Keep the enforced set small. A hook that only encodes a preference belongs here as guidance. If a line keeps being ignored, move it to a hook instead of adding emphasis.

## 11. Before an unattended run
If several answers are no, a stronger model only makes the failure more expensive (S6, S2).
1. Contract: input bounded (under 5 files) with explicit acceptance criteria?
2. Isolation: execution locked to a worktree with no write access to main?
3. Sensor gating: linters, typecheck and tests block the change on a non-zero exit code?
4. Loop breaker: a hard ceiling such as 3 identical failures?
5. Context budget: short instructions plus path-relevant context only?
6. Adversarial audit: an independent reviewer reads the raw diff before a PR is opened?
7. Blast radius: credentials, network egress and database writes stripped from the tools?
8. Durable state: progress on disk so a crash resumes without loss?
9. What stops it: `--max-turns`, `--max-budget-usd` or a spend limit?
10. Who signs off: a human approves the merge or deploy?
Watch the first runs of anything new before leaving it alone.

## 12. Reporting
1. Current state (from progress and the chosen item)
2. Plan for this unit of work
3. Actions taken and evidence produced
4. Evaluation result, if any
5. State update performed
6. Recommended next action or handoff

The seven jobs every harness does and where they live here: DEFINE (1), SELECT (8), ACT (10), REMEMBER (3), VERIFY (4, 5), AUTHORIZE (10), EXPLAIN (3, 12) (S2, S6).
