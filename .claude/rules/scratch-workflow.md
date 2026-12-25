# Where tickets, decisions and plans go

Follow the repo's own instructions first: its `CLAUDE.local.md` or `CLAUDE.md`,
and any tracker or ticket doc they point to. Use the rest of this file for
whatever they leave out.

Whose repo is it? `git shortlog -sne HEAD` and `git remote get-url origin`
settle it.

- **Personal**: only I contribute and it isn't for work, private or public.
  Agents may write to its issue tracker.
- **Work**: it's for my job, or other people contribute. Also when you can't
  tell. The issue tracker is read-only.

## Personal repos

GitHub Issues is the only record. A local copy drifts from it.

- Create, edit and close issues there when I ask for issues, tickets or a
  plan. No local drafts first.
- Decisions, test lists and plans go in the issue. Don't write ticket,
  decision or plan files in `.scratch/`.
- Review work against the issue. Write only the tests its test list names, if
  it has one. Only quote me where I typed the words.
- When you finish work from an issue, tick each acceptance criterion you met,
  in the issue itself. Close it when I or a skill I ran says to.

## Work repos

- Never create, edit, move, comment on or label an issue unless I say so.
  `/start-ticket` may assign a ticket to me and move it to In Progress.
- Tickets, decisions, plans and change notes are files in `.scratch/`. Before
  you start, plan, implement, commit or review a ticket, read the repo's own
  layout, or `~/.claude/docs/agents/scratch-workflow.md` when it has none.
