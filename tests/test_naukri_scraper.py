import unittest
from unittest.mock import patch, MagicMock
import requests
import os
from scrapers.naukri_scraper import NaukriScraper

class TestNaukriScraper(unittest.TestCase):
    @patch.dict("os.environ", {"FIRECRAWL_API_KEY": ""})
    def setUp(self):
        self.scraper = NaukriScraper()
        
        # Define mock HTML page response representing Naukri's selector schema
        self.mock_html = """
        <!DOCTYPE html>
        <html>
        <body>
            <!-- Valid Job Card -->
            <div class="srp-jobtuple-wrapper">
                <a class="title" href="/job-listings-python-dev-acme-1">Python Developer</a>
                <a class="comp-name">Acme Software Solutions</a>
                <span class="locWdth">Bengaluru / Bangalore</span>
                <span class="expwdth">3-5 Yrs</span>
                <div class="sal-wrap">
                    <span>5,00,000 - 8,00,000 PA</span>
                </div>
                <ul class="tags-gt">
                    <li>Python</li>
                    <li>Django</li>
                    <li>REST API</li>
                </ul>
                <span class="job-post-day">2 Days Ago</span>
            </div>
            
            <!-- Job Card with missing attributes -->
            <div class="srp-jobtuple-wrapper">
                <a class="title" href="https://external.com/job/2">Senior Engineer</a>
                <!-- No company name -->
                <!-- No location -->
                <!-- No salary -->
                <ul class="tags-gt">
                    <li>AWS</li>
                </ul>
                <span class="job-post-day">Active</span>
            </div>
            
            <!-- Invalid Job Card (missing title) -->
            <div class="srp-jobtuple-wrapper">
                <a class="comp-name">Broken Company</a>
            </div>
        </body>
        </html>
        """

    def test_slug_generation(self):
        self.assertEqual(self.scraper._build_slug("Data Scientist"), "data-scientist-jobs")
        self.assertEqual(self.scraper._build_slug("  Senior Python   Developer  "), "senior-python-developer-jobs")
        self.assertEqual(self.scraper._build_slug(""), "jobs")
        self.assertEqual(self.scraper._build_slug("Java Developer", "Delhi"), "java-developer-jobs-in-delhi")
        self.assertEqual(self.scraper._build_slug("Software Engineer", "Delhi NCR"), "software-engineer-jobs-in-delhi-ncr")

    @patch("scrapers.naukri_scraper.requests.get")
    @patch.dict("os.environ", {"FIRECRAWL_API_KEY": ""})
    def test_scrape_parsing_and_mapping(self, mock_get):
        # Configure mock response for page 1 and page 2 (empty)
        mock_response1 = MagicMock()
        mock_response1.status_code = 200
        mock_response1.text = self.mock_html
        
        mock_response2 = MagicMock()
        mock_response2.status_code = 200
        mock_response2.text = "<html><body></body></html>"
        
        mock_get.side_effect = [mock_response1, mock_response2]
        
        # Instantiate to ensure API key is cleared
        scraper = NaukriScraper()
        results = scraper.scrape("Python Developer")
        
        # Verify first call target url
        mock_get.assert_any_call(
            "https://www.naukri.com/python-developer-jobs",
            headers=unittest.mock.ANY,
            timeout=15
        )
        
        # Expecting 2 valid jobs (3rd was skipped since it lacks title_elem)
        self.assertEqual(len(results), 2)
        
        # Validate job 1 normalization (absolute link generation, tag joining, mapping)
        job1 = results[0]
        self.assertEqual(job1["job_title"], "Python Developer")
        self.assertEqual(job1["company"], "Acme Software Solutions")
        self.assertEqual(job1["location"], "Bengaluru / Bangalore")
        self.assertEqual(job1["experience_required"], "3-5 Yrs")
        self.assertEqual(job1["salary"], "5,00,000 - 8,00,000 PA")
        self.assertEqual(job1["job_url"], "https://www.naukri.com/job-listings-python-dev-acme-1")
        self.assertEqual(job1["tags"], "Python, Django, REST API")
        self.assertEqual(job1["date_posted"], "2 Days Ago")
        self.assertEqual(job1["source"], "naukri")
        self.assertTrue(job1["scraped_at"])
        
        # Validate job 2 normalization (external link, fallback location, empty fields)
        job2 = results[1]
        self.assertEqual(job2["job_title"], "Senior Engineer")
        self.assertEqual(job2["company"], "")
        self.assertEqual(job2["location"], "Remote")  # Falls back to Remote
        self.assertEqual(job2["experience_required"], "Not Specified")
        self.assertEqual(job2["salary"], "")
        self.assertEqual(job2["job_url"], "https://external.com/job/2")
        self.assertEqual(job2["tags"], "AWS")
        self.assertEqual(job2["date_posted"], "Active")

    @patch("scrapers.naukri_scraper.requests.get")
    @patch.dict("os.environ", {"FIRECRAWL_API_KEY": ""})
    def test_scrape_pagination_halting_on_old_jobs(self, mock_get):
        # Page 1: has only old jobs
        old_html = """
        <html>
        <body>
            <div class="srp-jobtuple-wrapper">
                <a class="title" href="/job-1">Old Python Developer</a>
                <span class="job-post-day">10 Days Ago</span>
            </div>
        </body>
        </html>
        """
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.text = old_html
        mock_get.return_value = mock_response
        
        scraper = NaukriScraper()
        # Search with max_days=3
        results = scraper.scrape("Python Developer", max_days=3)
        
        # Should return 0 jobs because the job on page 1 is older than 3 days
        self.assertEqual(len(results), 0)
        # requests.get should be called only once (stops pagination immediately)
        self.assertEqual(mock_get.call_count, 1)

    @patch("scrapers.naukri_scraper.requests.get")
    @patch.dict("os.environ", {"FIRECRAWL_API_KEY": ""})
    def test_network_failure(self, mock_get):
        # Configure mock to raise connection error
        mock_get.side_effect = requests.RequestException("Timeout reaching site")
        
        scraper = NaukriScraper()
        # Scraper should raise RuntimeError
        with self.assertRaises(RuntimeError):
            scraper.scrape("Python Developer")

    def test_markdown_parsing_and_mapping(self):
        # Test markdown parser with mock Firecrawl output format
        mock_markdown = """
        # Naukri Jobs Search
        
        ## [Java Developer (Pan India).](https://www.naukri.com/job-listings-java-developer-pan-india-infosys-pune-bengaluru-mumbai-all-areas-5-to-10-years-100325000953 "Java Developer (Pan India)")
        
        ![](https://img.naukimg.com/logo_images/groups/v1/13832.gif)
        
        [Infosys](https://www.naukri.com/infosys-jobs-careers-11244 "Infosys") 3.5 49340 Reviews
        
        5-10 YrsPune, Bengaluru, Mumbai (All Areas)
        
        Skills : Java developer, java spring boot
        
        - Java Spring Boot
        - Microservices
        
        1 week agosave
        
        ## [Walk In For Java Developer](https://www.naukri.com/job-listings-walk-in-for-java-developer-tata-consultancy-services-hyderabad-chennai-bengaluru-4-to-9-years-100626004019 "Walk In For Java Developer")
        
        [Tata Consultancy Services](https://www.naukri.com/tata-consultancy-services-jobs-careers-13542 "Tata Consultancy Services") 3.3
        
        4-9 Yrs3-8 Lacs PAHyderabad, Chennai, Bengaluru
        
        Description info...
        
        - Java
        - Springboot
        
        Few hours agosave
        """
        
        results = self.scraper._parse_markdown(mock_markdown)
        self.assertEqual(len(results), 2)
        
        # Test first job matching
        job1 = results[0]
        self.assertEqual(job1["job_title"], "Java Developer (Pan India)")
        self.assertEqual(job1["company"], "Infosys")
        self.assertEqual(job1["location"], "Pune, Bengaluru, Mumbai (All Areas)")
        self.assertEqual(job1["experience_required"], "5-10 Yrs")
        self.assertEqual(job1["salary"], "")
        self.assertEqual(job1["job_url"], "https://www.naukri.com/job-listings-java-developer-pan-india-infosys-pune-bengaluru-mumbai-all-areas-5-to-10-years-100325000953")
        self.assertEqual(job1["tags"], "Java Spring Boot, Microservices")
        self.assertEqual(job1["date_posted"], "1 week ago")
        self.assertEqual(job1["source"], "naukri")
        
        # Test second job matching
        job2 = results[1]
        self.assertEqual(job2["job_title"], "Walk In For Java Developer")
        self.assertEqual(job2["company"], "Tata Consultancy Services")
        self.assertEqual(job2["location"], "Hyderabad, Chennai, Bengaluru")
        self.assertEqual(job2["experience_required"], "4-9 Yrs")
        self.assertEqual(job2["salary"], "3-8 Lacs PA")
        self.assertEqual(job2["job_url"], "https://www.naukri.com/job-listings-walk-in-for-java-developer-tata-consultancy-services-hyderabad-chennai-bengaluru-4-to-9-years-100626004019")
        self.assertEqual(job2["tags"], "Java, Springboot")
        self.assertEqual(job2["date_posted"], "Few hours ago")

    @patch("scrapers.naukri_scraper.requests.get")
    @patch.dict("os.environ", {"FIRECRAWL_API_KEY": ""})
    def test_scrape_location_filtering(self, mock_get):
        # Configure mock page response with Delhi and Bangalore jobs
        location_html = """
        <html>
        <body>
            <div class="srp-jobtuple-wrapper">
                <a class="title" href="/job-1">Delhi Job</a>
                <span class="locWdth">Delhi NCR</span>
                <span class="job-post-day">Today</span>
            </div>
            <div class="srp-jobtuple-wrapper">
                <a class="title" href="/job-2">Bangalore Job</a>
                <span class="locWdth">Bangalore, Karnataka</span>
                <span class="job-post-day">Today</span>
            </div>
        </body>
        </html>
        """
        mock_response1 = MagicMock()
        mock_response1.status_code = 200
        mock_response1.text = location_html
        
        mock_response2 = MagicMock()
        mock_response2.status_code = 200
        mock_response2.text = "<html><body></body></html>"
        
        mock_get.side_effect = [mock_response1, mock_response2]
        
        scraper = NaukriScraper()
        # Search with location="Delhi"
        results = scraper.scrape("Python Developer", location="Delhi")
        
        # Verify it builds the slug with location
        mock_get.assert_any_call(
            "https://www.naukri.com/python-developer-jobs-in-delhi",
            headers=unittest.mock.ANY,
            timeout=15
        )
        # Should only return Delhi Job due to local post-filtering
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]["job_title"], "Delhi Job")

if __name__ == "__main__":
    unittest.main()
