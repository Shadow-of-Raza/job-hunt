import re
import logging
from datetime import datetime, timezone, timedelta

logger = logging.getLogger(__name__)

MONTH_MAP = {
    "jan": 1, "feb": 2, "mar": 3, "apr": 4, "may": 5, "jun": 6,
    "jul": 7, "aug": 8, "sep": 9, "oct": 10, "nov": 11, "dec": 12,
    "january": 1, "february": 2, "march": 3, "april": 4, "june": 6,
    "july": 7, "august": 8, "september": 9, "october": 10, "november": 11, "december": 12
}

def is_within_days(date_str: str, max_days: int) -> bool:
    """
    Checks if the given job posting date is within the last `max_days` days.
    If date_str cannot be parsed, defaults to True to avoid losing potentially valid listings.
    
    Args:
        date_str (str): The date string (e.g., ISO timestamp, relative date, or absolute month-day date).
        max_days (int): The threshold of days to filter.
        
    Returns:
        bool: True if the posting is within max_days, False otherwise.
    """
    if not date_str:
        return True
        
    clean_str = date_str.strip().lower()
    if not clean_str:
        return True
        
    now = datetime.now(timezone.utc)
    
    # 1. Check for absolute ISO timestamp (e.g. 2026-06-09T00:07:39+00:00 or 2026-06-09T00:07:39Z)
    try:
        # ISO format compatibility check for Z offset in Python < 3.11
        iso_str = clean_str
        if iso_str.endswith("z"):
            iso_str = iso_str[:-1] + "+00:00"
        parsed_dt = datetime.fromisoformat(iso_str)
        # Ensure parsed datetime is timezone-aware
        if parsed_dt.tzinfo is None:
            parsed_dt = parsed_dt.replace(tzinfo=timezone.utc)
        delta = now - parsed_dt
        return delta.days <= max_days
    except ValueError:
        pass  # Not an ISO string, proceed to relative check
        
    # 2. Check for relative dates
    # Check for immediate relative words (today, yesterday, just posted, hours/minutes ago)
    immediate_keywords = ["today", "just posted", "now", "hour", "hours", "minute", "minutes", "sec", "second", "seconds", "active today", "active now"]
    if any(k in clean_str for k in immediate_keywords):
        return True
        
    if "yesterday" in clean_str:
        return 1 <= max_days
        
    # Extract number from relative strings (e.g. "3 days ago", "active 2 days ago", "4d ago", "1 week ago")
    num_match = re.search(r"(\d+)\s*(day|days|d|week|weeks|w|month|months|m|year|years|y)\b", clean_str)
    if num_match:
        val = int(num_match.group(1))
        unit = num_match.group(2)
        
        calculated_days = 0
        if unit in ["day", "days", "d"]:
            calculated_days = val
        elif unit in ["week", "weeks", "w"]:
            calculated_days = val * 7
        elif unit in ["month", "months", "m"]:
            calculated_days = val * 30
        elif unit in ["year", "years", "y"]:
            calculated_days = val * 365
            
        return calculated_days <= max_days
        
    # If the relative text mentions "a week ago" or "a month ago" without number
    if "a week" in clean_str or "an week" in clean_str:
        return 7 <= max_days
    if "a month" in clean_str or "an month" in clean_str:
        return 30 <= max_days
        
    # Check for "30+ days ago"
    if "30+" in clean_str or "30+ days" in clean_str:
        return 30 <= max_days
        
    # 3. Check for absolute month-day strings (e.g. "13 Jun", "9 Jun", "Jun 13", "13-Jun")
    # Match pattern: digit followed by word, or word followed by digit
    month_pattern = r"(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*"
    
    # Format: "13 Jun" or "13-Jun"
    match_day_month = re.search(rf"(\d+)[-\s]+({month_pattern})", clean_str)
    # Format: "Jun 13"
    match_month_day = re.search(rf"({month_pattern})[-\s]+(\d+)", clean_str)
    
    parsed_day = None
    parsed_month_name = None
    
    if match_day_month:
        parsed_day = int(match_day_month.group(1))
        parsed_month_name = match_day_month.group(2)
    elif match_month_day:
        parsed_month_name = match_month_day.group(1)
        parsed_day = int(match_month_day.group(2))
        
    if parsed_day is not None and parsed_month_name in MONTH_MAP:
        month_num = MONTH_MAP[parsed_month_name]
        current_year = now.year
        
        try:
            # Construct naive date for this year (use current UTC date coordinates)
            target_dt = datetime(current_year, month_num, parsed_day, tzinfo=timezone.utc)
            # If constructed date is in the future, it is likely from the previous year
            if target_dt > now:
                target_dt = datetime(current_year - 1, month_num, parsed_day, tzinfo=timezone.utc)
            delta = now - target_dt
            return delta.days <= max_days
        except ValueError as e:
            logger.warning(f"Error constructing date for {clean_str}: {e}")
            
    logger.warning(f"Could not parse date format: '{date_str}'. Defaulting to True.")
    return True
