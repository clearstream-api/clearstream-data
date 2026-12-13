"""Zero-dependency Shopify Storefront Theme, App Stack & Best-Seller Inspector."""
from __future__ import annotations

import concurrent.futures
import html as html_lib
import json
import os
import re
import ssl
import urllib.error
import urllib.parse
import urllib.request
from typing import Any, Callable, Optional

APP_SIGNATURES: list[tuple[str, str, list[re.Pattern[str]]]] = [
    ("Klaviyo", "Email & SMS", [re.compile(r"klaviyo\.com", re.I), re.compile(r"_learnq", re.I)]),
    ("Attentive", "Email & SMS", [re.compile(r"attn\.tv", re.I), re.compile(r"attentivemobile", re.I)]),
    ("Postscript", "Email & SMS", [re.compile(r"postscript\.io", re.I)]),
    ("Omnisend", "Email & SMS", [re.compile(r"omnisend\.com", re.I)]),
    ("Yotpo", "Reviews & Loyalty", [re.compile(r"yotpo\.com", re.I)]),
    ("Judge.me", "Reviews & Loyalty", [re.compile(r"judge\.me", re.I), re.compile(r"judgeme", re.I)]),
    ("Okendo", "Reviews & Loyalty", [re.compile(r"okendo\.io", re.I)]),
    ("Loox", "Reviews & Loyalty", [re.compile(r"loox\.io", re.I)]),
    ("Stamped.io", "Reviews & Loyalty", [re.compile(r"stamped\.io", re.I)]),
    ("Smile.io", "Reviews & Loyalty", [re.compile(r"smile\.io", re.I)]),
    ("Recharge", "Subscriptions", [re.compile(r"rechargecdn\.com", re.I), re.compile(r"rechargepayments", re.I)]),
    ("Skio", "Subscriptions", [re.compile(r"skio\.com", re.I)]),
    ("Gorgias", "Support", [re.compile(r"gorgias\.(chat|io)", re.I)]),
    ("Zendesk", "Support", [re.compile(r"zdassets\.com", re.I), re.compile(r"zendesk\.com", re.I)]),
    ("Rebuy", "Upsell & Cart", [re.compile(r"rebuyengine\.com", re.I)]),
    ("Shogun", "Page Builder", [re.compile(r"getshogun\.com", re.I)]),
    ("Meta Pixel", "Ad Pixels", [re.compile(r"connect\.facebook\.net", re.I), re.compile(r"fbq\(", re.I)]),
    ("TikTok Pixel", "Ad Pixels", [re.compile(r"analytics\.tiktok\.com", re.I), re.compile(r"ttq\.", re.I)]),
    ("Google Analytics 4", "Analytics", [re.compile(r"googletagmanager\.com/gtag", re.I), re.compile(r"G-[A-Z0-9]{6,}")]),
    ("Google Tag Manager", "Analytics", [re.compile(r"googletagmanager\.com/gtm\.js", re.I), re.compile(r"GTM-[A-Z0-9]+")]),
    ("Triple Whale", "Analytics", [re.compile(r"triplewhale\.com", re.I), re.compile(r"api\.config-security\.com", re.I)]),
    ("Hotjar", "Analytics", [re.compile(r"static\.hotjar\.com", re.I)]),
    ("Microsoft Clarity", "Analytics", [re.compile(r"clarity\.ms", re.I)]),
    ("Pinterest Tag", "Ad Pixels", [re.compile(r"ct\.pinterest\.com", re.I), re.compile(r"pintrk\(", re.I)]),
    ("Snap Pixel", "Ad Pixels", [re.compile(r"sc-static\.net/scevent", re.I)]),
    ("Shop Pay", "Checkout", [re.compile(r"shop\.app", re.I), re.compile(r"shopify-payment-button", re.I)]),
]


def _ssl_context() -> ssl.SSLContext:
    ca = os.environ.get("CURL_CA_BUNDLE") or os.environ.get("SSL_CERT_FILE")
    if ca and os.path.exists(ca):
        return ssl.create_default_context(cafile=ca)
    return ssl.create_default_context()


def normalize_store_origin(raw_url: str) -> str:
    s = str(raw_url or "").strip()
    if not s:
        raise ValueError("Store URL is required")
    if not re.match(r"^https?://", s, re.I):
        s = f"https://{s}"
    u = urllib.parse.urlsplit(s)
    if not u.netloc:
        raise ValueError(f"Invalid store URL: {raw_url}")
    return f"{u.scheme}://{u.netloc}"


def detect_shopify_signals(html_text: str) -> dict[str, Any]:
    safe = str(html_text or "")
    is_shopify = bool(
        re.search(r"cdn\.shopify\.com|Shopify\.theme\b|Shopify\.shop\b|myshopify\.com", safe, re.I)
    )
    shop_m = re.search(r'Shopify\.shop\s*=\s*["\']([^"\']+)["\']', safe, re.I)
    theme_m = re.search(r'Shopify\.theme\s*=\s*\{[^}]*?["\']?name["\']?\s*:\s*["\']([^"\']+)["\']', safe, re.I)
    cur_m = re.search(r'Shopify\.currency\s*=\s*\{[^}]*?["\']?active["\']?\s*:\s*["\']([A-Z]{3})["\']', safe, re.I)
    title_m = re.search(r"<title\b[^>]*>([\s\S]*?)</title>", safe, re.I)

    apps = [
        {"name": name, "category": cat}
        for name, cat, pats in APP_SIGNATURES
        if any(p.search(safe) for p in pats)
    ]
    return {
        "isShopify": is_shopify,
        "storeTitle": html_lib.unescape(re.sub(r"\s+", " ", title_m.group(1)).strip()) if title_m else "",
        "myshopifyDomain": shop_m.group(1) if shop_m else None,
        "themeName": theme_m.group(1) if theme_m else None,
        "currency": cur_m.group(1) if cur_m else None,
        "detectedApps": apps,
    }


