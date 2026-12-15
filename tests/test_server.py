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