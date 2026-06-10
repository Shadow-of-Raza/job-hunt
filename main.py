import os
import sys
import argparse
import logging
from scrapers import RemoteOKScraper, NaukriScraper, WellfoundScraper
from utils import write_jobs_to_csv

# Setup logger configuration
logging.basicConfig(
    level=logging.WARNING,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    handlers=[logging.StreamHandler(sys.stdout)]
)
logger = logging.getLogger("job_agent")

def parse_args():
    """Parses command-line arguments."""
    parser = argparse.ArgumentParser(
        description="Job Agent: Aggregates listings from RemoteOK, Naukri, and Wellfound."
    )
    parser.add_argument(
        "-t", "--title",
        type=str,
        help="Job title search query (e.g. 'Data Scientist'). If not provided, you will be prompted."
    )
    parser.add_argument(
        "-d", "--days",
        type=int,
        default=3,
        help="Maximum age of jobs in days (default 3)."
    )
    parser.add_argument(
        "-l", "--location",
        type=str,
        default=None,
        help="Target location search query (e.g. 'Delhi'). If not provided, search will be global."
    )
    parser.add_argument(
        "-v", "--verbose",
        action="store_true",
        help="Enable verbose output logging."
    )
    return parser.parse_args()

def main():
    args = parse_args()
    
    # Configure verbose logging if flag is set
    if args.verbose:
        logging.getLogger().setLevel(logging.INFO)
        logger.setLevel(logging.INFO)
        
    job_title = args.title
    days_limit = args.days
    location_filter = args.location
    
    if not job_title:
        try:
            job_title = input("[?] Enter job title to search: ").strip()
            location_input = input("[?] Enter location to filter (leave blank for global): ").strip()
            if location_input:
                location_filter = location_input
            else:
                location_filter = None
                
            days_input = input("[?] Enter maximum age of jobs in days (default 3): ").strip()
            if days_input:
                days_limit = int(days_input)
            else:
                days_limit = 3
        except (KeyboardInterrupt, EOFError):
            print("\n[-] Execution cancelled.")
            sys.exit(0)
        except ValueError:
            print("[!] Invalid input for days. Defaulting to 3.")
            days_limit = 3
            
    if not job_title:
        print("[!] Error: Job title query cannot be empty.")
        sys.exit(1)
        
    loc_str = f" in \"{location_filter}\"" if location_filter else " globally"
    print(f"\n[*] Starting search for: \"{job_title}\"{loc_str} (posted within past {days_limit} days)...")
    
    # Instantiate scrapers
    scrapers = [
        ("RemoteOK", RemoteOKScraper()),
        ("Naukri", NaukriScraper()),
        ("Wellfound", WellfoundScraper()),
    ]
    
    all_jobs = []
    source_counts = {}
    
    for name, scraper in scrapers:
        print(f"  ... Scraping {name}")
        try:
            jobs = scraper.scrape(job_title, max_days=days_limit, location=location_filter)
            print(f"  [+] {name}: Found {len(jobs)} jobs")
            all_jobs.extend(jobs)
            source_counts[name] = len(jobs)
        except Exception as e:
            print(f"  [-] {name}: Failed - {e}")
            logger.error(f"{name} scraper failed: {e}", exc_info=True)
            source_counts[name] = 0
            
    total_scraped = len(all_jobs)
    
    if total_scraped == 0:
        print("\n[!] No jobs were found on any platform.")
        sys.exit(0)
        
    print(f"\n[*] Writing results to CSV...")
    try:
        filepath = write_jobs_to_csv(all_jobs)
        # Count rows in output file to verify final deduplicated total
        # We subtract 1 for the header row
        with open(filepath, mode="r", encoding="utf-8-sig") as f:
            deduped_total = sum(1 for _ in f) - 1
            
        print(f"\n[+] Search Completed Successfully!")
        print(f"[*] Summary:")
        for name, count in source_counts.items():
            print(f"  - {name}: {count} jobs")
        print(f"  - Total Scraped: {total_scraped}")
        print(f"  - Total Deduplicated: {deduped_total}")
        print(f"[*] File Saved: {os.path.abspath(filepath)}")
    except Exception as e:
        print(f"[-] Error writing CSV output file: {e}")
        logger.error(f"CSV writing failed: {e}", exc_info=True)
        sys.exit(1)

if __name__ == "__main__":
    main()
