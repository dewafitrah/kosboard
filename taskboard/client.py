"""Client proxy: hides sockets, timeouts and reconnection from the GUI."""
import itertools
import queue
import socket
import threading

from .protocol import MAX_REPLY, PORT, ProtocolError, decode, encode, read_lines


class BoardClient:
    """on_event(name, data) is called from background threads."""

    def __init__(self, host, port=PORT, name="guest", on_event=lambda n, d: None,
                 timeout=5, ping_every=10, max_retries=6, first_delay=1.0):
        self.host, self.port, self.name = host, port, name
        self.on_event = on_event
        self.timeout = timeout
        self.ping_every = ping_every
        self.max_retries = max_retries
        self.first_delay = first_delay
        self._sock = None
        self._send_lock = threading.Lock()
        self._pending = {}           # request id -> queue for its response
        self._ids = itertools.count(1)
        self._stop = threading.Event()
        self._thread = None

    def start(self):
        """Connect in the background. Also used to retry after giving up."""
        if self._thread and self._thread.is_alive():
            return
        self._stop.clear()
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def stop(self):
        self._stop.set()
        self._drop()
        if self._thread:
            self._thread.join(timeout=self.timeout + 1)

    def request(self, command, **fields):
        """Send one request and wait for the reply. Never raises."""
        sock = self._sock
        if sock is None:
            return self._failure("NOT_CONNECTED", "Not connected to the server")
        request_id = next(self._ids)
        box = queue.Queue()
        self._pending[request_id] = box
        try:
            self._send(sock, {"id": request_id, "cmd": command, **fields})
            return box.get(timeout=self.timeout)
        except queue.Empty:
            return self._failure("TIMEOUT", "No reply. Check the board before retrying")
        except OSError:
            return self._failure("CONNECTION_LOST", "Connection lost")
        finally:
            self._pending.pop(request_id, None)

    @staticmethod
    def _failure(code, message):
        return {"ok": False, "error": {"code": code, "message": message}}

    def _send(self, sock, message):
        with self._send_lock:
            sock.sendall(encode(message))

    def _drop(self):
        sock = self._sock
        if sock:
            try:
                sock.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass

    def _run(self):
        delay, attempts = self.first_delay, 0
        while not self._stop.is_set():
            try:
                if self._session():          # True if we had logged in
                    delay, attempts = self.first_delay, 0
            except (OSError, ProtocolError):
                pass
            if self._stop.is_set():
                return
            if attempts >= self.max_retries:
                self.on_event("gave_up", {})
                return
            attempts += 1
            self.on_event("connection_lost", {"retry_in": delay, "attempt": attempts})
            self._stop.wait(delay)
            delay = min(delay * 2, 16)

    def _session(self):
        """One connection from connect to disconnect."""
        logged_in = False
        sock = socket.create_connection((self.host, self.port), timeout=self.timeout)
        sock.settimeout(self.ping_every + self.timeout)  # silence means dead
        ended = threading.Event()
        try:
            self._sock = sock
            if self._stop.is_set():
                return False
            self._send(sock, {"id": 0, "cmd": "hello", "name": self.name})
            for line in read_lines(sock, MAX_REPLY):
                message = decode(line)
                if message.get("type") == "event":
                    self.on_event(message.pop("event"), message)
                elif message.get("id") == 0:
                    if not message["ok"]:
                        self._stop.set()     # bad name: retrying will not help
                        self.on_event("rejected", message["error"])
                        break
                    logged_in = True
                    self.on_event("connected", message)
                    threading.Thread(target=self._ping, args=(sock, ended),
                                     daemon=True).start()
                elif box := self._pending.get(message.get("id")):
                    box.put(message)
        except (OSError, ProtocolError):
            if not logged_in:
                raise
        finally:
            ended.set()
            self._sock = None
            sock.close()
            for box in list(self._pending.values()):
                box.put(self._failure("CONNECTION_LOST", "Connection lost"))
        return logged_in

    def _ping(self, sock, ended):
        """Keeps both idle timeouts from firing on a healthy connection."""
        while not ended.wait(self.ping_every):
            try:
                self._send(sock, {"id": -1, "cmd": "ping"})
            except OSError:
                return