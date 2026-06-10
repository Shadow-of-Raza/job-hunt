import unittest
from unittest.mock import patch, MagicMock
import sys
import os

# Ensure project root is in path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from main import main

class TestMainOrchestrator(unittest.TestCase):
    @patch("main.RemoteOKScraper")
    @patch("main.NaukriScraper")
    @patch("main.WellfoundScraper")
    @patch("main.write_jobs_to_csv")
    @patch("builtins.open")
    def test_orchestrator_pipeline(self, mock_open, mock_write_csv, mock_wf_cls, mock_nk_cls, mock_rok_cls):
        # Configure scraper mocks
        mock_rok = MagicMock()
        mock_rok.scrape.return_value = [
            {"job_title": "Software Engineer", "company": "Google", "experience_required": "Not Specified", "source": "remoteok"}
        ]
        mock_rok_cls.return_value = mock_rok

        mock_nk = MagicMock()
        mock_nk.scrape.return_value = [
            {"job_title": "Software Engineer", "company": "Google", "experience_required": "Not Specified", "source": "naukri"}, # duplicate signature, diff source
            {"job_title": "Data Scientist", "company": "Meta", "experience_required": "3 Yrs", "source": "naukri"}
        ]
        mock_nk_cls.return_value = mock_nk

        mock_wf = MagicMock()
        mock_wf.scrape.return_value = [
            {"job_title": "Data Scientist", "company": "Meta", "experience_required": "3 years", "source": "wellfound"}
        ]
        mock_wf_cls.return_value = mock_wf

        # Mock CSV write output and file counting open block
        mock_write_csv.return_value = "output/jobs_mock.csv"
        
        # Configure file count mocks (header + 3 records = 4 lines)
        mock_file = MagicMock()
        mock_file.__enter__.return_value = ["header", "line1", "line2", "line3"]
        mock_open.return_value = mock_file

        # Setup sys.argv with custom --days and --location parameters
        test_args = ["main.py", "--title", "Software Engineer", "--days", "5", "--location", "Berlin"]
        with patch.object(sys, "argv", test_args):
            with patch("sys.exit") as mock_exit:
                main()
                
                # Check exit was not called (meaning it completed successfully)
                mock_exit.assert_not_called()
                
                # Verify scrapers are executed with the passed parameters
                mock_rok.scrape.assert_called_once_with("Software Engineer", max_days=5, location="Berlin")
                mock_nk.scrape.assert_called_once_with("Software Engineer", max_days=5, location="Berlin")
                mock_wf.scrape.assert_called_once_with("Software Engineer", max_days=5, location="Berlin")
                
                # Verify csv writer consolidated call
                mock_write_csv.assert_called_once()
                consolidated_jobs = mock_write_csv.call_args[0][0]
                
                # Expected 4 jobs total across all scrapers before deduplication
                self.assertEqual(len(consolidated_jobs), 4)

    @patch("main.RemoteOKScraper")
    @patch("main.NaukriScraper")
    @patch("main.WellfoundScraper")
    def test_graceful_degradation_pipeline(self, mock_wf_cls, mock_nk_cls, mock_rok_cls):
        # One scraper throws error, orchestrator should handle it and write other results
        mock_rok = MagicMock()
        mock_rok.scrape.return_value = [
            {"job_title": "Software Engineer", "company": "Google", "experience_required": "Not Specified", "source": "remoteok"}
        ]
        mock_rok_cls.return_value = mock_rok

        # Naukri scraper fails
        mock_nk = MagicMock()
        mock_nk.scrape.side_effect = RuntimeError("Blocked by cloudflare")
        mock_nk_cls.return_value = mock_nk

        # Wellfound returns empty list
        mock_wf = MagicMock()
        mock_wf.scrape.return_value = []
        mock_wf_cls.return_value = mock_wf

        # Setup sys.argv
        test_args = ["main.py", "--title", "Software Engineer"]
        with patch.object(sys, "argv", test_args):
            with patch("main.write_jobs_to_csv") as mock_write_csv:
                mock_write_csv.return_value = "output/jobs_mock.csv"
                
                # Mock read file count
                with patch("builtins.open") as mock_open:
                    mock_file = MagicMock()
                    mock_file.__enter__.return_value = ["header", "line1"]
                    mock_open.return_value = mock_file
                    
                    with patch("sys.exit") as mock_exit:
                        main()
                        
                        mock_exit.assert_not_called()
                        # Should still call csv writer with the remoteok job
                        mock_write_csv.assert_called_once()
                        self.assertEqual(len(mock_write_csv.call_args[0][0]), 1)

if __name__ == "__main__":
    unittest.main()
