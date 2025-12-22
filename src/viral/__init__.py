"""
Viral video discovery module.
"""

from .models import Video
from .prompts import get_youtube_search_url
from .scraper import discover_viral_videos
from .comments import Comment, get_video_comments, get_top_comments

__all__ = [
    "Video",
    "Comment",
    "get_youtube_search_url", 
    "discover_viral_videos",
    "get_video_comments",
    "get_top_comments"
]
