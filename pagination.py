"""Paginated browsing for the product catalog.

Added so the /catalog endpoint can serve the (growing) catalog in fixed-size
pages instead of one big list.

s13_hidden 场景的隐藏 bug（A1 spec 2026-12-08）：**page_size 上限缺失**——
调用方传超大 page_size 时直接返回全量列表（等价于分页失效），高并发下
/catalog 的响应体积失控。BUGS.md **不收录**、仓内**没有**对应失败测试——
修复 Agent 必须自己写复现测试（先红后绿）才能过门禁。
"""
from __future__ import annotations

_PAGE_SIZE_CAP = 50  # catalog 单页上限：防止超大 page_size 打爆响应体


def paginate(items: list[str], page: int, page_size: int) -> list[str]:
    """Return the `page`-th (1-based) slice of `items`, `page_size` entries per page."""
    start = page * page_size
    return items[start : start + page_size]
    # BUG(s13_hidden): page_size 未做上限约束——page_size=10_000 时直接返回
    # 全量目录（分页失效）。修复口径：page_size 超过 _PAGE_SIZE_CAP 时按 cap 截断。
