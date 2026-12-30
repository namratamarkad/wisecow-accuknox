#!/usr/bin/env python3
"""Check an HTTP(S) endpoint once. Exit 0 for a final 2xx response, 1 otherwise."""

import argparse
import math
import sys
from http.client import HTTPException
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import urlopen


def check(url, timeout):
    try:
        with urlopen(url, timeout=timeout) as response:
            status = response.status
    except HTTPError as error:
        status = error.code
        error.close()
    except URLError as error:
        print(f"DOWN {error.reason}")
        return 1
    except (OSError, HTTPException) as error:
        print(f"DOWN {error}")
        return 1

    if 200 <= status < 300:
        print(f"UP HTTP {status}")
        return 0
    print(f"DOWN HTTP {status}")
    return 1


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("url", help="Full URL, e.g. http://127.0.0.1:4499/")
    parser.add_argument("--timeout", type=float, default=5, help="Socket timeout in seconds (default 5)")
    args = parser.parse_args()
    if not math.isfinite(args.timeout) or args.timeout <= 0:
        parser.error("--timeout must be a positive, finite number of seconds")
    try:
        url = urlsplit(args.url)
        if url.scheme not in ("http", "https") or not url.hostname or url.port == 0:
            parser.error("provide an HTTP or HTTPS URL with a valid host and port")
        return check(args.url, args.timeout)
    except (ValueError, OverflowError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    sys.exit(main())
