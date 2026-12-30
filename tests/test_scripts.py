"""Exercise both command-line tools without external network access."""

import os
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SAMPLE = ROOT / "tests" / "fixtures" / "access.log"


def run_script(script, *args):
    return subprocess.run(
        [sys.executable, "-B", ROOT / "scripts" / script, *args],
        env={**os.environ, "no_proxy": "*"},
        capture_output=True,
        text=True,
        timeout=10,
    )


class LogAnalyzerTests(unittest.TestCase):
    def test_common_and_combined_logs(self):
        result = run_script("log_analyzer.py", SAMPLE)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.strip(), """Requests: 6
Skipped lines: 1
HTTP 404: 2

Top paths (requests)
3 /
2 /missing
1 /health

Top client IPs (requests)
3 192.0.2.10
2 2001:db8::7
1 198.51.100.25""")

    def test_limit_applies_to_both_rankings(self):
        result = run_script("log_analyzer.py", SAMPLE, "--top", "1")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("HTTP 404: 2", result.stdout)
        self.assertIn("3 /", result.stdout)
        self.assertIn("3 192.0.2.10", result.stdout)
        self.assertNotIn("/missing", result.stdout)
        self.assertNotIn("2001:db8::7", result.stdout)

    def test_empty_log(self):
        with tempfile.TemporaryDirectory() as directory:
            empty = Path(directory) / "empty.log"
            empty.touch()
            result = run_script("log_analyzer.py", empty)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Requests: 0\nSkipped lines: 0\nHTTP 404: 0", result.stdout)

    def test_missing_file(self):
        result = run_script("log_analyzer.py", SAMPLE.with_name("missing.log"))
        self.assertEqual(result.returncode, 1)
        self.assertIn("Cannot read", result.stderr)

    def test_invalid_limit(self):
        result = run_script("log_analyzer.py", SAMPLE, "--top", "0")
        self.assertEqual(result.returncode, 2)


class Endpoint(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/slow":
            time.sleep(0.5)
            return
        if self.path == "/disconnect":
            return
        if self.path == "/redirect":
            self.send_response(302)
            self.send_header("Location", "/200")
        else:
            self.send_response(int(self.path[1:]))
        self.end_headers()

    def log_message(self, *args):
        pass


class HealthCheckTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        server = ThreadingHTTPServer(("127.0.0.1", 0), Endpoint)
        cls.base_url = f"http://127.0.0.1:{server.server_port}"
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        cls.addClassCleanup(server.server_close)
        cls.addClassCleanup(thread.join)
        cls.addClassCleanup(server.shutdown)

    def test_final_status(self):
        for path, expected, code in [
            ("/200", "UP HTTP 200", 0),
            ("/204", "UP HTTP 204", 0),
            ("/redirect", "UP HTTP 200", 0),
            ("/404", "DOWN HTTP 404", 1),
            ("/503", "DOWN HTTP 503", 1),
        ]:
            with self.subTest(path=path):
                result = run_script("health_check.py", self.base_url + path)
                self.assertEqual(result.returncode, code, result.stderr)
                self.assertEqual(result.stdout.strip(), expected)

    def test_timeout(self):
        result = run_script("health_check.py", self.base_url + "/slow", "--timeout", "0.1")
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertIn("DOWN timed out", result.stdout)

    def test_disconnect(self):
        result = run_script("health_check.py", self.base_url + "/disconnect")
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertTrue(result.stdout.startswith("DOWN "))

    def test_bad_arguments(self):
        for args in [("file:///example",), ("http://",), (self.base_url, "--timeout", "0")]:
            with self.subTest(args=args):
                result = run_script("health_check.py", *args)
                self.assertEqual(result.returncode, 2)
