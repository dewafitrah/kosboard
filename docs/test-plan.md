# 04. Testing and Git Workflow

## Part A: Git commits and feature branches (Table 15.7)

Repository: <https://github.com/dewafitrah/kosboard>

### A1. First commit on `main`

```bash
git add .gitignore README.md taskboard/__init__.py taskboard/protocol.py tests/__init__.py \
        docs/specification.md docs/design.md docs/test-plan.md
git commit -m "Add specification, protocol and project skeleton"
git push -u origin main
```

### A2. Server branch

```bash
git switch main
git pull
git switch -c feature/server
git add taskboard/repository.py tests/test_repository.py
git commit -m "Add SQLite repository so tasks survive restarts"
```

```bash
git add taskboard/server.py tests/scripted_client.py
git commit -m "Add multithreaded server that cleans up dropped clients"
git push -u origin feature/server
```

### A3. Client branch

```bash
git switch main
git pull
git switch -c feature/client
git add tests/stub_server.py
git commit -m "Add stub server to test the client alone"
git add taskboard/client.py taskboard/viewmodel.py
git commit -m "Add client with timeouts, retry and view model"
git push -u origin feature/client
```

### A4. GUI branch

```bash
git switch main
git pull
git switch -c feature/gui
git add taskboard/gui.py tests/stub_model.py
git commit -m "Add Tkinter board with thread-safe live updates"
git push -u origin feature/gui
```

### A5. Pull request after each branch

After each push, open a pull request on GitHub. Read the **Files changed** tab as if someone else wrote it, run the code, then choose **Create a merge commit**. Merge it **before** starting the next branch, so the next one begins from an updated `main`.

### A6. Interface tests

Server tests:

```bash
git switch main
git pull
git switch -c feature/server-tests
git add tests/test_server.py
git commit -m "Test server: errors, 20 clients, killed client"
git push -u origin feature/server-tests
```

Client tests (server and client must be merged):

```bash
git switch main
git pull
git switch -c feature/client-tests
git add tests/test_client.py
git commit -m "Test client: server down, restart and recovery"
git push -u origin feature/client-tests
```

Open and merge a pull request for each.

### A7. Fixes found while joining or testing

```bash
git switch main && git pull
git switch -c fix/short-name
git status                        # see what changed
git add taskboard/server.py       # only the files you fixed
git commit -m "Say what was wrong and why this fixes it"
git push -u origin fix/short-name
```

### A8. Documents

Fill in the documents and save the screenshot first.

```bash
git switch main
git pull
git switch -c feature/docs
git add README.md docs/user-guide.md docs/performance-criteria.md \
        docs/installation.md docs/troubleshooting.md docs/main-window.png
git commit -m "Add user, installation, performance and troubleshooting guides"
git push -u origin feature/docs
```

### A9. Demo-day tag

```bash
git switch main && git pull
python3 -m unittest -v
git log --oneline --graph --all
git tag -a v1.0 -m "Demo day"
git push origin v1.0
```

## Part B: Tests

| Kind | Where | Command |
| --- | --- | --- |
| Unit | `test_repository.py` | `python3 -m unittest tests.test_repository -v` |
| Stub client on real server | `test_server.py` | `python3 -m unittest tests.test_server -v` |
| Stub server on real client | `test_client.py` | `python3 -m unittest tests.test_client -v` |
| Concurrency (20 clients) | `test_server.py` | `python3 -m unittest -k 20_clients -v` |
| Client killed mid-request | `test_server.py` | `python3 -m unittest -k killed -v` |
| Server down and restart | `test_client.py` | `python3 -m unittest -k "gives_up" -k "restart" -v` |
| Everything | all | `python3 -m unittest -v` |

**`tests/test_server.py`**

