# Wayfinder

Where `/wayfinder` keeps its map and questions. The tracker is read-only, so
they are files under `.scratch/`. Where the skill says issue, ticket or label,
use these files. Adapted from the local tracker doc in
<https://github.com/mattpocock/skills>.

## Layout

    .scratch/<effort>/
      map.md
      questions/01-<slug>.md

- `<effort>` is the ticket's or epic's existing directory. Without a ticket,
  it is a short slug.
- Questions are numbered from `01` in the order they are created. They are
  decisions, not tickets, so they never go in `issues/`.

## Map

`map.md` is an index with these sections: `## Destination`, `## Notes`,
`## Decisions so far`, `## Not yet specified` and `## Out of scope`. Its
frontmatter has `issue:` when there is a ticket, and no `status:`.

## Questions

    ---
    type: grilling
    status: open
    blocked-by: [01, 03]
    ---

    # <title>

    ## Question

    <the decision or investigation this resolves>

- `type:` is `research`, `prototype`, `grilling` or `task`.
- `status:` is `open`, `claimed`, `resolved` or `out-of-scope`. These replace
  the triage roles for question files only.
- `blocked-by:` lists question numbers. Drop it when there are none.

## Operations

- **Frontier**: open questions whose blockers are all `resolved` or
  `out-of-scope`. The lowest number goes first.
- **Claim**: set `status: claimed` and save before any other work.
- **Resolve**: append the answer under `## Answer`, set `status: resolved`,
  and add a line to the map's Decisions so far:
  `- [<title>](questions/<file>): <one-line answer>`.
- **Rule out**: set `status: out-of-scope` and add a line with the reason to
  the map's Out of scope.
- **Refer by name**: use a question's title, linked to its file, never its
  bare number.
- **Research**: keep findings in the question's file or in a file beside it.
  Don't create or push a branch for them.
- **Finish**: settled decisions go in the effort's `decisions.md`.
