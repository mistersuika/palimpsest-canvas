import re
import threading
import unittest
from http.client import HTTPConnection

from palimpsest_canvas.server import (
    DEFAULT_HOST,
    DEFAULT_PORT,
    MAX_BODY,
    BadForm,
    Studio,
    build_server,
    parse_form,
)

FORM = {"Content-Type": "application/x-www-form-urlencoded"}


class ParseTest(unittest.TestCase):
    def test_exact_fields(self):
        self.assertEqual(parse_form(b"layer=3", ("layer",)), {"layer": "3"})
        for bad in (b"", b"layer=1&layer=2", b"layer=1&x=2", b"x=1", b"\xff", b"layer"):
            with self.assertRaises(BadForm, msg=bad):
                parse_form(bad, ("layer",))

    def test_defaults(self):
        self.assertEqual(DEFAULT_HOST, "127.0.0.1")
        self.assertEqual(DEFAULT_PORT, 8770)


class StudioTest(unittest.TestCase):
    def test_add_is_idempotent_per_depth(self):
        s = Studio(seed=3, width=40, height=50)
        self.assertTrue(s.add(0))
        self.assertFalse(s.add(0))
        self.assertTrue(s.add(1))
        self.assertEqual(s.sheet.depth, 2)
        s.reset()
        self.assertEqual(s.sheet.depth, 0)


class ServerTest(unittest.TestCase):
    def setUp(self):
        self.httpd = build_server("127.0.0.1", 0, Studio(seed=1, width=60, height=75))
        self.port = self.httpd.server_address[1]
        self.host = f"127.0.0.1:{self.port}"
        self.thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)
        self.thread.start()

    def tearDown(self):
        self.httpd.shutdown()
        self.httpd.server_close()

    def request(self, method, path, body=None, headers=None):
        conn = HTTPConnection("127.0.0.1", self.port, timeout=30)
        try:
            conn.request(method, path, body=body, headers=headers or {})
            response = conn.getresponse()
            return response.status, response.read(), dict(response.getheaders())
        finally:
            conn.close()

    def post(self, path, body, extra=None):
        headers = dict(FORM)
        headers.update(extra or {})
        return self.request("POST", path, body.encode(), headers)

    def assert_security_headers(self, headers):
        csp = headers["Content-Security-Policy"]
        self.assertIn("default-src 'none'", csp)
        self.assertIn("frame-ancestors 'none'", csp)
        self.assertNotIn("script-src", csp)
        self.assertEqual(headers["X-Content-Type-Options"], "nosniff")
        self.assertEqual(headers["X-Frame-Options"], "DENY")
        self.assertEqual(headers["Referrer-Policy"], "no-referrer")
        self.assertEqual(headers["Cache-Control"], "no-store")
        self.assertNotIn("Set-Cookie", headers)
        self.assertNotIn("Python", headers.get("Server", ""))

    def test_index_has_no_script(self):
        status, body, headers = self.request("GET", "/")
        self.assertEqual(status, 200)
        self.assert_security_headers(headers)
        self.assertNotIn(b"<script", body.lower())
        self.assertIn(b"data:image/png;base64,", body)

    def test_add_layer_flow(self):
        status, _, headers = self.post("/add", "layer=0")
        self.assertEqual(status, 303)
        self.assertEqual(headers["Location"], "/")
        self.post("/add", "layer=0")  # a repeated submission adds nothing
        status, body, _ = self.request("GET", "/")
        self.assertIn(b'name="layer" value="1"', body)
        status, body, headers = self.request("GET", "/excavation")
        self.assertEqual(status, 200)
        self.assert_security_headers(headers)
        self.assertIn(b"data:image/png;base64,", body)

    def test_excavation_without_layers_redirects(self):
        status, _, headers = self.request("GET", "/excavation")
        self.assertEqual(status, 303)

    def test_new_parchment(self):
        self.post("/add", "layer=0")
        status, _, _ = self.post("/new", "begin=1")
        self.assertEqual(status, 303)
        _, body, _ = self.request("GET", "/")
        self.assertIn(b'name="layer" value="0"', body)

    def test_stylesheet(self):
        status, body, headers = self.request("GET", "/style.css")
        self.assertEqual(status, 200)
        self.assertTrue(headers["Content-Type"].startswith("text/css"))

    def test_foreign_host_rejected(self):
        status, _, _ = self.request("GET", "/", headers={"Host": "evil.example:80"})
        self.assertEqual(status, 400)
        status, _, _ = self.post("/add", "layer=0", {"Host": "evil.example"})
        self.assertEqual(status, 400)

    def test_cross_origin_post_rejected(self):
        status, _, _ = self.post("/add", "layer=0", {"Origin": "http://evil.example"})
        self.assertEqual(status, 403)
        status, _, _ = self.post("/add", "layer=0", {"Sec-Fetch-Site": "cross-site"})
        self.assertEqual(status, 403)
        status, _, _ = self.post("/add", "layer=0", {"Origin": f"http://{self.host}", "Sec-Fetch-Site": "same-origin"})
        self.assertEqual(status, 303)

    def test_bad_bodies(self):
        for body in ("layer=x", "layer=-1", "layer=123", "layer=1&layer=2", "other=1", ""):
            status, _, _ = self.post("/add", body)
            self.assertEqual(status, 400, body)
        status, _, _ = self.post("/new", "begin=2")
        self.assertEqual(status, 400)
        status, _, _ = self.request("POST", "/add", b"layer=0", {"Content-Type": "text/plain"})
        self.assertEqual(status, 400)
        status, _, _ = self.post("/add", "layer=" + "0" * MAX_BODY)
        self.assertEqual(status, 400)

    def test_methods_and_paths(self):
        self.assertEqual(self.request("GET", "/add")[0], 405)
        self.assertEqual(self.request("PUT", "/")[0], 405)
        self.assertEqual(self.request("DELETE", "/")[0], 405)
        self.assertEqual(self.request("GET", "/nope")[0], 404)
        self.assertEqual(self.request("GET", "/?x=1")[0], 404)
        self.assertEqual(self.post("/elsewhere", "layer=0")[0], 404)

    def test_pages_only_contain_expected_dynamic_values(self):
        _, body, _ = self.request("GET", "/")
        text = re.sub(rb'src="data:image/png;base64,[A-Za-z0-9+/=]+"', b"", body)
        self.assertNotIn(b"http://", text)
        self.assertNotIn(b"https://", text)


if __name__ == "__main__":
    unittest.main()
