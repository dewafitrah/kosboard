# Troubleshooting

| Message | Meaning and fix |
| --- | --- |
| `Cannot start on port 5050: ... Address already in use` | Another server is running. Stop it, or use `--port 5051` on server and client. |
| `The board server is not reachable; retrying` | Check that the server runs, the IP and port are right, both are on one network and the firewall allows 5050. |
| `Gave up. Check the server...` | Fix the cause, then press Reconnect. |
| `Rejected: 'name' must be 1-30 characters` | Restart with a shorter, non-empty `--name`. |
| `Not connected to the server` | Wait until the status says Connected. |
| `No reply. Check the board before retrying` | The change may or may not have happened. Look first. |
| `Connection lost` | Same: check the board after reconnecting. |
| `That task no longer exists` | Someone else deleted it. |
| `Order is TODO, IN_PROGRESS, DONE` | Someone else already moved it. |
| `Delete some tasks first` | The board holds 500 tasks. |
| `The server could not do that` | Read the server terminal, e.g. disk full or read-only database. |
| `Select a task first` | Click a row. |
| `No module named 'tkinter'` | `sudo apt install python3-tk` |
| `No module named 'taskboard'` | Run the command from the `kosboard` folder. |
| `no display name` | Run the GUI in a desktop session, not plain SSH. |
