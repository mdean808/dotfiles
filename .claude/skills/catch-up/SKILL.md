---
name: catch-up
description: Trigger this if the user says 'catch up' or 'catch me up'.
---

# Catch Up

Get the user back into flow on an old thread with minimal cognitive load, or
clear it out if the work is no longer needed.

## 1. Work or personal repo

Decide this before changing anything:

- **Authors:** `git shortlog -sne --since='1 year ago' origin/HEAD`. The user
  may appear under several emails. Ignore bots, scripts and test authors.
- **Host:** `git remote get-url origin`. Work is usually GitLab, personal is
  usually GitHub.
- **Tracker:** the "Issue tracker" table in `CLAUDE.local.md`.

**Personal** means only the user contributes and it isn't for work, private or
public. Anything else, including unclear signals, is **work**. A repo whose own
instructions say the tracker is read-only keeps it read-only either way.

| | Work | Personal |
| --- | --- | --- |
| Issue tracker | Read only | May update and close this thread's issues |
| PRs/MRs | Read only | May close this thread's own |
| Branch | Leave as is, never push | May rebase, `--force-with-lease` |
| Record changes in | The ticket's `.scratch/` files | The issue tracker |

A "catch up" request authorizes only what this table allows, plus cleaning up
task-started resources and settling on Drop. Never merge a PR/MR, and never
close or comment on someone else's.

In a work repo, find the ticket's scratch files where the repo's own
`CLAUDE.local.md` or ticket doc says, or as
`~/.claude/docs/agents/scratch-workflow.md` says when it doesn't. If there are
none, put the changes in your reply instead of creating any.

## 2. Check if the work is still needed

Fetch latest `origin` and verify against the live PR/MR, the issue tracker and
the current default branch. In a work repo, also read the ticket's scratch
files; a recorded decision is not obsolete just because the code moved on.

- Was our PR/MR already merged or closed?
- Does the problem still exist on the default branch (not fixed, removed, or
  obsoleted by newer architecture)?
- Is a core teammate already further along (merged fix or further-along open
  PR/MR)?
- Is it still significant enough to deserve the user's attention?

Choose **DROP** only when the evidence is clear. Choose **CONTINUE** when the
work is still needed or when dropping is a borderline call.

## 3A. DROP — record, clean up, settle

1. **Record:**
   - **Work:** Set `status: wontfix` in the ticket file, or `status: done` if
     the work was merged. Put the reason and its evidence under
     `## Findings`. In the receipt, list what is left for the user to do by
     hand, such as closing the MR or telling a teammate.
   - **Personal:** Close this thread's open PR(s) and obsolete issues we
     opened, with a one-line reason.
2. **Clean up:** Stop task-started processes and resources (dev servers,
   watchers, tunnels, preview processes, temp databases/branches) strictly by
   recorded handle (task ID, PID after checking its command line, DB/branch
   name) — never by port, process name, or pattern. Leave shared data,
   unhandled items, and user-owned dirty worktree files untouched and note
   them. In T3 Code, call `unwatch_pull_request` if watching.
3. **Settle:** If every step succeeded, call `t3_thread_organize` with
   `settle` as your last tool call when in T3 Code, then post a brief receipt.
   On any failure, report the blocker and leave the thread unsettled.

## 3B. CONTINUE — modernize and ELI5

1. **Modernize:** Check base-branch changes since divergence for conceptual
   conflicts (changed APIs, invariants, or deleted/moved paths) — a clean
   rebase does not prove the implementation still fits.
   - **Work:** Record what changed and what it affects under `## Findings` in
     the ticket file. Leave the branch alone and say in the ELI5 how far
     behind it is.
   - **Personal:** If the goal still holds but the implementation no longer
     fits, stop before pushing and note the smallest credible rewrite in the
     ELI5. Otherwise:
     - Rebase onto the freshly fetched base (use a disposable worktree if the
       active one has uncommitted user edits), verify intent with
       `git range-diff`, run focused checks for the touched area, and push
       with `--force-with-lease` against the pre-rebase head SHA.
     - With no PR yet, rebase a clean local branch onto latest base and leave
       dirty edits untouched.
     - Update this thread's issue if what's left has changed.
2. **ELI5:** Leave the thread unsettled and summarize in plain English so the
   user can scan it in 15 seconds (no commit logs or diff play-by-play):
   - **What this is:** one sentence on the problem and why it still matters.
   - **Where it's at:** PR/MR and issue links, what's built, rebase/rework
     status, and live CI/review state.
   - **What's left:** 1–3 bullets on actual blockers or remaining work.
   - **Next step:** one concrete action or single decision, recommendation
     first.
