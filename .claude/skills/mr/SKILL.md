---
name: mr
description: Open a GitLab MR for the current branch: write its description, push, create the MR, then triage its review feedback. GitLab repos only. Use when the user asks for an MR or merge request, or for an MR description.
---

# mr

Write the MR description, open the MR, then hand it to `mr-feedback`. The
description's reader is a teammate who wants to know what changed. The git
diff shows exactly what changed; do not repeat it.

## Rules

- Running this skill is the user's ask to push the branch and open or
  update its MR. Nothing else: no Linear writes, no GitLab notes.
- Never force-push.
- Take the tracker and `<KEY>` from the "Issue tracker" table in
  `CLAUDE.local.md`.
- Run paths from `git rev-parse --show-toplevel`.
- When the diff and notes or documentation disagree, defer to the diff.
- When the user asks only for the description, stop after step 7.

## Steps

1. **Ticket.** Take the key from the branch name, or ask.
   Find the ticket's files where the repo's own `CLAUDE.local.md` or ticket
   doc says. When it doesn't say, use the global layout in
   `~/.claude/docs/agents/scratch-workflow.md`: a directory from
   `find .scratch -maxdepth 1 -type d -iname '<key>-<n>-*'`, else an epic's
   `issues/` file from
   `grep -rliE '^(issue|linear): *<key>-<n> *$' .scratch/*/issues/`.
   None: ask. Never guess one.
2. **Gather.** Read `git log main..HEAD`, `git diff main...HEAD` (every
   hunk), `git status`, and the ticket's scratch files (in an epic: its
   `issues/`, `decisions/` and `plans/` files, and its section of
   `changes.md`). No ticket file: fetch the issue with `get_issue`. Look
   for an open MR with
   `glab mr list --source-branch <branch> --output json`.
3. **Rebase.** Only when the branch has no upstream yet: rebase it onto
   main. Once it has been pushed, leave it, because a rebase would need a
   force-push. Say how far behind main it is instead. If conflicts occur, list what decisions you made.
   If you are unsure about a decision, ask.
4. **Tests and flags.** Don't run tests. Ask with AskUserQuestion: "All
   green", "Some failing" or "Not run yet". In the same call, for each
   existing flag the diff adds behaviour behind, ask: "Is flag GRO-<n> on
   in prod for any org?" On yes, stop and report it.
5. **Write** to the template below. Drop empty sections, headings included.
6. **Check** every sentence against a hunk, a results file or the answer
   to step 4. Cut what you can't point to. Cut anything from the scratch
   notes that is not for the team: agent assumptions, private details,
   secrets.
7. **Read it back.** Read the title, summary and each bullet as if saying
   them to a teammate at their desk. Rewrite any sentence you'd run out of
   breath on, any sentence joined with a semicolon, and any run of
   sentences with the same length and shape.
8. **Save** the description, without the title line, to the ticket's
   `mr.md` (`mrs/<KEY>-<n>-<slug>.md` in an epic), with the scratch
   frontmatter. Show the title and description with `send_to_user` in a
   fenced `markdown` block (four backticks if it holds a three-backtick
   fence), and above it, when it applies:
   `Uncommitted changes, left out: <files>.`
9. **Push.** When `git status -sb` shows the branch behind or diverged
   from its upstream, stop and report it. Otherwise
   `git push -u origin HEAD`. When the push is rejected, report it and
   stop.
10. **Open.** Pass the description with `--description-file`, stripped of
    its frontmatter.
    New MR, plus `--draft` when the user asked for a draft:

    ```sh
    glab mr create --source-branch <branch> --target-branch main \
      --title "<title>" --description-file <file> \
      --assignee "$(glab api user | jq -r .username)" --yes
    ```

    Existing MR:

    ```sh
    glab mr update <iid> --title "<title>" --description-file <file>
    ```

    Report the MR URL.

11. **Feedback.** When the repo has an `mr-feedback` skill, invoke it with
    the MR's iid. Otherwise stop.

## Template

```markdown
# <KEY>-<n> <What the MR does>

<Summary>

## Changes

- <change>

## Results

<table>

## Database

- <migration>

## Lithos

- <endpoint Lithos calls>: <whether what Lithos sends today still works>

## Testing

<sentence>

## Merge request checklist

- [x] Code meets completion criteria for this change
- [x] Cypress tests have been run and passed locally (or in CI)
- [x] If this MR adds a migration or touches a flagged data path: `./devtools.sh lint-migrations`
      passes, and the [migration checklist](docs/migrations/checklist.md) is complete
```

**Title.** The key and what the MR does, sentence case. A bug names the
fix: `GRO-12 Fix the Profile project dropdown for masquerading superusers`.
It becomes the MR title; the description starts at the summary.

**Summary.** A short paragraph of two or three sentences. Start with the
problem the ticket describes, in its words. Then say what a user will
notice now, and end with the flag if one gates it. Add a sentence only for
measured proof. If the ticket states no problem, skip it; never invent a
reason. Let sentence length vary, and never join clauses with a semicolon.

```markdown
Bad: Project Overview no longer shows the report settings card, and Edit
Project calls the group Report Content; a Rock Mass Classification
Frameworks card takes its place behind flag TT-1164.

Good: Report settings sat on Project Overview under the label Report
Aesthetic, which users found unclear and out of place. They now live only
in Edit Project, as Report Content. Behind flag TT-1164, the project's RMC
frameworks take the card's place.
```

**Changes.** One bullet per feature, named the way a reviewer would sum it
up out loud. Start with a verb. One idea per bullet; a few words is fine.
Name the main screen a change touches, not every one. At most five.
Nothing the diff or ticket already shows: no endpoints, no fields, no
rules for edge cases. Commits outside the ticket go in a final `Also:`
bullet, however big they are.

```markdown
Bad:

- Turn custom frameworks on or off per project, and archive one with
  assessed windows instead of deleting it. Restore keeps its on or off
  setting.
- Turn built-in RMR89, Q, Q' and GSI on or off per project
  (`GET`/`PATCH api/rmc-frameworks/built-in/`).
- Fix the Profile project dropdown: `get_active_project` now reads the
  masqueraded user's memberships.

Good:

- Turn custom frameworks on or off per project, and archive one with
  assessed windows instead of deleting it.
- Turn built-in RMR89, Q, Q' and GSI on or off per project.
- Fix saving the active project while masquerading.
```

```markdown
Bad:

- Speed up selecting, filtering and searching on long capture lists in All
  Data, Browse by location, the Add Data modal and the upload page.

Good:

- Also: speed up long capture lists, such as All Data's.
```

**Results.** Only with measurements in a results file. One sentence on the
dataset, then one table per metric. Copy the numbers; compute only the
change column, to one decimal place.

```markdown
| endpoint                   | baseline | final | change |
| -------------------------- | -------: | ----: | -----: |
| `GET /reports/api/window/` |    4,268 |    30 | -99.3% |
```

**Database.** One bullet per migration: its name and what it changes. Add
one sentence only if it backfills data, can't be reversed, or must deploy
in a set order.

**Testing.** Which kinds of test cover it, then the step 4 answer: "All
tests pass.", "<n> tests fail: <which>.", or nothing. Never list files.

```markdown
Covered by Django API tests and Cypress component tests. All tests pass.
```

**Checklist.** Tick the Cypress line only when the step 4 answer is "All
green"; otherwise leave it `[ ]`.

**Writing.** Wrap at 80 characters. Write a flag as "flag GRO-77". Use the
terms in `GLOSSARY.md`, or `.local/GLOSSARY.md`. Never write: implementation history,
decisions made while building, copy changes, what stayed the same, or file
walkthroughs.
