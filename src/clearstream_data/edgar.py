"""Zero-dependency single-ticker SEC EDGAR recent filings lookup (official data.sec.gov)."""
from __future__ import annotations

import json
import os
import ssl
import urllib.error
import urllib.request
from typing import Any, Callable, Optional

SEC_USER_AGENT = os.environ.get("SEC_USER_AGENT") or "ClearstreamDataCLI/1.0 (contact@clearstream.api)"


def _ssl_context() -> ssl.SSLContext:
    ca = os.environ.get("CURL_CA_BUNDLE") or os.environ.get("SSL_CERT_FILE")
    if ca and os.path.exists(ca):
        return ssl.create_default_context(cafile=ca)
    return ssl.create_default_context()


def _default_get_json(url: str, timeout_s: float) -> dict[str, Any]:
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": SEC_USER_AGENT,
            "Accept": "application/json",
        },
    )
    with urllib.request.urlopen(req, context=_ssl_context(), timeout=timeout_s) as resp:
        return json.loads(resp.read().decode("utf-8"))


def lookup_sec_filings(
    ticker_or_cik: str,
    forms: Optional[list[str]] = None,
    limit: int = 10,
    timeout_s: float = 15.0,
    get_json_fn: Optional[Callable[[str, float], dict[str, Any]]] = None,
) -> dict[str, Any]:
    """Looks up recent SEC EDGAR 10-K, 10-Q, 8-K, and Form 4 filings for a single ticker or CIK."""
    query = str(ticker_or_cik or "").strip().upper()
    if not query:
        raise ValueError("Ticker symbol or CIK is required")
    getter = get_json_fn or _default_get_json
    allowed_forms = {f.upper() for f in (forms or ["10-K", "10-Q", "8-K", "4"])}
    limit = max(1, min(50, int(limit)))

    try:
        cik_int: Optional[int] = int(query) if query.isdigit() else None
        company_name = ""
        matched_ticker = query

        if cik_int is None:
            tickers_data = getter("https://www.sec.gov/files/company_tickers.json", timeout_s)
            for row in tickers_data.values():
                if str(row.get("ticker", "")).upper() == query:
                    cik_int = int(row["cik_str"])
                    company_name = str(row.get("title", ""))
                    break
            if cik_int is None:
                return {"ok": False, "query": query, "error": f"Ticker '{query}' not found in SEC company_tickers.json", "filings": []}

        cik_padded = str(cik_int).zfill(10)
        sub = getter(f"https://data.sec.gov/submissions/CIK{cik_padded}.json", timeout_s)
        company_name = sub.get("name") or company_name
        tickers = sub.get("tickers") or [matched_ticker]
        recent = (sub.get("filings") or {}).get("recent") or {}
        form_list = recent.get("form") or []
        dates = recent.get("filingDate") or []
        acc_nums = recent.get("accessionNumber") or []
        primary_docs = recent.get("primaryDocument") or []
        descriptions = recent.get("primaryDocDescription") or []

        filings = []
        for idx, form in enumerate(form_list):
            if allowed_forms and str(form).upper() not in allowed_forms:
                continue
            acc = acc_nums[idx] if idx < len(acc_nums) else ""
            doc = primary_docs[idx] if idx < len(primary_docs) else ""
            acc_nodash = acc.replace("-", "")
            doc_url = f"https://www.sec.gov/Archives/edgar/data/{cik_int}/{acc_nodash}/{doc}" if (acc_nodash and doc) else ""
            filings.append({
                "form": form,
                "filingDate": dates[idx] if idx < len(dates) else "",
                "accessionNumber": acc,
                "description": descriptions[idx] if idx < len(descriptions) else "",
                "documentUrl": doc_url,
            })
            if len(filings) >= limit:
                break

        return {
            "ok": True,
            "query": query,
            "ticker": tickers[0] if tickers else matched_ticker,
            "cik": cik_padded,
            "companyName": company_name,
            "sicDescription": sub.get("sicDescription", ""),
            "filings": filings,
        }
    except Exception as exc:
        return {"ok": False, "query": query, "error": str(exc), "filings": []}
