# 🚀 Job Agent

A high-performance, resilient, and unified Python-based Job Agent that aggregates job listings from multiple sources: **RemoteOK** (via public API), **Naukri** (via BeautifulSoup HTML parsing), and **Wellfound** (via Firecrawl API for dynamic JavaScript rendering).

All scraped listings are automatically normalised, deduplicated, and exported to an Excel-friendly UTF-8 BOM CSV dataset file.

---

## 🏗️ Architecture & Scraping Strategies

The agent implements tailored extraction workflows for each platform to maximize throughput while avoiding complex browser automation overhead where possible:

1. **RemoteOK (API)**: Fetches all active listings via the public RemoteOK JSON API, applying client-side keyword extraction across job positions and tags.
2. **Naukri (Web Scraping)**: Scrapes search listings via direct HTTP requests and `BeautifulSoup` parsing targeting SEO-friendly role paths. Selectors are isolated as constants to remain resilient against UI redesigns.
3. **Wellfound (Firecrawl API)**: Employs `Firecrawl` to execute client-side JavaScript, bypass Cloudflare challenges, and extract clean markdown contents, which are parsed locally using structured list-item pattern priorities.

```
                  ┌──────────────┐
                  │  User Input  │   (job title string)
                  └──────┬───────┘
                         │
                         ▼
          ┌─────────────────────────────┐
          │     Job Agent (main.py)     │
          │  ┌───────────────────────┐  │
          │  │ Scraper Orchestrator  │  │
          │  └──────────┬────────────┘  │
          │             │               │
          │  ┌──────────▼────────────┐  │
          │  │       Scrapers        │  │
          │  │  ┌──────────────────┐ │  │
          │  │  │ remoteok_scraper │ │  │
          │  │  └──────────────────┘ │  │
          │  │  ┌──────────────────┐ │  │
          │  │  │  naukri_scraper  │ │  │
          │  │  └──────────────────┘ │  │
          │  │  ┌──────────────────┐ │  │
          │  │  │wellfound_scraper │ │  │
          │  │  └──────────────────┘ │  │
          │  └──────────┬────────────┘  │
          │             │               │
          │  ┌──────────▼────────────┐  │
          │  │ CSV Writer (utils.py) │  │
          │  └───────────────────────┘  │
          └─────────────┬───────────────┘
                        │
                        ▼
               ┌──────────────────┐
               │  output/jobs.csv │   (Aggregated results)
               └──────────────────┘
```

---

## 🛠️ Setup & Installation

### Prerequisites
- Python 3.10+ installed.
- Valid Firecrawl API key (optional, for Wellfound scraping; sign up for free at [firecrawl.dev](https://firecrawl.dev)).

### Installation Steps

1. **Clone the repository** and navigate to the project directory:
   ```bash
   cd job-agent
   ```

2. **Install dependencies**:
   ```bash
   pip install -r requirements.txt
   ```

3. **Configure the environment**:
   Copy `.env.example` to `.env`:
   ```bash
   cp .env.example .env
   ```
   Open `.env` and add your Firecrawl API key:
   ```env
   FIRECRAWL_API_KEY=fc-your_actual_api_key_here
   ```

---

## 🚀 Usage

You can run the script via CLI arguments or let it guide you interactively.

### 1. CLI Query (Direct Search)
Provide a search title using the `-t` or `--title` flags:
```bash
python main.py --title "Data Scientist"
```

### 2. Interactive Mode
If no search title is provided, the script will prompt you:
```bash
python main.py
[?] Enter job title to search: Data Scientist
```

### 3. Verbose Logging
To view full trace logs, scraper debug information, and request URLs, append the `-v` / `--verbose` flag:
```bash
python main.py --title "Backend Developer" --verbose
```

### Output Files
All output CSVs are saved in the `output/` directory with UTC timestamps:
`output/jobs_YYYY-MM-DD_HHMMSS.csv`

---

## 📊 Unified Data Schema

Output CSV fields include:

| Column | Description | Example |
| :--- | :--- | :--- |
| `job_title` | Job position name | `Senior Data Analyst` |
| `company` | Hiring company name | `Acme Corp` |
| `location` | Location location / Remote status | `New York, NY` (or `"Remote"`) |
| `experience_required` | Years of experience required (or "Not Specified") | `3-5 Yrs`, `Senior` |
| `salary` | Estimated/parsed salary range | `$120,000 - $140,000` |
| `job_url` | Direct URL to apply or read description | `https://wellfound.com/jobs/1234` |
| `tags` | Skill tags / related keywords | `python, sql, machine learning` |
| `date_posted` | Date posted / Active relative time | `2026-06-10T12:00:00+00:00` (or `"3 days ago"`) |
| `source` | Source portal | `remoteok` / `naukri` / `wellfound` |
| `scraped_at` | Scrape execution UTC ISO timestamp | `2026-06-10T07:18:10.120434+00:00` |

---

## 🛡️ Graceful Degradation & Resilience

Web Scraping is volatile. To ensure maximum availability, the Job Agent operates under **fault isolation**:
* If one scraper fails due to network failures, cloudflare blocks, or structural layout updates, the orchestrator logs the traceback to `stderr` but **proceeds to scrapers that are still online**.
* If a `FIRECRAWL_API_KEY` is not configured, the Wellfound scraper will log a warning and degrade gracefully, returning `0` results without throwing errors.
* Duplicate jobs are deduplicated across all platforms before saving using the case-insensitive composite key: `(job_title, company, source)`.

---

## 🧪 Testing

The project is backed by a unit test suite covering API formats, parsing logic, and orchestrator pipelines.

Run the test suite:
```bash
python -m unittest discover tests
```

To run a specific test file:
```bash
python -m unittest tests/test_main.py
```
