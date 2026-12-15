"""Stub view model: run the GUI with no network at all.
Run:  python3 -m tests.stub_model
"""
import tkinter as tk

from taskboard.gui import BoardWindow


class StubModel:
    tasks = {1: {"id": 1, "title": "Sample task", "owner": "Test", "status": "TODO"}}
    sent = False

    def poll(self):
        if self.sent:
            return []
        self.sent = True
        return [("connected", {"users": ["stub"]})]

    def __getattr__(self, name):      # any button just prints what it would do
        return lambda *args: print(name, args)


if __name__ == "__main__":
    root = tk.Tk()
    BoardWindow(root, StubModel())
    root.mainloop()