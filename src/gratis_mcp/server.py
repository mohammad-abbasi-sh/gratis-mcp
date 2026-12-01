"""MCP server: unofficial read-only access to Gratis (gratis.com) —
Türkiye's #1 personal-care & cosmetics retail chain (800+ stores in
81 provinces, founded 2009, 486 brands, 19.5M+ Gratis Kart members):
product search, full product detail, reviews, category listings, the
category tree, the brand directory, price statistics and the store
locator."""
from __future__ import annotations

import json
import statistics
from datetime import datetime, timezone

from mcp.server.fastmcp import FastMCP

from . import http as _http
from . import parse as _P

mcp = FastMCP("gratis-mcp")

INSTRUCTIONS = """\
Unofficial read-only MCP server for Gratis (www.gratis.com) — \
Türkiye's #1 personal-care & cosmetics retail chain (800+ stores in \
81 provinces, founded 2009): product search \
(gratis_search_products), full product detail with variants, \
analytics and review summary (gratis_get_product), product reviews \
(gratis_product_reviews), one category's products \
(gratis_category_products), the nested category tree \
(gratis_list_categories), the brand directory (gratis_list_brands), \
price statistics over a search (gratis_price_stats) and the store \
locator (gratis_list_stores). Data comes from the storefront's own \
public Retter backend (api.gratis.retter.io): search returns 24 \
products per page with prices in TRY, the Gratis Kart (promotion) \
price, discount %, stock status, categories and review counts; a \
nonsense query returns zero results (exact_match false) — there are \
no fallback products. Category listings filter by category id; brand \
listings filter by brand id (both from the list tools). Prices are \
live and move with campaigns; the effective shelf price is \
price_try, the Gratis Kart member price is gratis_card_price_try. \
No login, no API key. Read-only; requests are spaced ~0.5s apart. \
Built by Mohammad Abbasi (mohammad-abbasi-sh) — \
https://almanibama.ir · https://mabbasi.ir — Turkey MCP factory.\
"""

_SOURCE = "www.gratis.com"
_DISCLAIMER = (
    "Unofficial read-only Gratis data from the store's public API; "
    "verify prices and availability on the official site before "
    "buying — prices move with campaigns."
)


def _envelope() -> dict:
    return {
        "fetched_at": datetime.now(timezone.utc).isoformat(),
        "source": _SOURCE,
        "disclaimer": _DISCLAIMER,
    }


def _ok(payload: dict) -> str:
    return json.dumps({**_envelope(), **payload}, ensure_ascii=False)


def _err(e: Exception) -> str:
    return _ok({"error": str(e)})


def _limit(limit: int) -> int:
    try:
        limit = int(limit)
    except (TypeError, ValueError):
        limit = 10
    return max(1, min(limit, 50))


def _page(page: int) -> int:
    try:
        page = int(page)
    except (TypeError, ValueError):
        page = 1
    return max(1, page)


@mcp.tool()
def gratis_search_products(query: str, page: int = 1, limit: int = 10,
                           in_stock: bool = False) -> str:
    """Search Gratis products by keyword (Turkish).

    query: e.g. "şampuan" (shampoo), "ruj", "güneş kremi". page: result
    page (24 products per page, default 1). limit: how many of the
    page to return (1-50, default 10). in_stock: only products in
    stock. Returns each product's name, id, brand, current / list /
    Gratis Kart prices in TRY, discount %, stock status, categories,
    volume, review counts and URL. A nonsense query returns zero
    results (exact_match false)."""
    try:
        query = (query or "").strip()
        if not query:
            raise ValueError("query must not be empty")
        body = _http.search_products(query, _page(page), _P.PAGE_SIZE, in_stock=in_stock)
        res = _P.parse_search_response(body, query, _page(page))
        res["products"] = res["products"][: _limit(limit)]
        res["count"] = len(res["products"])
        return _ok(res)
    except (ValueError, _http.GratisError) as e:
        return _err(e)


@mcp.tool()
def gratis_get_product(product_id: str) -> str:
    """Full detail of one Gratis product.

    product_id: the numeric Gratis product id, e.g. "10217999" (find
    one with gratis_search_products first). Returns name, brand,
    current / list / Gratis Kart prices in TRY, stock status,
    categories, volume, EAN, origin, plain-text description, features,
    keywords, visible attributes, review summary, view/sales/favourite
    counts, variant products and image URLs."""
    try:
        value = (product_id or "").strip()
        if not value:
            raise ValueError("product_id must not be empty")
        return _ok(_P.parse_product_detail(_http.product_detail(value)))
    except (ValueError, _http.GratisError) as e:
        return _err(e)


@mcp.tool()
def gratis_product_reviews(product_id: str) -> str:
    """Reviews of one Gratis product.

    product_id: the numeric Gratis product id, e.g. "10217999".
    Returns the total review count, the average rating and the review
    list (rating, comment, masked reviewer name, date)."""
    try:
        value = (product_id or "").strip()
        if not value:
            raise ValueError("product_id must not be empty")
        return _ok(_P.parse_reviews(_http.product_reviews(value)))
    except (ValueError, _http.GratisError) as e:
        return _err(e)


