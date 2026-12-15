# 02. Protocol and Interfaces

Update this document before changing the code on either side of an interface.

## 1. Components

```text
[GUI] <--view model--> [Client] <==JSON lines / TCP 5050==> [Server] <--TaskRepository--> [SQLite]
```

## 2. Protocol rules

- One JSON object per line, UTF-8, ending in `\n`. A request may be at most 4096 bytes.
- `hello` must come first (`ping` is also allowed).
- Every request carries an `id`; the response repeats it.
- The client pings every 10 s. The server drops a client silent for 60 s.

## 3. Requests and responses

A task is `{"id":1,"title":"Buy water","owner":"Budi","status":"TODO"}`.

| `cmd` | Extra fields | Success adds | Event sent to everyone |
| --- | --- | --- | --- |
| `hello` | `name` (1 to 30) | `tasks`, `users` | `presence` |
| `list` | none | `tasks` | none |
| `add` | `title`, `owner` (optional) | `task` | `task_added` |
| `assign` | `task_id`, `owner` | `task` | `task_updated` |
| `status` | `task_id`, `status` | `task` | `task_updated` |
| `delete` | `task_id` | nothing | `task_deleted` |
| `ping` | none | nothing | none |

Request, response and broadcast:

```json
{"id": 2, "cmd": "add", "title": "Buy water", "owner": "Budi"}
{"type": "response", "id": 2, "ok": true, "task": {"id": 1, "title": "Buy water", "owner": "Budi", "status": "TODO"}}
{"type": "event", "event": "task_added", "task": {"id": 1, "title": "Buy water", "owner": "Budi", "status": "TODO"}}
```

| Event | Data |
| --- | --- |
| `task_added`, `task_updated` | `task` |
| `task_deleted` | `task_id` |
| `presence` (someone joined or left) | `users` |

## 4. Errors

```json
{"type": "response", "id": 5, "ok": false, "error": {"code": "NOT_FOUND", "message": "That task no longer exists"}}
```

| Code | Meaning | Connection |
| --- | --- | --- |
| `BAD_JSON` | Not a JSON object | stays open |
| `TOO_LONG` | Line over 4096 bytes | **closed** |
| `NOT_LOGGED_IN` | Command before `hello` | stays open |
| `BAD_REQUEST` | Missing or invalid field | stays open |
| `UNKNOWN_COMMAND` | Unknown `cmd` | stays open |
| `NOT_FOUND` | No such task | stays open |
| `BAD_TRANSITION` | Status not the next step | stays open |
| `BOARD_FULL` | 500 tasks already | stays open |
| `SERVER_ERROR` | Unexpected server fault | stays open |

The client creates `NOT_CONNECTED`, `CONNECTION_LOST` and `TIMEOUT` itself. A timed-out change may still have happened, so check the board before repeating it.

## 5. Client session states

```text
   ┌──────────────┐  connect fails   ┌───────────────────┐  6 retries used  ┌─────────┐
   │  CONNECTING  │ ───────────────► │ WAITING 1,2,4,8…s │ ───────────────► │ GAVE UP │
   └──────┬───────┘ ◄─────────────── └───────────────────┘                  └────┬────┘
          │ TCP open       retry              ▲                Reconnect button │
          ▼                                   │            (back to CONNECTING)◄┘
   ┌──────────────┐  hello refused   ┌────────┴──────┐
   │  SEND hello  │ ──► REJECTED     │ DISCONNECTED  │
   └──────┬───────┘                  └───────────────┘
          │ ok + board                        ▲
          ▼                                   │ EOF, error or silence
   ┌──────────────┐ ───────────────────────────┘
   │    READY     │ ◄─┐ request -> response, ping, events
   └──────┬───────┘ ──┘ (an error response keeps the state)
          │ window closed
          ▼
       CLOSED
```

## 6. Repository interface (server to database)

```python
class TaskRepository(ABC):
    def find_all(self) -> list[dict]: ...
    def save(self, task: dict) -> dict: ...        # no id: insert; else update
    def update_status(self, task_id: int, status: str) -> dict | None: ...
    def delete(self, task_id: int) -> bool: ...
```

```sql
CREATE TABLE IF NOT EXISTS tasks (
    id     INTEGER PRIMARY KEY AUTOINCREMENT,
    title  TEXT NOT NULL,
    owner  TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL DEFAULT 'TODO'
           CHECK (status IN ('TODO', 'IN_PROGRESS', 'DONE'))
);
```

## 7. View model interface (client to GUI)

| GUI calls | Purpose |
| --- | --- |
| `start()`, `stop()` | Connect (or retry), disconnect |
| `add_task(title, owner)` | F2 |
| `assign(task_id, owner)` | F3 |
| `advance(task_id)` | F4 |
| `delete(task_id)` | F5 |
| `poll()` | Return new events; call every 100 ms on the GUI thread |
| `tasks` | Current board, `{id: task}` |

| GUI receives | Data |
| --- | --- |
| `connected` | `tasks`, `users` |
| `task_added`, `task_updated`, `task_deleted`, `presence` | as in the protocol |
| `reply` | `cmd`, `ok`, `error` if failed |
| `connection_lost` | `retry_in`, `attempt` |
| `gave_up` | none |
| `rejected` | `code`, `message` |

## 8. Class diagram

```mermaid
classDiagram
    TaskRepository <|-- SqliteTaskRepository
    TaskServer o-- TaskRepository
    TaskServer o-- Session
    BoardViewModel *-- BoardClient
    BoardWindow --> BoardViewModel
    class TaskServer { +serve_forever() +stop() }
    class Session { +send(message) +kill() +close() }
    class BoardClient { +start() +stop() +request(cmd) }
    class BoardViewModel { +add_task() +assign() +advance() +delete() +poll() }
```
