import logging
import requests
import re
from datetime import datetime, timezone
from scrapers.base_scraper import BaseScraper
from utils.date_parser import is_within_days

logger = logging.getLogger(__name__)

# Common non-tech/generic keywords to filter out when choosing a specific tag query
GENERIC_WORDS = {
    'senior', 'junior', 'lead', 'staff', 'principal', 'developer', 'engineer',
    'software', 'manager', 'director', 'intern', 'remote', 'work', 'from',
    'home', 'associate', 'vp', 'executive', 'analyst'
}

class RemoteOKScraper(BaseScraper):
    """Scraper implementation for RemoteOK platform using its public REST API."""
    
    API_URL = "https://remoteok.com/api"
    
    def scrape(self, job_title: str, max_days: int = 3, location: str = None) -> list[dict]:
        """
        Fetches job listings from RemoteOK API and filters them by the given job_title, max_days, and location.
        Uses smart tag querying and regex word boundaries for precise matching.
        
        Args:
            job_title (str): The job title to search for (e.g., "Python Developer").
            
        Returns:
            list[dict]: A list of job dicts matching the unified schema.
        """
        # Determine best API URL: query a specific tag if a tech keyword is present
        words = [w.strip().lower() for w in job_title.split() if w.strip()]
        tech_words = [w for w in words if w not in GENERIC_WORDS]
        
        url = self.API_URL
        if tech_words:
            url = f"{self.API_URL}?tag={tech_words[0]}"
            
        logger.info(f"Starting RemoteOK scraper for query: '{job_title}' using URL: '{url}'")
        
        # User-Agent header is required by RemoteOK to avoid 403 Forbidden errors
        headers = {
            "Accept": "application/json",
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
        }
        
        try:
            response = requests.get(url, headers=headers, timeout=15)
            response.raise_for_status()
            data = response.json()
        except requests.RequestException as e:
            logger.error(f"Error calling RemoteOK API: {e}")
            raise RuntimeError(f"RemoteOK API request failed: {e}")
        except ValueError as e:
            logger.error(f"Failed to parse RemoteOK response as JSON: {e}")
            raise RuntimeError(f"RemoteOK API returned invalid JSON: {e}")
            
        if not isinstance(data, list):
            logger.error(f"Unexpected API response format: expected list, got {type(data)}")
            return []
            
        jobs = []
        search_terms = [t.strip().lower() for t in job_title.split()]
        if not search_terms:
            return []
            
        scraped_at = datetime.now(timezone.utc).isoformat()
        
        # Element 0 is metadata, skip it
        for idx, item in enumerate(data):
            if idx == 0 and ("legal" in item or "last_updated" in item):
                continue
                
            # Extract attributes
            position = item.get("position", "") or ""
            tags_list = item.get("tags", []) or []
            
            # Filter logic: position or tags must match all parts of the job title search terms using word boundaries
            position_lower = position.lower()
            tags_lower = [t.lower() for t in tags_list]
            
            # Check if all search terms are found in either position or tags as complete words
            match = True
            for term in search_terms:
                pattern = re.compile(rf"\b{re.escape(term)}\b")
                term_in_position = bool(pattern.search(position_lower))
                term_in_tags = any(bool(pattern.search(tag)) for tag in tags_lower)
                if not (term_in_position or term_in_tags):
                    match = False
                    break
                    
            if not match:
                continue
                
            # Format salary range
            salary_min = item.get("salary_min")
            salary_max = item.get("salary_max")
            salary_str = ""
            if salary_min and salary_max:
                salary_str = f"${salary_min:,} - ${salary_max:,}"
            elif salary_min:
                salary_str = f"${salary_min:,}+"
            elif salary_max:
                salary_str = f"Up to ${salary_max:,}"
                
            date_posted = item.get("date", "") or ""
            if not is_within_days(date_posted, max_days):
                continue
                
            # Filter by location if specified
            # Since RemoteOK lists remote jobs, they are generally open globally or to broad regions.
            # We match if the target location matches the job location, OR if the job is open "Worldwide" / "Remote" / "Anywhere" / "".
            job_loc = item.get("location", "") or ""
            if location:
                loc_lower = location.lower()
                job_loc_lower = job_loc.lower()
                is_match = (
                    loc_lower in job_loc_lower or
                    "worldwide" in job_loc_lower or
                    "remote" in job_loc_lower or
                    "anywhere" in job_loc_lower or
                    job_loc_lower == ""
                )
                if not is_match:
                    continue
                
            # Create normalised job dict
            job = {
                "job_title": position,
                "company": item.get("company", "") or "",
                "location": item.get("location", "") or "Remote",
                "experience_required": self._extract_experience(position, tags_list),
                "salary": salary_str,
                "job_url": item.get("url", "") or "",
                "tags": ", ".join(tags_list),
                "date_posted": date_posted,
                "source": "remoteok",
                "scraped_at": scraped_at
            }
            jobs.append(job)
            
        logger.info(f"RemoteOK scraper completed. Found {len(jobs)} matches.")
        return jobs

    def _extract_experience(self, position: str, tags: list[str]) -> str:
        """Helper to extract experience duration or levels from RemoteOK job data."""
        exp_match = re.search(r"(\d+(?:\+|-?\d+)?\s*(?:years?|yrs?|yoe))", position, re.IGNORECASE)
        if exp_match:
            return exp_match.group(1).strip()
            
        text_to_check = (position + " " + " ".join(tags)).lower()
        if "senior" in text_to_check or "sr." in text_to_check or "lead" in text_to_check:
            return "Senior"
        if "junior" in text_to_check or "jr." in text_to_check or "entry" in text_to_check:
            return "Junior"
        if "intern" in text_to_check:
            return "Internship"
            
        return "Not Specified"

