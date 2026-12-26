---
name: code-review
description: 'Review the changes since a fixed point (commit, branch, tag, or merge-base) along two axes: Standards (does the code follow this repo''s documented coding standards?) and Spec (does the code match what the originating issue/spec asked for?). Runs both reviews in parallel sub-agents and reports them side by side. Use when the user wants to review a branch, a PR, work-in-progress changes, or asks to "review since X".'
---

Two-axis review of the diff between `HEAD` and a fixed point the user supplies, or main otherwise:

- **Standards**: does the code conform to this repo's documented coding standards?
- **Spec**: does the code faithfully implement the originating issue / spec?

Both axes run as **parallel sub-agents** so they don't pollute each other's context, then this skill aggregates their findings. Start every sub-agent with a fresh context window.

The issue tracker should have been provided to you. If not, tell the user to run `/setup-matt-pocock-skills`.

## Process

### 1. Pin the fixed point

Whatever the user said is the fixed point (a commit SHA, branch name, tag, `main`, `HEAD~5`, etc.). If they didn't specify one, use `main`, or `origin/main` when `main` is checked out.

Capture the diff command once: `git diff <fixed-point>...HEAD` (three-dot, so the comparison is against the merge-base). Also note the list of commits via `git log <fixed-point>..HEAD --oneline`.

Before going further, confirm the fixed point resolves (`git rev-parse <fixed-point>`) and the diff is non-empty. A bad ref or empty diff should fail here, not inside two parallel sub-agents.

### 2. Identify the spec source

Look for the originating spec, in this order:

1. Issue references in the commit messages (`#123`, `Closes #45`, GitLab `!67`, etc.), fetched via the workflow in the tracker doc.
2. A path the user passed as an argument.
3. A spec file under `docs/`, `specs/`, or `.scratch/` matching the branch name or feature.
4. If nothing is found, skip the **Spec** sub-agent and report "no spec available".

Also collect the **feedback commits**: commits in the range whose message starts with `feedback:` (`git log <fixed-point>..HEAD --grep='^feedback:' --format='%h%n%B'`). They record the user's iteration after implementation and are the current intent: where a feedback commit and the spec disagree, the feedback commit wins.

### 3. Identify the standards sources

Search the repo for every file that documents how code should be written. When `CODING_STANDARDS.md` or `CONTRIBUTING.md` exists, it must be on the list.

On top of whatever the repo documents, the Standards axis always asks these **four slop questions**:

- **Can a failure here look like real data?** A `catch` or fallback that returns 0, `[]`, null or "ok", or an empty response that deletes or overwrites data. → throw, or return an error the caller shows.
- **Does this already exist somewhere else?** Search the repo for a helper or component that does the same job. → use it.
- **What did this change replace, and is it gone?** Old files, dependencies, settings, docs and tests. → delete them in this change.
- **Does anything use this option today?** A parameter, env var, setting or fallback with one value or no caller. → delete it.

A documented repo standard overrides them. Report one only when you can name its concrete cost in this diff, and skip anything tooling already enforces. At most three.

### 4. Spawn both sub-agents in parallel

Issue both sub-agent calls together, in the foreground, and aggregate the reports they return.

**Standards sub-agent prompt** should include:

- The full diff command and commit list.
- The list of standards-source files you found in step 3, **plus the four slop questions from step 3** pasted in full (the sub-agent has no other access to it).
- The brief: "Report, per file/hunk where relevant, (a) every place the diff violates a documented standard: cite the standard (file + the rule); and (b) every slop question the diff fails: name it and quote the hunk. A documented repo standard overrides the slop questions. Skip anything tooling enforces. Report only findings that cause a bug or carry a concrete maintenance cost you can name; an empty report is a valid result. Under 400 words."

**Spec sub-agent prompt** should include:

- The diff command and commit list.
- The path or fetched contents of the spec.
- The feedback commits from step 2, hashes and full messages.
- The brief: "Judge the diff against the spec's acceptance criteria and intent; visual details (spacing, styling, layout) are out of scope. The feedback commits are the user's later decisions and override the spec. Report: (a) acceptance criteria that are missing or partial; (b) behaviour that is buggy or breaks an acceptance criterion; (c) **spec drift**: places where the code follows a feedback commit instead of the spec, as 'ticket/spec X needs updating: …' with the commit hash. Quote the spec line for each finding. Report only findings that matter to the user; an empty report is a valid result. Under 400 words."

If the spec is missing, skip the Spec sub-agent and note this in the final report.

**Consumers sub-agent** (only when the repo's CLAUDE files name an outside consumer of its API, like Lithos), spawned alongside the other two: pass it the diff command, commit list and those files' consumer and flag rules. The brief: "Follow the consumer and flag rules. Report each changed endpoint the consumer calls, whether what it sends today still works (quote the consumer's file:line and ref), and every new behaviour gated by a flag that is live. An empty report is a valid result. Under 300 words."

### 5. Aggregate

Present the two reports under `## Standards` and `## Spec` headings, verbatim or lightly cleaned, plus `## Consumers` when that sub-agent ran, and move the Spec sub-agent's spec drift items to a final `## Spec drift` heading: they are updates to the tickets or spec, not defects, and don't count as findings. Do **not** merge or rerank findings, because the two axes are deliberately separate (see _Why two axes_).

End with a one-line summary: total findings per axis, and the worst issue _within each axis_ (if any). Don't pick a single winner across axes: that's the reranking the separation exists to prevent.

## Why two axes

A change can pass one axis and fail the other:

- Code that follows every standard but implements the wrong thing → **Standards pass, Spec fail.**
- Code that does exactly what the issue asked but breaks the project's conventions → **Spec pass, Standards fail.**

Reporting them separately stops one axis from masking the other.
