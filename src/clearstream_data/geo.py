"""Zero-dependency AI Search (GEO), /llms.txt, 6 AI Crawler & Technical SEO Auditor."""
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

AI_BOTS = [
    "GPTBot",
    "OAI-SearchBot",
    "ClaudeBot",
    "PerplexityBot",
    "Google-Extended",
    "Applebot-Extended",
]

_ATTR_RE = re.compile(
    r'([a-zA-Z_:][a-zA-Z0-9_.:-]*)\s*(?:=\s*(?:"([^"]*)"|\'([^\']*)\'|([^\s"\'=<>`]+)))?'
)


def _ssl_context() -> ssl.SSLContext:
    ca = os.environ.get("CURL_CA_BUNDLE") or os.environ.get("SSL_CERT_FILE")
    if ca and os.path.exists(ca):
        return ssl.create_default_context(cafile=ca)
    return ssl.create_default_context()


def _robots_pattern_matches(pattern: str, target_path: str) -> bool:
    end_anchor = pattern.endswith("$")
    p = pattern[:-1] if end_anchor else pattern
    escaped = re.escape(p).replace(r"\*", ".*")
    regex = f"^{escaped}{'$' if end_anchor else ''}"
    return re.match(regex, target_path) is not None


def evaluate_robots_for_bot(robots_text: str, bot_name: str, target_path: str = "/") -> dict[str, Any]:
    """RFC 9309 longest-path robots.txt evaluator; specific agent overrides wildcard '*'."""
    if not robots_text or not robots_text.strip():
        return {"allowed": True, "matchedRule": None, "group": None}

    groups: list[dict[str, Any]] = []
    current: Optional[dict[str, Any]] = None
    saw_rule = False

    for raw_line in robots_text.splitlines():
        line = raw_line.split("#", 1)[0].strip()
        if not line or ":" not in line:
            continue
        key, val = line.split(":", 1)
        key = key.strip().lower()
        val = val.strip()
        if key == "user-agent":
            if current is None or saw_rule:
                current = {"agents": [], "rules": []}
                groups.append(current)
                saw_rule = False
            current["agents"].append(val.lower())
        elif key in ("allow", "disallow") and current is not None:
            saw_rule = True
            current["rules"].append({"type": key, "pattern": val})

    bot_lower = bot_name.lower()
    specific = [g for g in groups if any(a == bot_lower for a in g["agents"])]
    wildcard = [g for g in groups if "*" in g["agents"]]
    chosen = specific if specific else wildcard
    if not chosen:
        return {"allowed": True, "matchedRule": None, "group": None}

    best: Optional[dict[str, Any]] = None
    for g in chosen:
        for r in g["rules"]:
            if not r["pattern"]:
                continue
            if _robots_pattern_matches(r["pattern"], target_path):
                score = len(r["pattern"])
                if (
                    best is None
                    or score > best["score"]
                    or (score == best["score"] and r["type"] == "allow" and best["type"] == "disallow")
                ):
                    best = {**r, "score": score}

    group_label = bot_name if specific else "*"
    if best is None:
        return {"allowed": True, "matchedRule": None, "group": group_label}
    return {
        "allowed": best["type"] == "allow",
        "matchedRule": f"{'Allow' if best['type'] == 'allow' else 'Disallow'}: {best['pattern']}",
        "group": group_label,
    }


def _parse_tag_attrs(tag: str) -> dict[str, str]:
    body = re.sub(r"^<\s*[a-zA-Z0-9_-]+\b", "", tag)
    body = re.sub(r"\s*/?>\s*$", "", body)
    attrs: dict[str, str] = {}
    for m in _ATTR_RE.finditer(body):
        k = m.group(1).lower()
        v = m.group(2) if m.group(2) is not None else (m.group(3) if m.group(3) is not None else (m.group(4) or ""))
        attrs[k] = html_lib.unescape(v.strip())
    return attrs


def _collect_schema_types(node: Any, out: list[str]) -> None:
    if isinstance(node, list):
        for item in node:
            _collect_schema_types(item, out)
    elif isinstance(node, dict):
        t = node.get("@type")
        if isinstance(t, str):
            out.append(t)
        elif isinstance(t, list):
            for x in t:
                if isinstance(x, str):
                    out.append(x)
        if isinstance(node.get("@graph"), list):
            _collect_schema_types(node["@graph"], out)


