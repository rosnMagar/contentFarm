"""
Video database operations.
"""

import json
import re
from typing import List, Optional, Dict, Any

from ..connection import get_connection
from . import channels


def _parse_duration_to_seconds(duration: str) -> Optional[int]:
    """Parse ISO 8601 duration to seconds (e.g., PT1H2M3S -> 3723)."""
    if not duration:
        return None
    
    match = re.match(r'PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?', duration)
    if not match:
        return None
    
    hours = int(match.group(1) or 0)
    minutes = int(match.group(2) or 0)
    seconds = int(match.group(3) or 0)
    
    return hours * 3600 + minutes * 60 + seconds


def save(video_data: Dict[str, Any]) -> int:
    """
    Save or update a video.
    Auto-ensures channel exists first.
    """
    channel_id = video_data.get("channel_id")
    if not channel_id:
        raise ValueError("video_data must include channel_id")
    
    # Ensure channel exists first (referential integrity)
    channel_name = video_data.get("channel_name", "Unknown")
    channels.ensure_exists(channel_id, channel_name)
    
    # Calculate duration_seconds if duration provided
    duration = video_data.get("duration")
    duration_seconds = video_data.get("duration_seconds") or _parse_duration_to_seconds(duration)
    
    # Detect if it's a short
    url = video_data.get("url", "")
    is_short = video_data.get("is_short", "/shorts/" in url)
    
    conn_mgr = get_connection()
    
    with conn_mgr.get_connection() as conn:
        cursor = conn.cursor()
        
        tags = video_data.get("tags", [])
        if isinstance(tags, list):
            tags = json.dumps(tags)
        
        cursor.execute("""
            INSERT INTO videos (
                video_id, title, description, channel_id, view_count, like_count, 
                comment_count, published_at, duration, duration_seconds, url, 
                thumbnail_url, tags, category_id, is_short, search_query, source, 
                updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
            ON CONFLICT(video_id) DO UPDATE SET
                title = excluded.title,
                description = excluded.description,
                view_count = excluded.view_count,
                like_count = excluded.like_count,
                comment_count = excluded.comment_count,
                duration = excluded.duration,
                duration_seconds = excluded.duration_seconds,
                updated_at = CURRENT_TIMESTAMP
        """, (
            video_data.get("video_id"),
            video_data.get("title"),
            video_data.get("description"),
            channel_id,
            video_data.get("view_count", 0),
            video_data.get("like_count", 0),
            video_data.get("comment_count", 0),
            video_data.get("published_at"),
            duration,
            duration_seconds,
            url,
            video_data.get("thumbnail_url"),
            tags,
            video_data.get("category_id"),
            is_short,
            video_data.get("search_query"),
            video_data.get("source", "crawl4ai")
        ))
        
        return cursor.lastrowid


def save_many(videos: List[Dict[str, Any]]) -> int:
    """Save multiple videos. Returns count of saved videos."""
    from utils.logger import setup_logger
    logger = setup_logger("database", level="INFO")
    
    count = 0
    for video in videos:
        try:
            save(video)
            count += 1
        except Exception as e:
            logger.warning(f"Failed to save video: {e}")
    return count


def get(video_id: str) -> Optional[Dict[str, Any]]:
    """Get a video by ID."""
    conn_mgr = get_connection()
    
    with conn_mgr.get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM videos WHERE video_id = ?", (video_id,))
        row = cursor.fetchone()
        return dict(row) if row else None


def update(video_id: str, **fields) -> bool:
    """
    Update specific fields of a video.
    
    Usage:
        videos.update("abc123", view_count=5000000, description="Updated")
    """
    if not fields:
        return False
    
    conn_mgr = get_connection()
    
    with conn_mgr.get_connection() as conn:
        cursor = conn.cursor()
        
        set_clauses = [f"{key} = ?" for key in fields.keys()]
        set_clauses.append("updated_at = CURRENT_TIMESTAMP")
        
        values = list(fields.values())
        values.append(video_id)
        
        cursor.execute(
            f"UPDATE videos SET {', '.join(set_clauses)} WHERE video_id = ?",
            values
        )
        return cursor.rowcount > 0


