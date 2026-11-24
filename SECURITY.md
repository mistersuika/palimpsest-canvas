# Security

This project is a local art piece. It calls no external services, has no accounts, and knows nothing about the person using it.

## Rendering

The `render` and `docs` commands take only a seed and a number of layers and write PNG files to the chosen directory. Generated PNG files contain only the `IHDR`, `IDAT` and `IEND` chunks, with no text or metadata.

## What the viewer stores

One sheet, in memory. The sheet is a random seed and the layers added to it; it is never written to disk and is lost when the server stops. The server sets no cookies, does not read or store IP addresses, user agents or referrers, and writes no request log: the standard request logging is disabled.

## Network

The viewer binds to `127.0.0.1` by default, so it is reachable only on the same machine. Binding to another address is possible but warned against.

Requests whose `Host` header is not the address the server listens on are refused, which protects against DNS rebinding. Forms sent from another origin (checked with the `Origin` and `Sec-Fetch-Site` headers when the browser provides them) are refused.

## HTTP surface

- `GET /` shows the current sheet.
- `GET /excavation` shows the excavation of the current sheet.
- `GET /style.css` serves the stylesheet.
- `POST /add` scrapes the sheet and lays a new work. Body: `layer`, the current number of layers. A submission made for an older state does nothing, so a repeated click or a reload cannot add twice.
- `POST /new` starts a new sheet with a new random seed. Body: `begin=1`.

Both `POST` routes answer with a redirect to `/`. Bodies must be `application/x-www-form-urlencoded`, ASCII, at most 64 bytes, and contain exactly the expected fields, each once; `layer` must be one or two digits. Anything else returns 400. Query strings are not accepted, other paths return 404 and other methods return 405. A sheet takes at most 36 layers.

Every response carries `Content-Security-Policy: default-src 'none'; style-src 'self'; img-src data:; form-action 'self'; base-uri 'none'; frame-ancestors 'none'`, which also forbids all scripts, along with `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: no-referrer`, `Cross-Origin-Opener-Policy` and `Cross-Origin-Resource-Policy` set to `same-origin`, a restrictive `Permissions-Policy`, and `Cache-Control: no-store`. The server header does not reveal the Python version. All values placed in pages are numbers or fixed strings and are HTML-escaped.

## Reporting

Please report security issues privately through the repository's security advisory page rather than in a public issue.
