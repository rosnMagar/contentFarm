import re
from typing import Dict, Any, List, Optional, Tuple

from youtube import channels as yt_channels
from youtube import comments as yt_comments
from youtube.videos import VideoMetrics

from database.models import channels as db_channels
from database.models import videos as db_videos
from database.models import comments as db_comments

from utils.logger import setup_logger

logger = setup_logger("channel_analyzer", level="INFO")


def _parse_channel_identifier(channel_id_or_handle: str) -> Tuple[Optional[str], Optional[str]]:
    """
    Parse a channel identifier into channel_id and handle.
    No API calls - just pattern matching.
    
    Returns:
        (channel_id, handle) - one or both may be None
    """
    channel_id = None
    handle = None
    
    # Direct channel ID (UC + 22 chars = 24 total)
    if channel_id_or_handle.startswith("UC") and len(channel_id_or_handle) == 24:
        channel_id = channel_id_or_handle
    
    # Channel URL: youtube.com/channel/UCxxx
    match = re.search(r'youtube\.com/channel/([a-zA-Z0-9_-]{24})', channel_id_or_handle)
    if match:
        channel_id = match.group(1)
    
    # Handle: @username or youtube.com/@username
    if channel_id_or_handle.startswith("@"):
        handle = channel_id_or_handle
    elif "/@" in channel_id_or_handle:
        handle = "@" + channel_id_or_handle.split("/@")[1].split("/")[0].split("?")[0]
    
    return channel_id, handle


def _lookup_channel_in_db(channel_id_or_handle: str) -> Optional[Dict[str, Any]]:
    """
    Look up channel in database by ID or handle. No API calls.
    """
    channel_id, handle = _parse_channel_identifier(channel_id_or_handle)
    
    # Try by channel ID first
    if channel_id:
        channel = db_channels.get(channel_id)
        if channel:
            return channel
    
    # Try by handle
    if handle:
        channel = db_channels.get_by_handle(handle)
        if channel:
            return channel
    
    return None


def get(channel_id_or_handle: str) -> Optional[Dict[str, Any]]:
    """
    Get channel data from database (no API calls).
    
    Searches by:
    1. Direct channel ID (UC...)
    2. Handle (@username) via custom_url field
    
    Returns None if channel not found in database.
    """
    channel = _lookup_channel_in_db(channel_id_or_handle)
    
    if not channel:
        return None
    
    channel_id = channel["channel_id"]
    
    # Get videos from database
    videos = db_videos.get_by_channel(channel_id)
    
    # Get top video
    top_video_id = channel.get("top_video_id")
    top_video = db_videos.get(top_video_id) if top_video_id else None
    
    # Get comments for top video
    comments_list = []
    if top_video_id:
        comments_list = db_comments.get_by_video(top_video_id)
    
    return {
        "channel": channel,
        "videos": videos,
        "top_video": top_video,
        "comments": comments_list,
        "from_cache": True
    }


