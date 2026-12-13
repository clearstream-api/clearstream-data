"""Zero-dependency Email DNS & DMARC/SPF/MX/MTA-STS/BIMI deliverability auditor (DoH)."""
from __future__ import annotations

import json
import os
import re
import ssl
import urllib.parse
import urllib.request
from typing import Any, Callable, Optional

DOH_ENDPOINTS = (
    "https://cloudflare-dns.com/dns-query",
    "https://dns.google/resolve",
)

MAIL_PROVIDERS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("Google Workspace", re.compile(r"(google\.com|googlemail\.com)$", re.I)),
    ("Microsoft 365", re.compile(r"(protection\.outlook\.com|mail\.eo\.outlook\.com)$", re.I)),
    ("Proofpoint", re.compile(r"(pphosted\.com|ppe-hosted\.com)$", re.I)),
    ("Mimecast", re.compile(r"mimecast\.com$", re.I)),
    ("Proton Mail", re.compile(r"(protonmail\.ch|proton\.me)$", re.I)),
    ("Fastmail", re.compile(r"messagingengine\.com$", re.I)),
    ("Zoho Mail", re.compile(r"(zoho\.com|zohomail\.com)$", re.I)),
    ("Amazon SES", re.compile(r"amazonses\.com$", re.I)),
    ("SendGrid", re.compile(r"sendgrid\.net$", re.I)),
    ("Mailgun", re.compile(r"mailgun\.org$", re.I)),
    ("Postmark", re.compile(r"postmarkapp\.com$", re.I)),
    ("Cloudflare Email Routing", re.compile(r"mx\.cloudflare\.net$", re.I)),
)

DISPOSABLE_DOMAINS = frozenset({
    "mailinator.com",
    "guerrillamail.com",
    "10minutemail.com",
    "tempmail.com",
    "yopmail.com",
    "trashmail.com",
    "sharklasers.com",
    "throwawaymail.com",
})


def _ssl_context() -> ssl.SSLContext:
    ca = os.environ.get("CURL_CA_BUNDLE") or os.environ.get("SSL_CERT_FILE")
    if ca and os.path.exists(ca):
        return ssl.create_default_context(cafile=ca)
    return ssl.create_default_context()


def extract_domain(target: str) -> str:
    raw = (target or "").strip()
    if not raw:
        raise ValueError("Domain or email address is required")
    if "@" in raw and not raw.lower().startswith(("http://", "https://")):
        raw = raw.rsplit("@", 1)[1]
    raw = re.sub(r"^https?://", "", raw, flags=re.I).split("/", 1)[0].split(":", 1)[0].strip(".").lower()
    if not raw or "." not in raw or not re.match(r"^[a-z0-9.-]+$", raw):
        raise ValueError(f"Invalid domain or email: {target}")
    return raw


def _default_doh_query(name: str, rtype: str, timeout_s: float = 8.0) -> list[str]:
    qs = urllib.parse.urlencode({"name": name, "type": rtype})
    last_err: Optional[Exception] = None
    for base in DOH_ENDPOINTS:
        try:
            req = urllib.request.Request(
                f"{base}?{qs}",
                headers={"Accept": "application/dns-json", "User-Agent": "clearstream-data/1.1.0"},
            )
            with urllib.request.urlopen(req, context=_ssl_context(), timeout=timeout_s) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            answers = data.get("Answer") or []
            return [str(a.get("data", "")).strip() for a in answers if a.get("data")]
        except Exception as exc:
            last_err = exc
    if last_err is not None:
        return []
    return []


def _unquote_txt(raw: str) -> str:
    parts = re.findall(r'"([^"]*)"', raw)
    return "".join(parts) if parts else raw.strip('"')


