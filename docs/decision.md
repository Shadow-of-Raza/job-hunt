# Job Agent — Decision Log

This document records the architectural decisions, compromises, and design choices made during the development of the Job Agent project.

---

## Decision 1: Platform Data Collection Strategies

*   **Date:** 2026-06-10
*   **Status:** Approved
*   **Context:**
    We need to extract job listings from Naukri, RemoteOK, and Wellfound. Each platform has distinct technological requirements and protections.
*   **Decision:**
    1.  **RemoteOK**: Use their public `/api` endpoint. Since it's fast, structured, and does not require authentication, it is the primary and fastest source.
    2.  **Naukri**: Use direct HTTP requests + BeautifulSoup parsing. Naukri's search listings are server-rendered, so we avoid browser automation (Selenium/Playwright) to minimize resource usage.
    3.  **Wellfound**: Use **Firecrawl** API to execute client-side JavaScript rendering and handle Cloudflare bypass, instead of setting up and maintaining a local browser automation profile.
*   **Consequences:**
    - RemoteOK will execute in milliseconds.
    - Naukri will be lightweight but sensitive to class/selector updates.
    - Wellfound relies on external API key configuration (`FIRECRAWL_API_KEY`) and usage limits, but is highly robust against local setup issues.

---

## Decision 2: Deduplication and Storage Rules

*   **Date:** 2026-06-10
*   **Status:** Approved
*   **Context:**
    Running the agent multiple times or combining sources can result in duplicate postings.
*   **Decision:**
    - Unify all listings into a 9-column schema.
    - Deduplicate jobs using the composite key: `(job_title, company, source)` case-insensitively.
    - Write files using `utf-8-sig` encoding (UTF-8 with Byte Order Mark) to ensure Excel compatibility on Windows platforms out of the box.
    - Save files with a timestamp prefix (`jobs_YYYY-MM-DD_HHMMSS.csv`) to preserve history and prevent accidental overwrites.

---

## Decision 3: RemoteOK Local Title Filtering & Match Logic

*   **Date:** 2026-06-10
*   **Status:** Approved
*   **Context:**
    RemoteOK's `/api` returns all active job listings at once. We must filter the list locally based on the search query.
*   **Decision:**
    - Split the search query (e.g. "python developer") into separate space-delimited terms.
    - Match **all** terms case-insensitively against the job title (`position`) and/or its `tags`.
*   **Consequences:**
    - High recall: captures a job like "Developer (Python/Django)" when searching for "Python Developer".
    - Avoids false-positives that would arise from simple title-only exact matches.

---

## Decision 4: Industry Standard UTC Timezone Handling

*   **Date:** 2026-06-10
*   **Status:** Approved
*   **Context:**
    Python 3.12+ deprecates `datetime.utcnow()` which raises warnings during test execution.
*   **Decision:**
    - Replaced all raw `utcnow()` calls with timezone-aware `datetime.now(timezone.utc)` calls for generating `scraped_at` timestamps.
*   **Consequences:**
    - Future-proofs the codebase against removal of `utcnow()` in upcoming Python versions.
    - Eliminates deprecation warnings from unit test logs.

---

## Decision 5: Naukri Search URL Slug Building

*   **Date:** 2026-06-10
*   **Status:** Approved
*   **Context:**
    Naukri search functionality uses URL routing segments instead of query parameters (e.g., `https://www.naukri.com/python-developer-jobs`).
*   **Decision:**
    - Split input search title by whitespace, convert words to lowercase, join using hyphens, and append `-jobs`.
*   **Consequences:**
    - Integrates seamlessly with Naukri's server-side URL routing system for jobs listings page generation.

---

## Decision 6: Naukri Selector Abstraction & Class-first Targeting

*   **Date:** 2026-06-10
*   **Status:** Approved
*   **Context:**
    Naukri's HTML markup is subject to frequent updates. For example, the salary element container varies between `div` and `span` under the class `sal-wrap`.
*   **Decision:**
    - Abstract all parsing selectors to a top-level dictionary (`SELECTORS`).
    - Use class-based matching (e.g. `".sal-wrap span"`) instead of rigid tag-and-class combinations (e.g. `"span.sal-wrap span"`).
*   **Consequences:**
    - Maximizes resilience to container tag refactoring.
    - Simplifies updates; any future markup adjustments only require editing the selectors dictionary.

---

## Decision 7: Wellfound URL Slug Building

*   **Date:** 2026-06-10
*   **Status:** Approved
*   **Context:**
    Wellfound indexes jobs by role paths (e.g., `https://wellfound.com/role/data-scientist`).
*   **Decision:**
    - Generate role slugs by splitting search queries into lowercase, hyphen-connected strings.
