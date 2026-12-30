---
name: copy
description: Write or edit the text in an app, website or document. Use for
  buttons, labels, hints, errors, empty states, confirmations, notifications,
  tooltips, settings, form text, instructions, READMEs, docs and taglines.
  Also use to fix, shorten or review copy.
---

# Copy

Write as little as possible, in words the reader already uses.

Read [examples.md](examples.md) first. If an example and a rule disagree,
follow the example.

"The user" is the person prompting you. "The reader" is anyone who sees the
text.

## 1. Know the reader

Finish this sentence as the reader: "I'm here to ___."

Check what is already on the screen. The reader has never seen the code.

Then pick the kind of screen:

- **Dashboard:** people come back often and know what everything is. Use
  names, numbers and single words. Leave out descriptions.
- **Product:** people may be new. Say what they can do and what happens
  next, in short sentences.

One app can have both. A SaaS home page is a product screen, and its settings
page is a dashboard screen. Keep labels and buttons short on both.

## 2. Keep the user's words

Check the request and the git history for text the user typed or approved.
Only fix typos in that text.

## 3. Delete

Keep titles, labels and buttons. Delete every other line unless the reader
would get stuck or lose something forever without the line.

Always delete:

- descriptions that repeat a heading, field or button
- instructions for everyday actions, such as swiping or choosing a file
- facts the reader already knows, such as where their files are
- how the software works, and why a limit exists
- rules that an error message will explain
- counts and details next to a name in a list, dropdown, notification or
  tooltip

## 4. Write

- **Every line:** use the word other apps use, such as "Settings" or
  "Generate".
- **Labels, titles and buttons:** 1 to 3 words. Leave out words that are
  already on the screen.
- **Errors:** what went wrong, in 2 to 4 words. "Upload failed"
- **Notifications:** what happened.
- **Confirmations:** the question. Add a line if the reader will lose
  something forever.
- **Placeholders:** common examples. Leave out facts about the user.
- **Instructions:** one short line per step. For a game, say how to score
  and how to win.
- **Privacy notes:** what is sent, when, and what is stored.
- **READMEs, docs, taglines and abstracts:** read
  [longer-text.md](longer-text.md).

## 5. Answer the reader's questions

Read the screen as the reader. Answer each question they would still have in
one line. Leave out the reason. Common questions:

- When will this finish?
- Can I leave this page?
- What will I lose?
- How do I win?

## 6. Edit

Read every line again. Delete lines, shorten lines and use simpler words.
Don't add anything.

If a subagent reviews the text, give the subagent section 6 and the kind of
screen.

## 7. Show the changes

Show a table of the old and new text. Write "Deleted" for deleted lines.

When the user corrects your text, add the old and new text to
[examples.md](examples.md). Leave out names, dates and sources.
