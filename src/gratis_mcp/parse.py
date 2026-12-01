"""Pure parsers for gratis_mcp — no network here.

Two product shapes exist in the Retter API: search/category listings
carry `attributes` as a DICT (brand, displayName, categories, ...),
while product detail carries `attributes` as a LIST of
{key, value, visibility, translation} where values are strings —
sometimes a Python-list repr like "['Keratin']". Both shapes are
handled. Prices arrive as integer kuruş (1/100 TRY) and are exposed
as TRY floats. HTML in descriptions is stripped to plain text.
"""
from __future__ import annotations

import ast
import html as _html
import re

BASE = "https://www.gratis.com"
PAGE_SIZE = 24


def _try(kurus) -> float | None:
    """Integer kuruş -> TRY float (71900 -> 719.0)."""
    if kurus is None:
        return None
    try:
        return round(float(kurus) / 100, 2)
    except (TypeError, ValueError):
        return None


def _clean_html(raw) -> str:
    """Strip tags/entities from a description, collapse whitespace."""
    if not raw:
        return ""
    text = re.sub(r"<[^>]+>", " ", str(raw))
    text = _html.unescape(text)
    text = re.sub(r"\s+", " ", text).strip()
    return text


def _as_list(value):
    """Parse a value that may be a list, a Python-list repr string, or a
    plain string -> always a list of strings."""
    if value is None:
        return []
    if isinstance(value, list):
        return [str(v) for v in value]
    if isinstance(value, str):
        s = value.strip()
        if s.startswith("[") and s.endswith("]"):
            try:
                parsed = ast.literal_eval(s)
                if isinstance(parsed, list):
                    return [str(v) for v in parsed]
            except (ValueError, SyntaxError):
                pass
        return [s] if s else []
    return [str(value)]


def _tr_fold(text: str) -> str:
    """Case-insensitive Turkish fold for substring matching."""
    return (
        (text or "")
        .replace("İ", "i").replace("I", "ı")
        .lower()
        .replace("ş", "s").replace("ğ", "g").replace("ü", "u")
        .replace("ö", "o").replace("ç", "c")
    )


def _prices(prices: dict) -> dict:
    out = {
        "currency": (prices or {}).get("currency", "TRY"),
        "price_try": _try((prices or {}).get("discountedPrice")),
        "list_price_try": _try((prices or {}).get("normalPrice")),
        "gratis_card_price_try": _try((prices or {}).get("promotionPrice")),
        "discount_pct": (prices or {}).get("discountRate"),
    }
    if out["price_try"] is not None:
        out["price_label"] = (prices or {}).get("discountedPriceLabel")
    return out


def _images(product: dict) -> list[str]:
    urls = []
    for im in product.get("imageUrls") or []:
        u = im.get("fileUrl") if isinstance(im, dict) else None
        if u:
            urls.append(u)
    return urls


def parse_product_card(p: dict) -> dict:
    """One product from a search/category listing (attributes = dict)."""
    attrs = p.get("attributes") or {}
    prices = _prices(p.get("prices") or {})
    return {
        "product_id": str(p.get("id", "")),
        "name": attrs.get("displayName", ""),
        "brand": attrs.get("brand", ""),
        "brand_id": str(attrs.get("brandId", "")) if attrs.get("brandId") else "",
        **prices,
        "stock_status": p.get("stockStatus", ""),
        "categories": _as_list(attrs.get("categories")),
        "category_ids": _as_list(attrs.get("categoryIds")),
        "volume": attrs.get("hacim", ""),
        "rating_avg": attrs.get("ratingAvg"),
        "review_count": p.get("reviewCount"),
        "review_average": p.get("reviewAverage"),
        "variant_count": p.get("variantCount"),
        "url": p.get("shareLink", ""),
        "images": _images(p),
    }


def parse_search_response(body: dict, query: str, page: int = 1) -> dict:
    """A Search API response -> listing envelope.

    A nonsense query returns itemCount 0 (no fallback products, unlike
    some retailers) — exact_match is False then."""
    data = body.get("data") or []
    total = body.get("itemCount") or 0
    products = [parse_product_card(p) for p in data]
    return {
        "query": query,
        "total": total,
        "page": page,
        "page_size": body.get("size") or PAGE_SIZE,
        "count": len(products),
        "exact_match": total > 0,
        "products": products,
    }


def _detail_attrs(product: dict) -> dict:
    """Detail attributes (list of {key, value}) -> plain dict."""
    out: dict = {}
    for item in product.get("attributes") or []:
        if not isinstance(item, dict):
            continue
        key = item.get("key")
        if key:
            out[key] = item.get("value")
    return out


