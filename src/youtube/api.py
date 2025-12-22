"""
YouTube Data API integration for fetching exact video metrics.
Uses the free tier (10,000 units/day) efficiently.

Search is done via crawl4ai (free), API is only used for video details (1 unit each).
"""

import os
import re
from dataclasses import dataclass
from datetime import datetime
from typing import List, Optional, Dict, Any

from utils.logger import setup_logger

logger = setup_logger("youtube_api", level="INFO")

# Lazy import
_youtube_api_available = None
_build = None

# API Key configuration
# Set via environment variable: YOUTUBE_API_KEY
_api_key: Optional[str] = None


def configure_api_key(api_key: str = None) -> bool:
    """
    Configure the YouTube API key.
    
    Args:
        api_key: API key string, or None to load from YOUTUBE_API_KEY env var
    
    Returns:
        True if API key is configured, False otherwise
    """
    global _api_key
    
    if api_key:
        _api_key = api_key
    else:
        _api_key = os.environ.get("YOUTUBE_API_KEY", "")
    
    if _api_key:
        logger.info("YouTube API key configured")
        return True
    else:
        logger.warning("No YouTube API key found. Set YOUTUBE_API_KEY environment variable.")
        return False


def _ensure_api():
    """Ensure google-api-python-client is available and API key is set."""
    global _youtube_api_available, _build, _api_key
    
    if _youtube_api_available is None:
        try:
            from googleapiclient.discovery import build
            _build = build
            _youtube_api_available = True
        except ImportError:
            logger.warning("google-api-python-client not installed. Run: pip install google-api-python-client")
            _youtube_api_available = False
    
    if not _api_key:
        configure_api_key()
    
    return _youtube_api_available and bool(_api_key)


def _get_youtube_client():
    """Create a YouTube API client."""
    if not _ensure_api():
        return None
    return _build("youtube", "v3", developerKey=_api_key)


def extract_video_id(url: str) -> Optional[str]:
    """Extract video ID from a YouTube URL."""
    if not url:
        return None
    
    patterns = [
        r'youtube\.com/watch\?v=([a-zA-Z0-9_-]{11})',
        r'youtube\.com/shorts/([a-zA-Z0-9_-]{11})',
        r'youtu\.be/([a-zA-Z0-9_-]{11})',
        r'^([a-zA-Z0-9_-]{11})$'  # Just the ID
    ]
    
    for pattern in patterns:
        match = re.search(pattern, url)
        if match:
            return match.group(1)
    
    return None


@dataclass
class VideoMetrics:
    """Exact video metrics from YouTube API."""
    video_id: str
    title: str
    channel_name: str
    channel_id: str
    published_at: datetime
    view_count: int
    like_count: int
    comment_count: int
    duration: str  # ISO 8601 format (PT1H2M3S)
    tags: List[str]
    category_id: str
    
    @property
    def age_days(self) -> int:
        """Calculate video age in days."""
        delta = datetime.now() - self.published_at
        return delta.days
    
    @property
    def views_per_day(self) -> float:
        """Calculate average views per day."""
        age = max(1, self.age_days)
        return round(self.view_count / age, 1)
    
    @property
    def engagement_rate(self) -> float:
        """Calculate engagement rate (likes / views * 100)."""
        if self.view_count == 0:
            return 0.0
        return round((self.like_count / self.view_count) * 100, 2)
    
    def to_dict(self) -> dict:
        return {
            "video_id": self.video_id,
            "title": self.title,
            "channel_name": self.channel_name,
            "channel_id": self.channel_id,
            "published_at": self.published_at.isoformat(),
            "view_count": self.view_count,
            "like_count": self.like_count,
            "comment_count": self.comment_count,
            "duration": self.duration,
            "tags": self.tags,
            "age_days": self.age_days,
            "views_per_day": self.views_per_day,
            "engagement_rate": self.engagement_rate
        }


def get_video_metrics(video_id_or_url: str) -> Optional[VideoMetrics]:
    """
    Get exact metrics for a single video.
    
    Cost: 1 API unit
    
    Args:
        video_id_or_url: YouTube video ID or URL
    
    Returns:
        VideoMetrics object or None on failure
    """
    video_id = extract_video_id(video_id_or_url) or video_id_or_url
    
    youtube = _get_youtube_client()
    if not youtube:
        return None
    
    try:
        response = youtube.videos().list(
            part="snippet,statistics,contentDetails",
            id=video_id
        ).execute()
        
        if not response.get("items"):
            logger.warning(f"Video not found: {video_id}")
            return None
        
        item = response["items"][0]
        snippet = item["snippet"]
        stats = item["statistics"]
        content = item["contentDetails"]
        
        # Parse published date
        published_str = snippet["publishedAt"]
        published_at = datetime.fromisoformat(published_str.replace("Z", "+00:00")).replace(tzinfo=None)
        
        return VideoMetrics(
            video_id=video_id,
            title=snippet["title"],
            channel_name=snippet["channelTitle"],
            channel_id=snippet["channelId"],
            published_at=published_at,
            view_count=int(stats.get("viewCount", 0)),
            like_count=int(stats.get("likeCount", 0)),
            comment_count=int(stats.get("commentCount", 0)),
            duration=content.get("duration", "PT0S"),
            tags=snippet.get("tags", []),
            category_id=snippet.get("categoryId", "")
        )
        
    except Exception as e:
        logger.error(f"Failed to get metrics for {video_id}: {e}")
        return None


