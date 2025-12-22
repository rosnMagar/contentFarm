"""
YouTube video metrics operations.
"""

from dataclasses import dataclass
from datetime import datetime
from typing import List, Optional

from .client import get_client, extract_video_id, logger


@dataclass
class VideoMetrics:
    """Exact video metrics from YouTube API."""
    video_id: str
    title: str
    description: str
    channel_name: str
    channel_id: str
    published_at: datetime
    view_count: int
    like_count: int
    comment_count: int
    duration: str  # ISO 8601 format (PT1H2M3S)
    tags: List[str]
    category_id: str
    thumbnail_url: str = ""
    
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
        """Convert to dictionary for database storage."""
        return {
            "video_id": self.video_id,
            "title": self.title,
            "description": self.description,
            "channel_name": self.channel_name,
            "channel_id": self.channel_id,
            "published_at": self.published_at.isoformat(),
            "view_count": self.view_count,
            "like_count": self.like_count,
            "comment_count": self.comment_count,
            "duration": self.duration,
            "tags": self.tags,
            "category_id": self.category_id,
            "thumbnail_url": self.thumbnail_url,
            "age_days": self.age_days,
            "views_per_day": self.views_per_day,
            "engagement_rate": self.engagement_rate
        }


def _parse_video_item(item: dict) -> VideoMetrics:
    """Parse a YouTube API video item into VideoMetrics."""
    snippet = item["snippet"]
    stats = item.get("statistics", {})
    content = item.get("contentDetails", {})
    
    published_str = snippet["publishedAt"]
    published_at = datetime.fromisoformat(published_str.replace("Z", "+00:00")).replace(tzinfo=None)
    
    thumbnails = snippet.get("thumbnails", {})
    thumbnail_url = thumbnails.get("high", thumbnails.get("default", {})).get("url", "")
    
    return VideoMetrics(
        video_id=item["id"],
        title=snippet["title"],
        description=snippet.get("description", ""),
        channel_name=snippet["channelTitle"],
        channel_id=snippet["channelId"],
        published_at=published_at,
        view_count=int(stats.get("viewCount", 0)),
        like_count=int(stats.get("likeCount", 0)),
        comment_count=int(stats.get("commentCount", 0)),
        duration=content.get("duration", "PT0S"),
        tags=snippet.get("tags", []),
        category_id=snippet.get("categoryId", ""),
        thumbnail_url=thumbnail_url
    )


def get_metrics(video_id_or_url: str) -> Optional[VideoMetrics]:
    """
    Get exact metrics for a single video.
    Cost: 1 API unit
    """
    video_id = extract_video_id(video_id_or_url) or video_id_or_url
    
    youtube = get_client()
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
        
        return _parse_video_item(response["items"][0])
        
    except Exception as e:
        logger.error(f"Failed to get metrics for {video_id}: {e}")
        return None


def get_metrics_batch(video_ids_or_urls: List[str]) -> List[VideoMetrics]:
    """
    Get exact metrics for multiple videos (batched for efficiency).
    Cost: 1 API unit per 50 videos
    """
    # Extract video IDs
    video_ids = []
    for item in video_ids_or_urls:
        vid = extract_video_id(item) or item
        if vid and len(vid) == 11:
            video_ids.append(vid)
    
    if not video_ids:
        return []
    
    youtube = get_client()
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
                results.append(_parse_video_item(item))
            
            logger.info(f"Fetched metrics for {len(response.get('items', []))} videos")
            
        except Exception as e:
            logger.error(f"Failed to get metrics for batch: {e}")
    
    return results
