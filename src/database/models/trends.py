"""
Trends database operations.
"""

import json
from typing import List, Optional, Dict, Any

from ..connection import get_connection


def save(trend_data: Dict[str, Any]) -> int:
    """Save trend data for a keyword."""
    conn_mgr = get_connection()
    
    with conn_mgr.get_connection() as conn:
        cursor = conn.cursor()
        
        related = trend_data.get("related_queries", [])
        rising = trend_data.get("rising_queries", [])
        
        cursor.execute("""
            INSERT INTO trends (
                keyword, interest_score, trend_direction,
                related_queries, rising_queries
            ) VALUES (?, ?, ?, ?, ?)
        """, (
            trend_data.get("keyword"),
            trend_data.get("interest_score"),
            trend_data.get("trend_direction"),
            json.dumps(related) if isinstance(related, list) else related,
            json.dumps(rising) if isinstance(rising, list) else rising
        ))
        
        return cursor.lastrowid


def get_latest(keyword: str) -> Optional[Dict[str, Any]]:
    """Get the most recent trend data for a keyword."""
    conn_mgr = get_connection()
    
    with conn_mgr.get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(
            "SELECT * FROM trends WHERE keyword = ? ORDER BY recorded_at DESC LIMIT 1",
            (keyword,)
        )
        row = cursor.fetchone()
        if row:
            result = dict(row)
            # Parse JSON fields
            if result.get("related_queries"):
                result["related_queries"] = json.loads(result["related_queries"])
            if result.get("rising_queries"):
                result["rising_queries"] = json.loads(result["rising_queries"])
            return result
        return None


def get_history(keyword: str, limit: int = 30) -> List[Dict[str, Any]]:
    """Get trend history for a keyword."""
    conn_mgr = get_connection()
    
    with conn_mgr.get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(
            "SELECT * FROM trends WHERE keyword = ? ORDER BY recorded_at DESC LIMIT ?",
            (keyword, limit)
        )
        return [dict(row) for row in cursor.fetchall()]


def get_rising_keywords(limit: int = 20) -> List[Dict[str, Any]]:
    """Get keywords that are trending upward."""
    conn_mgr = get_connection()
    
    with conn_mgr.get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            SELECT keyword, interest_score, trend_direction, recorded_at
            FROM trends
            WHERE trend_direction = 'rising'
            GROUP BY keyword
            HAVING recorded_at = MAX(recorded_at)
            ORDER BY interest_score DESC
            LIMIT ?
        """, (limit,))
        return [dict(row) for row in cursor.fetchall()]
