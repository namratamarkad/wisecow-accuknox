#!/usr/bin/env python3
"""Summarize an Apache or Nginx access log in common or combined format."""

import argparse
import re
import sys
from collections import Counter
from ipaddress import ip_address
from pathlib import Path


# The common and combined formats share all fields through the response size.
ENTRY = re.compile(
    r'^(?P<client>\S+) \S+ \S+ \[[^]]+\] '
    r'"[^\s"]+ (?P<target>[^\s"]+) HTTP/\d+(?:\.\d+)?" '
    r'(?P<status>[1-5]\d{2}) (?:\d+|-)(?:\s|$)'
)


def summarize(lines, top):
    paths = Counter()
    clients = Counter()
    requests = skipped = not_found = 0
    for line in lines:
        match = ENTRY.match(line)
        if not match:
            skipped += 1
            continue
        try:
            client = str(ip_address(match["client"]))
        except ValueError:
            skipped += 1
            continue

        # Count each path once per request, regardless of query parameters.
        path = match["target"].partition("?")[0]
        paths[path] += 1
        clients[client] += 1
        requests += 1
        if match["status"] == "404":
            not_found += 1

    print(f"Requests: {requests}")
    print(f"Skipped lines: {skipped}")
    print(f"HTTP 404: {not_found}")
    for title, counts in (("Top paths", paths), ("Top client IPs", clients)):
        print(f"\n{title} (requests)")
        for value, count in counts.most_common(top):
            print(f"{count} {value}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("log", type=Path, help="Path to the access log")
    parser.add_argument("--top", type=int, default=5, help="Entries per ranking (default 5)")
    args = parser.parse_args()
    if args.top < 1:
        parser.error("--top must be a positive integer")

    try:
        with args.log.open(encoding="utf-8-sig", errors="replace") as lines:
            summarize(lines, args.top)
    except OSError as error:
        print(f"Cannot read {args.log}: {error.strerror}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