def get_videos_metrics(video_ids_or_urls: List[str]) -> List[VideoMetrics]:
    """
    Get exact metrics for multiple videos (batched for efficiency).
    
    Cost: 1 API unit per 50 videos (batched)
    
    Args:
        video_ids_or_urls: List of YouTube video IDs or URLs
    
    Returns:
        List of VideoMetrics objects
    """
    # Extract video IDs
    video_ids = []
    for item in video_ids_or_urls:
        vid = extract_video_id(item) or item
        if vid and len(vid) == 11:
            video_ids.append(vid)
    
    if not video_ids:
        return []
    
    youtube = _get_youtube_client()
    if not youtube:
        return []
    
    results = []
    
    # Batch requests (max 50 per request)
    for i in range(0, len(video_ids), 50):
        batch = video_ids[i:i + 50]
        
        try:
            response = youtube.videos().list(
                part="snippet,statistics,contentDetails",
                id=",".join(batch)
            ).execute()
            
            for item in response.get("items", []):
                snippet = item["snippet"]
                stats = item["statistics"]
                content = item["contentDetails"]
                
                published_str = snippet["publishedAt"]
                published_at = datetime.fromisoformat(published_str.replace("Z", "+00:00")).replace(tzinfo=None)
                
                results.append(VideoMetrics(
                    video_id=item["id"],
                    title=snippet["title"],
                    channel_name=snippet["channelTitle"],
                    channel_id=snippet["channelId"],
                    published_at=published_at,
                    view_count=int(stats.get("viewCount", 0)),
                    like_count=int(stats.get("likeCount", 0)),
                    comment_count=int(stats.get("commentCount", 0)),
                    duration=content.get("duration", "PT0S"),
                    tags=snippet.get("tags", []),
                    category_id=snippet.get("categoryId", "")
                ))
            
            logger.info(f"Fetched metrics for {len(response.get('items', []))} videos")
            
        except Exception as e:
            logger.error(f"Failed to get metrics for batch: {e}")
    
    return results


def check_quota_status() -> Optional[Dict[str, Any]]:
    """
    Make a minimal API call to check if quota is available.
    
    Cost: 1 API unit
    
    Returns:
        Dict with status info, or None if quota exhausted
    """
    youtube = _get_youtube_client()
    if not youtube:
        return None
    
    try:
        # Minimal call - get a single well-known video
        response = youtube.videos().list(
            part="id",
            id="dQw4w9WgXcQ"  # Never gonna give you up :)
        ).execute()
        
        return {
            "status": "ok",
            "quota_available": True
        }
    except Exception as e:
        error_str = str(e)
        if "quotaExceeded" in error_str:
            return {
                "status": "quota_exceeded",
                "quota_available": False
            }
        return {
            "status": "error",
            "error": error_str
        }


def extract_channel_id(url_or_handle: str) -> Optional[str]:
    """
    Extract channel ID from a YouTube channel URL or handle.
    
    Supports:
    - Channel ID directly: UCxyz123...
    - Channel URL: youtube.com/channel/UCxyz123...
    - Handle: @channelname (requires API call to resolve)
    
    Args:
        url_or_handle: Channel ID, URL, or @handle
    
    Returns:
        Channel ID or None
    """
    if not url_or_handle:
        return None
    
    # Direct channel ID (starts with UC)
    if url_or_handle.startswith("UC") and len(url_or_handle) == 24:
        return url_or_handle
    
    # Channel URL pattern
    match = re.search(r'youtube\.com/channel/([a-zA-Z0-9_-]{24})', url_or_handle)
    if match:
        return match.group(1)
    
    # Handle pattern (@username) - needs API resolution
    if url_or_handle.startswith("@"):
        return _resolve_handle_to_channel_id(url_or_handle)
    
    # Try URL with handle
    match = re.search(r'youtube\.com/@([a-zA-Z0-9_-]+)', url_or_handle)
    if match:
        return _resolve_handle_to_channel_id(f"@{match.group(1)}")
    
    return None


def _resolve_handle_to_channel_id(handle: str) -> Optional[str]:
    """
    Resolve a YouTube handle (@username) to a channel ID.
    
    Cost: 1 API unit
    """
    youtube = _get_youtube_client()
    if not youtube:
        return None
    
    try:
        # Remove @ if present
        handle_clean = handle.lstrip("@")
        
        response = youtube.channels().list(
            part="id",
            forHandle=handle_clean
        ).execute()
        
        if response.get("items"):
            return response["items"][0]["id"]
        
        logger.warning(f"Could not resolve handle: {handle}")
        return None
        
    except Exception as e:
        logger.error(f"Failed to resolve handle {handle}: {e}")
        return None


