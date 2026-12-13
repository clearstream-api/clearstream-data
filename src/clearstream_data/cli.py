"""Command-line interface for clearstream-data (free zero-key utilities + 20 Apify Scrapers)."""
from __future__ import annotations

import argparse
import json
import sys
from typing import Optional

from . import __version__
from .ats import fetch_ats_board
from .client import ACTORS, ClearStreamClient, ClearStreamError
from .edgar import lookup_sec_filings
from .email_dns import audit_email_dns
from .geo import AI_BOTS, audit_url
from .shopify import spy_shopify_store


def _cmd_geo(args: argparse.Namespace) -> int:
    rep = audit_url(args.url, timeout_s=args.timeout)
    if args.json:
        print(json.dumps(rep, indent=2))
    else:
        print("\n=== AI Search (GEO), llms.txt & Technical SEO Audit ===")
        print(f"URL:      {rep['finalUrl']} (HTTP {rep['httpStatus']})")
        print(f"Score:    {rep['score']}/100 (Grade {rep['grade']})")
        if rep["grade"] != "ERR":
            df = rep["domainFiles"]
            print(f"Title:    {rep['seo']['title'] or '(missing)'}")
            print(f"JSON-LD:  {', '.join(rep['seo']['jsonLdTypes']) if rep['seo']['jsonLdTypes'] else '(none)'}")
            print(
                f"Files:    llms.txt={'YES (' + str(df['llmsTxt']['bytes']) + 'B)' if df['llmsTxt']['exists'] else 'NO'} | "
                f"llms-full.txt={'YES' if df['llmsFullTxt']['exists'] else 'NO'} | "
                f"sitemap.xml={'YES' if df['sitemap']['exists'] else 'NO'} | "
                f"robots.txt={'YES' if df['robotsTxt']['exists'] else 'NO'}"
            )
            print(f"\nAI Search Crawlers ({rep['allowedAiBots']}/{len(AI_BOTS)} allowed):")
            for bot in AI_BOTS:
                b = rep["bots"][bot]
                print(f"  {'PASS   ' if b['allowed'] else 'BLOCKED'} {bot:18s} {b['matchedRule'] or '(no disallow rule)'}")
        if rep["issues"]:
            print(f"\nIssues ({len(rep['issues'])}):")
            for iss in rep["issues"]:
                print(f"  - {iss}")
        print("\n--- Bulk 500-URL SEO/GEO Audit ($3.90/1k) & Auto llms.txt ($2.90/1k) | Free $5/mo Apify credit ---")
        print("Bulk SEO/GEO:   https://apify.com/clearstream/seo-technical-audit-ai-api")
        print("Auto llms.txt:  https://apify.com/clearstream/sitemap-llms-markdown-crawler-api\n")

    if rep["grade"] == "ERR":
        return 1
    if args.min_score is not None and rep["score"] < args.min_score:
        return 1
    return 0


def _cmd_shopify(args: argparse.Namespace) -> int:
    rep = spy_shopify_store(args.url, limit=args.limit, timeout_s=args.timeout)
    if args.json:
        print(json.dumps(rep, indent=2))
    else:
        print("\n=== Shopify Store Intelligence Report ===")
        print(f"Store:     {rep['origin']} (HTTP {rep['httpStatus']})")
        if not rep["ok"]:
            print(f"Error:     {rep.get('error')}")
            return 1
        dom = f" ({rep['myshopifyDomain']})" if rep["myshopifyDomain"] else ""
        print(f"Shopify:   {'YES' if rep['isShopify'] else 'NO / Protected'}{dom}")
        print(f"Title:     {rep['storeTitle'] or '(unknown)'}")
        print(f"Theme:     {rep['themeName'] or '(hidden/custom)'} | Currency: {rep['currency'] or '(unknown)'}")
        apps = rep["detectedApps"]
        print(f"\nDetected Apps & Ad Pixels ({len(apps)}):")
        for a in apps:
            print(f"  - {a['name']:20s} [{a['category']}]")
        c = rep["catalog"]
        if c["sampledCount"]:
            pr = c["priceRange"]
            print(f"\nTop Sampled Products ({c['sampledCount']} | In-Stock: {c['inStockCount']}/{c['sampledCount']} | Discounted: {c['discountedCount']}):")
            print(f"Price Band: min={pr['min']} | avg={pr['avg']} | max={pr['max']}")
            for p in c["products"][:10]:
                disc = f" (-{p['discountPct']}% off {p['compareAtPrice']})" if p["discountPct"] else ""
                print(f"  [{'IN ' if p['available'] else 'OOS'}] {str(p['price']):>7s} | {p['title'][:55]}{disc}")
        print("\n--- Bulk Shopify Scraper ($0.79/1k, ~6,300 products/mo FREE) & Official n8n #24701 ---")
        print("Apify Actor:   https://apify.com/clearstream/shopify-store-products-intel-api")
        print("n8n Template:  https://n8n.io/workflows/24701\n")
    return 0 if rep["ok"] else 1