def audit_email_dns(
    target: str,
    timeout_s: float = 8.0,
    query_fn: Optional[Callable[[str, str, float], list[str]]] = None,
) -> dict[str, Any]:
    """Audit MX, SPF (RFC 7208 lookup count), DMARC, MTA-STS, and BIMI via zero-dep DoH."""
    domain = extract_domain(target)
    q = query_fn or _default_doh_query

    mx_raw = q(domain, "MX", timeout_s)
    txt_root = [_unquote_txt(x) for x in q(domain, "TXT", timeout_s)]
    txt_dmarc = [_unquote_txt(x) for x in q(f"_dmarc.{domain}", "TXT", timeout_s)]
    txt_mta = [_unquote_txt(x) for x in q(f"_mta-sts.{domain}", "TXT", timeout_s)]
    txt_bimi = [_unquote_txt(x) for x in q(f"default._bimi.{domain}", "TXT", timeout_s)]

    mx_pairs: list[tuple[int, str]] = []
    for entry in mx_raw:
        m = re.match(r"^\s*(\d+)\s+(\S+)\s*$", entry)
        if m:
            mx_pairs.append((int(m.group(1)), m.group(2).rstrip(".").lower()))
        elif entry.strip():
            mx_pairs.append((10, entry.strip().rstrip(".").lower()))
    mx_pairs.sort(key=lambda x: x[0])
    mx_hosts = [h for _, h in mx_pairs]

    providers = [name for name, pat in MAIL_PROVIDERS if any(pat.search(h) for h in mx_hosts)]
    if mx_hosts and not providers:
        providers = ["Custom / Self-Hosted"]

    spf_rec = next((t for t in txt_root if re.match(r"^v=spf1\b", t, re.I)), None)
    spf_lookups = 0
    spf_all = None
    if spf_rec:
        tokens = spf_rec.split()
        for tok in tokens:
            if re.match(r"^[+\-~?]?(include:|a(?::|/|$)|mx(?::|/|$)|ptr(?::|$)|exists:|redirect=)", tok, re.I):
                spf_lookups += 1
            if re.match(r"^[+\-~?]?all$", tok, re.I):
                spf_all = tok.lower()

    dmarc_rec = next((t for t in txt_dmarc if re.match(r"^v=DMARC1\b", t, re.I)), None)
    dmarc_policy = None
    dmarc_rua = False
    if dmarc_rec:
        mp = re.search(r"\bp=(reject|quarantine|none)\b", dmarc_rec, re.I)
        dmarc_policy = mp.group(1).lower() if mp else "none"
        dmarc_rua = bool(re.search(r"\brua=mailto:", dmarc_rec, re.I))

    has_mta_sts = any(re.match(r"^v=STSv1\b", t, re.I) for t in txt_mta)
    has_bimi = any(re.match(r"^v=BIMI1\b", t, re.I) for t in txt_bimi)
    is_disposable = domain in DISPOSABLE_DOMAINS

    warnings: list[str] = []
    score = 0
    if mx_hosts:
        score += 25
    else:
        warnings.append("No MX records found — domain cannot receive email")

    if spf_rec:
        score += 25
        if spf_all == "+all":
            score -= 20
            warnings.append("SPF uses +all (open spoofing vulnerability)")
        elif spf_all not in ("-all", "~all"):
            score -= 5
            warnings.append("SPF lacks strict -all or ~all qualifier")
        if spf_lookups > 10:
            score -= 10
            warnings.append(f"SPF exceeds RFC 7208 10-lookup limit (~{spf_lookups} lookups)")
    else:
        warnings.append("Missing SPF TXT record (v=spf1)")

    if dmarc_rec:
        score += 35 if dmarc_policy == "reject" else (30 if dmarc_policy == "quarantine" else 15)
        if dmarc_policy == "none":
            warnings.append("DMARC policy is p=none (monitoring only, not enforcing)")
        if not dmarc_rua:
            score -= 5
            warnings.append("DMARC lacks aggregate reporting address (rua=mailto:...)")
    else:
        warnings.append("Missing DMARC TXT record (_dmarc)")

    if has_mta_sts:
        score += 10
    else:
        warnings.append("No MTA-STS TXT record (_mta-sts) for enforced TLS transport")

    if has_bimi:
        score += 5

    if is_disposable:
        score = min(score, 10)
        warnings.append("Disposable / temporary email domain detected")

    score = max(0, min(100, score))
    grade = "A+" if score >= 95 else ("A" if score >= 90 else ("B" if score >= 80 else ("C" if score >= 70 else ("D" if score >= 60 else "F"))))

    return {
        "ok": True,
        "domain": domain,
        "score": score,
        "grade": grade,
        "providers": providers,
        "mxHosts": [{"priority": p, "exchange": h} for p, h in mx_pairs],
        "spf": {"present": bool(spf_rec), "record": spf_rec, "allMechanism": spf_all, "estimatedLookups": spf_lookups},
        "dmarc": {"present": bool(dmarc_rec), "record": dmarc_rec, "policy": dmarc_policy, "hasRua": dmarc_rua},
        "mtaSts": has_mta_sts,
        "bimi": has_bimi,
        "isDisposable": is_disposable,
        "warnings": warnings,
    }
