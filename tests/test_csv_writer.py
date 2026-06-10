import os
import csv
import unittest
import tempfile
import shutil
from utils.csv_writer import write_jobs_to_csv, FIELDNAMES

class TestCSVWriter(unittest.TestCase):
    def setUp(self):
        # Create a temporary directory for test output files
        self.test_dir = tempfile.mkdtemp()
        
        # Define mock jobs, including a duplicate record
        self.mock_jobs = [
            {
                "job_title": "Software Engineer",
                "company": "Google",
                "location": "Remote",
                "experience_required": "Not Specified",
                "salary": "$150,000",
                "job_url": "https://careers.google.com/jobs/1",
                "tags": "Python, Go",
                "date_posted": "2026-06-10",
                "source": "remoteok",
                "scraped_at": "2026-06-10T12:00:00"
            },
            {
                "job_title": "Software Engineer",
                "company": "Google",
                "location": "Remote",
                "experience_required": "Not Specified",
                "salary": "$150,000",
                "job_url": "https://careers.google.com/jobs/1",
                "tags": "Python, Go",
                "date_posted": "2026-06-10",
                "source": "remoteok",
                "scraped_at": "2026-06-10T12:00:00"
            },  # Duplicate of first record
            {
                "job_title": "Data Scientist",
                "company": "Meta",
                "location": "Menlo Park",
                "experience_required": "2+ years",
                "salary": "$180,000",
                "job_url": "https://careers.meta.com/jobs/2",
                "tags": "Python, SQL",
                "date_posted": "2026-06-09",
                "source": "naukri",
                "scraped_at": "2026-06-10T12:00:00"
            }
        ]

    def tearDown(self):
        # Remove the temporary test directory and files
        shutil.rmtree(self.test_dir)

    def test_csv_creation_and_deduplication(self):
        # Write mock jobs to the temporary directory
        filepath = write_jobs_to_csv(self.mock_jobs, output_dir=self.test_dir)
        
        # Verify file creation
        self.assertTrue(os.path.exists(filepath), "CSV file was not created")
        
        # Read file contents and verify deduplication
        with open(filepath, mode="r", newline="", encoding="utf-8-sig") as csv_file:
            reader = csv.DictReader(csv_file)
            rows = list(reader)
            
            # Should have exactly 2 records (since the 2nd was a duplicate of the 1st)
            self.assertEqual(len(rows), 2, f"Expected 2 unique records, but found {len(rows)}")
            
            # Verify fields matches
            for row in rows:
                for field in FIELDNAMES:
                    self.assertIn(field, row, f"Field '{field}' missing from CSV output row")
                    
            # Verify specific record values
            self.assertEqual(rows[0]["company"], "Google")
            self.assertEqual(rows[0]["source"], "remoteok")
            self.assertEqual(rows[1]["company"], "Meta")
            self.assertEqual(rows[1]["source"], "naukri")

    def test_directory_creation(self):
        # Define a non-existent subdirectory inside test_dir to check auto-creation
        nested_dir = os.path.join(self.test_dir, "nested_output")
        self.assertFalse(os.path.exists(nested_dir))
        
        # This call should create nested_dir automatically
        filepath = write_jobs_to_csv(self.mock_jobs, output_dir=nested_dir)
        
        # Verify directory and file existence
        self.assertTrue(os.path.exists(nested_dir), "Nested output directory was not auto-created")
        self.assertTrue(os.path.exists(filepath), "CSV file inside auto-created directory was not created")

if __name__ == "__main__":
    unittest.main()
