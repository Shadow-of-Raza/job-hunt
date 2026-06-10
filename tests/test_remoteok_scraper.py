import unittest
from unittest.mock import patch, MagicMock
import requests
from scrapers.remoteok_scraper import RemoteOKScraper

class TestRemoteOKScraper(unittest.TestCase):
    def setUp(self):
        self.scraper = RemoteOKScraper()
        
        # Define mock API payload
        self.mock_payload = [
            # Metadata block
            {
                "last_updated": "2026-06-10T12:00:00Z",
                "legal": "Terms of Service details"
            },
            # Matching job 1
            {
                "position": "Senior Python Engineer",
                "company": "Tech Giants Inc",
                "location": "Berlin, Germany",
                "salary_min": 90000,
                "salary_max": 130000,
                "url": "https://remoteok.com/jobs/1",
                "tags": ["python", "django", "backend"],
                "date": "2026-06-10T08:00:00Z"
            },
            # Non-matching job 2
            {
                "position": "Frontend Specialist (React)",
                "company": "Startup Hub",
                "location": "Remote",
                "salary_min": 60000,
                "salary_max": 80000,
                "url": "https://remoteok.com/jobs/2",
                "tags": ["react", "typescript", "frontend"],
                "date": "2026-06-09T14:30:00Z"
            },
            # Matching job 3 (matches by tag)
            {
                "position": "Backend Developer",
                "company": "DataCorp",
                "location": "",
                "salary_min": 100000,
                "salary_max": 0,
                "url": "https://remoteok.com/jobs/3",
                "tags": ["python", "aws", "postgresql"],
                "date": "2026-06-08T11:15:00Z"
            }
        ]

    @patch("scrapers.remoteok_scraper.requests.get")
    def test_scrape_filtering_and_mapping(self, mock_get):
        # Configure mock response
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = self.mock_payload
        mock_get.return_value = mock_response
        
        # Execute scraper searching for "Python"
        results = self.scraper.scrape("Python")
        
        # Verify call arguments
        mock_get.assert_called_once_with(f"{RemoteOKScraper.API_URL}?tag=python", headers=unittest.mock.ANY, timeout=15)
        
        # Should return job 1 and job 3 (job 3 has python tag)
        self.assertEqual(len(results), 2, f"Expected 2 matches, got {len(results)}")
        
        # Verify job 1 normalization details
        job1 = results[0]
        self.assertEqual(job1["job_title"], "Senior Python Engineer")
        self.assertEqual(job1["company"], "Tech Giants Inc")
        self.assertEqual(job1["location"], "Berlin, Germany")
        self.assertEqual(job1["experience_required"], "Senior")
        self.assertEqual(job1["salary"], "$90,000 - $130,000")
        self.assertEqual(job1["job_url"], "https://remoteok.com/jobs/1")
        self.assertEqual(job1["tags"], "python, django, backend")
        self.assertEqual(job1["date_posted"], "2026-06-10T08:00:00Z")
        self.assertEqual(job1["source"], "remoteok")
        self.assertTrue(job1["scraped_at"])
        
        # Verify job 3 normalization details (partial salary_min info)
        job2 = results[1]
        self.assertEqual(job2["job_title"], "Backend Developer")
        self.assertEqual(job2["company"], "DataCorp")
        self.assertEqual(job2["location"], "Remote")  # Falls back to Remote
        self.assertEqual(job2["experience_required"], "Not Specified")
        self.assertEqual(job2["salary"], "$100,000+")
        self.assertEqual(job2["tags"], "python, aws, postgresql")

    @patch("scrapers.remoteok_scraper.requests.get")
    def test_api_network_failure(self, mock_get):
        # Configure mock to raise a network connection error
        mock_get.side_effect = requests.RequestException("Connection refused")
        
        # Verify scraper raises RuntimeError
        with self.assertRaises(RuntimeError):
            self.scraper.scrape("Python")

    @patch("scrapers.remoteok_scraper.requests.get")
    def test_api_invalid_json(self, mock_get):
        # Configure mock to return successful status but invalid JSON content
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.side_effect = ValueError("Invalid JSON control character")
        mock_get.return_value = mock_response
        
        # Verify scraper raises RuntimeError
        with self.assertRaises(RuntimeError):
            self.scraper.scrape("Python")

    @patch("scrapers.remoteok_scraper.requests.get")
    def test_scrape_date_filtering(self, mock_get):
        from datetime import datetime, timezone, timedelta
        now = datetime.now(timezone.utc)
        
        # Configure mock payload with jobs that have different ages
        mock_payload = [
            {"position": "Metadata"}, # Skip index 0
            {
                "position": "Python Developer",
                "company": "Company A",
                "date": now.isoformat()
            },
            {
                "position": "Python Developer",
                "company": "Company B",
                "date": (now - timedelta(days=2)).isoformat()
            },
            {
                "position": "Python Developer",
                "company": "Company C",
                "date": (now - timedelta(days=4)).isoformat()
            }
        ]
        
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = mock_payload
        mock_get.return_value = mock_response
        
        # Run search with max_days=3
        results = self.scraper.scrape("Python", max_days=3)
        # Should return Company A and Company B, but NOT Company C
        self.assertEqual(len(results), 2)
        companies = [r["company"] for r in results]
        self.assertIn("Company A", companies)
        self.assertIn("Company B", companies)
        self.assertNotIn("Company C", companies)

    @patch("scrapers.remoteok_scraper.requests.get")
    def test_scrape_location_filtering(self, mock_get):
        mock_payload = [
            {"position": "Metadata"}, # Skip index 0
            {
                "position": "Python Developer",
                "company": "Company A",
                "location": "Berlin, Germany",
                "date": "2026-06-10T08:00:00Z"
            },
            {
                "position": "Python Developer",
                "company": "Company B",
                "location": "New York, USA",
                "date": "2026-06-10T08:00:00Z"
            }
        ]
        
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = mock_payload
        mock_get.return_value = mock_response
        
        # Filter by location = "Berlin"
        results = self.scraper.scrape("Python", location="Berlin")
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]["company"], "Company A")

    @patch("scrapers.remoteok_scraper.requests.get")
    def test_scrape_location_filtering_remote_inclusive(self, mock_get):
        mock_payload = [
            {"position": "Metadata"}, # Skip index 0
            {
                "position": "Python Developer",
                "company": "Company A",
                "location": "Worldwide",
                "date": "2026-06-10T08:00:00Z"
            },
            {
                "position": "Python Developer",
                "company": "Company B",
                "location": "New York, USA",
                "date": "2026-06-10T08:00:00Z"
            },
            {
                "position": "Python Developer",
                "company": "Company C",
                "location": "Remote",
                "date": "2026-06-10T08:00:00Z"
            }
        ]
        
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = mock_payload
        mock_get.return_value = mock_response
        
        # Filter by location = "Delhi"
        # Since Company A is Worldwide and Company C is Remote, both should match. Company B (New York, USA) should be filtered out.
        results = self.scraper.scrape("Python", location="Delhi")
        self.assertEqual(len(results), 2)
        companies = [r["company"] for r in results]
        self.assertIn("Company A", companies)
        self.assertIn("Company C", companies)
        self.assertNotIn("Company B", companies)

if __name__ == "__main__":
    unittest.main()
