"""Offline tests for gratis_mcp — recorded API fixtures, no network."""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from gratis_mcp import parse as P  # noqa: E402

FIX = Path(__file__).resolve().parent / "fixtures"


def _load(name: str) -> dict:
    return json.loads((FIX / name).read_text(encoding="utf-8"))


def test_search_sampuan():
    res = P.parse_search_response(_load("search-sampuan.json"), "sampuan", 1)
    assert res["total"] == 719
    assert res["exact_match"] is True
    assert res["count"] == 24
    assert res["page"] == 1
    first = res["products"][0]
    assert first["product_id"] == "10217999"
    assert first["brand"] == "Cheeky Chic"
    assert "Şampuan" in first["name"]
    assert first["price_try"] == 719.0
    assert first["list_price_try"] == 719.0
    assert first["gratis_card_price_try"] == 359.5
    assert first["discount_pct"] == 0
    assert first["stock_status"] == "MEDIUM"
    assert "Saç Bakım" in first["categories"]
    assert first["url"].startswith("https://www.gratis.com/")
    assert first["images"] and first["images"][0].startswith("https://")
    assert all(p["price_try"] and p["price_try"] > 0 for p in res["products"])
    assert all(p["product_id"] for p in res["products"])


def test_search_nomatch():
    res = P.parse_search_response(_load("search-nomatch.json"), "zzzzqqqx", 1)
    assert res["total"] == 0
    assert res["exact_match"] is False
    assert res["count"] == 0
    assert res["products"] == []


def test_search_category_502():
    res = P.parse_search_response(_load("search-category-502.json"), "category:502", 1)
    assert res["total"] == 2014
    assert res["exact_match"] is True
    assert res["count"] == 24
    assert all("Cilt Bakım" in p["categories"] for p in res["products"])


def test_product_detail():
    d = P.parse_product_detail(_load("product-10217999.json"))
    assert d["product_id"] == "10217999"
    assert d["brand"] == "Cheeky Chic"
    assert "Step 1 Repair Shampoo" in d["name"]
    assert d["price_try"] == 719.0
    assert d["gratis_card_price_try"] == 359.5
    assert d["stock_status"] == "MEDIUM"
    assert d["categories"] == ["Saç Bakım", "Şampuanlar", "Kadın & Unisex Şampuan"]
    assert d["volume"] == "250 ml"
    assert d["ean_upc"] == "8683583823314"
    assert d["origin"] == "Türkiye"
    assert "Tüm saç tipleri" in d["description"]
    assert "<" not in d["description"]  # HTML stripped
    assert "E Vitamini" in d["features"]
    assert d["review_count"] == 1
    assert d["rating_avg"] == 1
    assert d["view_count"] == 8637
    assert d["sales_count"] == 84
    assert d["variants"]
    assert d["variants"][0]["product_id"] == "10217997"
    assert len(d["images"]) == 2
    assert d["url"].endswith("-p-10217999")


def test_reviews():
    r = P.parse_reviews(_load("reviews-10217999.json"))
    assert r["total_reviews"] == 1
    assert r["average_rating"] == 1
    assert r["count"] == 1
    rev = r["reviews"][0]
    assert rev["rating"] == 1
    assert "Barkodu" in rev["comment"]
    assert rev["reviewer"].startswith("M")
    assert rev["date"].startswith("2026-07-06")


def test_categories():
    res = P.parse_categories(_load("categories.json"))
    assert res["top_level_count"] == 14
    assert res["total"] > 200
    names = [d["name"] for d in res["departments"]]
    assert "Makyaj" in names and "Cilt Bakım" in names and "Saç Bakım" in names
    makyaj = next(d for d in res["departments"] if d["name"] == "Makyaj")
    assert makyaj["category_id"] == "501"
    assert any(s["name"] == "Dudak Makyajı" for s in makyaj["subcategories"])
    dudak = next(s for s in makyaj["subcategories"] if s["name"] == "Dudak Makyajı")
    assert any(s["name"] == "Ruj" for s in dudak["subcategories"])


def test_brands():
    res = P.parse_brands(_load("brands.json"))
    assert res["total"] == 486
    assert res["brands"][0] == {"brand_id": "61093", "name": "360 Hair Professional"}
    assert any(b["name"] == "Loreal Paris" for b in res["brands"])
    filtered = P.parse_brands(_load("brands.json"), "loreal")
    assert filtered["total"] >= 1
    assert all("loreal" in b["name"].lower() for b in filtered["brands"])
    assert P.parse_brands(_load("brands.json"), "zzzzqqq")["total"] == 0


def test_stores():
    res = P.parse_stores(_load("stores.json"))
    assert res["total_all_stores"] == 926
    assert res["total"] == 3
    assert res["count"] == 3
    assert "İSTANBUL" in res["cities"]
    first = res["stores"][0]
    assert first["store_id"] == "1001"
    assert first["name"] == "İST METROCITY AVM"
    assert first["city"] == "İSTANBUL"
    assert first["district"] == "BEŞİKTAŞ"
    assert first["latitude"] == "41.076181"
    assert first["working_hours"]["Pazartesi"] == "10:00 - 22:00"
    assert first["accepts_returns"] is True
    ist = P.parse_stores(_load("stores.json"), city="istanbul")
    assert ist["total"] == 3
    assert P.parse_stores(_load("stores.json"), city="Ankara")["total"] == 0


def test_price_conversion():
    assert P._try(71900) == 719.0
    assert P._try(35950) == 359.5
    assert P._try(0) == 0.0
    assert P._try(None) is None
