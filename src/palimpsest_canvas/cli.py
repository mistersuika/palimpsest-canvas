"""Command-line entry point."""

from __future__ import annotations

import argparse
import sys

from . import DEFAULT_LAYERS, MAX_LAYERS, __version__


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="palimpsest-canvas",
        description="Abstract works laid over each other, each one scraped away imperfectly.",
    )
    parser.add_argument("--version", action="version", version=f"palimpsest-canvas {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    r = sub.add_parser("render", help="render a palimpsest, its excavation sheet and intermediate states")
    r.add_argument("--seed", type=int, default=1, help="seed, 0 to 999999999 (default: 1)")
    r.add_argument("--layers", type=int, default=DEFAULT_LAYERS,
                   help=f"number of works, 1 to {MAX_LAYERS} (default: {DEFAULT_LAYERS})")
    r.add_argument("-o", "--output", default="out", help="output directory (default: out)")

    s = sub.add_parser("serve", help="run the local viewer")
    s.add_argument("--host", default="127.0.0.1", help="bind address (default: 127.0.0.1)")
    s.add_argument("--port", type=int, default=8770, help="bind port (default: 8770)")

    d = sub.add_parser("docs", help="regenerate the images in docs/")
    d.add_argument("-o", "--output", default="docs", help="output directory (default: docs)")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = _build_parser().parse_args(argv)
    if args.command == "render":
        if not 0 <= args.seed < 10**9:
            print("error: seed must be between 0 and 999999999", file=sys.stderr)
            return 2
        if not 1 <= args.layers <= MAX_LAYERS:
            print(f"error: layers must be between 1 and {MAX_LAYERS}", file=sys.stderr)
            return 2
        from .render import render_all
        for path in render_all(args.seed, args.layers, args.output):
            print(path)
        return 0
    if args.command == "docs":
        from .render import write_docs
        for path in write_docs(args.output):
            print(path)
        return 0
    if not 0 < args.port < 65536:
        print("error: port must be between 1 and 65535", file=sys.stderr)
        return 2
    from .server import serve
    try:
        serve(args.host, args.port)
    except OSError as exc:
        print(f"error: cannot start server ({exc.strerror or exc})", file=sys.stderr)
        return 1
    return 0
