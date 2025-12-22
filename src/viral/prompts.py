"""
URL helpers for video discovery.
"""

from urllib.parse import quote_plus


def get_youtube_search_url(keyword: str) -> str:
    """Get YouTube search URL for videos."""
    encoded = quote_plus(keyword)
    return f"https://www.youtube.com/results?search_query={encoded}"
