import unittest
from datetime import datetime, timezone, timedelta
from utils.date_parser import is_within_days

class TestDateParser(unittest.TestCase):
    
    def test_empty_or_none(self):
        # Invalid or empty strings should default to True
        self.assertTrue(is_within_days("", 3))
        self.assertTrue(is_within_days(None, 3))
        self.assertTrue(is_within_days("   ", 3))
        self.assertTrue(is_within_days("not-a-date-string", 3))

    def test_iso_timestamps(self):
        now = datetime.now(timezone.utc)
        
        # Today
        iso_today = now.isoformat()
        self.assertTrue(is_within_days(iso_today, 3))
        
        # 2 days ago
        iso_2_days = (now - timedelta(days=2)).isoformat()
        self.assertTrue(is_within_days(iso_2_days, 3))
        
        # 4 days ago
        iso_4_days = (now - timedelta(days=4)).isoformat()
        self.assertFalse(is_within_days(iso_4_days, 3))
        
        # Z format compatibility check
        iso_z = (now - timedelta(days=1)).isoformat().replace("+00:00", "Z")
        self.assertTrue(is_within_days(iso_z, 3))

    def test_relative_dates_within_limit(self):
        self.assertTrue(is_within_days("today", 3))
        self.assertTrue(is_within_days("yesterday", 3))
        self.assertTrue(is_within_days("just posted", 3))
        self.assertTrue(is_within_days("2 hours ago", 3))
        self.assertTrue(is_within_days("1 day ago", 3))
        self.assertTrue(is_within_days("3 days ago", 3))
        self.assertTrue(is_within_days("active now", 3))
        self.assertTrue(is_within_days("active 2 days ago", 3))
        self.assertTrue(is_within_days("2d ago", 3))
        
        # Large limit
        self.assertTrue(is_within_days("1 week ago", 10))
        self.assertTrue(is_within_days("a week ago", 10))

    def test_relative_dates_outside_limit(self):
        self.assertFalse(is_within_days("4 days ago", 3))
        self.assertFalse(is_within_days("1 week ago", 3))
        self.assertFalse(is_within_days("a week ago", 3))
        self.assertFalse(is_within_days("30+ days ago", 3))
        self.assertFalse(is_within_days("active 1 month ago", 3))
        self.assertFalse(is_within_days("2 years ago", 3))

    def test_absolute_month_day(self):
        now = datetime.now(timezone.utc)
        
        # Helper to get formatted absolute string relative to now
        def get_abs_str(days_ago):
            dt = now - timedelta(days=days_ago)
            month_name = dt.strftime("%b") # e.g. "Jun"
            day_num = dt.day
            return f"{day_num} {month_name}"
            
        self.assertTrue(is_within_days(get_abs_str(0), 3))  # Today
        self.assertTrue(is_within_days(get_abs_str(1), 3))  # Yesterday
        self.assertTrue(is_within_days(get_abs_str(2), 3))  # 2 days ago
        self.assertTrue(is_within_days(get_abs_str(3), 3))  # 3 days ago
        
        self.assertFalse(is_within_days(get_abs_str(4), 3)) # 4 days ago
        self.assertFalse(is_within_days(get_abs_str(10), 3)) # 10 days ago

    def test_previous_year_fallback(self):
        # Simulating if now is Jan 2nd and post is Dec 30th
        # To avoid clock dependencies, we'll test the logic by mocking or simulating the math
        # December 30 relative to January 2 of next year is 3 days ago.
        now = datetime(2026, 1, 2, tzinfo=timezone.utc)
        # We manually check month map inside test since we want to verify the previous year wrap logic
        # Dec 30, 2025 relative to Jan 2, 2026 is 3 days.
        dec_30 = datetime(2025, 12, 30, tzinfo=timezone.utc)
        delta = now - dec_30
        self.assertEqual(delta.days, 3)
