# Job Agent — Phase-wise Implementation Architecture

> Reference: [context.md](./context.md) for project goals, platform details, data schema, and tech stack.

---

## Overview

The implementation is split into **8 phases**, ordered so that each phase builds on the previous one and can be independently tested before moving forward.

```mermaid
graph LR
    P1["Phase 1\nProject Setup"]
    P2["Phase 2\nRemoteOK\n(API)"]
    P3["Phase 3\nNaukri\n(HTML Scraping)"]
    P4["Phase 4\nWellfound\n(Firecrawl)"]
    P5["Phase 5\nOrchestrator\n& CSV Output"]
    P6["Phase 6\nYOE Extraction"]
    P7["Phase 7\nPagination &\nDate Filtering"]
    P8["Phase 8\nLocation Filtering"]

    P1 --> P2 --> P3 --> P4 --> P5 --> P6 --> P7 --> P8

    style P1 fill:#1e293b,stroke:#38bdf8,color:#f8fafc
    style P2 fill:#064e3b,stroke:#34d399,color:#f8fafc
    style P3 fill:#78350f,stroke:#fbbf24,color:#f8fafc
    style P4 fill:#4c1d95,stroke:#a78bfa,color:#f8fafc
    style P5 fill:#7f1d1d,stroke:#f87171,color:#f8fafc
    style P6 fill:#854d0e,stroke:#facc15,color:#f8fafc
    style P7 fill:#3b0764,stroke:#c084fc,color:#f8fafc
    style P8 fill:#0f766e,stroke:#2dd4bf,color:#f8fafc
```
```

---

## Phase 1 — Project Setup & Scaffolding

**Goal:** Create the folder structure, install dependencies, and build the shared utilities that all scrapers will use.

### 1.1 Folder Structure

Create the complete project skeleton:

```
job-agent/
├── docs/
│   ├── context.md
│   └── implementation.md      ← this file
├── scrapers/
│   ├── __init__.py
│   ├── base_scraper.py        # Abstract base class
│   ├── remoteok_scraper.py
│   ├── naukri_scraper.py
│   └── wellfound_scraper.py
├── utils/
│   ├── __init__.py
│   └── csv_writer.py
├── output/                    # .gitkeep — CSV files land here
├── main.py
├── requirements.txt
├── .env                       # API keys (Firecrawl)
├── .gitignore
└── README.md
```

### 1.2 Dependencies (`requirements.txt`)

```txt
requests>=2.31.0
beautifulsoup4>=4.12.0
lxml>=5.0.0
firecrawl-py>=1.0.0
python-dotenv>=1.0.0
```

### 1.3 Base Scraper (Abstract Interface)

Every scraper must implement the same contract so the orchestrator can call them uniformly.

**File:** `scrapers/base_scraper.py`

```python
from abc import ABC, abstractmethod

class BaseScraper(ABC):
    """Contract that every platform scraper must follow."""

    @abstractmethod
    def scrape(self, job_title: str) -> list[dict]:
        """
        Search for jobs matching `job_title`.
        Returns a list of dicts, each matching the unified schema:
          job_title, company, location, salary, job_url,
          tags, date_posted, source, scraped_at
        """
        pass
```

### 1.4 CSV Writer Utility

**File:** `utils/csv_writer.py`

Responsibility:
- Accept a `list[dict]` of jobs
- Deduplicate by `(job_title, company, source)`
- Write to `output/jobs_<timestamp>.csv`

```python
import csv
from datetime import datetime

FIELDNAMES = [
    "job_title", "company", "location", "experience_required", "salary",
    "job_url", "tags", "date_posted", "source", "scraped_at"
]

def write_jobs_to_csv(jobs: list[dict]) -> str:
    """Deduplicate and write jobs to a timestamped CSV. Returns filepath."""
    ...
```

### 1.5 Deliverables Checklist

| # | Item | File |
|---|------|------|
| 1 | All folders created | `scrapers/`, `utils/`, `output/`, `docs/` |
| 2 | `requirements.txt` with all deps | `requirements.txt` |
| 3 | Base scraper abstract class | `scrapers/base_scraper.py` |
| 4 | CSV writer utility | `utils/csv_writer.py` |
| 5 | `.gitignore` (output/, .env, __pycache__) | `.gitignore` |
| 6 | `.env` template for Firecrawl key | `.env` |

### 1.6 Verification

```bash
pip install -r requirements.txt   # all deps install cleanly
python -c "from scrapers.base_scraper import BaseScraper"  # import works
python -c "from utils.csv_writer import write_jobs_to_csv" # import works
```

---

## Phase 2 — RemoteOK Scraper (Public API)

**Goal:** Build the fastest, simplest scraper first using RemoteOK's public API. This validates the end-to-end pipeline early.

> [!TIP]
> Always start with the API-based source — it's the fastest to build, debug, and test.

### 2.1 How It Works

```mermaid
sequenceDiagram
    participant Agent as main.py
    participant ROK as RemoteOK Scraper
    participant API as remoteok.com/api

    Agent->>ROK: scrape("data scientist")
    ROK->>API: GET /api (User-Agent header)
    API-->>ROK: JSON array of all jobs
    ROK->>ROK: Filter by job_title match
    ROK->>ROK: Normalise to unified schema
    ROK-->>Agent: list[dict]