def _cmd_edgar(args: argparse.Namespace) -> int:
    forms = [f.strip() for f in args.forms.split(",") if f.strip()] if args.forms else None
    rep = lookup_sec_filings(args.ticker, forms=forms, limit=args.limit, timeout_s=args.timeout)
    if args.json:
        print(json.dumps(rep, indent=2))
    else:
        if not rep["ok"]:
            print(f"Error: {rep.get('error')}", file=sys.stderr)
            return 1
        print(f"\n=== SEC EDGAR Recent Filings: {rep['companyName']} ({rep['ticker']} | CIK {rep['cik']}) ===")
        for f in rep["filings"]:
            print(f"  {f['filingDate']} | {f['form']:6s} | {f['accessionNumber']} | {f['documentUrl']}")
        print("\n--- Full Form 4 XML Insider Trades, XBRL Financials & RAG Markdown ($2.25/1k, $5/mo free credit) ---")
        print("Apify Actor:   https://apify.com/clearstream/sec-edgar-filings-rag-api\n")
    return 0 if rep["ok"] else 1


def _cmd_email_dns(args: argparse.Namespace) -> int:
    try:
        rep = audit_email_dns(args.target, timeout_s=args.timeout)
    except ValueError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    if args.json:
        print(json.dumps(rep, indent=2))
    else:
        print(f"\n=== Email DNS & Deliverability Audit: {rep['domain']} ===")
        print(f"Score:      {rep['score']}/100 (Grade {rep['grade']})")
        print(f"Providers:  {', '.join(rep['providers']) or '(none)'}")
        mx_str = " | ".join(f"{m['priority']} {m['exchange']}" for m in rep["mxHosts"][:4]) or "(none)"
        print(f"MX Hosts:   {mx_str}")
        spf = rep["spf"]
        print(f"SPF:        {'YES (' + str(spf['allMechanism'] or 'ok') + ', ~' + str(spf['estimatedLookups']) + ' lookups)' if spf['present'] else 'MISSING'}")
        dm = rep["dmarc"]
        print(f"DMARC:      {'YES (p=' + str(dm['policy']) + ', rua=' + ('YES' if dm['hasRua'] else 'NO') + ')' if dm['present'] else 'MISSING'}")
        print(f"Extras:     MTA-STS={'YES' if rep['mtaSts'] else 'NO'} | BIMI={'YES' if rep['bimi'] else 'NO'} | Disposable={'YES' if rep['isDisposable'] else 'NO'}")
        if rep["warnings"]:
            print(f"\nWarnings ({len(rep['warnings'])}):")
            for w in rep["warnings"]:
                print(f"  - {w}")
        print("\n--- Bulk Email List Verifier ($0.69/1k, ~7,240 emails/mo FREE) ---")
        print("Apify Actor:   https://apify.com/clearstream/email-verifier-smtp-mx-api\n")
    if args.min_score is not None and rep["score"] < args.min_score:
        return 1
    return 0


def _cmd_ats(args: argparse.Namespace) -> int:
    kws = [k.strip() for k in args.keywords.split(",") if k.strip()] if args.keywords else None
    try:
        rep = fetch_ats_board(args.board, keywords=kws, remote_only=args.remote_only, limit=args.limit, timeout_s=args.timeout)
    except ValueError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    if args.json:
        print(json.dumps(rep, indent=2))
    else:
        if not rep["ok"]:
            print(f"Error: {rep.get('error')}", file=sys.stderr)
            return 1
        print(f"\n=== ATS Board: {rep['company']} ({rep['provider']}) — {rep['totalJobs']} total | {rep['matchedJobs']} matching | {rep['remoteJobs']} remote ===")
        for j in rep["jobs"]:
            loc = f" [{j['location']}]" if j["location"] else ""
            print(f"  - {j['title']}{loc}")
            if j["url"]:
                print(f"    {j['url']}")
        print("\n--- 6-in-1 ATS Tech Jobs API ($3.50/1k) & LinkedIn Jobs ($1.20/1k) | Free $5/mo Apify credit ---")
        print("ATS Jobs API:  https://apify.com/clearstream/ats-tech-jobs-boards-api\n")
    return 0 if rep["ok"] else 1


