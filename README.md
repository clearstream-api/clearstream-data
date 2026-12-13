# clearstream-data

**Zero-dependency Python 3.9+ CLI & SDK** combining **5 instant zero-API-key research & CI commands** with a **20-Scraper Pure-HTTP Apify Cloud SDK + OpenAI / LangChain Toolkits** (`$0.09–$4.50 / 1,000 items`, `$5/mo` free credit on Apify — up to 4× cheaper than `#1` Apify Store rivals).

## Install (or Run Zero-Install via `uvx`)

```bash
pip install clearstream-data
# or run immediately with uv:
uvx clearstream-data geo https://stripe.com
```

## 1. Free Zero-API-Key CLI Commands (Work Immediately)

```bash
# Audit /llms.txt, 6 AI crawlers (GPTBot, ClaudeBot, PerplexityBot), JSON-LD & SEO
clearstream geo https://stripe.com
clearstream geo https://docs.apify.com --min-score 75 --json

# Spy on any Shopify store's theme, 26+ marketing apps/pixels & best-seller discounts
clearstream shopify https://www.allbirds.com --limit 15

# Look up recent SEC EDGAR 10-K, 10-Q, 8-K & Form 4 filings for any ticker or CIK
clearstream edgar NVDA --limit 8

# Audit MX, SPF (RFC 7208 10-lookup check), DMARC, MTA-STS & BIMI deliverability
clearstream email-dns stripe.com --min-score 80

# Monitor Greenhouse, Lever & Ashby hiring velocity and remote roles
clearstream ats linear:ashby --keywords engineer --remote-only

# List all 20 pure-HTTP Apify Scrapers
clearstream list
```

## 2. Bulk 20-Scraper Python SDK (`$5/mo` Free Apify Credit, No Card Required)

Get a free API token at [apify.com/clearstream](https://apify.com/clearstream) (`$5/mo` free credit = ~2,600 Amazon reviews, ~2,000 YouTube transcripts, ~6,300 Shopify products, or ~4,150 LinkedIn jobs free every month):

```python
import os
from clearstream_data import ClearStreamClient

client = ClearStreamClient(apify_token=os.environ["APIFY_TOKEN"])

# 4x cheaper than $10/1k YouTube transcript scrapers ($2.49/1k)
transcripts = client.youtube_transcript(["https://www.youtube.com/watch?v=aircAruvnKk"])

# 3.15x cheaper than $6/1k Amazon review scrapers ($1.90/1k reviews)
reviews = client.amazon_reviews(["wireless earbuds"], max_products=5, max_reviews=10)

# Cookie-free LinkedIn Jobs ($1.20/1k) & Company + Website Emails ($2.90/1k)
jobs = client.linkedin_jobs("AI Engineer", location="United States", max_results=20)
companies = client.linkedin_company(["openai", "stripe"])

# Bulk Email Verification MX/SPF/DMARC ($0.69/1k)
verified = client.email_verify(["alice@stripe.com", "test@mailinator.com"])

# Full SEC EDGAR Form 4 XML insider trades & XBRL financials ($2.25/1k)
filings = client.sec_edgar(["AAPL", "NVDA"])

# Or call ANY of the 20 live actors directly:
items = client.run("reddit-posts-comments-search-api", {"subreddits": ["SaaS"], "searchQueries": ["alternative to"]})
```

## 3. Drop-In LangChain / LangGraph Tools

```bash
pip install "clearstream-data[langchain]"
```

```python
from clearstream_data import ClearStreamClient

tools = ClearStreamClient().as_langchain_tools()
# Bind directly to any LangChain / LangGraph agent!
```

## All 20 Pure-HTTP (256 MB) ClearStream Apify Scrapers

| Scraper | Price / 1k | #1 Rival | Link |
| :--- | :---: | :---: | :--- |
| YouTube Transcript, Chapters & RAG | **`$2.49`** | `$10.00` | [clearstream/youtube-transcript-chapters-mcp](https://apify.com/clearstream/youtube-transcript-chapters-mcp) |
| Amazon Products & Reviews (12 mkts) | **`$1.90–$3.90`** | `$6.00` | [clearstream/amazon-reviews-products-api](https://apify.com/clearstream/amazon-reviews-products-api) |
| Shopify Products, Best-Sellers & Apps | **`$0.79`** | `$1.80` | [clearstream/shopify-store-products-intel-api](https://apify.com/clearstream/shopify-store-products-intel-api) |
| LinkedIn Jobs (Zero Login) | **`$1.20`** | `$2.00` | [clearstream/linkedin-jobs-realtime-api](https://apify.com/clearstream/linkedin-jobs-realtime-api) |
| LinkedIn Company + Website Emails | **`$2.90`** | `$4.00` | [clearstream/linkedin-company-scraper-api](https://apify.com/clearstream/linkedin-company-scraper-api) |
| Bulk Email Verifier (MX/DMARC/SMTP) | **`$0.69`** | `$3.00` | [clearstream/email-verifier-smtp-mx-api](https://apify.com/clearstream/email-verifier-smtp-mx-api) |
| SEO Audit, `/llms.txt` & 6 AI Crawlers | **`$3.90`** | `$4.50–$40` | [clearstream/seo-technical-audit-ai-api](https://apify.com/clearstream/seo-technical-audit-ai-api) |
| Sitemap, `/llms.txt` & RAG Crawler | **`$2.90`** | `$25.00` | [clearstream/sitemap-llms-markdown-crawler-api](https://apify.com/clearstream/sitemap-llms-markdown-crawler-api) |
| SEC EDGAR 10-K, Form 4 & XBRL | **`$2.25`** | `$3.00` | [clearstream/sec-edgar-filings-rag-api](https://apify.com/clearstream/sec-edgar-filings-rag-api) |
| Reddit Posts, Comments & Buyer Intent | **`$1.39`** | `$1.80` | [clearstream/reddit-posts-comments-search-api](https://apify.com/clearstream/reddit-posts-comments-search-api) |

Full 20-scraper catalog, interactive cost-savings calculator, Clay/Make/n8n/CrewAI templates & MCP (`npx -y clearstream-mcp`): **[https://clearstream-api.github.io/](https://clearstream-api.github.io/)**

## License

MIT