```

### 2.2 Implementation Details

**File:** `scrapers/remoteok_scraper.py`

| Step | Detail |
|------|--------|
| **1. Request** | `GET https://remoteok.com/api` with `User-Agent` and `Accept: application/json` headers |
| **2. Parse** | Response is a JSON array — skip index `0` (metadata) |
| **3. Filter** | Case-insensitive match of `job_title` against `position` and `tags` fields |
| **4. Normalise** | Map RemoteOK fields → unified schema |
| **5. Return** | `list[dict]` |

### 2.3 Field Mapping

| Unified Schema | RemoteOK JSON Field |
|----------------|---------------------|
| `job_title` | `position` |
| `company` | `company` |
| `location` | `location` (default: `"Remote"`) |
| `experience_required` | Extracted from `position` using regex/tags (default: `"Not Specified"`) |
| `salary` | `salary` (if present) |
| `job_url` | `url` |
| `tags` | `tags` (join list → comma-separated string) |
| `date_posted` | `date` |
| `source` | `"remoteok"` (hardcoded) |
| `scraped_at` | `datetime.utcnow().isoformat()` |

### 2.4 Verification

```bash
python -c "
from scrapers.remoteok_scraper import RemoteOKScraper
jobs = RemoteOKScraper().scrape('python')
print(f'Found {len(jobs)} jobs')
print(jobs[0] if jobs else 'No results')
"
```

---

## Phase 3 — Naukri Scraper (HTML Scraping)

**Goal:** Build the HTML scraper using `requests` + `BeautifulSoup` for Naukri's server-rendered pages.

> [!IMPORTANT]
> Naukri is server-rendered — `requests` gets the full HTML. No browser automation needed.

### 3.1 How It Works

```mermaid
sequenceDiagram
    participant Agent as main.py
    participant NK as Naukri Scraper
    participant Site as naukri.com

    Agent->>NK: scrape("data scientist")
    NK->>NK: Build URL: naukri.com/data-scientist-jobs
    NK->>Site: GET URL (custom headers)
    Site-->>NK: Full HTML response
    NK->>NK: Parse with BeautifulSoup
    NK->>NK: Extract job cards via CSS selectors
    NK->>NK: Normalise to unified schema
    NK-->>Agent: list[dict]
```

### 3.2 Implementation Details

**File:** `scrapers/naukri_scraper.py`

| Step | Detail |
|------|--------|
| **1. Build URL** | Convert job title → slug: `"Data Scientist"` → `"data-scientist-jobs"` |
| **2. Request** | `GET` with custom `User-Agent`, `Accept-Language`, `Referer` headers |
| **3. Parse** | `BeautifulSoup(html, "lxml")` |
| **4. Extract** | Find job card elements using CSS selectors (class-based) |
| **5. Per Card** | Extract: title, company, location, salary, link, tags, date |
| **6. Normalise** | Map to unified schema, set `source = "naukri"` |

### 3.3 Key Selectors (Initial — may change)

> [!WARNING]
> These selectors are based on the current Naukri HTML structure. **Isolate them as constants** at the top of the file so they can be updated easily when the site changes.

```python
# Keep selectors in one place for easy maintenance
SELECTORS = {
    "job_card":   "div.srp-jobtuple-wrapper",
    "title":      "a.title",
    "company":    "a.comp-name",
    "location":   "span.locWdth",
    "salary":     "span.sal-wrap span",
    "tags":       "ul.tags-gt li",
    "date":       "span.job-post-day",
}
```

### 3.4 Headers (Anti-block)

```python
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 ...",
    "Accept-Language": "en-US,en;q=0.9",
    "Accept": "text/html,application/xhtml+xml",
    "Referer": "https://www.naukri.com/",
}
```

### 3.5 Verification

