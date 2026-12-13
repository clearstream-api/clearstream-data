"""Zero-dependency Greenhouse, Lever & Ashby ATS public job board monitor."""
from __future__ import annotations

import json
import os
import re
import ssl
import urllib.parse
import urllib.request
from typing import Any, Callable, Optional

USER_AGENT = "clearstream-data/1.1.0 (+https://github.com/clearstream-api/clearstream-data)"


def _ssl_context() -> ssl.SSLContext:
    ca = os.environ.get("CURL_CA_BUNDLE") or os.environ.get("SSL_CERT_FILE")
    if ca and os.path.exists(ca):
        return ssl.create_default_context(cafile=ca)
    return ssl.create_default_context()


def parse_ats_target(raw: str) -> tuple[str, str]:
    s = (raw or "").strip()
    if not s:
        raise ValueError("ATS board target is required (e.g. stripe:greenhouse, linear:ashby, netlify:lever)")
    if re.match(r"^https?://", s, re.I):
        u = urllib.parse.urlparse(s)
        host = (u.hostname or "").lower()
        segs = [x for x in u.path.split("/") if x]
        if "greenhouse.io" in host and segs:
            slug = segs[2] if len(segs) >= 3 and segs[0] == "v1" and segs[1] == "boards" else segs[0]
            return ("greenhouse", slug.lower())
        if "lever.co" in host and segs:
            slug = segs[2] if len(segs) >= 3 and segs[0] == "v0" and segs[1] == "postings" else segs[0]
            return ("lever", slug.lower())
        if "ashbyhq.com" in host and segs:
            slug = segs[2] if len(segs) >= 3 and segs[0] == "posting-api" else segs[0]
            return ("ashby", slug.lower())
        raise ValueError(f"Unsupported ATS URL: {raw}")
    if ":" in s:
        a, b = [x.strip().lower() for x in s.split(":", 1)]
        if b in ("greenhouse", "lever", "ashby") and a:
            return (b, a)
        if a in ("greenhouse", "lever", "ashby") and b:
            return (a, b)
        raise ValueError(f"Invalid ATS target '{raw}' — use <slug>:greenhouse|lever|ashby")
    return ("greenhouse", s.lower())


def _default_get_json(url: str, timeout_s: float) -> Any:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "application/json"})
    with urllib.request.urlopen(req, context=_ssl_context(), timeout=timeout_s) as resp:
        return json.loads(resp.read().decode("utf-8"))


def fetch_ats_board(
    target: str,
    keywords: Optional[list[str]] = None,
    remote_only: bool = False,
    limit: int = 10,
    timeout_s: float = 12.0,
    get_json_fn: Optional[Callable[[str, float], Any]] = None,
) -> dict[str, Any]:
    """Fetch and filter open roles from Greenhouse, Lever, or Ashby (zero API key)."""
    provider, slug = parse_ats_target(target)
    if provider == "greenhouse":
        url = f"https://boards-api.greenhouse.io/v1/boards/{urllib.parse.quote(slug)}/jobs"
    elif provider == "lever":
        url = f"https://api.lever.co/v0/postings/{urllib.parse.quote(slug)}?mode=json"
    else:
        url = f"https://api.ashbyhq.com/posting-api/job-board/{urllib.parse.quote(slug)}"

    getter = get_json_fn or _default_get_json
    try:
        payload = getter(url, timeout_s)
    except Exception as exc:
        return {"ok": False, "provider": provider, "company": slug, "error": str(exc), "jobs": []}

    raw_jobs = payload if provider == "lever" and isinstance(payload, list) else (payload.get("jobs") or [] if isinstance(payload, dict) else [])
    normalized: list[dict[str, Any]] = []
    for j in raw_jobs:
        if provider == "greenhouse":
            loc = str((j.get("location") or {}).get("name") or "")
            depts = j.get("departments") or []
            dept = str(depts[0].get("name") or "") if depts and isinstance(depts[0], dict) else ""
            title = str(j.get("title") or "")
            job_url = str(j.get("absolute_url") or "")
            is_remote = bool(re.search(r"\bremote\b", f"{loc} {title}", re.I))
        elif provider == "lever":
            cats = j.get("categories") or {}
            loc = str(cats.get("location") or "")
            dept = str(cats.get("department") or cats.get("team") or "")
            title = str(j.get("text") or "")
            job_url = str(j.get("hostedUrl") or "")
            is_remote = bool(re.search(r"remote", f"{j.get('workplaceType') or ''} {loc}", re.I))
        else:
            loc = str(j.get("location") or "")
            dept = str(j.get("department") or j.get("team") or "")
            title = str(j.get("title") or "")
            job_url = str(j.get("jobUrl") or j.get("applyUrl") or "")
            is_remote = bool(j.get("isRemote")) or bool(re.search(r"\bremote\b", loc, re.I))
        normalized.append({
            "provider": provider,
            "company": slug,
            "title": title,
            "location": loc,
            "department": dept,
            "isRemote": is_remote,
            "url": job_url,
        })

    terms = [k.strip().lower() for k in (keywords or []) if k.strip()]
    matched = [
        job for job in normalized
        if (not remote_only or job["isRemote"])
        and (not terms or any(t in f"{job['title']} {job['department']} {job['location']}".lower() for t in terms))
    ]
    return {
        "ok": True,
        "provider": provider,
        "company": slug,
        "totalJobs": len(normalized),
        "matchedJobs": len(matched),
        "remoteJobs": sum(1 for j in normalized if j["isRemote"]),
        "jobs": matched[:limit] if limit > 0 else matched,
    }
