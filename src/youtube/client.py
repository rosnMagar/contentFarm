"""
YouTube API client setup and shared utilities.
"""

import os
import re
from typing import Optional, Dict, Any
import dotenv

dotenv.load_dotenv()

from utils.logger import setup_logger

logger = setup_logger("youtube", level="INFO")

# Lazy import
_youtube_api_available = None
_build = None

# API Key configuration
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


def _ensure_api() -> bool:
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


def get_client():
    """Get a YouTube API client."""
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
        r'^([a-zA-Z0-9_-]{11})$'
    ]
    
    for pattern in patterns:
        match = re.search(pattern, url)
        if match:
            return match.group(1)
    
    return None


def extract_channel_id(url_or_handle: str) -> Optional[str]:
    """
    Extract channel ID from a YouTube channel URL or handle.
    
    Supports:
    - Channel ID directly: UCxyz123...
    - Channel URL: youtube.com/channel/UCxyz123...
    - Handle: @channelname (requires API call to resolve)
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
    youtube = get_client()
    if not youtube:
        return None
    
    try:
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


def check_quota_status() -> Optional[Dict[str, Any]]:
    """
    Make a minimal API call to check if quota is available.
    Cost: 1 API unit
    """
    youtube = get_client()
    if not youtube:
        return None
    
    try:
        youtube.videos().list(
            part="id",
            id="dQw4w9WgXcQ"
        ).execute()
        
        return {"status": "ok", "quota_available": True}
    except Exception as e:
        error_str = str(e)
        if "quotaExceeded" in error_str:
            return {"status": "quota_exceeded", "quota_available": False}
        return {"status": "error", "error": error_str}
