"""
Comment database operations.
Comments are saved once and not updated after initial analysis.
"""

from typing import List, Optional, Dict, Any

from ..connection import get_connection


def save(comment_data: Dict[str, Any]) -> int:
    """
    Save a comment. Video must exist first (FK enforced).
    Uses INSERT OR IGNORE - comments are not updated after first save.
    """
    video_id = comment_data.get("video_id")
    if not video_id:
        raise ValueError("comment_data must include video_id")
    
    conn_mgr = get_connection()
    
    with conn_mgr.get_connection() as conn:
        cursor = conn.cursor()
        
        cursor.execute("""
            INSERT OR IGNORE INTO comments (
                comment_id, video_id, text, author, author_channel_id,
                like_count, reply_count, is_pinned, is_hearted, sentiment, published_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            comment_data.get("comment_id"),
            video_id,
            comment_data.get("text"),
            comment_data.get("author"),
            comment_data.get("author_channel_id"),
            comment_data.get("like_count", 0),
            comment_data.get("reply_count", 0),
            comment_data.get("is_pinned", False),
            comment_data.get("is_hearted", False),
            comment_data.get("sentiment"),
            comment_data.get("published_at")
        ))
        
        return cursor.lastrowid


def save_many(comments: List[Dict[str, Any]]) -> int:
    """Save multiple comments."""
    from utils.logger import setup_logger
    logger = setup_logger("database", level="INFO")
    
    count = 0
    for comment in comments:
        try:
            save(comment)
            count += 1
        except Exception as e:
            logger.warning(f"Failed to save comment: {e}")
    return count


def get(comment_id: str) -> Optional[Dict[str, Any]]:
    """Get a comment by ID."""
    conn_mgr = get_connection()
    
    with conn_mgr.get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM comments WHERE comment_id = ?", (comment_id,))
        row = cursor.fetchone()
        return dict(row) if row else None


def get_by_video(video_id: str, limit: int = 100) -> List[Dict[str, Any]]:
    """Get comments for a video, sorted by likes."""
    conn_mgr = get_connection()
    
    with conn_mgr.get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(
            "SELECT * FROM comments WHERE video_id = ? ORDER BY like_count DESC LIMIT ?",
            (video_id, limit)
        )
        return [dict(row) for row in cursor.fetchall()]


def get_top_by_likes(limit: int = 50) -> List[Dict[str, Any]]:
    """Get top comments across all videos by like count."""
    conn_mgr = get_connection()
    
    with conn_mgr.get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(
            "SELECT * FROM comments ORDER BY like_count DESC LIMIT ?",
            (limit,)
        )
        return [dict(row) for row in cursor.fetchall()]


def get_pinned(video_id: str) -> Optional[Dict[str, Any]]:
    """Get the pinned comment for a video."""
    conn_mgr = get_connection()
    
    with conn_mgr.get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(
            "SELECT * FROM comments WHERE video_id = ? AND is_pinned = TRUE LIMIT 1",
            (video_id,)
        )
        row = cursor.fetchone()
        return dict(row) if row else None


def get_by_sentiment(video_id: str, sentiment: str, limit: int = 50) -> List[Dict[str, Any]]:
    """Get comments filtered by sentiment."""
    conn_mgr = get_connection()
    
    with conn_mgr.get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(
            "SELECT * FROM comments WHERE video_id = ? AND sentiment = ? ORDER BY like_count DESC LIMIT ?",
            (video_id, sentiment, limit)
        )
        return [dict(row) for row in cursor.fetchall()]


def delete(comment_id: str) -> bool:
    """Delete a comment."""
    conn_mgr = get_connection()
    
    with conn_mgr.get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("DELETE FROM comments WHERE comment_id = ?", (comment_id,))
        return cursor.rowcount > 0


def delete_by_video(video_id: str) -> int:
    """Delete all comments for a video."""
    conn_mgr = get_connection()
    
    with conn_mgr.get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("DELETE FROM comments WHERE video_id = ?", (video_id,))
        return cursor.rowcount
