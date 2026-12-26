#!/usr/bin/env python3
"""Shows from the ph4upsmon logs which bot commands got no reply, when polling paused and when another client polled.
Reads the logs only. Prints no message text, user or token. Needs the "HTTP Request" lines of versions up to 0.1.1.
Usage: ssh <host> 'sudo python3 -' < tools/check_replies.py
"""
import datetime
import glob
import gzip
import re
import sys

TIME = re.compile(r"^(\d{4}-\d\d-\d\d \d\d:\d\d:\d\d) \S+ \S+\[(\d+)\] (.*)")
REPLY_WAIT = 60  # seconds
GAP = 90  # a poll normally ends every 15 s

events = set()
for path in glob.glob(sys.argv[1] if len(sys.argv) > 1 else "/var/log/ph4upsmon.log*"):
    last = None
    with (gzip.open if path.endswith(".gz") else open)(path, "rt", errors="replace") as fh:
        for line in fh:
            m = TIME.match(line)
            if m:
                last = (datetime.datetime.strptime(m[1], "%Y-%m-%d %H:%M:%S"), int(m[2]))
                text = m[3]
                cmd = re.search(r'New "(\w+)" message', text)
                if cmd:
                    events.add(last + ("cmd", cmd[1]))
                elif "/getUpdates" in text and " 200 OK" in text:
                    events.add(last + ("poll", ""))
                elif "/sendMessage" in text:
                    events.add(
                        last + ("send", "ok" if " 200 OK" in text else text.partition("HTTP/1.1 ")[2].strip('"'))
                    )
            elif last and line.startswith("telegram.error.Conflict"):
                events.add(last + ("conflict", ""))

events = sorted(events)
if not events:
    sys.exit("no events found")
print(f"logs from {events[0][0]} to {events[-1][0]}")
sends = [e for e in events if e[2] == "send"]
cmds = [e for e in events if e[2] == "cmd"]
print(f"\ncommands received: {len(cmds)}, the last 30:")
for t, _, _, name in cmds[-30:]:
    replies = [s for s in sends if 0 <= (s[0] - t).total_seconds() <= REPLY_WAIT]
    ok = next((s for s in replies if s[3] == "ok"), None)
    print(f"  {t} /{name}: " + (f"sent after {(ok[0] - t).seconds} s" if ok else f"NO REPLY {[s[3] for s in replies]}"))

polls = [e for e in events if e[2] == "poll"]
gaps = [(a, b) for a, b in zip(polls, polls[1:]) if (b[0] - a[0]).total_seconds() > GAP]
print(f"\npauses in polling over {GAP} s: {len(gaps)}, the last 30:")
for a, b in gaps[-30:]:
    print(f"  {a[0]} -> {b[0]}  {b[0] - a[0]}" + ("  (service restarted)" if a[1] != b[1] else ""))
print("\nanother client polled with the same token:")
for t in [e[0] for e in events if e[2] == "conflict"]:
    print(f"  {t}")
