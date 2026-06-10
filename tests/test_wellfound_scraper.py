import unittest
from unittest.mock import patch, MagicMock
from scrapers.wellfound_scraper import WellfoundScraper

class TestWellfoundScraper(unittest.TestCase):
    def setUp(self):
        # Mock markdown output representing Firecrawl document scrape output
        self.mock_markdown = """
        # Wellfound Jobs Search
        We found the following opportunities matching your profile:
        
        ## [Lead Data Scientist](https://wellfound.com/jobs/101) at TechCorp
        * **Company:** TechCorp
        * **Location:** Remote / New York
        * **Experience:** 3-5 years
        * **Salary:** $140,000 - $180,000
        * **Skills:** Python, SQL, PyTorch, Machine Learning
        * **Date Posted:** 3 days ago
        
        Some filler advertising content in between...
        
        ## [Machine Learning Engineer](https://wellfound.com/jobs/102)
        * **Company:** AICorp
        * **Location:** San Francisco, CA
        * **Experience:** 2+ years
        * **Salary:** $150,000 plus 0.2% equity
        * **Skills:** Python, PyTorch, TensorFlow
        * **Date Posted:** 1 day ago
        
        Footer context.
        """

    def test_slug_generation(self):
        scraper = WellfoundScraper()
        self.assertEqual(scraper._build_slug("Data Scientist"), "data-scientist")
        self.assertEqual(scraper._build_slug("  Senior   Java Developer  "), "senior-java-developer")
        self.assertEqual(scraper._build_slug(""), "jobs")

    @patch("scrapers.wellfound_scraper.Firecrawl")
    def test_scrape_parsing_and_mapping(self, mock_firecrawl_cls):
        # Mock the Firecrawl client instance and its scrape method
        mock_client = MagicMock()
        mock_document = MagicMock()
        mock_document.markdown = self.mock_markdown
        mock_client.scrape.return_value = mock_document
        mock_firecrawl_cls.return_value = mock_client
        
        # Instantiate scraper with a dummy API key
        with patch.dict("os.environ", {"FIRECRAWL_API_KEY": "fc-dummy-key"}):
            scraper = WellfoundScraper()
            results = scraper.scrape("Data Scientist")
            
            # Verify Firecrawl scrape call
            mock_client.scrape.assert_called_once_with(
                "https://wellfound.com/role/data-scientist",
                formats=['markdown']
            )
            
            # Expecting 2 successfully parsed job records
            self.assertEqual(len(results), 2)
            
            # Validate job 1 fields normalization
            job1 = results[0]
            self.assertEqual(job1["job_title"], "Lead Data Scientist")
            self.assertEqual(job1["company"], "TechCorp")
            self.assertEqual(job1["location"], "Remote / New York")
            self.assertEqual(job1["experience_required"], "3-5 years")
            self.assertEqual(job1["salary"], "$140,000 - $180,000")
            self.assertEqual(job1["job_url"], "https://wellfound.com/jobs/101")
            self.assertEqual(job1["tags"], "Python, SQL, PyTorch, Machine Learning")
            self.assertEqual(job1["date_posted"], "3 days ago")
            self.assertEqual(job1["source"], "wellfound")
            self.assertTrue(job1["scraped_at"])
            
            # Validate job 2 fields normalization (company extracted from list block)
            job2 = results[1]
            self.assertEqual(job2["job_title"], "Machine Learning Engineer")
            self.assertEqual(job2["company"], "AICorp")
            self.assertEqual(job2["location"], "San Francisco, CA")
            self.assertEqual(job2["experience_required"], "2+ years")
            self.assertEqual(job2["salary"], "$150,000 plus 0.2% equity")
            self.assertEqual(job2["tags"], "Python, PyTorch, TensorFlow")
            self.assertEqual(job2["date_posted"], "1 day ago")

    @patch("scrapers.wellfound_scraper.Firecrawl")
    def test_api_network_failure(self, mock_firecrawl_cls):
        # Mock the client to raise an exception during API request
        mock_client = MagicMock()
        mock_client.scrape.side_effect = Exception("API rate limit exceeded")
        mock_firecrawl_cls.return_value = mock_client
        
        with patch.dict("os.environ", {"FIRECRAWL_API_KEY": "fc-dummy-key"}):
            scraper = WellfoundScraper()
            with self.assertRaises(RuntimeError):
                scraper.scrape("Data Scientist")

    def test_missing_api_key_graceful_degradation(self):
        # Clear environment API key and verify empty results are returned
        with patch.dict("os.environ", {"FIRECRAWL_API_KEY": ""}):
            scraper = WellfoundScraper()
            results = scraper.scrape("Data Scientist")
            self.assertEqual(results, [])

    @patch("scrapers.wellfound_scraper.Firecrawl")
    def test_scrape_date_filtering(self, mock_firecrawl_cls):
        # Mock markdown containing one recent job (1 day ago) and one old job (10 days ago)
        filtered_markdown = """
        ## [Recent Engineer](https://wellfound.com/jobs/201)
        * **Date Posted:** 1 day ago
        
        ## [Old Engineer](https://wellfound.com/jobs/202)
        * **Date Posted:** 10 days ago
        """
        mock_client = MagicMock()
        mock_document = MagicMock()
        mock_document.markdown = filtered_markdown
        mock_client.scrape.return_value = mock_document
        mock_firecrawl_cls.return_value = mock_client
        
        with patch.dict("os.environ", {"FIRECRAWL_API_KEY": "fc-dummy-key"}):
            scraper = WellfoundScraper()
            # Search with max_days=3
            results = scraper.scrape("Data Scientist", max_days=3)
            # Should only return Recent Engineer
            self.assertEqual(len(results), 1)
            self.assertEqual(results[0]["job_title"], "Recent Engineer")

    @patch("scrapers.wellfound_scraper.Firecrawl")
    def test_scrape_location_filtering(self, mock_firecrawl_cls):
        # Mock markdown containing one Berlin job and one San Francisco job
        location_markdown = """
        ## [Berlin Engineer](https://wellfound.com/jobs/301)
        * **Location:** Berlin, Germany
        * **Date Posted:** 1 day ago
        
        ## [SF Engineer](https://wellfound.com/jobs/302)
        * **Location:** San Francisco, CA
        * **Date Posted:** 1 day ago
        """
        mock_client = MagicMock()
        mock_document = MagicMock()
        mock_document.markdown = location_markdown
        mock_client.scrape.return_value = mock_document
        mock_firecrawl_cls.return_value = mock_client
        
        with patch.dict("os.environ", {"FIRECRAWL_API_KEY": "fc-dummy-key"}):
            scraper = WellfoundScraper()
            # Search with location="Berlin"
            results = scraper.scrape("Data Scientist", location="Berlin")
            # Should only return Berlin Engineer
            self.assertEqual(len(results), 1)
            self.assertEqual(results[0]["job_title"], "Berlin Engineer")

if __name__ == "__main__":
    unittest.main()
