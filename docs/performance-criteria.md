# Performance Criteria

| Target | How to measure | Result | Date / machine |
| --- | --- | --- | --- |
| 20 clients at once, no lost tasks | `python3 -m unittest -k 20_clients` | | |
| Change visible on all screens within 1 s on Wi-Fi | Film two laptops with a phone, count the delay | | |
| Response within 200 ms on the LAN | Timing command below | | |
| Server memory below 256 MB | `ps -o rss= -p "$(pgrep -of taskboard.server)"` (in KB) | | |

Timing command (run from the project folder, server running):

    time python3 -m tests.scripted_client SERVER-IP

This times four requests plus Python start-up, so it is an upper limit. It adds one test task.

The automated test runs on one computer and checks 20 additions in under 2 s. It does not measure Wi-Fi.
