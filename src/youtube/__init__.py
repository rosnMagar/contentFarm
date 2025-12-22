"""
YouTube API module for fetching exact video metrics.
"""

from .api import (
    VideoMetrics,
    configure_api_key,
    get_video_metrics,
    get_videos_metrics,
    extract_video_id,
    check_quota_status,
    # Channel functions
    extract_channel_id,
    get_channel_top_videos,
    get_channel_info,
    get_channel_uploads_playlist_id
)

__all__ = [
    "VideoMetrics",
    "configure_api_key",
    "get_video_metrics",
    "get_videos_metrics",
    "extract_video_id",
    "check_quota_status",
    "extract_channel_id",
    "get_channel_top_videos",
    "get_channel_info",
    "get_channel_uploads_playlist_id"
]