```bash
python -c "
from scrapers.naukri_scraper import NaukriScraper
jobs = NaukriScraper().scrape('python developer')
print(f'Found {len(jobs)} jobs')
for j in jobs[:3]:
    print(j['job_title'], '|', j['company'])
"
```

---

## Phase 4 — Wellfound Scraper (Firecrawl)

**Goal:** Use Firecrawl to handle Wellfound's JavaScript-rendered pages and extract structured job data.

> [!NOTE]
> Wellfound content is loaded by JavaScript. Firecrawl handles JS execution, Cloudflare, and returns clean structured output — no Selenium/Playwright needed.

### 4.1 How It Works

```mermaid
sequenceDiagram
    participant Agent as main.py
    participant WF as Wellfound Scraper
    participant FC as Firecrawl API
    participant Site as wellfound.com

    Agent->>WF: scrape("data scientist")
    WF->>WF: Build URL: wellfound.com/role/data-scientist
    WF->>FC: scrape_url(url, params)
    FC->>Site: Load page + execute JS
    Site-->>FC: Rendered HTML
    FC-->>WF: Structured output (Markdown / JSON)
    WF->>WF: Parse structured output
    WF->>WF: Normalise to unified schema
    WF-->>Agent: list[dict]
```

### 4.2 Prerequisites