def parse_html_seo_signals(html_text: str) -> dict[str, Any]:
    """Parses quoted & minified unquoted HTML attributes (Docusaurus/Next.js) + JSON-LD @graph."""
    safe = str(html_text or "")
    t_match = re.search(r"<title\b[^>]*>([\s\S]*?)</title>", safe, re.I)
    title = html_lib.unescape(re.sub(r"\s+", " ", t_match.group(1)).strip()) if t_match else ""

    description = ""
    robots_meta = ""
    og_title = ""
    og_desc = ""
    for m in re.finditer(r"<meta\b[^>]*>", safe, re.I):
        attrs = _parse_tag_attrs(m.group(0))
        name = attrs.get("name", "").lower()
        prop = attrs.get("property", "").lower()
        content = attrs.get("content", "")
        if not description and name == "description" and content:
            description = content
        if not robots_meta and name == "robots" and content:
            robots_meta = content.lower()
        if not og_title and prop == "og:title" and content:
            og_title = content
        if not og_desc and prop == "og:description" and content:
            og_desc = content

    canonical = ""
    for m in re.finditer(r"<link\b[^>]*>", safe, re.I):
        attrs = _parse_tag_attrs(m.group(0))
        rel_tokens = attrs.get("rel", "").lower().split()
        if "canonical" in rel_tokens and attrs.get("href"):
            canonical = attrs["href"]
            break

    h1s = [
        re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", m.group(1))).strip()
        for m in re.finditer(r"<h1\b[^>]*>([\s\S]*?)</h1>", safe, re.I)
    ]

    ld_types: list[str] = []
    for m in re.finditer(r"<script\b([^>]*)>([\s\S]*?)</script>", safe, re.I):
        attrs = _parse_tag_attrs(f"<script {m.group(1)}>")
        if attrs.get("type", "").lower() != "application/ld+json":
            continue
        try:
            _collect_schema_types(json.loads(m.group(2).strip()), ld_types)
        except Exception:
            pass

    return {
        "title": title,
        "titleLength": len(title),
        "description": description,
        "descriptionLength": len(description),
        "canonical": canonical,
        "robotsMeta": robots_meta,
        "isNoindex": bool(re.search(r"\bnoindex\b", robots_meta, re.I)),
        "h1Count": len(h1s),
        "firstH1": h1s[0] if h1s else "",
        "ogTitle": og_title,
        "ogDescription": og_desc,
        "jsonLdTypes": list(dict.fromkeys(ld_types)),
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
            raw = resp.read()
            text = raw.decode("utf-8", errors="replace")
            ct = (resp.headers.get("Content-Type") or "").lower()
            return {"ok": 200 <= resp.status < 300, "status": resp.status, "contentType": ct, "text": text, "bytes": len(raw), "finalUrl": resp.geturl()}
    except urllib.error.HTTPError as err:
        raw = err.read() if hasattr(err, "read") else b""
        return {"ok": False, "status": err.code, "contentType": (err.headers.get("Content-Type") or "").lower() if err.headers else "", "text": raw.decode("utf-8", errors="replace"), "bytes": len(raw), "finalUrl": url}
    except Exception as exc:
        return {"ok": False, "status": 0, "contentType": "", "text": "", "bytes": 0, "finalUrl": url, "error": str(exc)}


def audit_url(
    raw_url: str,
    timeout_s: float = 12.0,
    fetch_fn: Optional[Callable[[str, str, float], dict[str, Any]]] = None,
) -> dict[str, Any]:
    """Audits any public URL for 6 AI crawlers, /llms.txt, /sitemap.xml, JSON-LD & technical SEO."""
    normalized = raw_url.strip()
    if not re.match(r"^https?://", normalized, re.I):
        normalized = f"https://{normalized}"
    parsed = urllib.parse.urlsplit(normalized)
    origin = f"{parsed.scheme}://{parsed.netloc}"
    target_path = parsed.path or "/"
    fetcher = fetch_fn or _default_fetch

    tasks = [
        (normalized, "text/html,application/xhtml+xml;q=0.9,*/*;q=0.5"),
        (f"{origin}/robots.txt", "text/plain,*/*;q=0.5"),
        (f"{origin}/llms.txt", "text/markdown,text/plain,*/*;q=0.5"),
        (f"{origin}/llms-full.txt", "text/markdown,text/plain,*/*;q=0.5"),
        (f"{origin}/sitemap.xml", "application/xml,text/xml,*/*;q=0.5"),
    ]
    with concurrent.futures.ThreadPoolExecutor(max_workers=5) as ex:
        futs = [ex.submit(fetcher, u, acc, timeout_s) for u, acc in tasks]
        page_res, robots_res, llms_res, llms_full_res, sitemap_res = [f.result() for f in futs]

    if not page_res.get("status"):
        return {
            "url": normalized,
            "finalUrl": page_res.get("finalUrl", normalized),
            "httpStatus": 0,
            "score": 0,
            "grade": "ERR",
            "allowedAiBots": 0,
            "blockedAiBots": [],
            "issues": [f"Network error fetching page: {page_res.get('error', 'request failed')}"],
            "passes": [],
            "bots": {},
            "domainFiles": {},
            "seo": parse_html_seo_signals(""),
        }

    def is_text_like(r: dict[str, Any]) -> bool:
        return bool(r["ok"] and r["bytes"] > 0 and "text/html" not in r["contentType"] and not re.match(r"^\s*<!doctype html", r["text"][:120], re.I))

    def is_xml_or_text(r: dict[str, Any]) -> bool:
        return bool(r["ok"] and r["bytes"] > 0 and "text/html" not in r["contentType"])

    robots_exists = is_text_like(robots_res)
    robots_text = robots_res["text"] if robots_exists else ""
    bots = {b: evaluate_robots_for_bot(robots_text, b, target_path) for b in AI_BOTS}
    llms_txt = {"exists": is_text_like(llms_res), "status": llms_res["status"], "bytes": llms_res["bytes"] if is_text_like(llms_res) else 0}
    llms_full = {"exists": is_text_like(llms_full_res), "status": llms_full_res["status"], "bytes": llms_full_res["bytes"] if is_text_like(llms_full_res) else 0}
    sitemap = {"exists": is_xml_or_text(sitemap_res), "status": sitemap_res["status"], "bytes": sitemap_res["bytes"] if is_xml_or_text(sitemap_res) else 0}
    seo = parse_html_seo_signals(page_res["text"])

    score = 0
    passes: list[str] = []
    issues: list[str] = []

    if 200 <= page_res["status"] < 300:
        score += 15
        passes.append(f"HTTP {page_res['status']}")
    else:
        issues.append(f"Page returned HTTP {page_res['status']}")

    if seo["title"] and 10 <= seo["titleLength"] <= 70:
        score += 10
        passes.append(f"Title present ({seo['titleLength']} chars)")
    elif seo["title"]:
        score += 5
        issues.append(f"Title length suboptimal ({seo['titleLength']} chars; aim for 10-70)")
    else:
        issues.append("Missing <title> tag")

    if seo["description"] and 50 <= seo["descriptionLength"] <= 170:
        score += 10
        passes.append(f"Meta description ({seo['descriptionLength']} chars)")
    elif seo["description"]:
        score += 5
        issues.append(f"Meta description length suboptimal ({seo['descriptionLength']} chars; aim for 50-170)")
    else:
        issues.append("Missing meta description")

    if seo["canonical"]:
        score += 8
        passes.append("Canonical URL set")
    else:
        issues.append('Missing rel="canonical" link')

    if seo["h1Count"] == 1:
        score += 7
        passes.append("Single H1 heading")
    elif seo["h1Count"] > 1:
        score += 4
        issues.append(f"Multiple H1 tags ({seo['h1Count']})")
    else:
        issues.append("Missing H1 heading")

    if seo["jsonLdTypes"]:
        score += 10
        passes.append("JSON-LD: " + ", ".join(seo["jsonLdTypes"][:5]))
    else:
        issues.append("No valid JSON-LD structured data")

    if seo["ogTitle"] and seo["ogDescription"]:
        score += 5
        passes.append("Open Graph complete")
    else:
        issues.append("Incomplete Open Graph tags")

    if seo["isNoindex"]:
        score = max(0, score - 25)
        issues.append("CRITICAL: meta robots noindex")

    allowed_cnt = sum(1 for b in bots.values() if b["allowed"])
    blocked = [name for name, b in bots.items() if not b["allowed"]]
    score += round((allowed_cnt / len(AI_BOTS)) * 18)
    if not blocked:
        passes.append("All 6/6 AI crawlers allowed")
    else:
        issues.append(f"Blocked AI crawlers ({len(blocked)}/6): {', '.join(blocked)}")

    if llms_txt["exists"]:
        score += 10
        passes.append(f"/llms.txt live ({llms_txt['bytes']}B)")
    else:
        issues.append("Missing /llms.txt")

    if sitemap["exists"]:
        score += 5
        passes.append(f"/sitemap.xml live ({sitemap['bytes']}B)")
    else:
        issues.append("Missing /sitemap.xml")

    if llms_full["exists"]:
        score += 2
        passes.append(f"/llms-full.txt live ({llms_full['bytes']}B)")

    score = min(100, max(0, score))
    grade = "A+" if score >= 95 else "A" if score >= 88 else "B" if score >= 80 else "C" if score >= 70 else "D" if score >= 60 else "F"
    return {
        "url": normalized,
        "finalUrl": page_res["finalUrl"],
        "httpStatus": page_res["status"],
        "score": score,
        "grade": grade,
        "allowedAiBots": allowed_cnt,
        "blockedAiBots": blocked,
        "passes": passes,
        "issues": issues,
        "bots": bots,
        "domainFiles": {
            "robotsTxt": {"exists": robots_exists, "status": robots_res["status"]},
            "llmsTxt": llms_txt,
            "llmsFullTxt": llms_full,
            "sitemap": sitemap,
        },
        "seo": seo,
    }
