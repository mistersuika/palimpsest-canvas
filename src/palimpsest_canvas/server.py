"""Local viewer: one parchment, held in memory, to which layers are added by hand.

Nothing is written to disk and nothing is logged. The state is a single
Palimpsest object in memory; it is lost when the server stops.
"""

from __future__ import annotations

import secrets
import sys
import threading
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qsl

from . import MAX_LAYERS, __version__
from . import pages
from .palimpsest import Palimpsest, present
from .pngutil import encode_png
from .sheets import excavation_sheet

DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = 8770
MAX_BODY = 64
MAX_PATH = 64
MAX_SEED = 10**9
FORM_TYPE = "application/x-www-form-urlencoded"

CSP = (
    "default-src 'none'; style-src 'self'; img-src data:; form-action 'self'; "
    "base-uri 'none'; frame-ancestors 'none'"
)
SECURITY_HEADERS = {
    "Content-Security-Policy": CSP,
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
    "Cross-Origin-Opener-Policy": "same-origin",
    "Cross-Origin-Resource-Policy": "same-origin",
    "Permissions-Policy": "camera=(), microphone=(), geolocation=(), interest-cohort=()",
    "Cache-Control": "no-store",
    "Pragma": "no-cache",
}
POST_PATHS = ("/add", "/new")


class BadForm(ValueError):
    pass


def parse_form(body: bytes, expected: tuple[str, ...]) -> dict[str, str]:
    """Strictly parse a small form: ASCII only, exactly the expected fields, once each."""
    try:
        text = body.decode("ascii")
    except UnicodeDecodeError as exc:
        raise BadForm("not ascii") from exc
    try:
        fields = parse_qsl(text, keep_blank_values=True, strict_parsing=bool(text), max_num_fields=len(expected))
    except ValueError as exc:
        raise BadForm("malformed") from exc
    names = [k for k, _ in fields]
    if sorted(names) != sorted(expected):
        raise BadForm("unexpected fields")
    return dict(fields)


class Studio:
    """The single sheet the viewer shows, with cached renderings."""

    def __init__(self, seed: int | None = None, width: int | None = None, height: int | None = None) -> None:
        self.lock = threading.Lock()
        self._size = {} if width is None else {"width": width, "height": height}
        self._new(seed)

    def _new(self, seed: int | None) -> None:
        self.sheet = Palimpsest(secrets.randbelow(MAX_SEED) if seed is None else seed, **self._size)
        self._sheet_png: tuple[int, bytes, tuple[int, int]] | None = None
        self._dig_png: tuple[int, bytes, tuple[int, int]] | None = None

    def reset(self) -> None:
        with self.lock:
            self._new(None)

    def add(self, expected_depth: int) -> bool:
        """Add a layer if the form was made for the current depth; repeated submissions do nothing."""
        with self.lock:
            if expected_depth != self.sheet.depth or self.sheet.depth >= MAX_LAYERS:
                return False
            self.sheet.add_layer()
            return True

    def sheet_view(self) -> tuple[int, bytes, tuple[int, int]]:
        with self.lock:
            d = self.sheet.depth
            if self._sheet_png is None or self._sheet_png[0] != d:
                img = present(self.sheet.surface, self.sheet.seed, 28)
                self._sheet_png = (d, encode_png(img.width, img.height, img.to_bytes()), (img.width, img.height))
            return self._sheet_png

    def excavation_view(self) -> tuple[int, bytes, tuple[int, int]] | None:
        with self.lock:
            d = self.sheet.depth
            if d == 0:
                return None
            if self._dig_png is None or self._dig_png[0] != d:
                img = excavation_sheet(self.sheet)
                self._dig_png = (d, encode_png(img.width, img.height, img.to_bytes()), (img.width, img.height))
            return self._dig_png