```python
"""Tests the real server from a client's side."""
import os
import socket
import tempfile
import threading
import time
import unittest

from taskboard.protocol import MAX_REPLY, decode, encode, read_lines
from taskboard.server import TaskServer


class Raw:
    def __init__(self, port, name=None):
        self.sock = socket.create_connection(("127.0.0.1", port), timeout=5)
        self.lines = read_lines(self.sock, MAX_REPLY)
        if name:
            self.call("hello", name=name)

    def call(self, command, **fields):
        self.sock.sendall(encode({"id": 1, "cmd": command, **fields}))
        return self.wait("response")

    def wait(self, kind):
        for line in self.lines:
            message = decode(line)
            if kind in (message["type"], message.get("event")):
                return message
        raise ConnectionError("closed")


class ServerTest(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.db = os.path.join(self.folder.name, "t.db")
        self.server = TaskServer("127.0.0.1", 0, self.db, idle_timeout=5)
        self.thread = threading.Thread(target=self.server.serve_forever)
        self.thread.start()
        self.clients = []

    def tearDown(self):
        for c in self.clients:
            c.sock.close()
        self.server.stop()
        self.thread.join()
        self.wait_for_sessions(0)
        self.server.repo.close()
        self.folder.cleanup()

    def client(self, name=None):
        self.clients.append(Raw(self.server.port, name))
        return self.clients[-1]

    def wait_for_sessions(self, count):
        end = time.time() + 3
        while len(self.server.sessions) != count and time.time() < end:
            time.sleep(0.02)
        self.assertEqual(count, len(self.server.sessions))

    def test_errors(self):
        c = self.client()
        self.assertEqual("NOT_LOGGED_IN", c.call("list")["error"]["code"])
        c.sock.sendall(b"not json\n")
        self.assertEqual("BAD_JSON", c.wait("response")["error"]["code"])
        c.call("hello", name="A")
        task = c.call("add", title="x")["task"]
        bad = c.call("status", task_id=task["id"], status="DONE")
        self.assertEqual("BAD_TRANSITION", bad["error"]["code"])
        self.assertEqual("NOT_FOUND", c.call("delete", task_id=999)["error"]["code"])
        c.sock.sendall(b"x" * 5000)
        self.assertEqual("TOO_LONG", c.wait("response")["error"]["code"])

    def test_other_client_gets_events(self):
        a, b = self.client("A"), self.client("B")
        a.call("add", title="Cook")
        self.assertEqual("Cook", b.wait("task_added")["task"]["title"])

    def test_20_clients_at_once(self):
        clients = [self.client(f"u{i}") for i in range(20)]
        threads = [threading.Thread(target=c.call, args=("add",),
                                    kwargs={"title": "t"}) for c in clients]
        start = time.time()
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        self.assertEqual(20, len(self.server.repo.find_all()))
        self.assertLess(time.time() - start, 2)

    def test_client_killed_mid_request(self):
        survivor, victim = self.client("A"), self.client("B")
        victim.sock.sendall(b'{"id": 1, "cmd": "ad')
        victim.sock.close()
        self.wait_for_sessions(1)
        self.assertTrue(survivor.call("add", title="still alive")["ok"])

    def test_silent_client_is_dropped(self):
        self.server.idle_timeout = 0.3
        self.client("sleepy")
        self.wait_for_sessions(0)
```

**`tests/test_client.py`**

```python
"""Tests the client proxy from the server's side."""
import os
import queue
import socket
import tempfile
import threading
import unittest

from taskboard.client import BoardClient
from taskboard.server import TaskServer
from tests.stub_server import start_stub


def wait_for(events, wanted):
    while True:
        name, data = events.get(timeout=5)
        if name == wanted:
            return data


class ClientTest(unittest.TestCase):
    def make(self, port, **options):
        events = queue.Queue()
        client = BoardClient("127.0.0.1", port, "tester",
                             lambda n, d: events.put((n, d)),
                             first_delay=0.1, **options)
        client.start()
        self.addCleanup(client.stop)
        return client, events

    def test_against_stub(self):
        stub = start_stub()
        self.addCleanup(stub.server_close)
        self.addCleanup(stub.shutdown)
        client, events = self.make(stub.server_address[1])
        self.assertEqual(1, len(wait_for(events, "connected")["tasks"]))
        self.assertTrue(client.request("add", title="x")["ok"])

    def test_server_down_gives_up(self):
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            port = s.getsockname()[1]
        client, events = self.make(port, max_retries=2)
        wait_for(events, "gave_up")
        self.assertEqual("NOT_CONNECTED", client.request("list")["error"]["code"])

    def test_reconnects_after_server_restart(self):
        with tempfile.TemporaryDirectory() as folder:
            def start(port):
                server = TaskServer("127.0.0.1", port, os.path.join(folder, "t.db"))
                thread = threading.Thread(target=server.serve_forever)
                thread.start()
                return server, thread

            def stop(server, thread):
                server.stop()
                thread.join()

            first = start(0)
            client, events = self.make(first[0].port)
            wait_for(events, "connected")
            self.assertTrue(client.request("add", title="keep me")["ok"])
            stop(*first)
            wait_for(events, "connection_lost")
            second = start(first[0].port)
            tasks = wait_for(events, "connected")["tasks"]
            self.assertEqual("keep me", tasks[0]["title"])
            client.stop()
            stop(*second)
```

## Part C: Manual failure tests

| Action | Expected |
| --- | --- |
| Ctrl+C the server with two windows open | Both say the server is not reachable and retry |
| Restart the server | Both reconnect; tasks are still there |
| Leave it off for about a minute | "Gave up"; Reconnect works after restart |
| `pkill -9 -f "name Budi"` | Server logs "Cleaned up"; Budi leaves the online list |
| Turn off a client's Wi-Fi | Server drops it within about 60 s |

## Part D: Distributed LAN test

On the server laptop:

```bash
ip a                              # note the Wi-Fi inet address, e.g. 192.168.1.20
sudo ufw status
sudo ufw allow 5050/tcp           # only needed if ufw is active
python3 -m taskboard.server --host 0.0.0.0 --port 5050
```

On a second, borrowed laptop (same network):

```bash
ping -c 3 192.168.1.20
nc -vz 192.168.1.20 5050          # should say "succeeded"
python3 -m taskboard.gui --host 192.168.1.20 --name Budi
```

If `nc` fails although the server runs, the Wi-Fi may block device-to-device traffic (common on campus). Use a phone hotspot or your own router. After the demo: `sudo ufw delete allow 5050/tcp`.
