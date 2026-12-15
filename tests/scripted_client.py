"""Scripted client for checking a running server by hand.
Run:  python3 -m tests.scripted_client [host]
"""
import socket
import sys

from taskboard.protocol import MAX_REPLY, PORT, encode, read_lines

SCRIPT = [{"id": 1, "cmd": "list"},                      # expect NOT_LOGGED_IN
          {"id": 2, "cmd": "hello", "name": "script"},
          {"id": 3, "cmd": "add", "title": "Scripted task"},
          {"id": 4, "cmd": "fly"}]                       # expect UNKNOWN_COMMAND

host = sys.argv[1] if len(sys.argv) > 1 else "127.0.0.1"
with socket.create_connection((host, PORT), timeout=5) as sock:
    lines = read_lines(sock, MAX_REPLY)
    for request in SCRIPT:
        print(">", request)
        sock.sendall(encode(request))
        for line in lines:
            print("<", line.decode())
            if b'"type": "response"' in line:
                break