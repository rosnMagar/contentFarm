from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import List, Optional


@dataclass
class Creator:
    """Represents a content creator across any platform."""
    name: str
    handle: str
    platform: str
    followers: Optional[str] = None
    description: Optional[str] = None
    profile_url: Optional[str] = None
    
    def to_dict(self) -> dict:
        return {
            "name": self.name,
            "handle": self.handle,
            "platform": self.platform,
            "followers": self.followers,
            "description": self.description,
            "profile_url": self.profile_url
        }


@dataclass
class Video:
    """Represents a video from a platform."""
    title: str
    views: str
    channel: str
    platform: str
    uploaded: Optional[str] = None
    url: Optional[str] = None
    
    def to_dict(self) -> dict:
        return {
            "title": self.title,
            "views": self.views,
            "channel": self.channel,
            "platform": self.platform,
            "uploaded": self.uploaded,
            "url": self.url
        }
    
    @property
    def views_count(self) -> int:
        """Parse views string to integer for sorting."""
        if not self.views:
            return 0
        views_str = self.views.lower().replace(",", "").replace(" views", "")
        try:
            if "m" in views_str:
                return int(float(views_str.replace("m", "")) * 1_000_000)
            elif "k" in views_str:
                return int(float(views_str.replace("k", "")) * 1_000)
            else:
                return int(views_str)
        except ValueError:
            return 0


class Platform(ABC):
    """Base class for all platform scrapers."""
    
    name: str = "base"
    
    @abstractmethod
    def get_search_url(self, keyword: str) -> str:
        """Generate the search URL for finding creators."""
        pass
    
    @abstractmethod
    def get_extraction_prompt(self) -> str:
        """Return the LLM prompt for extracting creator data."""
        pass
    
    def get_base_url(self) -> str:
        """Return the platform's base URL."""
        pass
