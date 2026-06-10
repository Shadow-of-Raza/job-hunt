# Job Agent — Project Context

## Problem Statement

Job seekers today must manually visit multiple job portals — Naukri, RemoteOK, and Wellfound (formerly AngelList) — to find relevant openings for a given job title. This is repetitive, time-consuming, and error-prone. There is no unified tool that aggregates job listings from all three platforms into a single, searchable dataset.

## Goal

Build a **Python-based Job Agent** that:

1. Accepts a **job title** (e.g., "Data Scientist", "Backend Engineer") as input.
2. Searches for matching job listings on **three platforms**:
   - **Naukri** (naukri.com)
   - **RemoteOK** (remoteok.com)
   - **Wellfound** (wellfound.com)
3. Collects structured job data from each platform.
4. Supports **Multi-page Pagination & Date-based Filtering** (e.g., jobs posted within the past N days) and **Location-Based Filtering** (e.g., targeting specific cities or remote-only postings) to retrieve highly relevant and fresh datasets.
5. Stores the aggregated results in a **CSV file** for easy review, filtering, and analysis.

---

## Target Platforms

### 1. RemoteOK — Public API

| Attribute       | Detail                                        |
| --------------- | --------------------------------------------- |
| **URL**         | `https://remoteok.com`                        |
| **API**         | Public REST API — `https://remoteok.com/api`  |
| **Auth**        | None required                                 |
| **Format**      | JSON array (first element is metadata)        |
| **Approach**    | Hit `/api` → JSON                             |
| **Speed**       | ⚡ Fastest of the three                       |

> [!TIP]
> **Always check for an API first.** RemoteOK is the gold standard here — a single GET request returns structured JSON with zero scraping needed.

RemoteOK provides a **public JSON API** that returns all current job listings. We simply hit the `/api` endpoint, receive clean JSON, and filter results client-side by matching the user's job title against the `position` and `tags` fields. No authentication, no browser automation — just a direct HTTP call.

### 2. Naukri — HTML Scraping

| Attribute       | Detail                                              |
| --------------- | --------------------------------------------------- |
| **URL**         | `https://www.naukri.com`                             |
| **API**         | No official public API                               |
| **Approach**    | `requests` + `BeautifulSoup`                         |
| **Rendering**   | Server-rendered HTML (scraper-friendly)              |
| **Key Concern** | ⚠️ Care with CSS selectors — they can change        |

> [!IMPORTANT]
> Naukri is **server-rendered**, which makes it friendly for traditional HTML scraping. No browser automation needed — `requests` + `BeautifulSoup` is sufficient.

Naukri does **not** provide a public API. We will scrape the search results page by constructing a search URL from the job title (e.g., `https://www.naukri.com/data-scientist-jobs`). The scraper uses `requests` to fetch the page HTML and `BeautifulSoup` to parse it. Since the content is server-rendered, we get the full HTML in the initial response without needing JavaScript execution.

> [!WARNING]
> **Care with selectors** — Naukri may update its HTML structure / class names at any time. Keep selectors isolated and easy to update.

### 3. Wellfound (formerly AngelList) — Firecrawl

| Attribute       | Detail                                                        |
| --------------- | ------------------------------------------------------------- |
| **URL**         | `https://wellfound.com`                                       |
| **API**         | No official public API                                        |
| **Rendering**   | JavaScript-rendered (needs JS execution to get content)       |
| **Approach**    | **Firecrawl** — handles JS rendering & returns structured output |
| **Output**      | Clean, structured data (Markdown / structured JSON)           |

> [!NOTE]
> Wellfound is **JavaScript-rendered**, meaning the job listing content is loaded dynamically via JS and isn't present in the raw HTML. Instead of managing Selenium/Playwright ourselves, we use **Firecrawl** which handles the JS execution and returns clean, structured output.

Firecrawl acts as a smart scraping layer — it loads the page in a headless browser, waits for JS to render, and returns the content in a structured format. This eliminates the need to manage browser drivers, session cookies, or Cloudflare bypass logic ourselves.

---

## Unified Data Schema (CSV Columns)

Every job listing, regardless of source, will be normalised into the following schema:

| Column           | Type   | Description                                      |
| ---------------- | ------ | ------------------------------------------------ |
| `job_title`      | string | Title / position name                            |
| `company`        | string | Hiring company name                              |
| `location`       | string | Job location (or "Remote")                       |
| `experience_required` | string | Years of experience required (or "Not Specified") |
| `salary`         | string | Salary range (if available, else empty)          |
| `job_url`        | string | Direct link to the job posting                   |
| `tags`           | string | Comma-separated skills / tags                    |
| `date_posted`    | string | Posting date (ISO format if available)           |
| `source`         | string | Platform name — `naukri`, `remoteok`, `wellfound` |
| `scraped_at`     | string | Timestamp when the job was scraped (ISO 8601)    |

