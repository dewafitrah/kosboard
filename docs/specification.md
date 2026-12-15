# 01. Project Brief and Specification

**Title:** KosBoard, a Shared To-Do Board

## Pitch

Residents of a boarding house (or members of a student committee) share chores and jobs, but tasks get lost in the group chat and two people end up doing the same one. KosBoard is one board that everyone opens on their own laptop to add tasks, choose who does them and move them from `TODO` to `IN_PROGRESS` to `DONE`, with every screen updating live.

| Test (15.11.1) | How it passes |
| --- | --- |
| Network | Several people use it at once from different laptops and see each other's actions. A single program could not do that. |
| Size | The core (F1 to F4) is one table and a few commands, small enough for one person, due in Week 3 of 4. |
| Failure | The server stops while someone is adding a task, or a laptop dies mid-request. Both matter to users and can be demonstrated. |

## Features

| ID | Feature | Accepted when |
| --- | --- | --- |
| F1 | A user joins with a name and sees the board and who is online | The board appears within 2 s; an empty name is refused |
| F2 | A user adds a task (1 to 100 characters) | It appears on all screens within 1 s; the text box clears only on success |
| F3 | A user sets or clears a task's owner | All screens show the new owner within 1 s |
| F4 | A user moves a task one step: TODO, IN_PROGRESS, DONE | All screens update; skipping or going back is refused |
| F5 | A user deletes a task after confirming | It disappears from all screens |
| F6 | The system survives failures | Client reports a dead server, retries after 1, 2, 4, 8, 16 s, then gives up with a Reconnect button; unsent text stays; server removes dead clients; tasks survive a restart |

**Out of scope:** passwords, several boards, due dates, editing titles. Use only on a trusted network with invented test data.

## Ownership and job descriptions (solo: Dewa)

| Component | Does / offers | Needs | Delivers |
| --- | --- | --- | --- |
| Server | Accepts clients, checks commands, owns shared state, sends events | Repository, protocol | Week 2 |
| DB & DB connectivity | Stores tasks through `TaskRepository` | SQLite | Week 2 |
| Client | Connects, matches replies, pings, retries; offers the view model | Protocol, stub server | Week 2 |
| GUI | Window, buttons, status messages | View model, stub model | Week 2 |
| Testing & Documentation | Test plan, four documents, demo | All components | Week 4 |

**Testing across interfaces:** with no teammate to cross-test, test each component from its caller's side: the server with a scripted client, the client with a stub server, the GUI with a stub model. If the rules allow, ask a friend to try breaking the finished app and record what they find.
