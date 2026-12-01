"""HTTP layer for gratis_mcp — Gratis (gratis.com), Türkiye's #1
personal-care & cosmetics retail chain (800+ stores in 81 provinces,
founded 2009).

The storefront is a Next.js app backed by a public Retter.io backend
(api.gratis.retter.io, project 1oakekr4e). All catalogue data comes from
that backend's CALL endpoints — no login, no API key, plain HTTP 200
(verified live 2026-12-01):

- Search:        GET /CALL/Search/search
- Product:       GET /CALL/Product/getProductDetail/<id>
- Reviews:       GET /CALL/Product/getReviews/<id>
- Similar:       GET /CALL/Product/getSimilarProducts/<id>
- Categories:    GET /CALL/Search/getCategoryTree
- Brands:        GET /CALL/Search/getBrands
- Stores:        GET /CALL/StoreManager/getStores/default

GET calls that carry an input object follow the Retter SDK convention
(found by reading the site's own JS bundle): the input JSON is sorted
by key, JSON-stringified, base64-encoded and sent as the `data` query
param with `__isbase64=true` (plus `__culture=tr-TR` and
`__platform=WEB`). A plain `?query=<json>` does NOT work — the server
validates the raw query string against the SearchInput model and
rejects it. Requests are kept gentle (one at a time, ~0.5s apart) and
read-only. Prices come back as integer kuruş (1/100 TRY).
"""
from __future__ import annotations

import base64
import json
import os
import time
from urllib.parse import urlencode

import httpx

API_BASE = "https://api.gratis.retter.io/1oakekr4e"
SITE_BASE = "https://www.gratis.com"
TIMEOUT = 60.0
MIN_INTERVAL = 0.5  # seconds between requests — be polite

_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/131.0 Safari/537.36"
    ),
    "Accept": "application/json",
    "Accept-Language": "tr-TR,tr;q=0.9,en;q=0.8",
    "client-version": "4.13.1",
    "Referer": "https://www.gratis.com/",
}
_last_fetch = 0.0

# httpx's env-proxy parsing chokes on this VM's NO_PROXY entries
# ("[::1]" -> InvalidURL "Invalid port: ':1]'"), so the proxy is
# read explicitly and trust_env is off. On a machine without proxy
# variables this is just a direct connection.
_PROXY = (
    os.environ.get("HTTPS_PROXY") or os.environ.get("https_proxy")
    or os.environ.get("HTTP_PROXY") or os.environ.get("http_proxy")
    or None
)

# TLS trust: the egress proxy MITMs with its own CA, which lives in
# the system bundle (/etc/ssl/certs/ca-certificates.crt) but NOT in
# httpx's bundled certifi store — certifi-only verification fails
# with CERTIFICATE_VERIFY_FAILED from this VM. Prefer an explicit
# CA-bundle env var, then the system bundle, then certifi default.
_VERIFY: str | bool = (
    os.environ.get("SSL_CERT_FILE")
    or os.environ.get("CURL_CA_BUNDLE")
    or os.environ.get("REQUESTS_CA_BUNDLE")
    or (
        "/etc/ssl/certs/ca-certificates.crt"
        if os.path.exists("/etc/ssl/certs/ca-certificates.crt")
        else True
    )
)


def _http_get(url: str, timeout: float = TIMEOUT) -> httpx.Response:
    return httpx.get(url, headers=_HEADERS, timeout=timeout,
                     follow_redirects=True, trust_env=False,
                     proxy=_PROXY, verify=_VERIFY)


class GratisError(RuntimeError):
    pass


def _sorted(obj):
    """Recursively sort dict keys (Retter SDK sorts before encoding)."""
    if isinstance(obj, dict):
        return {k: _sorted(obj[k]) for k in sorted(obj)}
    if isinstance(obj, list):
        return [_sorted(v) for v in obj]
    return obj


def _encode_data(obj: dict) -> str:
    raw = json.dumps(_sorted(obj), separators=(",", ":"), ensure_ascii=False)
    return base64.b64encode(raw.encode("utf-8")).decode("ascii")


def _get_json(path: str, params: dict | None = None, data_obj: dict | None = None) -> dict:
    """GET one CALL endpoint, return the parsed JSON object.

    params: plain query params. data_obj: input object, sent Retter-style
    as base64 `data` + `__isbase64=true`. Retries once on a transport
    error; a JSON error body ({"message": ...}) raises GratisError.
    """
    global _last_fetch
    wait = MIN_INTERVAL - (time.monotonic() - _last_fetch)
    if wait > 0:
        time.sleep(wait)
    query: dict[str, str] = {"__culture": "tr-TR", "__platform": "WEB"}
    if params:
        query.update(params)
    if data_obj is not None:
        query["data"] = _encode_data(data_obj)
        query["__isbase64"] = "true"
    url = f"{API_BASE}{path}?{urlencode(query)}"
    last_exc: Exception | None = None
    for _ in range(2):
        try:
            resp = _http_get(url)
        except Exception as e:  # noqa: BLE001 — transport failure, retry once
            last_exc = e
            time.sleep(1.0)
            continue
        _last_fetch = time.monotonic()
        if resp.status_code == 429:
            raise GratisError(
                "api.gratis.retter.io rate-limited the request (HTTP 429) — try again later"
            )
        if resp.status_code != 200:
            raise GratisError(f"unexpected HTTP {resp.status_code} fetching {url}")
        try:
            body = resp.json()
        except ValueError as e:
            raise GratisError(f"non-JSON response from {url}") from e
        if isinstance(body, dict) and "message" in body and "data" not in body:
            raise GratisError(f"gratis API error: {body['message']}")
        if not isinstance(body, dict):
            # some endpoints (similar products) return a bare list
            return {"items": body}
        return body
    raise GratisError(f"network error fetching {url}: {last_exc}")


