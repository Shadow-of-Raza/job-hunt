from abc import ABC, abstractmethod

class BaseScraper(ABC):
    """Contract that every platform scraper must follow."""

    @abstractmethod
    def scrape(self, job_title: str, max_days: int = 3, location: str = None) -> list[dict]:
        """
        Search for jobs matching `job_title`.
        
        Returns a list of dicts, each matching the unified schema:
        {
            "job_title": str,
            "company": str,
            "location": str,
            "salary": str,
            "job_url": str,
            "tags": str,          # Comma-separated
            "date_posted": str,   # ISO format if available, else descriptive/empty
            "source": str,        # "naukri", "remoteok", "wellfound"
            "scraped_at": str     # ISO 8601 timestamp
        }
        """
        pass
