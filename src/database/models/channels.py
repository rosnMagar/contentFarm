"""
Channel database operations.
"""

import json
from typing import List, Optional, Dict, Any
from datetime import datetime

from ..connection import get_connection


def save(channel_data: Dict[str, Any]) -> int:
    """Save or update a channel."""
    conn_mgr = get_connection()
    
    with conn_mgr.get_connection() as conn:
        cursor = conn.cursor()
        
        cursor.execute("""
            INSERT INTO channels (
                channel_id, platform, title, custom_url, subscriber_count,
                video_count, total_view_count, description, thumbnail_url,
                country, created_at, creator_id, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
            ON CONFLICT(channel_id) DO UPDATE SET
                title = excluded.title,
                subscriber_count = excluded.subscriber_count,
                video_count = excluded.video_count,
                total_view_count = excluded.total_view_count,
                description = excluded.description,
                thumbnail_url = excluded.thumbnail_url,
                updated_at = CURRENT_TIMESTAMP
        """, (
            channel_data.get("channel_id"),
            channel_data.get("platform", "youtube"),
            channel_data.get("title"),
            channel_data.get("custom_url"),
            channel_data.get("subscriber_count", 0),
            channel_data.get("video_count", 0),
            channel_data.get("total_view_count") or channel_data.get("view_count", 0),
            channel_data.get("description"),
            channel_data.get("thumbnail_url"),
            channel_data.get("country"),
            channel_data.get("created_at"),
            channel_data.get("creator_id")
        ))
        
        return cursor.lastrowid


def get(channel_id: str) -> Optional[Dict[str, Any]]:
    """Get a channel by ID."""
    conn_mgr = get_connection()
    
    with conn_mgr.get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM channels WHERE channel_id = ?", (channel_id,))
        row = cursor.fetchone()
        return dict(row) if row else None


def get_by_handle(handle: str) -> Optional[Dict[str, Any]]:
    """
    Get a channel by handle (@username).
    Searches the custom_url field in database.
    Returns None if not found (no API call made).
    """
    # Normalize handle
    handle_clean = handle.lstrip("@").lower()
    
    conn_mgr = get_connection()
    
    with conn_mgr.get_connection() as conn:
        cursor = conn.cursor()
        # custom_url is stored as @handle format
        cursor.execute(
            "SELECT * FROM channels WHERE LOWER(custom_url) = ? OR LOWER(custom_url) = ?",
            (f"@{handle_clean}", handle_clean)
        )
        row = cursor.fetchone()
        return dict(row) if row else None


def exists(channel_id: str) -> bool:
    """Check if a channel exists."""
    return get(channel_id) is not None


def ensure_exists(channel_id: str, channel_name: str = "Unknown", platform: str = "youtube") -> None:
    """Ensure a channel exists, creating a minimal record if not."""
    if not exists(channel_id):
        save({
            "channel_id": channel_id,
            "title": channel_name,
            "platform": platform
        })


def update(channel_id: str, **fields) -> bool:
    """
    Update specific fields of a channel.
    
    Usage:
        channels.update("UC...", subscriber_count=1000000, description="New desc")
    """
    if not fields:
        return False
    
    conn_mgr = get_connection()
    
    with conn_mgr.get_connection() as conn:
        cursor = conn.cursor()
        
        set_clauses = [f"{key} = ?" for key in fields.keys()]
        set_clauses.append("updated_at = CURRENT_TIMESTAMP")
        
        values = list(fields.values())
        values.append(channel_id)
        
        cursor.execute(
            f"UPDATE channels SET {', '.join(set_clauses)} WHERE channel_id = ?",
            values
        )
        return cursor.rowcount > 0


def set_analysis(channel_id: str, analysis: Dict[str, Any]) -> bool:
    """
    Store LLM analysis result for a channel.
    
    Args:
        channel_id: Channel ID
        analysis: Dict with analysis results (will be stored as JSON)
    """
    conn_mgr = get_connection()
    
    with conn_mgr.get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            UPDATE channels 
            SET analysis = ?, analysis_date = CURRENT_TIMESTAMP, updated_at = CURRENT_TIMESTAMP
            WHERE channel_id = ?
        """, (json.dumps(analysis), channel_id))
        return cursor.rowcount > 0


def get_analysis(channel_id: str) -> Optional[Dict[str, Any]]:
    """Get the LLM analysis for a channel."""
    channel = get(channel_id)
    if channel and channel.get("analysis"):
        return json.loads(channel["analysis"])
    return None


def get_all(platform: str = None, limit: int = 100) -> List[Dict[str, Any]]:
    """Get all channels, optionally filtered by platform."""
    conn_mgr = get_connection()
    
    with conn_mgr.get_connection() as conn:
        cursor = conn.cursor()
        
        if platform:
            cursor.execute(
                "SELECT * FROM channels WHERE platform = ? ORDER BY subscriber_count DESC LIMIT ?",
                (platform, limit)
            )
        else:
            cursor.execute(
                "SELECT * FROM channels ORDER BY subscriber_count DESC LIMIT ?",
                (limit,)
            )
        
        return [dict(row) for row in cursor.fetchall()]


def get_by_creator(creator_id: int) -> List[Dict[str, Any]]:
    """Get all channels for a creator."""
    conn_mgr = get_connection()
    
    with conn_mgr.get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM channels WHERE creator_id = ?", (creator_id,))
        return [dict(row) for row in cursor.fetchall()]


def get_without_analysis(limit: int = 50) -> List[Dict[str, Any]]:
    """Get channels that haven't been analyzed yet."""
    conn_mgr = get_connection()
    
    with conn_mgr.get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(
            "SELECT * FROM channels WHERE analysis IS NULL ORDER BY subscriber_count DESC LIMIT ?",
            (limit,)
        )
        return [dict(row) for row in cursor.fetchall()]


def link_to_creator(channel_id: str, creator_id: int) -> bool:
    """Link a channel to a creator."""
    return update(channel_id, creator_id=creator_id)


def set_top_video(channel_id: str, video_id: str) -> bool:
    """Link a channel to its top performing video."""
    return update(channel_id, top_video_id=video_id)


def get_top_video_id(channel_id: str) -> Optional[str]:
    """Get the top video ID for a channel."""
    channel = get(channel_id)
    return channel.get("top_video_id") if channel else None


def delete(channel_id: str) -> bool:
    """Delete a channel and all its videos (cascade)."""
    conn_mgr = get_connection()
    
    with conn_mgr.get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("DELETE FROM channels WHERE channel_id = ?", (channel_id,))
        return cursor.rowcount > 0
