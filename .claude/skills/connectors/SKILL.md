---
name: connectors
description: Reach a claude.ai connector that is off by default. Use when the user asks for something in Notion, Strava, PostHog, Claude Docs or Google Calendar.
---

# connectors

`~/.claude/settings.json` blocks these connectors so they don't fill every
session's context. Run the request in a one-off session that skips those
settings:

```sh
claude -p '<the request>' --setting-sources project,local \
  --no-session-persistence \
  --allowedTools 'ToolSearch,mcp__claude_ai_<Name>__*' < /dev/null
```

`<Name>` is `Notion`, `Strava`, `PostHog`, `Claude_Docs` or `Google_Calendar`.

- That session knows nothing about this conversation. Put everything it needs
  in the request, and say what to return.
- Say in the request that it is read-only, unless the user asked for a change.
- To turn a connector on for good, the user removes its entry from
  `deniedMcpServers`.
