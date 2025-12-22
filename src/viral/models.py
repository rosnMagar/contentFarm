"""
Data models for viral video discovery.
"""

import re
from dataclasses import dataclass, asdict, field
from typing import Optional


@dataclass
class Video:
    """Represents a video."""
    title: str
    views: str
    channel: str
    uploaded: str = None
    url: str = None
    
    def to_dict(self) -> dict:
        """Convert to dictionary, including computed properties."""
        data = asdict(self)
        data['age_days'] = self.age_days
        data['views_per_day'] = self.views_per_day
        return data
    
    @property
    def age_days(self) -> Optional[int]:
        """
        Parse upload date string to approximate age in days.
        Handles formats like: "7 months ago", "2 hours ago", "1 year ago", etc.
        """
        if not self.uploaded:
            return None
        
        uploaded_str = self.uploaded.lower().strip()
        
        # Try to extract number and unit
        match = re.search(r'(\d+)\s*(second|minute|hour|day|week|month|year)s?\s*ago', uploaded_str)
        if not match:
            return None
        
        number = int(match.group(1))
        unit = match.group(2)
        
        # Convert to days
        if unit == 'second':
            return 0
        elif unit == 'minute':
            return 0
        elif unit == 'hour':
            return max(1, number // 24)  # At least 1 day if hours
        elif unit == 'day':
            return number
        elif unit == 'week':
            return number * 7
        elif unit == 'month':
            return number * 30  # Approximate
        elif unit == 'year':
            return number * 365
        
        return None
    
    @property
    def views_per_day(self) -> Optional[float]:
        """Calculate views per day (view velocity)."""
        age = self.age_days
        if not age or age == 0:
            # For very new videos, assume 1 day
            age = 1
        views = self.views_count
        if views == 0:
            return 0.0
        return round(views / age, 1)
    
    @property
    def views_count(self) -> int:
        """Parse views string to integer for sorting."""
        if not self.views:
            return 0
        
        # Handle numeric values directly (LLM sometimes returns floats like 5.2 for 5.2M)
        if isinstance(self.views, (int, float)):
            # Assume millions if it's a small number
            if self.views < 1000:
                return int(self.views * 1_000_000)
            return int(self.views)
        
        views_str = str(self.views).lower().replace(",", "").replace(" views", "").replace(" view", "")
        try:
            if "b" in views_str:
                return int(float(views_str.replace("b", "")) * 1_000_000_000)
            elif "m" in views_str:
                return int(float(views_str.replace("m", "")) * 1_000_000)
            elif "k" in views_str:
                return int(float(views_str.replace("k", "")) * 1_000)
            else:
                return int(float(views_str))
        except ValueError:
            return 0
    
    @property
    def views_formatted(self) -> str:
        """Format views for display."""
        count = self.views_count
        if count >= 1_000_000_000:
            return f"{count / 1_000_000_000:.1f}B views"
        elif count >= 1_000_000:
            return f"{count / 1_000_000:.1f}M views"
        elif count >= 1_000:
            return f"{count / 1_000:.1f}K views"
        else:
            return f"{count} views"
