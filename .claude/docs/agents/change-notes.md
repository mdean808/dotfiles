# Change notes

How to write a ticket's `changes.md`.
The repo's own ticket layout says where the file lives and which frontmatter it
opens with. When the repo has none, use
`~/.claude/docs/agents/scratch-workflow.md`.

## What goes in

An entry is work the ticket's acceptance criteria and decisions file didn't
ask for, or a criterion the user agreed to change or drop. Reviews and MR
descriptions read entries as approved amendments, so write one only for work
the user asked for or accepted. Raise anything else with the user first.

Leave out work the ticket already asks for, process notes, test results and
facts. Facts go where the scratch workflow puts them.

## Format

A standalone ticket's file holds the entries directly. An epic's `changes.md`
has one `## <KEY>-<n>: <title>` section per ticket, with entries under it.

Each entry is one bullet:

```markdown
- **<what changed>**: <why>. Files: `<path>`, `<path>`.
```

Name behavior, not implementation. Append new entries at the end of the
ticket's entries. When later work reverses an entry, strike it through and
add the new one.

When nothing went beyond the ticket, write one entry:

```markdown
- Nothing outside the ticket.
```

Remove that line when a real entry is added.
