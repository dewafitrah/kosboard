"""Multithreaded TCP server: one reader and one writer thread per client."""
import argparse
import logging
import queue
import socket
import threading

from .protocol import (MAX_REQUEST, PORT, STATUSES, ProtocolError, decode,
                       encode, read_lines)
from .repository import SqliteTaskRepository

log = logging.getLogger("server")
MAX_TASKS = 500


class Session:
    """One connected client. A slow client only fills its own outbox."""

    def __init__(self, sock):
        self.sock = sock
        self.name = None
        self.outbox = queue.Queue(maxsize=200)
        self.writer = threading.Thread(target=self._write, daemon=True)
        self.writer.start()

    def send(self, message):
        try:
            self.outbox.put_nowait(encode(message))
        except queue.Full:
            self.kill()

    def _write(self):
        while (data := self.outbox.get()) is not None:
            try:
                self.sock.sendall(data)
            except OSError:
                self.kill()
                return

    def kill(self):
        """Wake the reader thread so that it runs its cleanup."""
        try:
            self.sock.shutdown(socket.SHUT_RDWR)
        except OSError:
            pass

    def close(self):
        try:
            self.outbox.put(None, timeout=1)
        except queue.Full:
            pass
        self.writer.join(timeout=2)  # flush the last reply
        self.sock.close()


def text_field(request, key, limit, required=True):
    value = request.get(key, "")
    if not isinstance(value, str):
        raise ProtocolError("BAD_REQUEST", f"'{key}' must be text")
    value = value.strip()
    if (required and not value) or len(value) > limit:
        raise ProtocolError("BAD_REQUEST", f"'{key}' must be 1-{limit} characters")
    return value


class TaskServer:
    def __init__(self, host="0.0.0.0", port=PORT, db_path="board.db", idle_timeout=60.0):
        self.repo = SqliteTaskRepository(db_path)
        self.idle_timeout = idle_timeout
        self.sessions = set()
        self.lock = threading.Lock()  # guards sessions AND keeps events in order
        self.running = threading.Event()
        self.running.set()
        self.listener = socket.create_server((host, port))
        self.listener.settimeout(0.5)
        self.port = self.listener.getsockname()[1]

    def serve_forever(self):
        log.info("Listening on port %s", self.port)
        try:
            while self.running.is_set():
                try:
                    sock, address = self.listener.accept()
                except socket.timeout:
                    continue
                sock.settimeout(self.idle_timeout)
                threading.Thread(target=self._handle, args=(sock, address),
                                 daemon=True).start()
        finally:
            self.listener.close()

    def stop(self):
        self.running.clear()
        with self.lock:
            for session in self.sessions:
                session.kill()

    def _handle(self, sock, address):
        session = Session(sock)
        with self.lock:
            self.sessions.add(session)
        log.info("Connected %s", address)
        try:
            for line in read_lines(sock, MAX_REQUEST):
                self._process(session, line)
        except ProtocolError as error:  # oversized line: reply, then disconnect
            session.send(self._error(None, error))
        except socket.timeout:
            log.info("Idle timeout %s", address)
        except OSError as error:
            log.info("Connection lost %s: %s", address, error)
        finally:
            with self.lock:
                self.sessions.discard(session)
                if session.name:
                    self._broadcast("presence", users=self._users())
            session.close()
            log.info("Cleaned up %s", address)

    def _users(self):
        return sorted(s.name for s in self.sessions if s.name)

    def _broadcast(self, event, **data):
        """Caller must hold self.lock."""
        for session in self.sessions:
            if session.name:
                session.send({"type": "event", "event": event, **data})

    @staticmethod
    def _error(request_id, error):
        return {"type": "response", "id": request_id, "ok": False,
                "error": {"code": error.code, "message": error.message}}

    def _process(self, session, line):
        request_id = None
        try:
            request = decode(line)
            request_id = request.get("id")
            with self.lock:
                self._execute(session, request)
        except ProtocolError as error:
            session.send(self._error(request_id, error))
        except Exception:
            log.exception("Request failed")
            session.send(self._error(request_id, ProtocolError(
                "SERVER_ERROR", "The server could not do that")))

    def _execute(self, session, request):
        command = request.get("cmd")

        def reply(**data):
            session.send({"type": "response", "id": request.get("id"),
                          "ok": True, **data})

        if command == "hello":
            session.name = text_field(request, "name", 30)
            reply(tasks=self.repo.find_all(), users=self._users())
            self._broadcast("presence", users=self._users())
        elif command == "ping":
            reply()
        elif session.name is None:
            raise ProtocolError("NOT_LOGGED_IN", "Send 'hello' first")
        elif command == "list":
            reply(tasks=self.repo.find_all())
        elif command == "add":
            title = text_field(request, "title", 100)
            owner = text_field(request, "owner", 30, required=False)
            if len(self.repo.find_all()) >= MAX_TASKS:
                raise ProtocolError("BOARD_FULL", "Delete some tasks first")
            task = self.repo.save({"title": title, "owner": owner})
            reply(task=task)
            self._broadcast("task_added", task=task)
        elif command in ("assign", "status", "delete"):
            task_id = request.get("task_id")
            task = next((t for t in self.repo.find_all() if t["id"] == task_id), None)
            if task is None:
                raise ProtocolError("NOT_FOUND", "That task no longer exists")
            if command == "delete":
                self.repo.delete(task_id)
                reply()
                self._broadcast("task_deleted", task_id=task_id)
                return
            if command == "assign":
                task["owner"] = text_field(request, "owner", 30, required=False)
                task = self.repo.save(task)
            else:
                status = request.get("status")
                step = STATUSES.index(task["status"]) + 1
                if step >= len(STATUSES) or status != STATUSES[step]:
                    raise ProtocolError("BAD_TRANSITION",
                                        "Order is TODO, IN_PROGRESS, DONE")
                task = self.repo.update_status(task_id, status)
            reply(task=task)
            self._broadcast("task_updated", task=task)
        else:
            raise ProtocolError("UNKNOWN_COMMAND", "Unknown command")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--host", default="0.0.0.0")
    parser.add_argument("--port", type=int, default=PORT)
    parser.add_argument("--db", default="board.db")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
    try:
        server = TaskServer(args.host, args.port, args.db)
    except OSError as error:
        raise SystemExit(f"Cannot start on port {args.port}: {error}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        server.stop()
        print("Server stopped")


if __name__ == "__main__":
    main()