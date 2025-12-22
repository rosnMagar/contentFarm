"""
YouTube video downloader using yt-dlp.
Downloads videos to data/videos/{uuid}.mp4
"""

import os
import re
import uuid
from pathlib import Path
from typing import Optional

from utils.logger import setup_logger

logger = setup_logger("downloader", level="INFO")

# Video storage directory
VIDEOS_DIR = Path(__file__).parent.parent.parent / "data" / "videos"

# YouTube URL patterns
YOUTUBE_PATTERNS = [
    r'(?:youtube\.com/watch\?v=|youtu\.be/|youtube\.com/shorts/)([a-zA-Z0-9_-]{11})',
    r'^([a-zA-Z0-9_-]{11})$'  # Just the video ID
]


def _ensure_videos_dir():
    """Ensure the videos directory exists."""
    VIDEOS_DIR.mkdir(parents=True, exist_ok=True)


def _validate_and_normalize_url(video_id_or_url: str) -> Optional[str]:
    """
    Validate and normalize a YouTube URL or video ID.
    
    Accepts:
    - Video ID: dQw4w9WgXcQ
    - Watch URL: youtube.com/watch?v=dQw4w9WgXcQ
    - Short URL: youtu.be/dQw4w9WgXcQ
    - Shorts URL: youtube.com/shorts/dQw4w9WgXcQ
    
    Returns:
        Normalized YouTube watch URL or None if invalid
    """
    if not video_id_or_url:
        return None
    
    video_id_or_url = video_id_or_url.strip()
    
    # Try to extract video ID from URL patterns
    for pattern in YOUTUBE_PATTERNS:
        match = re.search(pattern, video_id_or_url)
        if match:
            video_id = match.group(1)
            return f"https://www.youtube.com/watch?v={video_id}"
    
    return None


def download(
    video_id_or_url: str,
    quality: str = "best",
    format: str = "mp4"
) -> Optional[str]:
    """
    Download a YouTube video and save with UUID filename.
    
    Args:
        video_id_or_url: YouTube video ID or URL
        quality: Video quality - "best", "worst", "720p", "1080p", etc.
        format: Output format - "mp4", "webm", etc.
    
    Returns:
        UUID filename (e.g., "a1b2c3d4-5678-90ab-cdef.mp4") or None on failure
    """
    try:
        import yt_dlp
    except ImportError:
        logger.error("yt-dlp not installed. Run: pip install yt-dlp")
        return None
    
    _ensure_videos_dir()
    
    # Generate UUID for filename
    file_id = str(uuid.uuid4())
    output_filename = f"{file_id}.{format}"
    output_path = VIDEOS_DIR / output_filename
    
    # Validate and normalize URL
    url = _validate_and_normalize_url(video_id_or_url)
    if not url:
        logger.error(f"Invalid YouTube URL or video ID: {video_id_or_url}")
        return None
    
    # Configure yt-dlp options
    ydl_opts = {
        "format": _get_format_string(quality, format),
        "outtmpl": str(output_path),
        "quiet": True,
        "no_warnings": True,
        "extract_flat": False,
    }
    
    # Add format conversion if needed
    if format == "mp4":
        ydl_opts["postprocessors"] = [{
            "key": "FFmpegVideoConvertor",
            "preferedformat": "mp4"
        }]
    
    try:
        logger.info(f"Downloading video: {url}")
        
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            ydl.download([url])
        
        # Verify file exists
        if output_path.exists():
            logger.info(f"Downloaded: {output_filename} ({output_path.stat().st_size / 1024 / 1024:.1f} MB)")
            return output_filename
        else:
            logger.error(f"Download completed but file not found: {output_path}")
            return None
            
    except Exception as e:
        logger.error(f"Failed to download video: {e}")
        return None


def _get_format_string(quality: str, format: str) -> str:
    """Convert quality preference to yt-dlp format string."""
    if quality == "best":
        return f"bestvideo[ext={format}]+bestaudio/best[ext={format}]/best"
    elif quality == "worst":
        return f"worstvideo[ext={format}]+worstaudio/worst[ext={format}]/worst"
    elif quality in ["720p", "1080p", "1440p", "2160p"]:
        height = quality.replace("p", "")
        return f"bestvideo[height<={height}][ext={format}]+bestaudio/best[height<={height}]"
    else:
        return "best"


def get_video_path(file_id: str) -> Optional[Path]:
    """
    Get the full path to a downloaded video.
    
    Args:
        file_id: UUID filename (e.g., "a1b2c3d4.mp4")
    
    Returns:
        Path object or None if file doesn't exist
    """
    path = VIDEOS_DIR / file_id
    return path if path.exists() else None


def delete_video(file_id: str) -> bool:
    """
    Delete a downloaded video file.
    
    Args:
        file_id: UUID filename
    
    Returns:
        True if deleted, False if not found
    """
    path = VIDEOS_DIR / file_id
    if path.exists():
        path.unlink()
        logger.info(f"Deleted: {file_id}")
        return True
    return False


def list_downloaded() -> list:
    """List all downloaded video files."""
    _ensure_videos_dir()
    return [f.name for f in VIDEOS_DIR.glob("*.mp4")]


def get_storage_size() -> int:
    """Get total size of downloaded videos in bytes."""
    _ensure_videos_dir()
    return sum(f.stat().st_size for f in VIDEOS_DIR.glob("*") if f.is_file())