| Item | Detail |
|------|--------|
| **Firecrawl API Key** | Sign up at [firecrawl.dev](https://firecrawl.dev) and get a free API key |
| **Environment Variable** | Store as `FIRECRAWL_API_KEY` in `.env` |
| **Package** | `firecrawl-py` (already in `requirements.txt`) |

### 4.3 Implementation Details

**File:** `scrapers/wellfound_scraper.py`

| Step | Detail |
|------|--------|
| **1. Load Key** | Read `FIRECRAWL_API_KEY` from `.env` via `python-dotenv` |
| **2. Build URL** | Convert job title → Wellfound search/role URL |
| **3. Call Firecrawl** | Use `FirecrawlApp.scrape_url()` with the target URL |
| **4. Parse Output** | Firecrawl returns clean Markdown/JSON — extract job blocks |
| **5. Normalise** | Map extracted fields → unified schema, set `source = "wellfound"` |

### 4.4 Code Skeleton

```python
import os
from dotenv import load_dotenv
from firecrawl import FirecrawlApp
from scrapers.base_scraper import BaseScraper

load_dotenv()

class WellfoundScraper(BaseScraper):
    def __init__(self):
        api_key = os.getenv("FIRECRAWL_API_KEY")
        self.app = FirecrawlApp(api_key=api_key)

    def scrape(self, job_title: str) -> list[dict]:
        url = self._build_url(job_title)
        result = self.app.scrape_url(url, params={"formats": ["markdown"]})
        return self._parse(result, job_title)
```

### 4.5 Verification

```bash
python -c "
from scrapers.wellfound_scraper import WellfoundScraper
jobs = WellfoundScraper().scrape('frontend engineer')
print(f'Found {len(jobs)} jobs')
for j in jobs[:3]:
    print(j['job_title'], '|', j['company'])
"
```

---

## Phase 5 — Orchestrator & CSV Output

**Goal:** Wire all three scrapers together in `main.py`, merge results, deduplicate, and write the final CSV.

### 5.1 How It Works

```mermaid
flowchart TD
    A["User runs: python main.py"] --> B["Input: job title"]
    B --> C["Orchestrator"]

    C --> D["RemoteOK Scraper"]
    C --> E["Naukri Scraper"]
    C --> F["Wellfound Scraper"]

    D --> G["Jobs list A"]
    E --> H["Jobs list B"]
    F --> I["Jobs list C"]

    G --> J["Merge all jobs"]
    H --> J
    I --> J

    J --> K["Deduplicate"]
    K --> L["CSV Writer"]
    L --> M["output/jobs_2026-06-10_120000.csv"]

    style A fill:#1e293b,stroke:#38bdf8,color:#f8fafc
    style C fill:#1e293b,stroke:#38bdf8,color:#f8fafc
    style D fill:#064e3b,stroke:#34d399,color:#f8fafc
    style E fill:#78350f,stroke:#fbbf24,color:#f8fafc
    style F fill:#4c1d95,stroke:#a78bfa,color:#f8fafc
    style M fill:#7f1d1d,stroke:#f87171,color:#f8fafc
```

### 5.2 Implementation Details

**File:** `main.py`

| Step | Detail |
|------|--------|
| **1. Accept Input** | `input("Enter job title: ")` or CLI argument |
| **2. Instantiate Scrapers** | Create instances of all three scraper classes |
| **3. Run Scrapers** | Call `.scrape(job_title)` on each, wrapped in `try/except` for graceful degradation |
| **4. Merge** | Concatenate all result lists |
| **5. Deduplicate** | Remove duplicates by `(job_title, company, source)` |
| **6. Write CSV** | Pass merged list to `csv_writer.write_jobs_to_csv()` |
| **7. Report** | Print summary — total jobs, per-source counts, output filepath |

### 5.3 Graceful Degradation

Each scraper call is wrapped in a try/except. If one fails, the others still run:

```python
all_jobs = []

scrapers = [
    ("RemoteOK",  RemoteOKScraper()),
    ("Naukri",    NaukriScraper()),
    ("Wellfound", WellfoundScraper()),
]

for name, scraper in scrapers:
    try:
        jobs = scraper.scrape(job_title)
        print(f"  ✅ {name}: {len(jobs)} jobs found")
        all_jobs.extend(jobs)
    except Exception as e:
        print(f"  ❌ {name}: failed — {e}")
```

### 5.4 Console Output (Example)

```
🔍 Searching for: "Data Scientist"

  ✅ RemoteOK:  12 jobs found
  ✅ Naukri:    25 jobs found
  ❌ Wellfound: failed — API key not configured

📊 Total: 37 jobs (after dedup: 35)
💾 Saved to: output/jobs_2026-06-10_120451.csv
```

### 5.5 Verification

```bash
python main.py
# Enter: "data scientist"
# Check: output/ folder for new CSV
# Verify: CSV has correct columns, no duplicates, multiple sources
```

---

## Phase 6 — Years of Experience (YOE) Extraction

**Goal:** Extract and normalize Years of Experience (YOE) requirements from all three target portals to display in a new `experience_required` CSV column.

### 6.1 Requirements & Approach
1. **RemoteOK**: Parse the position title and tag lists using regular expression patterns (e.g., `\b[0-9]+\+?\s*(?:-\s*[0-9]+\+?\s*)?(?:years?|yrs?)\b`). Map standard tag keywords (`Senior`, `Junior`, `Intern`) as fallback.
2. **Naukri**: Extract via BeautifulSoup selector `.expwdth` (span) in the static HTML fallback and parse Firecrawl markdown structures.
3. **Wellfound**: Retrieve from bold-bullet structures (e.g., lines containing `* **Experience:**`) or match text using regex.
4. **Defaulting**: Set default value to `"Not Specified"` if no experience range can be parsed.

---

## Phase 7 — Pagination & Date-Based Filtering

**Goal:** Implement page-by-page scraping and date threshold checks (past N days) to scrape complete datasets without fetching older postings or wasting API credits.

### 7.1 Multi-Page Pagination Workflows
* **RemoteOK**: The API delivers up to 200 of the most recent active jobs in a single request. No pagination loops are required.
* **Naukri**:
  - Sequential request loop: Request page `1`, page `2`, page `3`, etc. by appending page suffixes (e.g., `-2`, `-3`) to the URL search slug or passing `?pageNo=X`.
  - Termination condition: If a page yields no results, or if we parse a job posted older than the N-day limit (e.g. `4 days ago`), halt page loops.
* **Wellfound**:
  - Pass scrolling/wait parameters to Firecrawl's scrape endpoint options to load additional jobs dynamically.
  - Traverse pagination paths if available, filtering locally based on the relative age of the postings.

### 7.2 Date Filtering Logic
Develop a date validation helper `is_within_days(date_str: str, max_days: int) -> bool` inside a new helper module:
- **Absolute ISO strings** (RemoteOK): Parse via `datetime.fromisoformat()` and calculate delta.
- **Relative text** (Naukri & Wellfound): Match strings against common patterns:
  - <= max_days: `"Today"`, `"Yesterday"`, `"Just posted"`, `"1 day ago"`, `"2 days ago"`, `"3 days ago"`, `"active 2 days ago"`.
  - > max_days: `"4 days ago"`, `"1 week ago"`, `"30+ days ago"`, `"active 1 week ago"`.
- **Absolute text** (Naukri): Match `"13 Jun"` by appending current year and comparing.

### 7.3 CLI Interface Extension
Extend the `main.py` entry point:
- Add a new command line argument `-d` / `--days` (defaulting to `3`).
- Pass the days argument into scraper routines to dynamically control pagination thresholds.

---

## Phase 8 — Location-Based Filtering

**Goal:** Allow users to target jobs in specific locations (e.g. "Delhi") by passing it via CLI or interactive prompt, and filtering listings across all three platforms.

### 8.1 Requirements & Approach
1. **Scraper Contract**: Add `location: str = None` parameter to the `scrape` method in `BaseScraper` contract.
2. **Naukri Scraper**:
   - Construct search URL targeting specific locations if provided, using Naukri's URL convention: `f"{clean_title}-jobs-in-{clean_location}"`.
   - Fallback local filter: check if the parsed location string contains the location search query case-insensitively, OR if the job location contains "Remote", "Worldwide", or "Anywhere".
3. **RemoteOK & Wellfound Scrapers**:
   - Perform local post-filtering on the parsed listing results.
   - Remote-Inclusive Strategy: Because all RemoteOK jobs are remote and Wellfound lists many remote positions, if a location filter is active, jobs marked "Remote", "Worldwide", "Anywhere", or left blank are treated as matching to prevent them from being incorrectly filtered out. Otherwise, target location must be a case-insensitive substring of the job location.
4. **Interactive Prompt**: Prompt the user for a location if not supplied via CLI; if left empty, default to global search (None).

---

## Phase Summary

| Phase | What's Built | Key File(s) | Scraping Method |
|-------|-------------|-------------|-----------------|
| **1** | Project scaffold, base class, CSV writer | `base_scraper.py`, `csv_writer.py` | — |
| **2** | RemoteOK scraper | `remoteok_scraper.py` | Public API → JSON |
| **3** | Naukri scraper | `naukri_scraper.py` | `requests` + `BeautifulSoup` |
| **4** | Wellfound scraper | `wellfound_scraper.py` | Firecrawl |
| **5** | Orchestrator + CSV output | `main.py` | All combined |
| **6** | Years of Experience (YOE) Extraction | `remoteok_scraper.py`, `naukri_scraper.py`, `wellfound_scraper.py` | Parsed from text, HTML, and markdown |
| **7** | Pagination & Date-Based Filtering | `main.py`, scrapers, and date helper | Multi-page looping and date threshold filtering |
| **8** | Location-Based Filtering | `main.py` and scrapers | Targeted URL building and local location matching |

---

## Execution Order & Dependencies

```mermaid
graph TD
    P1["Phase 1: Setup"]
    P2["Phase 2: RemoteOK"]
    P3["Phase 3: Naukri"]
    P4["Phase 4: Wellfound"]
    P5["Phase 5: Orchestrator"]
    P6["Phase 6: YOE Extraction"]
    P7["Phase 7: Pagination"]
    P8["Phase 8: Location Filtering"]

    P1 --> P2
    P1 --> P3
    P1 --> P4
    P2 --> P5
    P3 --> P5
    P4 --> P5
    P5 --> P6
    P6 --> P7
    P7 --> P8

    style P1 fill:#1e293b,stroke:#38bdf8,color:#f8fafc
    style P2 fill:#064e3b,stroke:#34d399,color:#f8fafc
    style P3 fill:#78350f,stroke:#fbbf24,color:#f8fafc
    style P4 fill:#4c1d95,stroke:#a78bfa,color:#f8fafc
    style P5 fill:#7f1d1d,stroke:#f87171,color:#f8fafc
    style P6 fill:#854d0e,stroke:#facc15,color:#f8fafc
    style P7 fill:#3b0764,stroke:#c084fc,color:#f8fafc
    style P8 fill:#0f766e,stroke:#2dd4bf,color:#f8fafc
```

> **Note:** Phase 8 adds CLI arguments and scraper parameter mapping to execute location-targeted searches, with local filtering fallbacks.

---

## Risk Register

| Risk | Impact | Mitigation |
|------|--------|------------|
| Naukri changes HTML structure | Scraper breaks | Isolate selectors as constants; log warnings on parse failures |
| Wellfound blocks Firecrawl | No Wellfound results | Graceful degradation — other scrapers still run |
| RemoteOK rate-limits requests | Temporary 429 errors | Add retry with exponential backoff |
| Firecrawl free tier quota exceeded | Wellfound scraper stops | Monitor usage; cache results locally |
| CSV encoding issues (Unicode company names) | Garbled output | Use `utf-8-sig` encoding in CSV writer |
| Multi-page scraping triggers bot blocks | Naukri block / rate-limit | Keep requests sequential, add random sleep delays between pages, keep page limit reasonable |
| Date parsing fails on new formats | Jobs filtered out incorrectly | Add comprehensive unit tests, log warnings for unrecognized date formats, and fallback to including the job |
| Location mismatch in local filters | Valid jobs filtered out | Use lenient case-insensitive substring checks (e.g. check if filter string matches part of location) |


