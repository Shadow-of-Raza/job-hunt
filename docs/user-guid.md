# 📘 Job Agent User Guide

Welcome to the **Job Agent**! This guide describes how the application works, how to configure it, run searches, inspect the output, and troubleshoot any issues.

---

## 🔍 How the Job Agent Works

The Job Agent is a command-line tool that aggregates job listings from three popular job portals into a single, deduplicated, Excel-friendly CSV dataset. 

```mermaid
flowchart TD
    User["User runs Job Agent"] --> Input{"Search Query Provided?"}
    Input -- Yes --> Query["Search for Job Title"]
    Input -- No --> Prompt["Interactive Console Prompt"] --> Query
    
    Query --> ROK["RemoteOK Scraper (Smart tag queries & regex boundaries)"]
    Query --> NK["Naukri Scraper (Firecrawl JS with static HTTP fallback)"]
    Query --> WF["Wellfound Scraper (Firecrawl API)"]

    ROK --> Merge["Merge listings & Apply Unified Schema"]
    NK --> Merge
    WF --> Merge

    Merge --> Dedup["Deduplicate by (job_title, company, source)"]
    Dedup --> CSV["Write to output/jobs_YYYY-MM-DD_HHMMSS.csv"]
    CSV --> Summary["Display Summary Dashboard in Console"]

    style User fill:#1e293b,stroke:#38bdf8,color:#f8fafc
    style ROK fill:#064e3b,stroke:#34d399,color:#f8fafc
    style NK fill:#78350f,stroke:#fbbf24,color:#f8fafc
    style WF fill:#4c1d95,stroke:#a78bfa,color:#f8fafc
    style CSV fill:#7f1d1d,stroke:#f87171,color:#f8fafc
```

### Scraping Workflows

*   **RemoteOK Scraper**: Checks your job query for specific technical terms (e.g. `java`, `python`) and queries the API endpoint with `?tag=<term>`. It then performs local filtering using strict word boundaries (`\bkeyword\b`) across position titles and tag lists to eliminate false positives. Since all listings on RemoteOK are remote, when a location filter is active (e.g. Delhi), any job marked "Remote", "Worldwide", "Anywhere", or left blank is treated as compatible and included in the output.
*   **Naukri Scraper**: Performs dynamic client-side JS rendering via **Firecrawl** to bypass React shimmer page shells and anti-scraping walls, parsing the resulting markdown using structured card layouts. If the Firecrawl API key is missing or the request fails, it degrades gracefully to a static HTTP parser using `requests` + `BeautifulSoup`. When a location is targeted, it loads location-specific pages and includes both local listings and remote listings matching the profile.
*   **Wellfound Scraper**: Uses **Firecrawl** to execute JavaScript rendering and bypass Cloudflare challenges. It retrieves the rendered page as a clean markdown structure, parsing card blocks to extract title, company, location, salary, tags, and posting dates. It integrates remote-inclusive location matching, allowing remote positions to remain in results when a specific region filter is requested.

---

## 🛠️ Installation & Configuration

### 1. Requirements
- **Python**: Version 3.10 or higher.
- **Packages**: `requests`, `beautifulsoup4`, `lxml`, `firecrawl-py`, and `python-dotenv`.

### 2. Install Dependencies
Open your terminal inside the project directory and run:
```bash
pip install -r requirements.txt
```

### 3. Setup Environment Variables
To extract listings from Wellfound, you need a Firecrawl API key.
1. Copy the template:
   ```bash
   cp .env.example .env
   ```
2. Open `.env` in a text editor.
3. Replace the placeholder value with your Firecrawl API key:
   ```env
   FIRECRAWL_API_KEY=fc-your_actual_key_here
   ```
   > [!NOTE]
   > If you do not have a key, leave the placeholder value as is. The agent will run successfully but skip Wellfound listings.

---

## 🚀 How to Run the Tool

You can run the script directly through command-line arguments or using an interactive prompt.

### 1. Command-Line Arguments (Recommended)
Search for jobs by supplying the `-t` or `--title` argument, and optionally specify `-d`/`--days` and `-l`/`--location`:
```bash
python main.py --title "Java Developer" --days 3 --location Delhi
```

To perform a global search (omit the location filter):
```bash
python main.py --title "Data Scientist" --days 3
```

To enable detailed logging, add the `-v` or `--verbose` flag:
```bash
python main.py --title "Backend Developer" --verbose
```

