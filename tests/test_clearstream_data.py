import json
import unittest

from clearstream_data import (
    ACTORS,
    ClearStreamClient,
    ClearStreamError,
    audit_email_dns,
    audit_url,
    detect_shopify_signals,
    evaluate_robots_for_bot,
    fetch_ats_board,
    lookup_sec_filings,
    parse_ats_target,
    parse_html_seo_signals,
    spy_shopify_store,
)


class ClearStreamDataTests(unittest.TestCase):
    def test_robots_rfc9309_longest_match_and_override(self) -> None:
        robots = """
User-agent: *
Allow: /

User-agent: GPTBot
Disallow: /

User-agent: ClaudeBot
Disallow: /private/
Allow: /private/open
"""
        self.assertFalse(evaluate_robots_for_bot(robots, "GPTBot", "/")["allowed"])
        self.assertTrue(evaluate_robots_for_bot(robots, "PerplexityBot", "/")["allowed"])
        self.assertFalse(evaluate_robots_for_bot(robots, "ClaudeBot", "/private/secret")["allowed"])
        self.assertTrue(evaluate_robots_for_bot(robots, "ClaudeBot", "/private/open")["allowed"])

    def test_parse_minified_unquoted_html_and_jsonld_graph(self) -> None:
        html = """<!doctype html><html><head>
        <title data-rh=true>Apify Documentation</title>
        <meta data-rh=true name=description content="Build reliable web scrapers and AI agents on Apify Cloud with zero infrastructure overhead."/>
        <link data-rh=true rel=canonical href=https://docs.apify.com/ />
        <meta property=og:title content="Apify Docs"/>
        <meta property=og:description content="Apify platform docs"/>
        <script type=application/ld+json>{"@graph":[{"@type":"Organization"},{"@type":"WebSite"}]}</script>
        </head><body><h1>Apify Documentation</h1></body></html>"""
        seo = parse_html_seo_signals(html)
        self.assertEqual(seo["title"], "Apify Documentation")
        self.assertEqual(seo["canonical"], "https://docs.apify.com/")
        self.assertEqual(sorted(seo["jsonLdTypes"]), ["Organization", "WebSite"])
        self.assertEqual(seo["h1Count"], 1)

    def test_audit_url_fail_closed_on_network_error(self) -> None:
        def bad_fetch(url, accept, timeout):
            return {"ok": False, "status": 0, "contentType": "", "text": "", "bytes": 0, "finalUrl": url, "error": "DNS fail"}

        rep = audit_url("https://offline.invalid", fetch_fn=bad_fetch)
        self.assertEqual(rep["score"], 0)
        self.assertEqual(rep["grade"], "ERR")

    def test_shopify_signals_and_spy(self) -> None:
        html = """<html><head><title>Allbirds &amp; Co</title>
        <script>Shopify.shop="allbirds.myshopify.com";Shopify.theme={"name":"Dawn"};Shopify.currency={"active":"USD"};</script>
        <script src="https://static.klaviyo.com/a.js"></script><script src="https://triplewhale.com/t.js"></script>
        </head></html>"""
        sig = detect_shopify_signals(html)
        self.assertTrue(sig["isShopify"])
        self.assertEqual(sig["storeTitle"], "Allbirds & Co")
        names = [a["name"] for a in sig["detectedApps"]]
        self.assertIn("Klaviyo", names)
        self.assertIn("Triple Whale", names)

        def mock_fetch(url, accept, timeout):
            if "best-selling" in url:
                return {"ok": True, "status": 200, "finalUrl": url, "text": json.dumps({"products": [{"id": 1, "title": "Shoe", "variants": [{"price": "80.00", "compare_at_price": "100.00", "available": True}]}]})}
            return {"ok": True, "status": 200, "finalUrl": url, "text": html}

        rep = spy_shopify_store("https://allbirds.com", fetch_fn=mock_fetch)
        self.assertTrue(rep["ok"])
        self.assertEqual(rep["catalog"]["products"][0]["discountPct"], 20)

    def test_edgar_lookup_parses_filings(self) -> None:
        def mock_get(url, timeout):
            if "company_tickers.json" in url:
                return {"0": {"cik_str": 320193, "ticker": "AAPL", "title": "Apple Inc."}}
            return {
                "name": "Apple Inc.",
                "tickers": ["AAPL"],
                "sicDescription": "ELECTRONIC COMPUTERS",
                "filings": {
                    "recent": {
                        "form": ["10-K", "4", "DEF 14A"],
                        "filingDate": ["2026-11-01", "2026-12-01", "2026-01-15"],
                        "accessionNumber": ["0000320193-26-000106", "0000320193-26-000110", "0000320193-26-000010"],
                        "primaryDocument": ["aapl-20260926.htm", "form4.xml", "proxy.htm"],
                        "primaryDocDescription": ["10-K", "FORM 4", "PROXY"],
                    }
                },
            }

        rep = lookup_sec_filings("aapl", forms=["10-K", "4"], get_json_fn=mock_get)
        self.assertTrue(rep["ok"])
        self.assertEqual(rep["cik"], "0000320193")
        self.assertEqual(len(rep["filings"]), 2)
        self.assertEqual(rep["filings"][0]["form"], "10-K")

    def test_client_catalog_20_actors_and_auth_guard(self) -> None:
        self.assertEqual(len(ACTORS), 20)
        no_tok = ClearStreamClient(apify_token="")
        with self.assertRaises(ClearStreamError):
            no_tok.youtube_transcript(["https://www.youtube.com/watch?v=dQw4w9WgXcQ"])

        captured = {}

        def fake_post(url, payload, timeout):
            captured["url"] = url
            captured["payload"] = payload
            return [{"url": payload["urls"][0], "seoScore": 95}]

        client = ClearStreamClient(apify_token="tok_test", post_json_fn=fake_post)
        res = client.seo_audit(["https://stripe.com"])
        self.assertEqual(res[0]["seoScore"], 95)
        self.assertIn("clearstream~seo-technical-audit-ai-api/run-sync-get-dataset-items", captured["url"])

        tools = client.as_openai_tools()
        self.assertEqual(len(tools), 5)
        dispatched = client.dispatch_openai_tool("clearstream_seo_geo_audit", {"urls": ["https://apify.com"]})
        self.assertEqual(dispatched[0]["url"], "https://apify.com")

    def test_email_dns_audit_scoring_and_spf_warnings(self) -> None:
        def mock_doh(name, rtype, timeout):
            if name == "apify.com" and rtype == "MX":
                return ["1 aspmx.l.google.com."]
            if name == "apify.com" and rtype == "TXT":
                return ['"v=spf1 include:_spf.google.com -all"']
            if name == "_dmarc.apify.com" and rtype == "TXT":
                return ['"v=DMARC1; p=reject; rua=mailto:dmarc@apify.com"']
            if name == "_mta-sts.apify.com" and rtype == "TXT":
                return ['"v=STSv1; id=2026"']
            if name == "default._bimi.apify.com" and rtype == "TXT":
                return ['"v=BIMI1; l=https://apify.com/logo.svg"']
            return []

        rep = audit_email_dns("ops@apify.com", query_fn=mock_doh)
        self.assertEqual(rep["score"], 100)
        self.assertEqual(rep["grade"], "A+")
        self.assertIn("Google Workspace", rep["providers"])

    def test_ats_target_parser_and_filter(self) -> None:
        self.assertEqual(parse_ats_target("linear:ashby"), ("ashby", "linear"))
        self.assertEqual(parse_ats_target("https://boards.greenhouse.io/stripe"), ("greenhouse", "stripe"))

        def mock_get(url, timeout):
            return {
                "jobs": [
                    {"title": "Staff AI Engineer", "location": "Remote", "department": "Eng", "isRemote": True, "jobUrl": "https://jobs.ashbyhq.com/linear/1"},
                    {"title": "Office Manager", "location": "NYC", "department": "Ops", "isRemote": False, "jobUrl": "https://jobs.ashbyhq.com/linear/2"},
                ]
            }

        rep = fetch_ats_board("linear:ashby", keywords=["engineer"], remote_only=True, get_json_fn=mock_get)
        self.assertTrue(rep["ok"])
        self.assertEqual(rep["totalJobs"], 2)
        self.assertEqual(rep["matchedJobs"], 1)
        self.assertEqual(rep["jobs"][0]["title"], "Staff AI Engineer")


if __name__ == "__main__":
    unittest.main()