def search_products(query: str, page: int = 1, size: int = 24,
                    filters: list | None = None, in_stock: bool = False) -> dict:
    """Search the catalogue.

    query: Turkish search term, e.g. "şampuan". page: 1-based (24 per
    page). filters: e.g. [{"filterId": "categories", "filterValues":
    ["502"]}] or [{"filterId": "brand", "filterValues": ["60148"]}].
    Returns {"data": [...], "itemCount": N, "from": ..., "size": ...}.
    A nonsense query returns itemCount 0 (no fallback products).
    """
    start = max(0, (page - 1) * size)
    q: dict = {"searchTerm": query, "from": start, "size": size,
               "inStock": in_stock}
    if filters:
        q["filters"] = filters
    return _get_json("/CALL/Search/search", data_obj={"query": q})


def category_products(category_id: str, page: int = 1, size: int = 24) -> dict:
    """Products of one category (id from gratis_list_categories)."""
    return search_products(
        "", page=page, size=size,
        filters=[{"filterId": "categories", "filterValues": [str(category_id)]}],
    )


def product_detail(product_id: str) -> dict:
    """Full detail of one product (id from a search — numeric string)."""
    pid = str(product_id).strip()
    if not pid.isdigit():
        raise GratisError(
            "product_id must be the numeric Gratis product id "
            "(find one with gratis_search_products first)"
        )
    return _get_json(f"/CALL/Product/getProductDetail/{pid}")


def product_reviews(product_id: str) -> dict:
    """Review summary + review list of one product."""
    pid = str(product_id).strip()
    if not pid.isdigit():
        raise GratisError(
            "product_id must be the numeric Gratis product id "
            "(find one with gratis_search_products first)"
        )
    return _get_json(f"/CALL/Product/getReviews/{pid}")


def similar_products(product_id: str) -> dict:
    """Products similar to one product (same assortment family)."""
    pid = str(product_id).strip()
    if not pid.isdigit():
        raise GratisError(
            "product_id must be the numeric Gratis product id "
            "(find one with gratis_search_products first)"
        )
    return _get_json(f"/CALL/Product/getSimilarProducts/{pid}")


def category_tree() -> dict:
    """The full nested category tree (14 top-level departments)."""
    return _get_json("/CALL/Search/getCategoryTree")


def brands() -> dict:
    """All brands (name + id)."""
    return _get_json("/CALL/Search/getBrands")


def stores() -> dict:
    """All stores (926 across Türkiye). _cb is the site's own 5-minute
    cache-buster, copied from the storefront JS."""
    cb = str(int(time.time() // 300))
    return _get_json("/CALL/StoreManager/getStores/default", params={"_cb": cb})


def fetch_home_html() -> str:
    """Homepage HTML (health probe)."""
    global _last_fetch
    wait = MIN_INTERVAL - (time.monotonic() - _last_fetch)
    if wait > 0:
        time.sleep(wait)
    try:
        resp = _http_get(SITE_BASE + "/")
    except Exception as e:
        raise GratisError(f"network error fetching {SITE_BASE}/: {e}") from e
    finally:
        _last_fetch = time.monotonic()
    if resp.status_code != 200:
        raise GratisError(f"unexpected HTTP {resp.status_code} fetching {SITE_BASE}/")
    return resp.text


def health_check() -> dict:
    """One polite probe of the source API (one search).

    The API host (api.gratis.retter.io) is the server's only data
    source and answers plain httpx; the storefront homepage
    (www.gratis.com) 403s httpx's TLS fingerprint while answering
    curl — so health is judged on the API, not the homepage.
    Returns {"status": "ok"|"blocked"|"error", "http_status": int|None,
    "url": ..., "detail": ...}. Used by the `gratis_health` tool.
    """
    url = API_BASE + "/CALL/Search/search"
    try:
        search_products("şampuan", page=1, size=1)
    except GratisError as e:
        msg = str(e)
        if "429" in msg:
            return {"status": "blocked", "http_status": 429, "url": url, "detail": msg}
        return {"status": "error", "http_status": None, "url": url, "detail": msg}
    return {"status": "ok", "http_status": 200, "url": url}
