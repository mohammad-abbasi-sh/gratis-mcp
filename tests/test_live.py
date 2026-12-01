"""Live tests for gratis_mcp — hit the real API (read-only, polite).

Run with:  python -m pytest tests/test_live.py -v
Skipped automatically when the API is unreachable (network error).
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from gratis_mcp import http as H  # noqa: E402
from gratis_mcp import parse as P  # noqa: E402


def _live_or_skip():
    try:
        H.search_products("şampuan", 1, 1)
    except H.GratisError as e:
        pytest.skip(f"gratis API unreachable: {e}")


def test_live_search():
    _live_or_skip()
    res = P.parse_search_response(H.search_products("şampuan", 1, 24), "şampuan", 1)
    assert res["exact_match"] is True
    assert res["total"] > 100
    assert len(res["products"]) == 24
    assert all(p["price_try"] and p["price_try"] > 0 for p in res["products"])
    assert all(p["url"] for p in res["products"])


def test_live_search_page2_differs():
    _live_or_skip()
    p1 = P.parse_search_response(H.search_products("şampuan", 1, 24), "şampuan", 1)
    p2 = P.parse_search_response(H.search_products("şampuan", 2, 24), "şampuan", 2)
    ids1 = {p["product_id"] for p in p1["products"]}
    ids2 = {p["product_id"] for p in p2["products"]}
    assert not ids1 & ids2  # pages must not repeat products


def test_live_search_nomatch():
    _live_or_skip()
    res = P.parse_search_response(H.search_products("zzzzqqqx", 1, 24), "zzzzqqqx", 1)
    assert res["exact_match"] is False
    assert res["total"] == 0


def test_live_product_detail():
    _live_or_skip()
    res = P.parse_search_response(H.search_products("şampuan", 1, 24), "şampuan", 1)
    pid = res["products"][0]["product_id"]
    d = P.parse_product_detail(H.product_detail(pid))
    assert d["name"]
    assert d["price_try"] and d["price_try"] > 0
    assert d["brand"]
    assert d["categories"]
    assert d["images"]


def test_live_reviews():
    _live_or_skip()
    r = P.parse_reviews(H.product_reviews("10217999"))
    assert r["total_reviews"] == 1
    assert r["average_rating"] == 1
    assert r["count"] == 1


def test_live_categories():
    _live_or_skip()
    res = P.parse_categories(H.category_tree())
    assert res["top_level_count"] == 14
    assert res["total"] > 200
    names = [d["name"] for d in res["departments"]]
    assert "Makyaj" in names and "Cilt Bakım" in names


def test_live_category_products():
    _live_or_skip()
    res = P.parse_search_response(H.category_products("502", 1, 24), "category:502", 1)
    assert res["total"] > 1000
    assert len(res["products"]) == 24
    assert all("Cilt Bakım" in p["categories"] for p in res["products"])


def test_live_brands():
    _live_or_skip()
    res = P.parse_brands(H.brands())
    assert res["total"] > 400
    assert any(b["name"] == "Loreal Paris" for b in res["brands"])


def test_live_stores():
    _live_or_skip()
    res = P.parse_stores(H.stores())
    assert res["total_all_stores"] > 800
    assert len(res["cities"]) >= 60
    istanbul = P.parse_stores(H.stores(), city="İstanbul")
    assert istanbul["total"] > 10
    assert all(s["address"] for s in istanbul["stores"][:10])


def test_live_health():
    _live_or_skip()
    assert H.health_check()["status"] == "ok"