def _cmd_list(_: argparse.Namespace) -> int:
    print(f"\nClearStream 20 Live Pure-HTTP Apify Scrapers ($5/mo free credit at https://apify.com/clearstream):\n")
    for slug, info in sorted(ACTORS.items()):
        print(f"  {slug:38s} {info['price']:14s} {info['desc']}")
    print()
    return 0


def _cmd_run(args: argparse.Namespace) -> int:
    try:
        payload = json.loads(args.input)
        client = ClearStreamClient(apify_token=args.token, timeout_s=args.timeout)
        items = client.run(args.actor, payload)
        print(json.dumps(items, indent=2))
        return 0
    except (json.JSONDecodeError, ClearStreamError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1


def main(argv: Optional[list[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        prog="clearstream",
        description="Free zero-key GEO/llms.txt auditor, Shopify store spy, SEC EDGAR lookup + 20 Apify Scrapers SDK.",
    )
    parser.add_argument("--version", action="version", version=f"clearstream-data {__version__}")
    sub = parser.add_subparsers(dest="command")

    p_geo = sub.add_parser("geo", help="Free AI Search (GEO), /llms.txt & 6 AI bot audit (zero API key)")
    p_geo.add_argument("url")
    p_geo.add_argument("--json", action="store_true")
    p_geo.add_argument("--min-score", type=int, default=None)
    p_geo.add_argument("--timeout", type=float, default=12.0)
    p_geo.set_defaults(func=_cmd_geo)

    p_shop = sub.add_parser("shopify", help="Free Shopify theme, 26+ apps/pixels & best-seller spy (zero API key)")
    p_shop.add_argument("url")
    p_shop.add_argument("--limit", type=int, default=10)
    p_shop.add_argument("--json", action="store_true")
    p_shop.add_argument("--timeout", type=float, default=12.0)
    p_shop.set_defaults(func=_cmd_shopify)

    p_edgar = sub.add_parser("edgar", help="Free SEC EDGAR 10-K/10-Q/8-K/Form 4 lookup by ticker or CIK (zero API key)")
    p_edgar.add_argument("ticker")
    p_edgar.add_argument("--forms", default="10-K,10-Q,8-K,4")
    p_edgar.add_argument("--limit", type=int, default=10)
    p_edgar.add_argument("--json", action="store_true")
    p_edgar.add_argument("--timeout", type=float, default=15.0)
    p_edgar.set_defaults(func=_cmd_edgar)

    p_dns = sub.add_parser("email-dns", help="Free MX, SPF (RFC 7208), DMARC, MTA-STS & BIMI deliverability audit (zero API key)")
    p_dns.add_argument("target", help="Domain or email address (e.g. stripe.com)")
    p_dns.add_argument("--min-score", type=int, default=None)
    p_dns.add_argument("--json", action="store_true")
    p_dns.add_argument("--timeout", type=float, default=8.0)
    p_dns.set_defaults(func=_cmd_email_dns)

    p_ats = sub.add_parser("ats", help="Free Greenhouse, Lever & Ashby job board monitor (zero API key)")
    p_ats.add_argument("board", help="<slug>:greenhouse|lever|ashby or board URL (e.g. linear:ashby)")
    p_ats.add_argument("--keywords", default="")
    p_ats.add_argument("--remote-only", action="store_true")
    p_ats.add_argument("--limit", type=int, default=10)
    p_ats.add_argument("--json", action="store_true")
    p_ats.add_argument("--timeout", type=float, default=12.0)
    p_ats.set_defaults(func=_cmd_ats)

    p_list = sub.add_parser("list", help="List all 20 live @clearstream pure-HTTP Apify Scrapers")
    p_list.set_defaults(func=_cmd_list)

    p_run = sub.add_parser("run", help="Run any of the 20 @clearstream Apify Scrapers synchronously (requires APIFY_TOKEN)")
    p_run.add_argument("actor")
    p_run.add_argument("--input", required=True, help="JSON input payload string")
    p_run.add_argument("--token", default=None, help="Apify API token (defaults to $APIFY_TOKEN)")
    p_run.add_argument("--timeout", type=float, default=120.0)
    p_run.set_defaults(func=_cmd_run)

    args = parser.parse_args(argv)
    if not hasattr(args, "func"):
        parser.print_help()
        return 0
    return int(args.func(args))


if __name__ == "__main__":
    sys.exit(main())