### 2. Interactive Prompts
If you execute the script without passing a job title, you will be prompted interactively for each argument:
```bash
python main.py
[?] Enter job title to search: Frontend Engineer
[?] Enter location to filter (leave blank for global): Delhi
[?] Enter maximum age of jobs in days (default 3): 3
```
```

---

## 📂 Understanding the Output

### CSV Location
All generated CSV files are saved in the `output/` folder using a UTC date-time filename format:
`output/jobs_YYYY-MM-DD_HHMMSS.csv`

### Unified Data Columns
Each listing is mapped to a standardized schema:

| Column Header | Description | Example |
| :--- | :--- | :--- |
| `job_title` | The role's position name | `Python Developer` |
| `company` | The name of the hiring organization | `Google` |
| `location` | Geographical location or "Remote" | `Remote / Bangalore` |
| `experience_required` | Years of experience required (or "Not Specified") | `3-5 Yrs`, `Senior`, `Not Specified` |
| `salary` | Salary details (if provided) | `$120,000 - $150,000 / Year` |
| `job_url` | Direct application URL | `https://wellfound.com/jobs/1234` |
| `tags` | Comma-separated list of tags/skills | `python, django, backend` |
| `date_posted` | Relative or absolute posting date | `3 days ago` |
| `source` | Platform source | `remoteok`, `naukri`, or `wellfound` |
| `scraped_at` | The exact ISO UTC timestamp of the search | `2026-06-10T07:18:10.120434+00:00` |

### Deduplication Logic
Before writing, the agent merges listings and filters out duplicates. A listing is considered a duplicate if it matches the same case-insensitive composite signature:
`lower(job_title) + lower(company) + lower(source)`

---

## 🛡️ Troubleshooting & Graceful Degradation

The Job Agent is designed to fail gracefully. Here is how to handle common scenarios:

### 1. Wellfound Scraper Logs "Firecrawl API client not initialized"
*   **Cause**: You have not set a valid API key in your `.env` file.
*   **Resolution**: Sign up at [firecrawl.dev](https://firecrawl.dev) (free tier available) and paste your key into `.env`.
*   **Behavior**: The tool proceeds without failing, aggregating jobs from Naukri and RemoteOK.

### 2. Naukri Scraper Returns 0 Jobs
*   **Cause**: Naukri's search page might be dynamic or loaded with a React shimmer placeholder shell.
*   **Resolution**: When running in production, ensure your user-agent represents a modern browser. Check if the Naukri website class selectors have updated.
*   **Behavior**: The scraper logs the structure but exits safely without crashing the execution loop.

### 3. Windows Terminal Crashes with `UnicodeEncodeError`
*   **Cause**: Trying to print emojis or non-ASCII characters directly to standard Windows command prompts (CMD or older PowerShell) using CP1252.
*   **Resolution**: The Job Agent has been updated to print plain ASCII statuses (`[*]`, `[+]`, `[-]`). Avoid adding raw emojis to print statements in `main.py`.

---

## 🧪 Verification & Testing

To run the automated test suite and ensure all parsing modules are functioning correctly, run:
```bash
python -m unittest discover tests
```
This discovery command runs 28 tests across the codebase, asserting:
- Scraper slug builders and location-based URL structures.
- Page parser selectors and markdown pattern parsing.
- Date parser utilities and pagination termination thresholds.
- Deduplication and Excel-friendly BOM file writing.
- Failure tolerance, error isolation, and graceful fallbacks.

---

## 🎬 Demo Commands — All Scenarios

Below is a comprehensive list of commands covering every execution scenario of the Job Agent.

### 1. Show All Available Options (Help Menu)
```bash
python main.py --help
```

### 2. Run the Full Unit Test Suite
```bash
python -m unittest discover tests -v
```

### 3. Global Search — No Location Filter (Default 3 Days)
```bash
python main.py --title "Java Developer"
```

### 4. Global Search — Custom Date Range (Past 7 Days)
```bash
python main.py --title "Python Developer" --days 7
```

### 5. Global Search — Narrow Date Range (Today Only)
```bash
python main.py --title "Frontend Developer" --days 1
```

### 6. Location-Targeted Search (e.g. Delhi)
```bash
python main.py --title "Java Developer" --days 3 --location Delhi
```
> RemoteOK remote listings are **included** automatically — they are not filtered out.

### 7. Location-Targeted Search (e.g. Bangalore)
```bash
python main.py --title "Full Stack Developer" --days 3 --location Bangalore
```

### 8. Location-Targeted Search (e.g. Mumbai, Wider Window)
```bash
python main.py --title "Data Scientist" --days 7 --location Mumbai
```

### 9. Verbose Mode — With Debug Logs
```bash
python main.py --title "Backend Developer" --days 3 --location Delhi --verbose
```
> Shows which URLs are being fetched, how many job cards are parsed per page, and detailed stack traces on failures.

### 10. Interactive Mode — No CLI Arguments (User is Prompted)
```bash
python main.py
```
> You will be prompted to enter:
> 1. Job title
> 2. Location (leave blank for global)
> 3. Maximum age in days (default 3)

### 11. Different Job Roles
```bash
python main.py --title "Data Scientist" --days 3
python main.py --title "DevOps Engineer" --days 3
python main.py --title "React Developer" --days 3 --location Pune
python main.py --title "Machine Learning Engineer" --days 5
```

### 12. View Generated Output Files
```bash
dir output\
```

### 13. Open the Latest CSV in Terminal
```bash
type output\jobs_*.csv | more
```