*   **Consequences:**
    - Allows the scraper to target pre-filtered role landing pages, reducing search payload sizes.

---

## Decision 8: Structured Markdown Parsing Priority

*   **Date:** 2026-06-10
*   **Status:** Approved
*   **Context:**
    Markdown returned from Firecrawl contains a mixture of structured list items (e.g. `* **Salary:** $120,000`) and unstructured text descriptions. Simple regex lookups can truncate data (e.g. matching only `$150,000` from `$150,000 plus 0.2% equity`).
*   **Decision:**
    - Prioritize matching bold-bullet patterns (e.g. lines starting with `* **[Field Name]**`) to extract the entire line value.
    - Fallback to generic regex patterns only when structural matching fails.
*   **Consequences:**
    - Preserves complete context details (like equity, currency details, or multi-city locations).
    - Maximizes scraper accuracy on structured tables/lists.

---

## Decision 9: CLI Console Output Encoding Safety

*   **Date:** 2026-06-10
*   **Status:** Approved
*   **Context:**
    Windows command-line shells (CMD/PowerShell) typically defaults to non-UTF-8 console encodings (e.g. CP1252). Attempting to print emojis or non-ASCII characters (like em-dashes) directly to `stdout` causes `UnicodeEncodeError` exceptions.
*   **Decision:**
    - Avoid using raw emojis and special unicode punctuation inside `print` statements in `main.py`.
    - Use plain-text ASCII representations (like `[*]`, `[+]`, `[-]`, `[!]`) for CLI logging blocks.
*   **Consequences:**
    - Ensures the tool operates cleanly across all default Windows CLI systems without crashing.

---

## Decision 10: Scraper Fault Isolation & Consolidation

*   **Date:** 2026-06-10
*   **Status:** Approved
*   **Context:**
    Web scrapers are highly volatile. One platform could be down, blocked, or change structure at any time.
*   **Decision:**
    - Execute each scraper inside a separate `try/except` loop block inside `main.py`.
    - Catch all exceptions, log details for debugging, but proceed to next scraper.
*   **Consequences:**
    - Implements robust graceful degradation; the orchestrator will output any jobs successfully retrieved from other sites even if one fails.

---

## Decision 11: RemoteOK Smart Tag-Based Querying & Regex Word-Boundary Matching

*   **Date:** 2026-06-10
*   **Status:** Approved
*   **Context:**
    RemoteOK's default `/api` endpoint returns only the latest 100-200 jobs. A search for specific technologies like "Java" often results in 0 matches because the latest general feed lacks active listings for that key. Additionally, simple substring matches (e.g. searching for `"java"` or `"go"`) matching against tags (like `"javascript"`, `"django"`) lead to false positives.
*   **Decision:**
    - Modified the scraper to parse words in the job title, filter out generic terms (like `senior`, `developer`, `engineer`), and pass the first technical term as a query tag (e.g. `https://remoteok.com/api?tag=java`).
    - Upgraded the local filter engine to compile terms into strict word-boundary regexes (`\bkeyword\b`) for matching both position titles and tag lists.
*   **Consequences:**
    - Retrieves targeted listings for specific technologies that are stored in the RemoteOK database but not present in the default latest feed.
    - Completely eliminates false positive matches (e.g. "Java Developer" will no longer match a Vue Front End Developer position that contains the "javascript" tag).

---

## Decision 12: Naukri Dynamic JS Rendering Fallback to Firecrawl

*   **Date:** 2026-06-10
*   **Status:** Approved
*   **Context:**
    Naukri serves client-side Next.js app shells when requested via standard Python requests. The actual listings are loaded dynamically via JS, meaning traditional BeautifulSoup HTML scrapers find 0 listings. Direct API access returns 406 Recaptcha required.
*   **Decision:**
    - Upgraded `NaukriScraper` to check for `FIRECRAWL_API_KEY` and perform dynamic JS rendering via Firecrawl's scrape endpoint (which bypasses bot checks and fetches the fully populated React page).
    - Wrote a robust markdown parser to parse Firecrawl's markdown output, extracting title, company, location, salary, tags, and posting date.
    - Implemented a graceful fallback to traditional BeautifulSoup static HTML scraping if the API key is not configured or the Firecrawl request fails, ensuring test coverage and offline runs continue to operate.
*   **Consequences:**
    - Naukri scraper is now highly resilient and retrieves real-time active job listings.
    - Graceful fallback ensures existing unit tests continue to function.

---

## Decision 13: YOE Field Extraction and Normalization

