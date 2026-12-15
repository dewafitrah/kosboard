# Installation

The server uses TCP port **5050** (change with `--port`). No environment variables are needed. The database is `board.db` in the folder you start the server from (change with `--db`).

## Ubuntu
    sudo apt update && sudo apt install -y git python3 python3-tk
    git clone https://github.com/dewafitrah/kosboard.git && cd kosboard
    python3 -m taskboard.server

## Windows
Install Python 3.10+ from python.org (keep "tcl/tk" selected, tick "Add to PATH") and Git. In a terminal:

    git clone https://github.com/dewafitrah/kosboard.git
    cd kosboard
    py -m taskboard.server

Allow Python on private networks if the firewall asks.

## macOS
Install Python 3.10+ from python.org (includes Tkinter) and Git.

    git clone https://github.com/dewafitrah/kosboard.git
    cd kosboard
    python3 -m taskboard.server

## Start a client (second terminal)
    python3 -m taskboard.gui --host SERVER-IP --name YourName

On Windows use `py` instead of `python3`.
