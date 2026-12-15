# KosBoard: Shared To-Do Board

Multi-user GUI and TCP socket-based client-server Shared To-Do Board with live updates, SQLite persistence, and graceful failure handling. Final Exam Project for Object-Oriented Programming (EF234302).

## Author

Dewa Fitrah Fakhrusy Imron - 5025251113 (server, database, client, GUI, testing and documentation)

## Requirements

Python 3.10+ with Tkinter.

## Run

    python3 -m taskboard.server
    python3 -m taskboard.gui --host localhost --name Dewa

## Documentation

docs/user-guide.md, installation.md, troubleshooting.md, performance-criteria.md,
specification.md, design.md, test-plan.md

## Tests

    python3 -m unittest -v
    