def parse_product_detail(body: dict) -> dict:
    """A getProductDetail response -> full product record."""
    product = body.get("product") or {}
    attrs = _detail_attrs(product)
    prices = _prices(product.get("prices") or {})
    analytics = product.get("analytics") or {}
    variants = []
    for v in body.get("variants") or []:
        if isinstance(v, dict):
            variants.append(
                {
                    "product_id": str(v.get("id", "")),
                    "name": v.get("name", ""),
                    "assortment": v.get("assortment", ""),
                    "url": v.get("shareLink", ""),
                }
            )
    visible = {
        a.get("key"): a.get("value")
        for a in product.get("attributes") or []
        if isinstance(a, dict) and a.get("visibility")
    }
    return {
        "product_id": str(product.get("id", "")),
        "name": attrs.get("displayName", ""),
        "brand": attrs.get("brand", ""),
        "brand_id": str(attrs.get("brandId", "")) if attrs.get("brandId") else "",
        **prices,
        "stock_status": product.get("stockStatus", ""),
        "categories": _as_list(attrs.get("categories")),
        "category_ids": _as_list(attrs.get("categoryIds")),
        "volume": attrs.get("hacim", ""),
        "ean_upc": attrs.get("eanUpc", ""),
        "origin": attrs.get("zmensei", ""),
        "description": _clean_html(attrs.get("description", ""))[:2000],
        "features": _as_list(attrs.get("features")),
        "keywords": _as_list(attrs.get("keywords")),
        "attributes": visible,
        "rating_avg": body.get("reviewAverage"),
        "review_count": body.get("reviewCount"),
        "view_count": analytics.get("viewCount"),
        "sales_count": analytics.get("salesCount"),
        "favorite_count": analytics.get("favoriteCount"),
        "variants": variants,
        "url": body.get("shareLink", ""),
        "images": _images(product),
    }


def parse_reviews(body: dict) -> dict:
    """A getReviews response -> summary + review list."""
    data = body.get("data") or {}
    reviews = []
    for r in data.get("reviewList") or []:
        reviews.append(
            {
                "rating": r.get("rating"),
                "comment": (r.get("comment") or "").strip(),
                "reviewer": r.get("reviewerName", ""),
                "date": r.get("reviewDate", ""),
            }
        )
    return {
        "total_reviews": data.get("totalReviewCount"),
        "average_rating": data.get("totalReviewPointAverage"),
        "total_pages": data.get("totalPageCount"),
        "count": len(reviews),
        "reviews": reviews,
    }


def _category_node(node: dict) -> dict:
    subs = [_category_node(s) for s in node.get("subCategories") or []]
    return {
        "category_id": str(node.get("id", "")),
        "name": node.get("name", ""),
        "subcategories": subs,
    }


def _count_nodes(nodes: list) -> int:
    return sum(1 + _count_nodes(n["subcategories"]) for n in nodes)


def parse_categories(body: dict) -> dict:
    """A getCategoryTree response -> nested department tree."""
    tree = [_category_node(n) for n in body.get("categoryList") or []]
    return {
        "departments": tree,
        "top_level_count": len(tree),
        "total": _count_nodes(tree),
    }


def parse_brands(body: dict, query: str | None = None) -> dict:
    """A getBrands response -> brand directory, optionally filtered."""
    brands = [
        {"brand_id": str(b.get("id", "")), "name": b.get("name", "")}
        for b in body.get("brandList") or []
    ]
    if query:
        folded = _tr_fold(query.strip())
        brands = [b for b in brands if folded in _tr_fold(b["name"])]
    return {"query": query, "total": len(brands), "count": len(brands), "brands": brands}


def parse_stores(body: dict, city: str | None = None, limit: int = 20) -> dict:
    """A getStores response -> store list, optionally filtered by city."""
    stores = []
    cities: list[str] = []
    for s in body.get("storeList") or []:
        if s.get("city") and s["city"] not in cities:
            cities.append(s["city"])
        hours = {}
        for h in s.get("workingHours") or []:
            if isinstance(h, dict) and h.get("day"):
                hours[h["day"]] = h.get("hours", "")
        stores.append(
            {
                "store_id": str(s.get("storeId", "")),
                "name": s.get("name", ""),
                "city": s.get("city", ""),
                "district": s.get("district", ""),
                "neighborhood": s.get("neighborhood", ""),
                "address": s.get("addressText", "") or s.get("street", ""),
                "phone": s.get("phoneNumber", "") or "",
                "store_type": s.get("storeType", ""),
                "accepts_returns": bool(s.get("returnAccept")),
                "latitude": s.get("lat", ""),
                "longitude": s.get("long", ""),
                "working_hours": hours,
            }
        )
    total_all = len(stores)
    if city:
        folded = _tr_fold(city.strip())
        stores = [s for s in stores if s.get("city") and folded in _tr_fold(s["city"])]
    total = len(stores)
    return {
        "city": city,
        "total": total,
        "count": min(len(stores), limit),
        "cities": sorted(cities),
        "stores": stores[:limit],
        # the live API returns no total; trimmed fixtures may carry one
        "total_all_stores": body.get("total") or total_all,
    }