def get_channel_uploads_playlist_id(channel_id: str) -> Optional[str]:
    """
    Get the uploads playlist ID for a channel.
    
    Cost: 1 API unit
    
    Args:
        channel_id: YouTube channel ID (UCxxx...)
    
    Returns:
        Uploads playlist ID (UUxxx...) or None
    """
    youtube = _get_youtube_client()
    if not youtube:
        return None
    
    try:
        response = youtube.channels().list(
            part="contentDetails",
            id=channel_id
        ).execute()
        
        if not response.get("items"):
            logger.warning(f"Channel not found: {channel_id}")
            return None
        
        return response["items"][0]["contentDetails"]["relatedPlaylists"]["uploads"]
        
    except Exception as e:
        logger.error(f"Failed to get uploads playlist for {channel_id}: {e}")
        return None


def get_channel_top_videos(
    channel_id_or_url: str,
    max_videos: int = 50,
    top_n: int = 10
) -> List[VideoMetrics]:
    """
    Get the most popular videos from a channel, sorted by view count.
    
    This uses the efficient method:
    1. Get channel's uploads playlist (1 unit)
    2. Get video IDs from playlist (1 unit per 50 videos)
    3. Get video stats (1 unit per 50 videos)
    4. Sort by views locally
    
    Total cost: ~3 units for up to 50 videos (vs 100 units using search)
    
    Args:
        channel_id_or_url: Channel ID, URL, or @handle
        max_videos: Maximum videos to fetch from channel (default 50)
        top_n: Return top N videos sorted by views (default 10)
    
    Returns:
        List of VideoMetrics sorted by view count (highest first)
    """
    # Resolve channel ID
    channel_id = extract_channel_id(channel_id_or_url)
    if not channel_id:
        # Try treating it as a direct channel ID
        if len(channel_id_or_url) == 24 and channel_id_or_url.startswith("UC"):
            channel_id = channel_id_or_url
        else:
            logger.error(f"Could not resolve channel: {channel_id_or_url}")
            return []
    
    youtube = _get_youtube_client()
    if not youtube:
        return []
    
    # Step 1: Get uploads playlist ID (1 unit)
    uploads_playlist_id = get_channel_uploads_playlist_id(channel_id)
    if not uploads_playlist_id:
        return []
    
    logger.info(f"Found uploads playlist: {uploads_playlist_id}")
    
    # Step 2: Get video IDs from playlist (1 unit per 50)
    video_ids = []
    next_page_token = None
    
    try:
        while len(video_ids) < max_videos:
            response = youtube.playlistItems().list(
                part="contentDetails",
                playlistId=uploads_playlist_id,
                maxResults=min(50, max_videos - len(video_ids)),
                pageToken=next_page_token
            ).execute()
            
            for item in response.get("items", []):
                video_ids.append(item["contentDetails"]["videoId"])
            
            next_page_token = response.get("nextPageToken")
            if not next_page_token:
                break
        
        logger.info(f"Found {len(video_ids)} videos in uploads playlist")
        
    except Exception as e:
        logger.error(f"Failed to get playlist items: {e}")
        return []
    
    if not video_ids:
        return []
    
    # Step 3: Get video stats (1 unit per 50)
    all_metrics = get_videos_metrics(video_ids)
    
    # Step 4: Sort by view count and return top N
    all_metrics.sort(key=lambda v: v.view_count, reverse=True)
    
    top_videos = all_metrics[:top_n]
    logger.info(f"Returning top {len(top_videos)} videos by view count")
    
    return top_videos


def get_channel_info(channel_id_or_url: str) -> Optional[Dict[str, Any]]:
    """
    Get basic channel information.
    
    Cost: 1 API unit
    
    Args:
        channel_id_or_url: Channel ID, URL, or @handle
    
    Returns:
        Dict with channel info or None
    """
    channel_id = extract_channel_id(channel_id_or_url)
    if not channel_id:
        return None
    
    youtube = _get_youtube_client()
    if not youtube:
        return None
    
    try:
        response = youtube.channels().list(
            part="snippet,statistics",
            id=channel_id
        ).execute()
        
        if not response.get("items"):
            return None
        
        item = response["items"][0]
        snippet = item["snippet"]
        stats = item["statistics"]
        
        return {
            "channel_id": channel_id,
            "title": snippet["title"],
            "description": snippet.get("description", "")[:200],
            "custom_url": snippet.get("customUrl", ""),
            "subscriber_count": int(stats.get("subscriberCount", 0)),
            "video_count": int(stats.get("videoCount", 0)),
            "view_count": int(stats.get("viewCount", 0)),
            "created_at": snippet.get("publishedAt", "")
        }
        
    except Exception as e:
        logger.error(f"Failed to get channel info: {e}")
        return None