def set_analysis(video_id: str, analysis: Dict[str, Any]) -> bool:
    """
    Store LLM analysis result for a video.
    
    Args:
        video_id: Video ID
        analysis: Dict with analysis results (hook, content breakdown, etc.)
    """
    conn_mgr = get_connection()
    
    with conn_mgr.get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            UPDATE videos 
            SET analysis = ?, analysis_date = CURRENT_TIMESTAMP, updated_at = CURRENT_TIMESTAMP
            WHERE video_id = ?
        """, (json.dumps(analysis), video_id))
        return cursor.rowcount > 0


def get_analysis(video_id: str) -> Optional[Dict[str, Any]]:
    """Get the LLM analysis for a video."""
    video = get(video_id)
    if video and video.get("analysis"):
        return json.loads(video["analysis"])
    return None


def get_by_channel(channel_id: str, limit: int = 100) -> List[Dict[str, Any]]:
    """Get all videos for a channel."""
    conn_mgr = get_connection()
    
    with conn_mgr.get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(
            "SELECT * FROM videos WHERE channel_id = ? ORDER BY view_count DESC LIMIT ?",
            (channel_id, limit)
        )
        return [dict(row) for row in cursor.fetchall()]


def get_by_query(search_query: str, limit: int = 50) -> List[Dict[str, Any]]:
    """Get videos found by a specific search query."""
    conn_mgr = get_connection()
    
    with conn_mgr.get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(
            "SELECT * FROM videos WHERE search_query = ? ORDER BY view_count DESC LIMIT ?",
            (search_query, limit)
        )
        return [dict(row) for row in cursor.fetchall()]


def get_top(
    limit: int = 50,
    min_views: int = 0,
    days_old: int = None,
    channel_id: str = None,
    shorts_only: bool = None
) -> List[Dict[str, Any]]:
    """Get top videos sorted by view count."""
    conn_mgr = get_connection()
    
    with conn_mgr.get_connection() as conn:
        cursor = conn.cursor()
        
        query = "SELECT * FROM videos WHERE view_count >= ?"
        params = [min_views]
        
        if days_old:
            query += " AND published_at >= datetime('now', ?)"
            params.append(f"-{days_old} days")
        
        if channel_id:
            query += " AND channel_id = ?"
            params.append(channel_id)
        
        if shorts_only is not None:
            query += " AND is_short = ?"
            params.append(shorts_only)
        
        query += " ORDER BY view_count DESC LIMIT ?"
        params.append(limit)
        
        cursor.execute(query, params)
        return [dict(row) for row in cursor.fetchall()]


def get_without_analysis(limit: int = 50, shorts_only: bool = None) -> List[Dict[str, Any]]:
    """Get videos that haven't been analyzed yet."""
    conn_mgr = get_connection()
    
    with conn_mgr.get_connection() as conn:
        cursor = conn.cursor()
        
        query = "SELECT * FROM videos WHERE analysis IS NULL"
        params = []
        
        if shorts_only is not None:
            query += " AND is_short = ?"
            params.append(shorts_only)
        
        query += " ORDER BY view_count DESC LIMIT ?"
        params.append(limit)
        
        cursor.execute(query, params)
        return [dict(row) for row in cursor.fetchall()]


def get_shorts(limit: int = 50, min_views: int = 0) -> List[Dict[str, Any]]:
    """Get only short-form videos."""
    return get_top(limit=limit, min_views=min_views, shorts_only=True)


def get_long_form(limit: int = 50, min_views: int = 0) -> List[Dict[str, Any]]:
    """Get only long-form videos."""
    return get_top(limit=limit, min_views=min_views, shorts_only=False)


def set_local_file(video_id: str, file_id: str) -> bool:
    """Set the local file ID for a downloaded video."""
    return update(video_id, local_file_id=file_id)


def get_local_file(video_id: str) -> Optional[str]:
    """Get the local file ID for a video."""
    video = get(video_id)
    return video.get("local_file_id") if video else None


def get_without_local_file(limit: int = 50, shorts_only: bool = None) -> List[Dict[str, Any]]:
    """Get videos that haven't been downloaded yet."""
    conn_mgr = get_connection()
    
    with conn_mgr.get_connection() as conn:
        cursor = conn.cursor()
        
        query = "SELECT * FROM videos WHERE local_file_id IS NULL"
        params = []
        
        if shorts_only is not None:
            query += " AND is_short = ?"
            params.append(shorts_only)
        
        query += " ORDER BY view_count DESC LIMIT ?"
        params.append(limit)
        
        cursor.execute(query, params)
        return [dict(row) for row in cursor.fetchall()]


def delete(video_id: str) -> bool:
    """Delete a video and all its comments (cascade)."""
    conn_mgr = get_connection()
    
    with conn_mgr.get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("DELETE FROM videos WHERE video_id = ?", (video_id,))
        return cursor.rowcount > 0