---

## High-Level Architecture

```
┌──────────────┐
│  User Input  │   (job title string)
└──────┬───────┘
       │
       ▼
┌──────────────────────────────────┐
│          Job Agent (main.py)     │
│  ┌────────────────────────────┐  │
│  │   Scraper Orchestrator     │  │
│  │   - accepts job title      │  │
│  │   - invokes all scrapers   │  │
│  │   - merges results         │  │
│  └────────┬───────────────────┘  │
│           │                      │
│  ┌────────▼───────────────────┐  │
│  │       Scrapers             │  │
│  │  ┌──────────────────────┐  │  │
│  │  │  remoteok_scraper.py │  │  │
│  │  │  (API-based)         │  │  │
│  │  └──────────────────────┘  │  │
│  │  ┌──────────────────────┐  │  │
│  │  │  naukri_scraper.py   │  │  │
│  │  │  (Web scraping)      │  │  │
│  │  └──────────────────────┘  │  │
│  │  ┌──────────────────────┐  │  │
│  │  │  wellfound_scraper.py│  │  │
│  │  │  (Browser automation)│  │  │
│  │  └──────────────────────┘  │  │
│  └────────────────────────────┘  │
│           │                      │
│  ┌────────▼───────────────────┐  │
│  │    CSV Writer (utils.py)   │  │
│  │  - normalises data         │  │
│  │  - writes to output/*.csv  │  │
│  └────────────────────────────┘  │
└──────────────────────────────────┘
       │
       ▼
┌──────────────────┐
│  output/jobs.csv │   (aggregated results)
└──────────────────┘
```

---

## Project Structure

```
job-agent/
├── docs/
│   └── context.md           # This file — project context & decisions
├── scrapers/
│   ├── __init__.py
│   ├── remoteok_scraper.py  # RemoteOK API scraper
│   ├── naukri_scraper.py    # Naukri web scraper
│   └── wellfound_scraper.py # Wellfound web scraper
├── utils/
│   ├── __init__.py
│   └── csv_writer.py        # CSV normalisation & writing
├── output/                  # Generated CSV files land here
├── main.py                  # Entry point — orchestrates scrapers
├── requirements.txt         # Python dependencies
└── README.md                # Usage instructions
```

---

## Tech Stack

| Layer                  | Technology                                       |
| ---------------------- | ------------------------------------------------ |
| **Language**           | Python 3.10+                                     |
| **HTTP Client**        | `requests`                                       |
| **HTML Parsing**       | `beautifulsoup4`, `lxml` (for Naukri)            |
| **JS Rendering**       | `firecrawl-py` (for Wellfound)                   |
| **CSV Handling**       | Python `csv` (stdlib)                            |
| **Date/Time**          | Python `datetime` (stdlib)                       |

---

## Key Decisions & Constraints

1. **No paid APIs** — the agent uses only free, publicly available data and endpoints.
2. **Respectful scraping** — all scrapers include randomised delays between requests, proper `User-Agent` headers, and respect `robots.txt` guidelines.
3. **Graceful degradation** — if a single scraper fails (e.g., Naukri blocks the request), the agent still returns results from the other platforms and logs the error.
4. **Deduplication** — jobs are de-duplicated by `(job_title, company, source)` tuple before writing to CSV.
5. **Idempotent output** — each run produces a new timestamped CSV file (e.g., `jobs_2026-06-10_115200.csv`) so previous results are never overwritten.
6. **Date-based Pagination Limits** — to conserve resources, avoid anti-scraping triggers, and save API credits, scrapers loop through search results sequentially and halt further requests as soon as they encounter jobs posted older than the requested day limit (e.g. 3 days).
7. **Location-Based Targeting** — when a location parameter is supplied, it is incorporated directly into platform search requests where supported (e.g. Naukri URL routing `/java-developer-jobs-in-delhi`) and used for local post-filtering across all scrapers. To prevent remote-only postings (like all listings from RemoteOK and select listings from Wellfound/Naukri) from being filtered out incorrectly when a specific city or region is targeted, any job with a location designated as "Remote", "Worldwide", "Anywhere", or left blank is treated as compatible with any location search query. If no location parameter is provided, searches default to global results.

---

## Ethical & Legal Considerations

- Only **publicly visible** job listings are scraped — no login-gated or private data.
- The tool is intended for **personal / educational use** only.
- Always review each platform's Terms of Service before deploying at scale.
- Rate limiting and delays are built in to avoid overloading target servers.
