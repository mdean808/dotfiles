---
name: handoff
description: Write a handoff the user can copy into another agent's session. Use when the user asks for a handoff.
argument-hint: What will the next session be used for?
---

# handoff

Reply with the handoff in one fenced code block, so the user can copy it from
the chat into a new session. Don't write it to a file unless the user asks for
one. Fence it with four backticks, so code blocks inside it survive.

The next agent starts with none of this conversation. Give it:

- The goal, and the repo's path.
- What is done, with commits or issues to check it against, and whether it is
  pushed and live.
- What is left, in order, and where to start.
- Decisions the user made that the code doesn't show.
- Which skills to use, if any.

Link to issues, commits and docs instead of repeating them. Mark what the user
decided as theirs and everything else as your suggestion, so the next agent
doesn't treat your advice as a rule. Leave out keys, passwords and personal
details.

If the user says what the next session is for, cover only that.
