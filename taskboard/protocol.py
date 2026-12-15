"""JSON-lines protocol: one JSON object per line, UTF-8, ending in '\n'."""
import json

PORT = 5050
MAX_REQUEST = 4096          # bytes per client request
MAX_REPLY = 1_000_000       # bytes per server message (a full board)
STATUSES = ("TODO", "IN_PROGRESS", "DONE")


class ProtocolError(Exception):
    def __init__(self, code, message):
        super().__init__(message)
        self.code = code
        self.message = message


def encode(obj):
    return (json.dumps(obj) + "\n").encode("utf-8")


def decode(line):
    try:
        obj = json.loads(line.decode("utf-8"))
    except (UnicodeDecodeError, ValueError, RecursionError):
        raise ProtocolError("BAD_JSON", "Line is not valid JSON")
    if not isinstance(obj, dict):
        raise ProtocolError("BAD_JSON", "Message must be a JSON object")
    return obj


def read_lines(sock, limit):
    """Yield complete lines until the peer closes. Raises on oversized lines.

    Socket timeouts and errors pass through to the caller.
    """
    buffer = b""
    while True:
        chunk = sock.recv(4096)
        if not chunk:
            return
        buffer += chunk
        while b"\n" in buffer:
            line, buffer = buffer.split(b"\n", 1)
            if len(line) > limit:
                raise ProtocolError("TOO_LONG", "Line too long")
            yield line
        if len(buffer) > limit:
            raise ProtocolError("TOO_LONG", "Line too long")