def summarize_products(raw_products: list[dict[str, Any]]) -> dict[str, Any]:
    items = []
    prices: list[float] = []
    discounted = 0
    in_stock = 0

    for p in raw_products or []:
        variants = p.get("variants") if isinstance(p.get("variants"), list) else []
        first = variants[0] if variants else {}
        try:
            price = float(first.get("price"))
        except (TypeError, ValueError):
            price = None
        try:
            compare_at = float(first.get("compare_at_price"))
        except (TypeError, ValueError):
            compare_at = None
        valid_compare = compare_at if (price is not None and compare_at is not None and compare_at > price) else None
        disc_pct = round(((valid_compare - price) / valid_compare) * 100) if (valid_compare and price is not None) else 0
        available = any(v.get("available") is True for v in variants if isinstance(v, dict))

        if price is not None:
            prices.append(price)
        if disc_pct > 0:
            discounted += 1
        if available:
            in_stock += 1

        items.append({
            "id": p.get("id"),
            "title": str(p.get("title") or "").strip(),
            "handle": str(p.get("handle") or "").strip(),
            "vendor": str(p.get("vendor") or "").strip(),
            "productType": str(p.get("product_type") or "").strip(),
            "price": price,
            "compareAtPrice": valid_compare,
            "discountPct": disc_pct,
            "available": available,
            "variantCount": len(variants),
        })

    return {
        "sampledCount": len(items),
        "inStockCount": in_stock,
        "discountedCount": discounted,
        "priceRange": {
            "min": min(prices) if prices else None,
            "max": max(prices) if prices else None,
            "avg": round(sum(prices) / len(prices), 2) if prices else None,
        },
        "products": items,
    }


def _default_fetch(url: str, accept: str, timeout_s: float) -> dict[str, Any]:
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": "clearstream-data/1.0 (+https://github.com/clearstream-api/clearstream-data)",
            "Accept": accept,
        },
    )
    try:
        with urllib.request.urlopen(req, context=_ssl_context(), timeout=timeout_s) as resp:
            text = resp.read().decode("utf-8", errors="replace")
            return {"ok": 200 <= resp.status < 300, "status": resp.status, "text": text, "finalUrl": resp.geturl()}
    except urllib.error.HTTPError as err:
        return {"ok": False, "status": err.code, "text": "", "finalUrl": url}
    except Exception as exc:
        return {"ok": False, "status": 0, "text": "", "finalUrl": url, "error": str(exc)}


def spy_shopify_store(
    raw_url: str,
    limit: int = 10,
    timeout_s: float = 12.0,
    fetch_fn: Optional[Callable[[str, str, float], dict[str, Any]]] = None,
) -> dict[str, Any]:
    origin = normalize_store_origin(raw_url)
    limit = max(1, min(50, int(limit)))
    fetcher = fetch_fn or _default_fetch

    tasks = [
        (f"{origin}/", "text/html,application/xhtml+xml;q=0.9,*/*;q=0.5"),
        (f"{origin}/collections/all/products.json?sort_by=best-selling&limit={limit}", "application/json,*/*;q=0.5"),
        (f"{origin}/products.json?limit={limit}", "application/json,*/*;q=0.5"),
    ]
    with concurrent.futures.ThreadPoolExecutor(max_workers=3) as ex:
        home_res, best_res, prod_res = [f.result() for f in [ex.submit(fetcher, u, acc, timeout_s) for u, acc in tasks]]

    if not home_res["status"] and not best_res["status"] and not prod_res["status"]:
        return {
            "ok": False,
            "origin": origin,
            "httpStatus": 0,
            "error": home_res.get("error") or prod_res.get("error") or "Network request failed",
            "isShopify": False,
            "storeTitle": "",
            "myshopifyDomain": None,
            "themeName": None,
            "currency": None,
            "detectedApps": [],
            "catalog": summarize_products([]),
        }

    signals = detect_shopify_signals(home_res["text"])
    products: list[dict[str, Any]] = []
    source = None
    for label, res in (("collections/all (best-selling)", best_res), ("products.json", prod_res)):
        if res["ok"] and res["text"].lstrip().startswith("{"):
            try:
                parsed = json.loads(res["text"])
                if isinstance(parsed.get("products"), list) and parsed["products"]:
                    products = parsed["products"]
                    source = label
                    break
            except Exception:
                pass

    return {
        "ok": True,
        "origin": origin,
        "finalUrl": home_res["finalUrl"],
        "httpStatus": home_res["status"],
        "isShopify": signals["isShopify"] or bool(products),
        "storeTitle": signals["storeTitle"],
        "myshopifyDomain": signals["myshopifyDomain"],
        "themeName": signals["themeName"],
        "currency": signals["currency"],
        "detectedApps": signals["detectedApps"],
        "productSource": source,
        "catalog": summarize_products(products),
    }
