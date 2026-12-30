"""Exercise a running Wisecow instance. Set WISECOW_URL to change the target."""
import os
import unittest
from concurrent.futures import ThreadPoolExecutor
from urllib.error import HTTPError
from urllib.request import Request, urlopen

URL = os.environ.get("WISECOW_URL", "http://127.0.0.1:4499/")


class WisecowTests(unittest.TestCase):
    def check_page(self):
        with urlopen(URL, timeout=10) as response:
            self.assertEqual(response.status, 200)
            self.assertEqual(response.headers.get_content_type(), "text/html")
            body = response.read().decode("utf-8").strip()
        self.assertTrue(body.startswith("<pre>") and body.endswith("</pre>"))
        self.assertIn("^__^", body)
        self.assertIn("(oo)", body)

    def test_fortune_page(self):
        self.check_page()

    def test_head(self):
        with urlopen(Request(URL, method="HEAD"), timeout=5) as response:
            self.assertEqual(response.status, 200)
            self.assertEqual(response.read(), b"")

    def test_unsupported_method(self):
        with self.assertRaises(HTTPError) as result:
            urlopen(Request(URL, method="POST"), timeout=5)
        with result.exception as response:
            self.assertEqual(response.code, 405)
            self.assertEqual(response.headers["Allow"], "GET, HEAD")

    def test_overlapping_requests(self):
        with ThreadPoolExecutor(max_workers=4) as pool:
            requests = [pool.submit(self.check_page) for _ in range(8)]
            for request in requests:
                request.result()


if __name__ == "__main__":
    unittest.main(verbosity=2)
