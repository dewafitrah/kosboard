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