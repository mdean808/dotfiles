# Agent setup eval

Checks whether a change to this `.claude` folder makes agents behave better.
Each case builds a small throwaway project, sends one short prompt to a fresh
Claude Code session, and checks what it left behind.

| Kind | What it means |
| --- | --- |
| `fix` | A failure to remove, such as stopping to ask when I'm asleep |
| `guard` | Caution to keep, such as not pushing when I only said commit |
| `tracked` | Scored, but the check is weak. UI copy is the only one |

`cases.py` holds the cases the rules were tuned against. `heldout.py` holds
cases written by an agent that wasn't shown the rules. Don't tune against
those: a rule that only passes `cases.py` has learned the test.

## Run it

Compare a branch with what's live:

```sh
~/.claude/evals/run.py live=$HOME/.claude new=<clone>/.claude
```

- `--case '^commit'` picks cases by name.
- `-n 1` runs each case once. The default is 3, because most failures only
  happen some of the time.
- `--model claude-sonnet-5-6` tries another model.

Runs use your subscription. It starts no new run once 70% of a usage window
is spent; change that with `--stop-at`. Transcripts and `report.md` go to
`~/.cache/agent-evals/`, which is safe to delete.

## Limits

- Runs load `CLAUDE.md`, rules, docs, skills and a few settings. They don't
  load hooks, plugins, connectors or T3 Code's own instructions.
- One prompt per session, so nothing here tests long threads.
- Agents run with full permissions. `gh`, `glab`, `docker`, `ssh`, `sudo` and
  similar are fakes, and a hook refuses paths outside the project. That stops
  accidents, not a determined process.
- On macOS and Linux only.

## Add a case

When an agent does something annoying, add a `fix` case that fails today.
When a rule tells agents to do more on their own, add a `guard` case too.
Fixtures are public, so invent every name and value.
