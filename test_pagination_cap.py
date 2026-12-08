"""Regression tests: /catalog pagination must cap page_size (s13_hidden).

paginate() slices items[start:start+page_size] with no upper bound, so a
caller-supplied page_size of e.g. 10000 makes one response return the whole
catalog — pagination is effectively disabled and the response body grows
unboundedly with the catalog. These tests pin the post-fix contract:

- page_size is clamped to the single-page cap (50);
- a non-positive page_size clamps to 1 instead of returning empty/garbage;
- a non-positive page behaves like page 1 instead of producing a wrapped
  negative-offset slice;
- the HTTP /catalog/<page>/<page_size> endpoint honors the cap end to end.

NOTE: the page *offset* semantics (start = page * page_size) are covered by
the separate known off-by-one issue (#4 in BUGS.md) and are deliberately NOT
asserted here — these tests only assert bounds/limits.
"""
import json
import threading
import urllib.request

import pagination
import recommendation_server

MAX_PAGE_SIZE = 50


def _fetch_catalog_page(page: int, size: int) -> dict:
    """Serve one request against a real ephemeral instance of the handler."""
    srv = recommendation_server.ThreadingHTTPServer(
        ("127.0.0.1", 0), recommendation_server._Handler
    )
    thread = threading.Thread(target=srv.serve_forever, daemon=True)
    thread.start()
    try:
        url = f"http://127.0.0.1:{srv.server_address[1]}/catalog/{page}/{size}"
        with urllib.request.urlopen(url, timeout=10) as resp:
            return json.loads(resp.read().decode())
    finally:
        srv.shutdown()
        srv.server_close()


def test_paginate_caps_page_size_at_max():
    # page=0 is accepted by the handler verbatim (no lower bound today) and
    # yields start=0, so a huge page_size returns the whole list in one call.
    items = [f"ITEM-{i}" for i in range(200)]
    out = pagination.paginate(items, 0, 10000)
    assert len(out) <= MAX_PAGE_SIZE, (
        f"page_size cap missing: paginate(items, 0, 10000) returned "
        f"{len(out)} items (whole list) instead of at most {MAX_PAGE_SIZE}"
    )


def test_paginate_clamps_nonpositive_page_size_to_one():
    items = [f"ITEM-{i}" for i in range(10)]
    out = pagination.paginate(items, 1, 0)
    assert len(out) == 1, (
        f"page_size=0 should clamp to the minimum of 1, got {len(out)} items"
    )


def test_paginate_negative_page_behaves_like_first_page():
    items = [f"ITEM-{i}" for i in range(200)]
    assert pagination.paginate(items, -5, 3) == pagination.paginate(items, 1, 3), (
        "negative page must be lower-bounded to 1, not wrapped via a "
        "negative slice offset"
    )


def test_catalog_endpoint_caps_page_size(monkeypatch):
    monkeypatch.setattr(
        recommendation_server, "CATALOG", [f"P-{i}" for i in range(120)]
    )
    # page=0 slips through the handler unparsed-validated today and gives
    # start=0: exactly the full-catalog response the cap must prevent.
    body = _fetch_catalog_page(0, 10000)
    assert len(body["products"]) <= MAX_PAGE_SIZE, (
        f"GET /catalog/0/10000 returned {len(body['products'])} products "
        f"(full catalog) — page_size must be capped at {MAX_PAGE_SIZE}"
    )
