"""View model: the only thing the GUI talks to. No tkinter in here."""
import queue
import threading

from .client import BoardClient
from .protocol import STATUSES


class BoardViewModel:
    def __init__(self, host, port, name, **options):
        self.tasks = {}                  # id -> task; changed only by poll()
        self._events = queue.Queue()     # thread-safe hand-over to the GUI
        self._client = BoardClient(host, port, name, on_event=self._push, **options)

    def _push(self, name, data):
        self._events.put((name, data))

    def start(self):
        self._client.start()

    def stop(self):
        self._client.stop()

    def _submit(self, command, **fields):
        def work():                      # never block the GUI thread
            response = self._client.request(command, **fields)
            self._push("reply", {"cmd": command, **response})
        threading.Thread(target=work, daemon=True).start()

    def add_task(self, title, owner=""):
        self._submit("add", title=title, owner=owner)

    def assign(self, task_id, owner):
        self._submit("assign", task_id=task_id, owner=owner)

    def advance(self, task_id):
        task = self.tasks.get(task_id)
        if task and task["status"] != STATUSES[-1]:
            next_status = STATUSES[STATUSES.index(task["status"]) + 1]
            self._submit("status", task_id=task_id, status=next_status)

    def delete(self, task_id):
        self._submit("delete", task_id=task_id)

    def poll(self):
        """Call from the GUI thread. Applies events and returns them."""
        events = []
        while not self._events.empty():
            name, data = self._events.get()
            if name == "connected":
                self.tasks = {t["id"]: t for t in data["tasks"]}
            elif name in ("task_added", "task_updated"):
                self.tasks[data["task"]["id"]] = data["task"]
            elif name == "task_deleted":
                self.tasks.pop(data["task_id"], None)
            events.append((name, data))
        return events