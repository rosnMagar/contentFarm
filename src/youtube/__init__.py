"""
YouTube API module for fetching video metrics, channel info, comments, and downloading.

Usage:
    from youtube import channels, videos, comments, downloader
    from youtube import configure_api_key, check_quota_status
    
    # Get channel info
    info = channels.get_info("@MrBeast")
    
    # Get top videos
    top_vids = channels.get_top_videos("@MrBeast", top_n=10)
    
    # Get single video metrics
    metrics = videos.get_metrics("dQw4w9WgXcQ")
    
    # Get comments
    comms = comments.get_comments("dQw4w9WgXcQ", max_results=100)
    
    # Download video
    file_id = downloader.download("dQw4w9WgXcQ")
"""

from .client import (
    configure_api_key,
    check_quota_status,
    extract_video_id,
    extract_channel_id
)

from .videos import (
    VideoMetrics,
    get_metrics,
    get_metrics_batch
)

from . import channels
from . import videos
from . import comments
from . import downloader

__all__ = [
    # Client utilities
    "configure_api_key",
    "check_quota_status",
    "extract_video_id",
    "extract_channel_id",
    # Video functions
    "VideoMetrics",
    "get_metrics",
    "get_metrics_batch",
    # Submodules
    "channels",
    "videos",
    "comments",
    "downloader"
]
