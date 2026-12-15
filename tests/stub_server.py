"""Fake server with fixed answers, for building the client and GUI alone.
Run:  python3 -m tests.stub_server
"""
import socketserver
import threading

from taskboard.protocol import PORT, decode, encode

TASK = {"id": 1, "title": "Buy gallon water", "owner": "Test User", "status": "TODO"}


class StubHandler(socketserver.StreamRequestHandler):
    def handle(self):
        for line in self.rfile:
            request = decode(line)
            reply = {"type": "response", "id": request.get("id"), "ok": True}
            if request["cmd"] == "hello":
                reply.update(tasks=[TASK], users=[request["name"]])
            elif request["cmd"] == "add":
                reply["task"] = TASK
            self.wfile.write(encode(reply))


def start_stub(port=0):
    socketserver.ThreadingTCPServer.allow_reuse_address = True
    server = socketserver.ThreadingTCPServer(("127.0.0.1", port), StubHandler)
    server.daemon_threads = True
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server


if __name__ == "__main__":
    start_stub(PORT)
    print(f"Stub server on port {PORT}. Ctrl+C to stop.")
    threading.Event().wait()