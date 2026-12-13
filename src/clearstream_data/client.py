"""Zero-dependency Python SDK & LangChain toolkit for all 20 @clearstream Apify Scrapers."""
from __future__ import annotations

import json
import os
import ssl
import urllib.error
import urllib.parse
import urllib.request
from typing import Any, Callable, Optional

APIFY_API_BASE = "https://api.apify.com/v2/acts"

ACTORS: dict[str, dict[str, str]] = {
    "youtube-transcript-chapters-mcp": {"price": "$2.49/1k", "desc": "YouTube transcripts, chapters, SRT/VTT & RAG chunks"},
    "linkedin-jobs-realtime-api": {"price": "$1.20/1k", "desc": "Cookie-free LinkedIn jobs, salary parsing & descriptions"},
    "google-ads-transparency-api": {"price": "$2.25/1k", "desc": "Google Ads Transparency creatives, formats & longevity"},
    "linkedin-company-scraper-api": {"price": "$2.90/1k", "desc": "Cookie-free LinkedIn company profiles + website emails"},
    "youtube-channel-search-api": {"price": "$0.99/1k", "desc": "YouTube channel uploads, search & 10x viral outliers"},
    "youtube-comments-replies-api": {"price": "$1.49/1k", "desc": "YouTube top/newest comments & nested reply threads"},
    "google-trends-realtime-api": {"price": "$4.50/1k", "desc": "Google Trends breakout momentum, timelines & rising queries"},
    "website-contact-tech-markdown-api": {"price": "$2.50/1k", "desc": "Website emails, phones, socials, tech stack & Markdown"},
    "google-news-realtime-api": {"price": "$2.50/1k", "desc": "Google News RSS + real publisher URL decoder"},
    "linkedin-ad-library-api": {"price": "$2.20/1k", "desc": "Zero-login LinkedIn Ad Library creatives & EU spend spy"},
    "reddit-posts-comments-search-api": {"price": "$1.39/1k", "desc": "Reddit posts, nested comments & buyer-intent signals"},
    "youtube-shorts-viral-api": {"price": "$2.90/1k", "desc": "YouTube Shorts viral outlier ratios & velocity"},
    "amazon-reviews-products-api": {"price": "$1.90-$3.90/1k", "desc": "Amazon products, BSR & customer reviews (12 marketplaces)"},
    "email-verifier-smtp-mx-api": {"price": "$0.69/1k", "desc": "Bulk email verifier: MX, SPF, DMARC, gateway & SMTP"},
    "ats-tech-jobs-boards-api": {"price": "$3.50/1k", "desc": "6-in-1 ATS jobs: Greenhouse, Lever, Ashby, Workable & more"},
    "appstore-googleplay-reviews-api": {"price": "$0.09/1k", "desc": "Apple App Store + Google Play reviews & VoC sentiment"},
    "seo-technical-audit-ai-api": {"price": "$3.90/1k", "desc": "67+ technical SEO signals, /llms.txt & 6 AI bot GEO audit"},
    "sitemap-llms-markdown-crawler-api": {"price": "$2.90/1k", "desc": "Docs & sitemap to clean Markdown, RAG chunks & llms.txt"},
    "sec-edgar-filings-rag-api": {"price": "$2.25/1k", "desc": "SEC EDGAR 10-K, 10-Q, 8-K, Form 4 XML insider trades & XBRL"},
    "shopify-store-products-intel-api": {"price": "$0.79/1k", "desc": "Shopify catalogs, best-sellers, apps, pixels & store emails"},
}


class ClearStreamError(RuntimeError):
    """Raised when an Apify Actor call fails or APIFY_TOKEN is missing."""


def _ssl_context() -> ssl.SSLContext:
    ca = os.environ.get("CURL_CA_BUNDLE") or os.environ.get("SSL_CERT_FILE")
    if ca and os.path.exists(ca):
        return ssl.create_default_context(cafile=ca)
    return ssl.create_default_context()


