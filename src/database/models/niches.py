"""
Niche database operations.
Niches are saved once with their analysis and not updated afterward.
"""

import json
from typing import List, Optional, Dict, Any

from ..connection import get_connection


def save(
    name: str, 
    description: str = None, 
    keywords: List[str] = None,
    analysis: Dict[str, Any] = None,
    status: str = "active"
) -> int:
    """
    Save a niche with all its data.
    Uses INSERT OR IGNORE - niches are not updated after creation.
    """
    conn_mgr = get_connection()
    
    with conn_mgr.get_connection() as conn:
        cursor = conn.cursor()
        
        cursor.execute("""
            INSERT OR IGNORE INTO niches (name, description, keywords, analysis, status)
            VALUES (?, ?, ?, ?, ?)
        """, (
            name,
            description,
            json.dumps(keywords) if keywords else None,
            json.dumps(analysis) if analysis else None,
            status
        ))
        return cursor.lastrowid


def get(name: str) -> Optional[Dict[str, Any]]:
    """Get a niche by name."""
    conn_mgr = get_connection()
    
    with conn_mgr.get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM niches WHERE name = ?", (name,))
        row = cursor.fetchone()
        if row:
            result = dict(row)
            # Parse JSON fields
            if result.get("keywords"):
                result["keywords"] = json.loads(result["keywords"])
            if result.get("top_channels"):
                result["top_channels"] = json.loads(result["top_channels"])
            if result.get("analysis"):
                result["analysis"] = json.loads(result["analysis"])
            return result
        return None


def get_all(status: str = None) -> List[Dict[str, Any]]:
    """Get all niches, optionally filtered by status."""
    conn_mgr = get_connection()
    
    with conn_mgr.get_connection() as conn:
        cursor = conn.cursor()
        if status:
            cursor.execute("SELECT * FROM niches WHERE status = ? ORDER BY avg_views DESC", (status,))
        else:
            cursor.execute("SELECT * FROM niches ORDER BY avg_views DESC")
        return [dict(row) for row in cursor.fetchall()]


def exists(name: str) -> bool:
    """Check if a niche exists."""
    return get(name) is not None


def get_by_status(status: str, limit: int = 20) -> List[Dict[str, Any]]:
    """Get niches by status."""
    conn_mgr = get_connection()
    
    with conn_mgr.get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(
            "SELECT * FROM niches WHERE status = ? ORDER BY avg_views DESC LIMIT ?",
            (status, limit)
        )
        return [dict(row) for row in cursor.fetchall()]


def get_active(limit: int = 20) -> List[Dict[str, Any]]:
    """Get active niches."""
    return get_by_status("active", limit)


def get_emerging(limit: int = 20) -> List[Dict[str, Any]]:
    """Get emerging niches."""
    return get_by_status("emerging", limit)


def get_saturated(limit: int = 20) -> List[Dict[str, Any]]:
    """Get saturated niches."""
    return get_by_status("saturated", limit)


def delete(name: str) -> bool:
    """Delete a niche."""
    conn_mgr = get_connection()
    
    with conn_mgr.get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("DELETE FROM niches WHERE name = ?", (name,))
        return cursor.rowcount > 0