*   **Date:** 2026-06-10
*   **Status:** Approved
*   **Context:**
    Job seekers want to see the Years of Experience (YOE) required for each job listing directly in the output CSV, avoiding the need to click each link to check qualifications.
*   **Decision:**
    1.  **Unified Schema Update**: Add the `experience_required` field in the 4th column (between `location` and `salary`) across the orchestrator, scrapers, and CSV writer.
    2.  **RemoteOK Parsing Logic**: Since RemoteOK has no explicit YOE fields, extract experience using regex from position titles (e.g. mapping `\b[0-9]+\+?\s*(?:-\s*[0-9]+\+?\s*)?(?:years?|yrs?)\b` pattern) or parsing keyword tags (`Senior`, `Junior`, `Internship`, `Lead`).
    3.  **Naukri Parsing Logic**: Extract YOE from BeautifulSoup selectors (`span.expwdth`) for static HTML parsing and map lists from Firecrawl markdown headers.
    4.  **Wellfound Parsing Logic**: Parse experience from markdown list bullet patterns (e.g., matching lines with `* **Experience:**`) or searching text using regex.
    5.  **Default Handling**: Default missing fields to `"Not Specified"` rather than empty strings to maintain consistent data format.
*   **Consequences:**
    - Unified output contains experience metrics for easy filtering.
    - Tests and mock data updated to assert correct extraction and column alignment.

---

## Decision 14: Multi-Page Pagination & Date-Based Filtering

*   **Date:** 2026-06-10
*   **Status:** Approved
*   **Context:**
    Prior versions of the Job Agent scraped only a single page of results for each platform, yielding few jobs. Additionally, users wanted the ability to filter listings to only those posted within the past N days (e.g. 3 days) at execution time to get fresh datasets.
*   **Decision:**
    1.  **Expose Days Constraint**: Added a `-d`/`--days` integer flag (default: 3) to the command-line interface and updated the interactive prompt.
    2.  **Date Parsing Helper**: Implemented a comprehensive date parsing utility (`is_within_days`) in `utils/date_parser.py` capable of analyzing ISO 8601 timestamps, relative terms (e.g., `"Today"`, `"3 days ago"`, `"1 week ago"`), and absolute formats (e.g., `"13 Jun"`).
    3.  **Sequential Pagination Loops**: Modified `NaukriScraper` to request sequential page numbers (`-2`, `-3`, etc.) up to a maximum limit (5 pages) or until encountering jobs older than the requested day threshold.
    4.  **Local Filtering**: Filtered scraped results locally for platforms where pagination or server-side filtering is not natively supported or is credit-intensive (RemoteOK and Wellfound).
    5.  **Graceful Fallbacks**: Defaulted unparseable or missing date values to `True` (include in results) to prevent losing potentially valid postings.
*   **Consequences:**
    - Conserves API keys and credits (e.g., Firecrawl) by halting pagination requests early when older jobs are detected.
    - Prevents rate-limiting and bot blocks in fallback HTML mode by introducing randomized sleep delays between pages.
    - Captures significantly larger, highly fresh datasets.

---

## Decision 15: Location-Based Filtering

*   **Date:** 2026-06-10
*   **Status:** Approved
*   **Context:**
    Users want to search for jobs in specific locations (e.g., "Delhi") rather than just globally. If a location is omitted, it should default to global.
*   **Decision:**
    1.  **Orchestrator Arguments:** Expose a `-l`/`--location` option in `main.py` and update the interactive query prompts.
    2.  **Scraper Contract:** Add `location: str = None` to `BaseScraper.scrape` signature.
    3.  **Naukri Slug-based Fetching:** In `NaukriScraper`, append `-in-<location>` to the URL slug to query location-specific job pages directly on Naukri (e.g., `java-developer-jobs-in-delhi`).
    4.  **Local Filtering Fallback & Remote-Inclusive Matching:** Apply local string matching on all scraper platforms. RemoteOK and Wellfound do not support robust location slugs natively without API key/routing complications, so they rely on local string matching, while Naukri uses local matching as a secondary filter. To prevent remote-only postings (like all listings from RemoteOK and select listings from Wellfound/Naukri) from being filtered out incorrectly when a specific city or region is targeted, any job with a location designated as "Remote", "Worldwide", "Anywhere", or left blank is treated as compatible with any location search query.
*   **Consequences:**
    - Provides a direct URL routing capability for Naukri, improving accuracy.
    - Standardizes the location filter across all platforms under the unified schema.
    - Default behavior when no location is provided is fully backward-compatible (global search).
    - Ensures 100% of global remote jobs (such as RemoteOK listings) are successfully fetched and preserved under localized searches, while respecting regional restrictions (e.g. "USA Only" is still filtered out for a "Delhi" search).
