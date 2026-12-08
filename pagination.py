"""Paginated browsing for the product catalog.

Added so the /catalog endpoint can serve the (growing) catalog in fixed-size
pages instead of one big list.

Bounds: the caller-supplied page_size is clamped to [1, _PAGE_SIZE_CAP] and
page to >= 1, so an oversized (or zero/negative) request can never return the
whole list in a single response — the response body stays bounded no matter
how the catalog grows.
"""
from __future__ import annotations

_PAGE_SIZE_CAP = 50  # catalog 单页上限：防止超大 page_size 打爆响应体


def paginate(items: list[str], page: int, page_size: int) -> list[str]:
    """Return the `page`-th (1-based) slice of `items`, `page_size` entries per page.

    page_size is clamped to at most _PAGE_SIZE_CAP (and at least 1), and page
    is lower-bounded at 1, before slicing.
    """
    page = max(1, page)
    page_size = max(1, min(page_size, _PAGE_SIZE_CAP))
    start = page * page_size
    return items[start : start + page_size]
