"""Tkinter window. All widget changes happen on the main thread."""
import argparse
import getpass
import tkinter as tk
from tkinter import messagebox, ttk

from .protocol import PORT


class BoardWindow:
    def __init__(self, root, model):
        self.root, self.model = root, model
        root.title("Shared To-Do Board")
        root.geometry("680x420")

        self.status = tk.StringVar(value="Connecting...")
        ttk.Label(root, textvariable=self.status, padding=6).pack(fill="x")

        form = ttk.Frame(root, padding=6)
        form.pack(fill="x")
        ttk.Label(form, text="Task").pack(side="left")
        self.title_box = ttk.Entry(form)
        self.title_box.pack(side="left", fill="x", expand=True, padx=4)
        ttk.Label(form, text="Owner").pack(side="left")
        self.owner_box = ttk.Entry(form, width=14)
        self.owner_box.pack(side="left", padx=4)
        ttk.Button(form, text="Add", command=self.add).pack(side="left")
        self.title_box.bind("<Return>", lambda event: self.add())

        self.table = ttk.Treeview(root, columns=("title", "owner", "status"),
                                  show="headings", selectmode="browse")
        for column, width in (("title", 380), ("owner", 130), ("status", 120)):
            self.table.heading(column, text=column.title())
            self.table.column(column, width=width)
        self.table.pack(fill="both", expand=True, padx=6)

        bar = ttk.Frame(root, padding=6)
        bar.pack(fill="x")
        for label, action in (
                ("Next status", lambda i: self.model.advance(i)),
                ("Set owner", lambda i: self.model.assign(i, self.owner_box.get())),
                ("Delete", self.confirm_delete)):
            ttk.Button(bar, text=label,
                       command=lambda a=action: self.on_selected(a)).pack(side="left", padx=2)
        ttk.Button(bar, text="Reconnect", command=model.start).pack(side="right")
        self.users = tk.StringVar()
        ttk.Label(bar, textvariable=self.users).pack(side="right", padx=8)

        root.protocol("WM_DELETE_WINDOW", self.close)
        self.tick()

    def add(self):
        if self.title_box.get().strip():
            self.model.add_task(self.title_box.get(), self.owner_box.get())

    def on_selected(self, action):
        selected = self.table.selection()
        if selected:
            action(int(selected[0]))
        else:
            self.status.set("Select a task first")

    def confirm_delete(self, task_id):
        if messagebox.askyesno("Delete", "Delete this task for everyone?"):
            self.model.delete(task_id)

    def redraw(self):
        selected = self.table.selection()
        self.table.delete(*self.table.get_children())
        for task_id, task in sorted(self.model.tasks.items()):
            self.table.insert("", "end", iid=str(task_id),
                              values=(task["title"], task["owner"], task["status"]))
        if selected and self.table.exists(selected[0]):
            self.table.selection_set(selected[0])

    def handle(self, name, data):
        if name == "connected":
            self.status.set("Connected")
        elif name == "connection_lost":
            self.status.set("The board server is not reachable; retrying in "
                            f"{data['retry_in']} s (attempt {data['attempt']})")
        elif name == "gave_up":
            self.status.set("Gave up. Check the server, then press Reconnect")
        elif name == "rejected":
            self.status.set(f"Rejected: {data['message']}")
        elif name == "reply" and not data["ok"]:
            self.status.set(data["error"]["message"])
        elif name == "reply" and data["cmd"] == "add":
            self.title_box.delete(0, "end")   # clear only after success
            self.status.set("Task added")
        if "users" in data:
            self.users.set("Online: " + ", ".join(data["users"]))

    def tick(self):
        events = self.model.poll()
        for name, data in events:
            self.handle(name, data)
        if any(n == "connected" or n.startswith("task_") for n, _ in events):
            self.redraw()
        self.root.after(100, self.tick)

    def close(self):
        self.model.stop()
        self.root.destroy()


def main():
    from .viewmodel import BoardViewModel  # not needed with the stub model

    parser = argparse.ArgumentParser()
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=PORT)
    parser.add_argument("--name", default=getpass.getuser())
    args = parser.parse_args()
    root = tk.Tk()
    model = BoardViewModel(args.host, args.port, args.name)
    BoardWindow(root, model)
    model.start()
    root.mainloop()


if __name__ == "__main__":
    main()