@mcp.tool()
def gratis_category_products(category_id: str, page: int = 1, limit: int = 10) -> str:
    """Products of one Gratis category.

    category_id: a category id from gratis_list_categories, e.g. "502"
    (Cilt Bakım / skincare), "503" (Saç Bakım / hair care). page:
    result page (24 products per page, default 1). limit: how many of
    the page to return (1-50, default 10)."""
    try:
        cid = (category_id or "").strip()
        if not cid:
            raise ValueError("category_id must not be empty")
        body = _http.category_products(cid, _page(page), _P.PAGE_SIZE)
        res = _P.parse_search_response(body, f"category:{cid}", _page(page))
        res["category_id"] = cid
        res["products"] = res["products"][: _limit(limit)]
        res["count"] = len(res["products"])
        return _ok(res)
    except (ValueError, _http.GratisError) as e:
        return _err(e)


@mcp.tool()
def gratis_list_categories() -> str:
    """Gratis' full nested category tree.

    Returns 14 top-level departments (Makyaj, Cilt Bakım, Saç Bakım,
    ...) with their subcategories down to leaf level, each with its
    Turkish name and numeric id. Use a category's id with
    gratis_category_products. No arguments."""
    try:
        return _ok(_P.parse_categories(_http.category_tree()))
    except (ValueError, _http.GratisError) as e:
        return _err(e)


@mcp.tool()
def gratis_list_brands(query: str | None = None) -> str:
    """Gratis' brand directory (486 brands).

    query: optional substring to filter brand names, e.g. "loreal"
    (Turkish-insensitive). Returns each brand's Turkish name and
    numeric id. No arguments lists all brands."""
    try:
        return _ok(_P.parse_brands(_http.brands(), query))
    except (ValueError, _http.GratisError) as e:
        return _err(e)


@mcp.tool()
def gratis_list_stores(city: str | None = None, limit: int = 20) -> str:
    """Gratis stores in Türkiye (926 stores).

    city: optional Turkish city name to filter by, e.g. "İstanbul",
    "Ankara", "İzmir" (substring match, case-insensitive). limit: how
    many stores to return (1-50, default 20). Returns each store's
    name, city, district, neighbourhood, address, phone, store type,
    whether it accepts returns, latitude/longitude and opening hours
    per weekday — plus the full list of cities the locator covers."""
    try:
        res = _P.parse_stores(_http.stores(), city, _limit(limit))
        return _ok(res)
    except (ValueError, _http.GratisError) as e:
        return _err(e)


@mcp.tool()
def gratis_price_stats(query: str) -> str:
    """Price statistics for a Gratis search (first 24 results).

    query: e.g. "şampuan". Returns the search total, the number of
    products analysed, min / median / mean / max shelf price in TRY,
    the cheapest and most expensive product, how many are discounted
    and the average discount, and the most common categories. Use it
    to answer "how much does X cost at Gratis?" without paging
    through listings."""
    try:
        query = (query or "").strip()
        if not query:
            raise ValueError("query must not be empty")
        body = _http.search_products(query, 1, _P.PAGE_SIZE)
        res = _P.parse_search_response(body, query, 1)
        products = res["products"]
        prices = [p["price_try"] for p in products if p["price_try"] is not None]
        if not products:
            return _ok(
                {
                    "query": query,
                    "exact_match": res["exact_match"],
                    "total": res["total"],
                    "analysed": 0,
                    "note": "no products found",
                }
            )
        discounted = [p for p in products if p["discount_pct"]]
        cats: dict[str, int] = {}
        for p in products:
            for c in p["categories"]:
                cats[c] = cats.get(c, 0) + 1
        out: dict = {
            "query": query,
            "exact_match": res["exact_match"],
            "total": res["total"],
            "analysed": len(products),
        }
        if prices:
            out.update(
                {
                    "min_try": min(prices),
                    "median_try": round(statistics.median(prices), 2),
                    "mean_try": round(statistics.mean(prices), 2),
                    "max_try": max(prices),
                    "cheapest": min(products, key=lambda p: p["price_try"] or 1e18)["name"],
                    "most_expensive": max(products, key=lambda p: p["price_try"] or 0)["name"],
                }
            )
        out.update(
            {
                "discounted_count": len(discounted),
                "avg_discount_pct": round(
                    statistics.mean(p["discount_pct"] for p in discounted), 1
                )
                if discounted
                else None,
                "top_categories": sorted(cats.items(), key=lambda kv: -kv[1])[:5],
            }
        )
        return _ok(out)
    except (ValueError, _http.GratisError) as e:
        return _err(e)


@mcp.tool()
def gratis_health() -> str:
    """Check whether Gratis is reachable right now.

    Returns status ok (HTTP 200), blocked (HTTP 429 — rate limit) or
    error, plus the HTTP status and the probed URL. One polite search
    against the API; it fetches no product detail."""
    return _ok(_http.health_check())


def main() -> None:
    mcp.run()


if __name__ == "__main__":
    import sys

    sys.exit(main())