def analyze(
    channel_id_or_handle: str,
    max_videos: int = 20,
    max_comments: int = 100,
    save_to_db: bool = True,
    force_refresh: bool = False
) -> Dict[str, Any]:
    """
    Analyze a YouTube channel and optionally save to database.
    
    If channel exists in database, returns cached data unless force_refresh=True.
    
    Workflow:
    1. Check database for existing data (0 API units)
    2. If not found or force_refresh, fetch from YouTube API (~4 units)
    3. Save to database
    
    Args:
        channel_id_or_handle: Channel ID, URL, or @handle
        max_videos: Maximum videos to fetch (default 20)
        max_comments: Maximum comments to fetch for top video (default 100)
        save_to_db: Whether to save results to database (default True)
        force_refresh: Force fetch from API even if cached (default False)
    
    Returns:
        Dict with:
        - channel: Channel info
        - videos: List of top videos
        - top_video: Most viewed video details
        - comments: Comments on top video
        - saved: Whether data was saved to DB
        - from_cache: Whether data came from database cache
    """
    result = {
        "channel": None,
        "videos": [],
        "top_video": None,
        "comments": [],
        "saved": False,
        "from_cache": False,
        "error": None
    }
    
    # Check cache first (unless force_refresh)
    if not force_refresh:
        cached = get(channel_id_or_handle)
        if cached:
            logger.info(f"Found cached data for: {channel_id_or_handle}")
            return cached
    
    # Fetch from YouTube API
    logger.info(f"Fetching channel info for: {channel_id_or_handle}")
    channel_info = yt_channels.get_info(channel_id_or_handle)
    
    if not channel_info:
        result["error"] = f"Could not fetch channel: {channel_id_or_handle}"
        logger.error(result["error"])
        return result
    
    result["channel"] = channel_info
    channel_id = channel_info["channel_id"]
    logger.info(f"Found channel: {channel_info['title']} ({channel_info['subscriber_count']:,} subs)")
    
    # Get top videos
    logger.info(f"Fetching top {max_videos} videos...")
    top_videos = yt_channels.get_top_videos(
        channel_id,
        max_videos=max_videos,
        top_n=max_videos
    )
    
    result["videos"] = [v.to_dict() for v in top_videos]
    logger.info(f"Found {len(top_videos)} videos")
    
    # Get the #1 video details and comments
    if top_videos:
        top_video = top_videos[0]
        result["top_video"] = top_video.to_dict()
        
        logger.info(f"Top video: {top_video.title} ({top_video.view_count:,} views)")
        
        # Get comments for top video
        logger.info(f"Fetching {max_comments} comments for top video...")
        comments_list = yt_comments.get_comments(top_video.video_id, max_results=max_comments)
        result["comments"] = comments_list
        logger.info(f"Found {len(comments_list)} comments")
    
    # Save to database
    if save_to_db:
        result["saved"] = _save_to_database(channel_info, top_videos, result["comments"])
    
    return result


def _save_to_database(
    channel_info: Dict[str, Any],
    videos: List[VideoMetrics],
    comments: List[Dict[str, Any]]
) -> bool:
    """Save channel, videos, and comments to database."""
    try:
        channel_id = channel_info["channel_id"]
        
        # Save channel
        db_channels.save(channel_info)
        logger.info(f"Saved channel: {channel_info['title']}")
        
        # Save videos
        for video in videos:
            video_dict = video.to_dict()
            video_dict["channel_id"] = channel_id
            video_dict["source"] = "youtube_api"
            db_videos.save(video_dict)
        
        logger.info(f"Saved {len(videos)} videos")
        
        # Set top video reference
        if videos:
            db_channels.set_top_video(channel_id, videos[0].video_id)
            logger.info(f"Set top video: {videos[0].video_id}")
        
        # Save comments
        if comments:
            db_comments.save_many(comments)
            logger.info(f"Saved {len(comments)} comments")
        
        return True
        
    except Exception as e:
        logger.error(f"Failed to save to database: {e}")
        return False


def analyze_multiple(
    channels: List[str],
    max_videos: int = 20,
    max_comments: int = 100,
    save_to_db: bool = True,
    force_refresh: bool = False
) -> List[Dict[str, Any]]:
    """
    Analyze multiple channels.
    
    Uses cached data when available unless force_refresh=True.
    
    Args:
        channels: List of channel IDs, URLs, or @handles
        max_videos: Max videos per channel
        max_comments: Max comments per channel
        save_to_db: Whether to save to database
        force_refresh: Force refresh from API even if cached
    
    Returns:
        List of analysis results
    """
    results = []
    
    for i, channel in enumerate(channels, 1):
        logger.info(f"Analyzing channel {i}/{len(channels)}: {channel}")
        result = analyze(
            channel,
            max_videos=max_videos,
            max_comments=max_comments,
            save_to_db=save_to_db,
            force_refresh=force_refresh
        )
        results.append(result)
    
    cached = sum(1 for r in results if r.get("from_cache"))
    fresh = sum(1 for r in results if r["channel"] and not r.get("from_cache"))
    logger.info(f"Completed: {cached} from cache, {fresh} freshly fetched")
    
    return results
