"""
Search history database operations.
"""

from typing import List, Dict, Any

from ..connection import get_connection


def log(query: str, videos_found: int, source: str = "youtube") -> int:
    """Log a search query."""
    conn_mgr = get_connection()
    
    with conn_mgr.get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(
            "INSERT INTO searches (query, source, videos_found) VALUES (?, ?, ?)",
            (query, source, videos_found)
        )
        return cursor.lastrowid


def get_recent(limit: int = 20) -> List[Dict[str, Any]]:
    """Get recent searches."""
    conn_mgr = get_connection()
    
    with conn_mgr.get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(
            "SELECT * FROM searches ORDER BY searched_at DESC LIMIT ?",
            (limit,)
        )
        return [dict(row) for row in cursor.fetchall()]


def get_by_query(query: str) -> List[Dict[str, Any]]:
    """Get all searches for a specific query."""
    conn_mgr = get_connection()
    
    with conn_mgr.get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(
            "SELECT * FROM searches WHERE query = ? ORDER BY searched_at DESC",
            (query,)
        )
        return [dict(row) for row in cursor.fetchall()]


def get_popular_queries(limit: int = 20) -> List[Dict[str, Any]]:
    """Get most frequently searched queries."""
    conn_mgr = get_connection()
    
    with conn_mgr.get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            SELECT query, COUNT(*) as search_count, SUM(videos_found) as total_videos
            FROM searches
            GROUP BY query
            ORDER BY search_count DESC
            LIMIT ?
        """, (limit,))
        return [dict(row) for row in cursor.fetchall()]