def make_handler(studio: Studio, allowed_hosts: frozenset[str]):
    class Handler(BaseHTTPRequestHandler):
        server_version = "Palimpsest"
        sys_version = ""
        protocol_version = "HTTP/1.1"

        def version_string(self) -> str:
            return self.server_version

        def log_message(self, format: str, *args) -> None:
            # Deliberately silent: no addresses, paths, or times are logged.
            return

        def log_error(self, format: str, *args) -> None:
            return

        def _send(self, status: HTTPStatus, body: bytes, content_type: str = "text/html; charset=utf-8",
                  head: bool = False, extra: dict[str, str] | None = None) -> None:
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            for name, value in SECURITY_HEADERS.items():
                self.send_header(name, value)
            for name, value in (extra or {}).items():
                self.send_header(name, value)
            if status == HTTPStatus.METHOD_NOT_ALLOWED:
                self.send_header("Allow", "GET, HEAD, POST")
            self.end_headers()
            if not head:
                self.wfile.write(body)

        def _plain(self, status: HTTPStatus, head: bool = False) -> None:
            self._send(status, f"{status.value} {status.phrase}\n".encode("ascii"), "text/plain; charset=utf-8", head)

        def _redirect_home(self) -> None:
            self._send(HTTPStatus.SEE_OTHER, b"", "text/plain; charset=utf-8", extra={"Location": "/"})

        def _host_ok(self) -> bool:
            # Rejects foreign Host headers, which also blocks DNS rebinding.
            return self.headers.get("Host", "") in allowed_hosts

        def _path(self) -> str | None:
            if len(self.path) > MAX_PATH or "?" in self.path or "#" in self.path:
                return None
            return self.path

        def _get(self, head: bool) -> None:
            if not self._host_ok():
                self._plain(HTTPStatus.BAD_REQUEST, head)
                return
            path = self._path()
            if path == "/":
                depth, png, size = studio.sheet_view()
                self._send(HTTPStatus.OK, pages.sheet_page(depth, png, size), head=head)
            elif path == "/excavation":
                view = studio.excavation_view()
                if view is None:
                    self._redirect_home()
                else:
                    self._send(HTTPStatus.OK, pages.excavation_page(*view), head=head)
            elif path == "/style.css":
                self._send(HTTPStatus.OK, pages.STYLE.encode("utf-8"), "text/css; charset=utf-8", head)
            elif path in POST_PATHS:
                self._plain(HTTPStatus.METHOD_NOT_ALLOWED, head)
            else:
                self._plain(HTTPStatus.NOT_FOUND, head)

        def do_GET(self) -> None:
            self._get(head=False)

        def do_HEAD(self) -> None:
            self._get(head=True)

        def _same_origin(self) -> bool:
            origin = self.headers.get("Origin")
            if origin is not None and origin != "http://" + self.headers.get("Host", ""):
                return False
            site = self.headers.get("Sec-Fetch-Site")
            if site is not None and site not in ("same-origin", "none"):
                return False
            return True

        def _read_body(self) -> bytes | None:
            ctype = self.headers.get("Content-Type", "").split(";", 1)[0].strip().lower()
            if ctype != FORM_TYPE or self.headers.get("Transfer-Encoding"):
                return None
            length = self.headers.get("Content-Length", "")
            if not length.isdigit() or int(length) > MAX_BODY:
                return None
            return self.rfile.read(int(length))

        def do_POST(self) -> None:
            self.close_connection = True
            if not self._host_ok():
                self._plain(HTTPStatus.BAD_REQUEST)
                return
            path = self._path()
            if path not in POST_PATHS:
                self._plain(HTTPStatus.NOT_FOUND)
                return
            if not self._same_origin():
                self._plain(HTTPStatus.FORBIDDEN)
                return
            body = self._read_body()
            if body is None:
                self._plain(HTTPStatus.BAD_REQUEST)
                return
            try:
                if path == "/add":
                    value = parse_form(body, ("layer",))["layer"]
                    if not (value.isascii() and value.isdigit() and len(value) <= 2):
                        raise BadForm("bad layer")
                    studio.add(int(value))
                else:
                    if parse_form(body, ("begin",)) != {"begin": "1"}:
                        raise BadForm("bad begin")
                    studio.reset()
            except BadForm:
                self._plain(HTTPStatus.BAD_REQUEST)
                return
            self._redirect_home()

        def _not_allowed(self) -> None:
            self.close_connection = True
            self._plain(HTTPStatus.METHOD_NOT_ALLOWED)

        do_PUT = do_DELETE = do_PATCH = do_OPTIONS = do_TRACE = do_CONNECT = _not_allowed

    return Handler


def allowed_hosts_for(host: str, port: int) -> frozenset[str]:
    names = {host, "127.0.0.1", "localhost"}
    hosts = {f"{name}:{port}" for name in names}
    hosts.add(f"[::1]:{port}")
    return frozenset(hosts)


def build_server(host: str, port: int, studio: Studio | None = None) -> ThreadingHTTPServer:
    httpd = ThreadingHTTPServer((host, port), BaseHTTPRequestHandler)
    httpd.daemon_threads = True
    # The handler is attached once the real port is known (port 0 picks one).
    actual = httpd.server_address[1]
    httpd.RequestHandlerClass = make_handler(studio or Studio(), allowed_hosts_for(host, actual))
    return httpd


def serve(host: str, port: int) -> None:
    if host not in ("127.0.0.1", "localhost", "::1"):
        print(f"Warning: binding to {host} exposes the work beyond this machine.", file=sys.stderr)
    httpd = build_server(host, port)
    shown = f"[{host}]" if ":" in host else host
    print(f"Palimpsest {__version__} is open at http://{shown}:{httpd.server_address[1]}/  (Ctrl+C to stop)", flush=True)
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        httpd.server_close()
