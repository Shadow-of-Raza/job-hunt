import os
import re
import logging
from datetime import datetime, timezone
from dotenv import load_dotenv
from firecrawl import Firecrawl
from scrapers.base_scraper import BaseScraper
from utils.date_parser import is_within_days

logger = logging.getLogger(__name__)

class WellfoundScraper(BaseScraper):
    """Scraper implementation for Wellfound using the Firecrawl API for JS rendering and structured markdown extraction."""
    
    BASE_URL = "https://wellfound.com"
    
    def __init__(self):
        # Load environment variables
        load_dotenv()
        self.api_key = os.getenv("FIRECRAWL_API_KEY")
        
        # Initialize Firecrawl client if key is set and not a placeholder
        if self.api_key and self.api_key != "your_firecrawl_api_key_here":
            self.app = Firecrawl(api_key=self.api_key)
        else:
            self.app = None
            logger.warning("FIRECRAWL_API_KEY not configured or is a placeholder. Wellfound scraper will degrade gracefully.")

    def _build_slug(self, job_title: str) -> str:
        """Converts a job title to a lowercase hyphenated slug (e.g. 'Data Scientist' -> 'data-scientist')."""
        slug = "-".join([word.strip().lower() for word in job_title.split() if word.strip()])
        return slug or "jobs"

    def scrape(self, job_title: str, max_days: int = 3, location: str = None) -> list[dict]:
        """
        Scrapes Wellfound role page using Firecrawl and parses the resulting markdown.
        
        Args:
            job_title (str): The job title to search for.
            max_days (int): The maximum days ago a job could be posted.
            location (str): The location filter to apply.
            
        Returns:
            list[dict]: A list of job dicts matching the unified schema.
        """
        if not self.app:
            logger.error("Firecrawl API client not initialized due to missing/invalid API key.")
            return []
            
        slug = self._build_slug(job_title)
        url = f"{self.BASE_URL}/role/{slug}"
        logger.info(f"Requesting Wellfound role page via Firecrawl: {url}")
        
        try:
            # Call Firecrawl to render the page and extract markdown
            document = self.app.scrape(url, formats=['markdown'])
            markdown_content = document.markdown if document else ""
        except Exception as e:
            logger.error(f"Firecrawl scrape failed for {url}: {e}")
            raise RuntimeError(f"Firecrawl scraping error: {e}")
            
        if not markdown_content:
            logger.warning(f"Firecrawl returned empty markdown content for {url}")
            return []
            
        jobs = self._parse_markdown(markdown_content)
        
        # Filter jobs by date and location
        valid_jobs = []
        for job in jobs:
            # Filter by location if specified
            job_loc = job.get("location", "") or ""
            if location:
                loc_lower = location.lower()
                job_loc_lower = job_loc.lower()
                is_match = (
                    loc_lower in job_loc_lower or
                    "remote" in job_loc_lower or
                    "worldwide" in job_loc_lower or
                    "anywhere" in job_loc_lower
                )
                if not is_match:
                    logger.debug(f"Filtering out Wellfound job in other location: {job['job_title']} in {job_loc}")
                    continue
                
            dt = job.get("date_posted", "")
            if is_within_days(dt, max_days):
                valid_jobs.append(job)
            else:
                logger.debug(f"Filtering out older Wellfound job: {job['job_title']} posted {dt}")
                
        return valid_jobs

    def _parse_markdown(self, markdown_text: str) -> list[dict]:
        """
        Parses Firecrawl's markdown content to extract job details.
        Uses regex and line block parsing to identify listings.
        """
        jobs = []
        scraped_at = datetime.now(timezone.utc).isoformat()
        
        # Split markdown into lines
        lines = markdown_text.splitlines()
        
        # Regex to match job link headers (e.g. [Senior Developer](https://wellfound.com/jobs/123))
        job_link_pattern = re.compile(r"\[([^\]]+)\]\((https?://wellfound\.com/jobs/\d+[^)]*)\)")
        
        for idx, line in enumerate(lines):
            match = job_link_pattern.search(line)
            if not match:
                continue
                
            title = match.group(1).strip()
            job_url = match.group(2).strip()
            
            # Initialize extracted values
            company = ""
            location = "Remote"
            experience = "Not Specified"
            salary = ""
            tags = []
            date_posted = ""
            
            # Scan surrounding lines (up to 6 lines after the link) for additional details
            scan_limit = min(len(lines), idx + 7)
            for j in range(idx + 1, scan_limit):
                sub_line = lines[j].strip()
                if not sub_line:
                    continue
                    
                # If we hit another job link, stop scanning for this card
                if job_link_pattern.search(sub_line):
                    break
                    
                # Extract company if we see format like "at TechCorp" or "Company: TechCorp"
                if not company:
                    if sub_line.startswith("* **") and "**" in sub_line[4:]:
                        parts = sub_line.split("**")
                        if len(parts) >= 3 and "company" in parts[1].lower():
                            company = parts[2].strip(" :•*").strip()
                    if not company:
                        comp_match = re.search(r"(?:^at\s+|Company:\s*)([A-Za-z0-9\s\.\,\-\&]+)", sub_line, re.IGNORECASE)
                        if comp_match:
                            company = comp_match.group(1).strip()
                            
                # Extract location
                if location == "Remote" or not location:
                    if sub_line.startswith("* **") and "**" in sub_line[4:]:
                        parts = sub_line.split("**")
                        if len(parts) >= 3 and "location" in parts[1].lower():
                            location = parts[2].strip(" :•*").strip()
                    if location == "Remote" or not location:
                        loc_match = re.search(r"(?:Location|Locality):\s*([A-Za-z0-9\s\.\,\/\-]+)", sub_line, re.IGNORECASE)
                        if loc_match:
                            location = loc_match.group(1).strip()
                            
                # Extract salary
                if not salary:
                    if sub_line.startswith("* **") and "**" in sub_line[4:]:
                        parts = sub_line.split("**")
                        if len(parts) >= 3 and "salary" in parts[1].lower():
                            salary = parts[2].strip(" :•*").strip()
                    if not salary:
                        sal_match = re.search(r"(\$[0-9kK,\s\$\-–—]+|\d+%\s*equity|Salary:\s*([^\*]+))", sub_line, re.IGNORECASE)
                        if sal_match:
                            salary = sal_match.group(1).strip()
                            
                # Extract tags (usually lists of skills)
                if sub_line.startswith("* **") and "**" in sub_line[4:]:
                    parts = sub_line.split("**")
                    if len(parts) >= 3 and any(k in parts[1].lower() for k in ["skills", "tags", "technologies"]):
                        skills_str = parts[2].strip(" :•*").strip()
                        tags = [s.strip() for s in skills_str.split(",") if s.strip()]
                elif "Skills:" in sub_line or "Tags:" in sub_line:
                    parts = sub_line.split(":")
                    if len(parts) >= 2:
                        tags = [s.strip() for s in parts[1].split(",") if s.strip()]
                        
                # Extract date posted
                if not date_posted:
                    if sub_line.startswith("* **") and "**" in sub_line[4:]:
                        parts = sub_line.split("**")
                        if len(parts) >= 3 and any(k in parts[1].lower() for k in ["date", "posted", "active"]):
                            date_posted = parts[2].strip(" :•*").strip()
                    if not date_posted:
                        date_match = re.search(r"(?:posted|active|ago):\s*([A-Za-z0-9\s]+)", sub_line, re.IGNORECASE)
                        if date_match:
                            date_posted = date_match.group(1).strip()
                # Extract experience
                if experience == "Not Specified":
                    if sub_line.startswith("* **") and "**" in sub_line[4:]:
                        parts = sub_line.split("**")
                        if len(parts) >= 3 and "experience" in parts[1].lower():
                            experience = parts[2].strip(" :•*").strip()
                    if experience == "Not Specified":
                        exp_match = re.search(r"(?:experience|yoe):\s*([^\*]+)", sub_line, re.IGNORECASE)
                        if exp_match:
                            experience = exp_match.group(1).strip()
            
            # If company wasn't found in surrounding list block, check if it's in the link line itself
            if not company:
                # E.g. [Software Engineer](url) at Google
                link_line_comp = re.search(r"\) at ([A-Za-z0-9\s\.\,\-\&]+)", line, re.IGNORECASE)
                if link_line_comp:
                    company = link_line_comp.group(1).strip()
                    
            job = {
                "job_title": title,
                "company": company or "Unknown Company",
                "location": location or "Remote",
                "experience_required": experience or "Not Specified",
                "salary": salary,
                "job_url": job_url,
                "tags": ", ".join(tags),
                "date_posted": date_posted,
                "source": "wellfound",
                "scraped_at": scraped_at
            }
            jobs.append(job)
            
        logger.info(f"Parsed markdown content. Found {len(jobs)} jobs.")
        return jobs
