---
name: implement
description: "Implement a piece of work based on a spec, plan, or set of tickets."
disable-model-invocation: true
---

Implement the work described by the user in the spec, plan or tickets.

If the user passes a ticket reference, fetch it from the issue tracker and state its title before starting. If the reference is ambiguous, ask.

Run typechecking once you finish a ticket, and the related tests once all changes are complete. If the user said no tests, neither write nor run any.

Commit your work after each ticket to the current branch.
