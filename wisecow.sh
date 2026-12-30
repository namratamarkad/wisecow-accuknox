#!/usr/bin/env bash
# Adapted from nyrahul/wisecow (Apache-2.0). A forked listener replaces the
# shared FIFO so simultaneous probes and browser requests have their own pipes.
set -euo pipefail
export PATH="$PATH:/usr/games"

if [[ ${1:-} != "respond" ]]; then
    echo "Wisdom served on port 4499"
    exec socat TCP-LISTEN:4499,reuseaddr,fork,max-children=32 "EXEC:$0 respond"
fi

# Read the request and headers before replying. Each connection serves one page.
IFS= read -rt 5 request
while IFS= read -rt 5 header; do
    [[ -z "$header" || "$header" == $'\r' ]] && break
done

if [[ "$request" != "GET "* && "$request" != "HEAD "* ]]; then
    printf 'HTTP/1.1 405 Method Not Allowed\r\nAllow: GET, HEAD\r\nConnection: close\r\n\r\n'
    exit 0
fi

# Pipe the fortune as text and preserve the cow's spacing in a browser.
cow=$(fortune -s | cowsay | sed 's/\&/\&amp;/g; s/</\&lt;/g; s/>/\&gt;/g')
printf 'HTTP/1.1 200 OK\r\nContent-Type: text/html; charset=utf-8\r\nConnection: close\r\n\r\n'
if [[ "$request" == "GET "* ]]; then
    printf '<pre>%s</pre>\n' "$cow"
fi
