import os
import csv
from datetime import datetime

FIELDNAMES = [
    "job_title",
    "company",
    "location",
    "experience_required",
    "salary",
    "job_url",
    "tags",
    "date_posted",
    "source",
    "scraped_at"
]

def write_jobs_to_csv(jobs: list[dict], output_dir: str = "output") -> str:
    """
    Deduplicates a list of jobs by (job_title, company, source) tuple,
    and writes them into a timestamped CSV file in the output directory.
    
    Returns:
        str: Absolute or relative path to the generated CSV file.
    """
    # Create output directory if it doesn't exist
    if not os.path.exists(output_dir):
        os.makedirs(output_dir)
        
    # Deduplicate jobs
    seen = set()
    deduplicated_jobs = []
    
    for job in jobs:
        # Construct deduplication key
        title = (job.get("job_title") or "").strip().lower()
        company = (job.get("company") or "").strip().lower()
        source = (job.get("source") or "").strip().lower()
        key = (title, company, source)
        
        if key not in seen:
            seen.add(key)
            deduplicated_jobs.append(job)
            
    # Generate timestamped filename
    timestamp = datetime.now().strftime("%Y-%m-%d_%H%M%S")
    filename = f"jobs_{timestamp}.csv"
    filepath = os.path.join(output_dir, filename)
    
    # Write to CSV
    # We use utf-8-sig to write a BOM, ensuring Excel displays non-ASCII characters correctly.
    with open(filepath, mode="w", newline="", encoding="utf-8-sig") as csv_file:
        writer = csv.DictWriter(csv_file, fieldnames=FIELDNAMES)
        writer.writeheader()
        
        for job in deduplicated_jobs:
            # Create a clean record with only our expected fields, defaulted to empty string
            row = {field: job.get(field, "") for field in FIELDNAMES}
            writer.writerow(row)
            
    return filepath