class ClearStreamClient:
    """Thin, zero-dependency Python client for all 20 @clearstream pure-HTTP Apify Scrapers."""

    def __init__(
        self,
        apify_token: Optional[str] = None,
        timeout_s: float = 120.0,
        post_json_fn: Optional[Callable[[str, dict[str, Any], float], Any]] = None,
    ) -> None:
        self.apify_token = apify_token or os.environ.get("APIFY_TOKEN") or ""
        self.timeout_s = float(timeout_s)
        self._post_json_fn = post_json_fn

    def _post_json(self, url: str, payload: dict[str, Any], timeout_s: float) -> Any:
        if self._post_json_fn is not None:
            return self._post_json_fn(url, payload, timeout_s)
        req = urllib.request.Request(
            url,
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "Accept": "application/json",
                "User-Agent": "clearstream-data/1.0 (+https://github.com/clearstream-api/clearstream-data)",
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, context=_ssl_context(), timeout=timeout_s) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as err:
            body = err.read().decode("utf-8", errors="replace")[:400]
            raise ClearStreamError(f"Apify HTTP {err.code}: {body}") from err
        except Exception as exc:
            raise ClearStreamError(f"Apify request failed: {exc}") from exc

    def run(self, actor_slug: str, payload: dict[str, Any], timeout_s: Optional[float] = None) -> list[dict[str, Any]]:
        """Runs any @clearstream Apify Actor synchronously and returns its dataset items."""
        if not self.apify_token:
            raise ClearStreamError(
                "APIFY_TOKEN is required for bulk Apify Actor calls. "
                "Get a free $5/month Apify token (no credit card) at https://apify.com/clearstream"
            )
        slug = actor_slug.replace("clearstream/", "").replace("clearstream~", "").strip()
        if slug not in ACTORS:
            raise ClearStreamError(f"Unknown ClearStream actor '{actor_slug}'. Available: {', '.join(sorted(ACTORS))}")
        qs = urllib.parse.urlencode({"token": self.apify_token})
        url = f"{APIFY_API_BASE}/clearstream~{slug}/run-sync-get-dataset-items?{qs}"
        res = self._post_json(url, payload, timeout_s or self.timeout_s)
        return res if isinstance(res, list) else [res]

    # Convenience methods for top high-demand scrapers
    def amazon_reviews(self, search_queries: list[str], marketplace: str = "amazon.com", max_products: int = 5, max_reviews: int = 10, **extra: Any) -> list[dict[str, Any]]:
        return self.run("amazon-reviews-products-api", {"searchQueries": search_queries, "marketplace": marketplace, "maxProductsPerQuery": max_products, "extractReviews": True, "maxReviewsPerProduct": max_reviews, **extra})

    def youtube_transcript(self, urls: list[str], languages: Optional[list[str]] = None, include_chapters: bool = True, include_rag_chunks: bool = True, **extra: Any) -> list[dict[str, Any]]:
        return self.run("youtube-transcript-chapters-mcp", {"urls": urls, "languages": languages or ["en"], "includeChapters": include_chapters, "includeRagChunks": include_rag_chunks, **extra})

    def shopify_products(self, store_urls: list[str], max_products: int = 25, sort_by_best_selling: bool = True, only_new_items: bool = False, **extra: Any) -> list[dict[str, Any]]:
        return self.run("shopify-store-products-intel-api", {"storeUrls": store_urls, "maxProductsPerStore": max_products, "sortByBestSelling": sort_by_best_selling, "onlyNewItems": only_new_items, **extra})

    def linkedin_jobs(self, keywords: str, location: str = "United States", max_results: int = 20, **extra: Any) -> list[dict[str, Any]]:
        return self.run("linkedin-jobs-realtime-api", {"keywords": keywords, "location": location, "maxResults": max_results, **extra})

    def linkedin_company(self, companies: list[str], **extra: Any) -> list[dict[str, Any]]:
        return self.run("linkedin-company-scraper-api", {"companies": companies, **extra})

    def email_verify(self, emails: list[str], enable_catch_all: bool = True, **extra: Any) -> list[dict[str, Any]]:
        return self.run("email-verifier-smtp-mx-api", {"emails": emails, "enableCatchAllCheck": enable_catch_all, **extra})

    def seo_audit(self, urls: list[str], check_domain_files: bool = True, **extra: Any) -> list[dict[str, Any]]:
        return self.run("seo-technical-audit-ai-api", {"urls": urls, "checkDomainFiles": check_domain_files, **extra})

    def llms_crawl(self, start_urls: list[str], max_pages: int = 25, generate_llms_txt: bool = True, **extra: Any) -> list[dict[str, Any]]:
        return self.run("sitemap-llms-markdown-crawler-api", {"startUrls": start_urls, "maxPages": max_pages, "generateLlmsTxt": generate_llms_txt, **extra})

    def sec_edgar(self, tickers_or_ciks: list[str], form_types: Optional[list[str]] = None, max_filings: int = 8, **extra: Any) -> list[dict[str, Any]]:
        return self.run("sec-edgar-filings-rag-api", {"tickersOrCiks": tickers_or_ciks, "formTypes": form_types or ["10-K", "10-Q", "8-K", "4"], "maxFilingsPerCompany": max_filings, **extra})

    def reddit(self, subreddits: Optional[list[str]] = None, search_queries: Optional[list[str]] = None, max_posts: int = 10, **extra: Any) -> list[dict[str, Any]]:
        return self.run("reddit-posts-comments-search-api", {"subreddits": subreddits or [], "searchQueries": search_queries or [], "maxPostsPerTarget": max_posts, **extra})

    def as_langchain_tools(self) -> list[Any]:
        """Returns LangChain @tool wrappers (requires `pip install 'clearstream-data[langchain]'`)."""
        from langchain_core.tools import tool

        client = self

        @tool
        def clearstream_youtube_transcript(video_url: str) -> list[dict[str, Any]]:
            """Extract timestamped YouTube transcript, chapters & RAG chunks ($2.49/1k)."""
            return client.youtube_transcript([video_url])

        @tool
        def clearstream_seo_geo_audit(urls: list[str]) -> list[dict[str, Any]]:
            """Audit URLs for 67+ technical SEO signals, /llms.txt, JSON-LD & 6 AI search bots ($3.90/1k)."""
            return client.seo_audit(urls)

        @tool
        def clearstream_sec_edgar(tickers: list[str]) -> list[dict[str, Any]]:
            """Extract SEC EDGAR 10-K, 10-Q, 8-K, Form 4 XML insider trades & XBRL financials ($2.25/1k)."""
            return client.sec_edgar(tickers)

        @tool
        def clearstream_shopify_products(store_urls: list[str]) -> list[dict[str, Any]]:
            """Extract Shopify store catalogs, best-sellers, installed apps & contact emails ($0.79/1k)."""
            return client.shopify_products(store_urls)

        @tool
        def clearstream_reddit_intent(subreddits: list[str], queries: list[str]) -> list[dict[str, Any]]:
            """Monitor Reddit posts & comments for buyer-intent signals & pain points ($1.39/1k)."""
            return client.reddit(subreddits=subreddits, search_queries=queries)

        return [
            clearstream_youtube_transcript,
            clearstream_seo_geo_audit,
            clearstream_sec_edgar,
            clearstream_shopify_products,
            clearstream_reddit_intent,
        ]

    def as_openai_tools(self) -> list[dict[str, Any]]:
        """Returns zero-dependency OpenAI / Responses API function-calling tool definitions."""
        return [
            {
                "type": "function",
                "function": {
                    "name": "clearstream_youtube_transcript",
                    "description": "Extract YouTube video transcript, chapters, SRT & RAG chunks ($2.49/1k).",
                    "parameters": {
                        "type": "object",
                        "properties": {"urls": {"type": "array", "items": {"type": "string"}}},
                        "required": ["urls"],
                    },
                },
            },
            {
                "type": "function",
                "function": {
                    "name": "clearstream_seo_geo_audit",
                    "description": "Audit URLs for 67+ technical SEO signals, /llms.txt, JSON-LD & 6 AI search bots ($3.90/1k).",
                    "parameters": {
                        "type": "object",
                        "properties": {"urls": {"type": "array", "items": {"type": "string"}}},
                        "required": ["urls"],
                    },
                },
            },
            {
                "type": "function",
                "function": {
                    "name": "clearstream_sec_edgar",
                    "description": "Extract SEC EDGAR 10-K, 10-Q, 8-K, Form 4 XML insider trades & XBRL ratios ($2.25/1k).",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "tickers_or_ciks": {"type": "array", "items": {"type": "string"}},
                            "form_types": {"type": "array", "items": {"type": "string"}},
                        },
                        "required": ["tickers_or_ciks"],
                    },
                },
            },
            {
                "type": "function",
                "function": {
                    "name": "clearstream_shopify_products",
                    "description": "Extract Shopify catalogs, best-sellers, installed apps & contact emails ($0.79/1k).",
                    "parameters": {
                        "type": "object",
                        "properties": {"store_urls": {"type": "array", "items": {"type": "string"}}},
                        "required": ["store_urls"],
                    },
                },
            },
            {
                "type": "function",
                "function": {
                    "name": "clearstream_email_verify",
                    "description": "Verify bulk emails via MX, SPF, DMARC & catch-all checks ($0.69/1k).",
                    "parameters": {
                        "type": "object",
                        "properties": {"emails": {"type": "array", "items": {"type": "string"}}},
                        "required": ["emails"],
                    },
                },
            },
        ]

    def dispatch_openai_tool(self, name: str, arguments: dict[str, Any]) -> list[dict[str, Any]]:
        """Execute an OpenAI / Anthropic tool call returned by `as_openai_tools()`."""
        if name == "clearstream_youtube_transcript":
            return self.youtube_transcript(arguments["urls"])
        if name == "clearstream_seo_geo_audit":
            return self.seo_audit(arguments["urls"])
        if name == "clearstream_sec_edgar":
            return self.sec_edgar(arguments["tickers_or_ciks"], form_types=arguments.get("form_types"))
        if name == "clearstream_shopify_products":
            return self.shopify_products(arguments["store_urls"])
        if name == "clearstream_email_verify":
            return self.email_verify(arguments["emails"])
        raise ClearStreamError(f"Unknown OpenAI tool name: {name}")
