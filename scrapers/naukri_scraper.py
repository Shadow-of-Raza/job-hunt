import os
import re
import logging
import requests
import time
import random
from bs4 import BeautifulSoup
from datetime import datetime, timezone
from dotenv import load_dotenv
from firecrawl import Firecrawl
from scrapers.base_scraper import BaseScraper
from utils.date_parser import is_within_days

logger = logging.getLogger(__name__)

# CSS Selectors isolated for fallback HTML scraping (standard BS4 mode)
SELECTORS = {
    "job_card": "div.srp-jobtuple-wrapper",
    "title": "a.title",
    "company": "a.comp-name",
    "location": "span.locWdth",
    "experience": "span.expwdth",
    "salary": ".sal-wrap span",
    "tags": "ul.tags-gt li",
    "date": "span.job-post-day",
}

class NaukriScraper(BaseScraper):
    """Scraper implementation for Naukri platform. Supports dynamic Firecrawl rendering and static HTML fallback."""
    
    BASE_URL = "https://www.naukri.com"
    
    def __init__(self):
        # Load environment variables
        load_dotenv()
        self.api_key = os.getenv("FIRECRAWL_API_KEY")
        
        # Initialize Firecrawl client if key is set and not a placeholder
        if self.api_key and self.api_key != "your_firecrawl_api_key_here":
            self.app = Firecrawl(api_key=self.api_key)
        else:
            self.app = None
            logger.warning("FIRECRAWL_API_KEY not configured or is placeholder. Naukri scraper will fall back to static HTTP.")

    def _build_slug(self, job_title: str, location: str = None) -> str:
        """Converts a job title and location to a URL slug (e.g. 'python-developer-jobs-in-delhi')."""
        clean_title = "-".join([word.strip().lower() for word in job_title.split() if word.strip()])
        if not clean_title:
            base = "jobs"
        else:
            base = f"{clean_title}-jobs"
            
        if location:
            clean_loc = "-".join([word.strip().lower() for word in location.split() if word.strip()])
            return f"{base}-in-{clean_loc}"
        return base
        
    def scrape(self, job_title: str, max_days: int = 3, location: str = None) -> list[dict]:
        """
        Fetches search results page from Naukri.com and parses job listings.
        Uses Firecrawl for dynamic Javascript rendering if available, else static HTTP request fallback.
        Paginates up to 5 pages or until jobs are older than max_days.
        
        Args:
            job_title (str): The job title to search for.
            max_days (int): The maximum days ago a job could be posted.
            location (str): The location filter to apply.
            
        Returns:
            list[dict]: A list of job dicts matching the unified schema.
        """
        slug = self._build_slug(job_title, location)
        
        all_jobs = []
        page = 1
        max_pages = 5
        scraped_at = datetime.now(timezone.utc).isoformat()
        
        while page <= max_pages:
            if page == 1:
                url = f"{self.BASE_URL}/{slug}"
            else:
                url = f"{self.BASE_URL}/{slug}-{page}"
                
            page_jobs = []
            
            # 1. Try Firecrawl if initialized
            if self.app:
                logger.info(f"Scraping Naukri page {page} via Firecrawl. Target URL: {url}")
                try:
                    document = self.app.scrape(url, formats=['markdown'])
                    markdown_content = document.markdown if document else ""
                    if markdown_content:
                        page_jobs = self._parse_markdown(markdown_content)
                except Exception as e:
                    logger.error(f"Firecrawl Naukri page {page} scrape failed: {e}")
                    if page == 1:
                        logger.info("Falling back to static HTTP for page 1.")
                    else:
                        break
            
            # 2. Fallback to static HTTP request + BeautifulSoup parsing
            if not page_jobs:
                logger.info(f"Scraping Naukri page {page} via static HTTP. Target URL: {url}")
                headers = {
                    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
                    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8",
                    "Accept-Language": "en-US,en;q=0.9",
                    "Referer": "https://www.google.com/"
                }
                
                try:
                    if page > 1:
                        sleep_time = random.uniform(1.5, 3.0)
                        logger.info(f"Sleeping for {sleep_time:.2f}s before request...")
                        time.sleep(sleep_time)
                        
                    response = requests.get(url, headers=headers, timeout=15)
                    response.raise_for_status()
                    
                    soup = BeautifulSoup(response.text, "lxml")
                    cards = soup.select(SELECTORS["job_card"])
                    logger.info(f"Parsed page {page}. Found {len(cards)} job card elements.")
                    
                    for card in cards:
                        title_elem = card.select_one(SELECTORS["title"])
                        if not title_elem:
                            continue
                            
                        title = title_elem.text.strip()
                        
                        job_href = title_elem.get("href", "")
                        if job_href and not job_href.startswith("http"):
                            job_url = f"{self.BASE_URL}{job_href}"
                        else:
                            job_url = job_href
                            
                        company_elem = card.select_one(SELECTORS["company"])
                        company = company_elem.text.strip() if company_elem else ""
                        
                        loc_elem = card.select_one(SELECTORS["location"])
                        job_loc = loc_elem.text.strip() if loc_elem else ""
                        
                        # Filter by location if specified
                        if location:
                            loc_lower = location.lower()
                            job_loc_lower = (job_loc or "").lower()
                            is_match = (
                                loc_lower in job_loc_lower or
                                "remote" in job_loc_lower or
                                "worldwide" in job_loc_lower or
                                "anywhere" in job_loc_lower
                            )
                            if not is_match:
                                continue
                            
                        sal_elem = card.select_one(SELECTORS["salary"])
                        salary = sal_elem.text.strip() if sal_elem else ""
                        
                        tag_elems = card.select(SELECTORS["tags"])
                        tags = ", ".join([t.text.strip() for t in tag_elems if t.text.strip()])
                        
                        date_elem = card.select_one(SELECTORS["date"])
                        date_posted = date_elem.text.strip() if date_elem else ""
                        
                        exp_elem = card.select_one(SELECTORS["experience"])
                        experience = exp_elem.text.strip() if exp_elem else "Not Specified"
                        
                        job = {
                            "job_title": title,
                            "company": company,
                            "location": job_loc or "Remote",
                            "experience_required": experience or "Not Specified",
                            "salary": salary,
                            "job_url": job_url,
                            "tags": tags,
                            "date_posted": date_posted,
                            "source": "naukri",
                            "scraped_at": scraped_at
                        }
                        page_jobs.append(job)
                except requests.RequestException as e:
                    logger.error(f"Error requesting Naukri page {page}: {e}")
                    if page == 1:
                        raise RuntimeError(f"Naukri request failed: {e}")
                    else:
                        break
                        
            if not page_jobs:
                logger.info("No more jobs found on this page. Stopping pagination.")
                break
                
            valid_page_jobs = []
            all_older_than_limit = True
            
            for job in page_jobs:
                # Filter by location if specified
                job_location = job.get("location", "") or ""
                if location:
                    loc_lower = location.lower()
                    job_loc_lower = job_location.lower()
                    is_match = (
                        loc_lower in job_loc_lower or
                        "remote" in job_loc_lower or
                        "worldwide" in job_loc_lower or
                        "anywhere" in job_loc_lower
                    )
                    if not is_match:
                        logger.debug(f"Filtering out Naukri job in other location: {job['job_title']} in {job_location}")
                        continue
                    
                dt = job.get("date_posted", "")
                if is_within_days(dt, max_days):
                    valid_page_jobs.append(job)
                    all_older_than_limit = False
                else:
                    logger.debug(f"Filtering out older Naukri job: {job['job_title']} posted {dt}")
                    
            all_jobs.extend(valid_page_jobs)
            
            if all_older_than_limit:
                logger.info(f"All jobs on page {page} are older than {max_days} days. Stopping pagination.")
                break
                
            page += 1
            
        logger.info(f"Naukri scraper completed. Extracted {len(all_jobs)} jobs across {page-1} pages.")
        return all_jobs

    def _parse_markdown(self, markdown_text: str) -> list[dict]:
        """Parses Firecrawl's markdown content to extract Naukri job details."""
        lines = markdown_text.splitlines()
        jobs = []
        scraped_at = datetime.now(timezone.utc).isoformat()
        
        # Match H2 headers of the form: ## [Java Developer (Pan India).](https://www.naukri.com/job-listings-...)
        job_header_pattern = re.compile(r"^##\s*\[([^\]]+)\]\((https?://(?:www\.)?naukri\.com/job-listings-[^)]+)\)")
        
        for idx, line in enumerate(lines):
            match = job_header_pattern.match(line.strip())
            if not match:
                continue
                
            title = match.group(1).strip()
            # Strip hover title parts from url
            job_url = match.group(2).strip().split()[0]
            
            company = ""
            experience = ""
            salary = ""
            location = ""
            tags = []
            date_posted = ""
            
            # Scan forward up to 30 lines
            scan_limit = min(len(lines), idx + 30)
            for j in range(idx + 1, scan_limit):
                sub_line = lines[j].strip()
                if not sub_line:
                    continue
                    
                # Stop if we reach another job header
                if job_header_pattern.match(sub_line):
                    break
                    
                # Extract Company Name from a markdown link format
                if not company:
                    comp_match = re.search(r"\[([^\]]+)\]\(https?://(?:www\.)?naukri\.com/[^/]+-jobs-careers-[^)]+\)", sub_line)
                    if comp_match:
                        company = comp_match.group(1).strip()
                        
                # Extract Experience, Salary, and Location
                if not location and ("Yrs" in sub_line or "Lacs" in sub_line or "PA" in sub_line or any(m in sub_line for m in ["Jan","Feb","Mar","Apr","May","Jun","Jul","Aug","Sep","Oct","Nov","Dec"])):
                    # Clean up any markdown link formats in this line
                    clean_line = re.sub(r"\[[^\]]+\]\([^)]+\)", "", sub_line).strip()
                    
                    # Check experience
                    exp_match = re.search(r"(\d+(?:-\d+)?\s*Yrs)", clean_line)
                    if exp_match:
                        experience = exp_match.group(1).strip()
                        clean_line = clean_line.replace(experience, "").strip()
                        
                    # Check date (e.g. 13 Jun)
                    date_prefix_match = re.search(r"(\d+\s+(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec))", clean_line, re.IGNORECASE)
                    if date_prefix_match:
                        date_prefix = date_prefix_match.group(1)
                        clean_line = clean_line.replace(date_prefix, "").strip()
                        
                    # Check salary
                    sal_match = re.search(r"([0-9\.\-]+\s*Lacs?\s*PA)", clean_line, re.IGNORECASE)
                    if sal_match:
                        salary = sal_match.group(1).strip()
                        clean_line = clean_line.replace(salary, "").strip()
                        
                    location = clean_line.strip()
                    
                # Extract tags (skills)
                if sub_line.startswith("- "):
                    tag_name = sub_line[2:].strip()
                    if tag_name.lower() not in ["relevance", "date", "save", "share"]:
                        tags.append(tag_name)
                        
                # Extract posted date
                if not date_posted and "save" in sub_line:
                    date_match = re.search(r"([A-Za-z0-9\s\|]+)\s*save", sub_line, re.IGNORECASE)
                    if date_match:
                        pot_date = date_match.group(1).strip()
                        if any(x in pot_date.lower() for x in ["ago", "now", "hour", "day", "week", "month", "today", "yesterday"]):
                            date_posted = pot_date
                            
            # Clean title suffix (hover titles)
            title = re.sub(r'\s*\.\s*$', '', title)
            
            job = {
                "job_title": title,
                "company": company or "Unknown Company",
                "location": location or "Remote",
                "experience_required": experience or "Not Specified",
                "salary": salary,
                "job_url": job_url,
                "tags": ", ".join(tags),
                "date_posted": date_posted or "Active",
                "source": "naukri",
                "scraped_at": scraped_at
            }
            jobs.append(job)
            
        logger.info(f"Naukri Firecrawl parser completed. Extracted {len(jobs)} jobs.")
        return jobs
