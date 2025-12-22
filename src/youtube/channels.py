"""
YouTube channel operations.
"""

from typing import List, Optional, Dict, Any

from .client import get_client, extract_channel_id, logger
from .videos import VideoMetrics, get_metrics_batch


def get_info(channel_id_or_url: str) -> Optional[Dict[str, Any]]:
    """
    Get basic channel information.
    Cost: 1 API unit
    """
    channel_id = extract_channel_id(channel_id_or_url)
    if not channel_id:
        return None
    
    youtube = get_client()
    if not youtube:
        return None
    
    try:
        response = youtube.channels().list(
            part="snippet,statistics,contentDetails",
            id=channel_id
        ).execute()
        
        if not response.get("items"):
            return None
        
        item = response["items"][0]
        snippet = item["snippet"]
        stats = item["statistics"]
        
        thumbnails = snippet.get("thumbnails", {})
        thumbnail_url = thumbnails.get("high", thumbnails.get("default", {})).get("url", "")
        
        return {
            "channel_id": channel_id,
            "title": snippet["title"],
            "description": snippet.get("description", ""),
            "custom_url": snippet.get("customUrl", ""),
            "thumbnail_url": thumbnail_url,
            "country": snippet.get("country", ""),
            "subscriber_count": int(stats.get("subscriberCount", 0)),
            "video_count": int(stats.get("videoCount", 0)),
            "total_view_count": int(stats.get("viewCount", 0)),
            "created_at": snippet.get("publishedAt", ""),
            "uploads_playlist_id": item["contentDetails"]["relatedPlaylists"]["uploads"]
        }
        
    except Exception as e:
        logger.error(f"Failed to get channel info: {e}")
        return None


def get_uploads_playlist_id(channel_id: str) -> Optional[str]:
    """
    Get the uploads playlist ID for a channel.
    Cost: 1 API unit
    """
    youtube = get_client()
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


def get_top_videos(
    channel_id_or_url: str,
    max_videos: int = 50,
    top_n: int = 30
) -> List[VideoMetrics]:
    """
    Get the most popular videos from a channel, sorted by view count.
    
    Uses efficient method:
    1. Get channel's uploads playlist (included in get_info)
    2. Get video IDs from playlist (1 unit per 50 videos)
    3. Get video stats (1 unit per 50 videos)
    4. Sort by views locally
    
    Total cost: ~3 units for up to 50 videos
    """
    # Resolve channel ID
    channel_id = extract_channel_id(channel_id_or_url)
    if not channel_id:
        if len(channel_id_or_url) == 24 and channel_id_or_url.startswith("UC"):
            channel_id = channel_id_or_url
        else:
            logger.error(f"Could not resolve channel: {channel_id_or_url}")
            return []
    
    youtube = get_client()
    if not youtube:
        return []
    
    # Get uploads playlist ID
    uploads_playlist_id = get_uploads_playlist_id(channel_id)
    if not uploads_playlist_id:
        return []
    
    logger.info(f"Found uploads playlist: {uploads_playlist_id}")
    
    # Get video IDs from playlist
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
    
    # Get video stats
    all_metrics = get_metrics_batch(video_ids)
    
    # Sort by view count and return top N
    all_metrics.sort(key=lambda v: v.view_count, reverse=True)
    
    top_videos = all_metrics[:top_n]
    logger.info(f"Returning top {len(top_videos)} videos by view count")
    
    return top_videos
