"""
Database package with modular structure.

Usage:
    from database import models
    from database.models import videos, channels, comments
    
    # Save a channel
    channels.save({"channel_id": "UC...", "title": "MrBeast"})
    
    # Save a video
    videos.save({"video_id": "abc", "title": "Cool", "channel_id": "UC..."})
    
    # Get top videos
    top = videos.get_top(limit=10, min_views=1000000)
"""

from .connection import Connection, get_connection
from . import models
from .utils import get_stats, execute_query, vacuum

__all__ = [
    "Connection",
    "get_connection",
    "models",
    "get_stats",
    "execute_query",
    "vacuum"
]
