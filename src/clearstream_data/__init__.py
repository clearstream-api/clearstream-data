"""ClearStream Data — Free zero-key CLI utilities + 20 pure-HTTP Apify Scrapers SDK."""
from .ats import fetch_ats_board, parse_ats_target
from .client import ACTORS, ClearStreamClient, ClearStreamError
from .edgar import lookup_sec_filings
from .email_dns import audit_email_dns, extract_domain
from .geo import AI_BOTS, audit_url, evaluate_robots_for_bot, parse_html_seo_signals
from .shopify import APP_SIGNATURES, detect_shopify_signals, spy_shopify_store

__version__ = "1.1.0"

__all__ = [
    "__version__",
    "ACTORS",
    "AI_BOTS",
    "APP_SIGNATURES",
    "ClearStreamClient",
    "ClearStreamError",
    "audit_email_dns",
    "audit_url",
    "detect_shopify_signals",
    "evaluate_robots_for_bot",
    "extract_domain",
    "fetch_ats_board",
    "lookup_sec_filings",
    "parse_ats_target",
    "parse_html_seo_signals",
    "spy_shopify_store",
]
