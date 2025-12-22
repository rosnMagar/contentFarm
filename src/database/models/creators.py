"""
Creator database operations.
"""

from typing import List, Optional, Dict, Any

from ..connection import get_connection


def save(name: str, description: str = None) -> int:
    """Create a new creator."""
    conn_mgr = get_connection()
    
    with conn_mgr.get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(
            "INSERT INTO creators (name, description) VALUES (?, ?)",
            (name, description)
        )
        return cursor.lastrowid


def get(creator_id: int) -> Optional[Dict[str, Any]]:
    """Get a creator by ID."""
    conn_mgr = get_connection()
    
    with conn_mgr.get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM creators WHERE id = ?", (creator_id,))
        row = cursor.fetchone()
        return dict(row) if row else None


def get_by_name(name: str) -> Optional[Dict[str, Any]]:
    """Get a creator by name."""
    conn_mgr = get_connection()
    
    with conn_mgr.get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM creators WHERE name = ?", (name,))
        row = cursor.fetchone()
        return dict(row) if row else None


def get_all(limit: int = 100) -> List[Dict[str, Any]]:
    """Get all creators."""
    conn_mgr = get_connection()
    
    with conn_mgr.get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM creators ORDER BY created_at DESC LIMIT ?", (limit,))
        return [dict(row) for row in cursor.fetchall()]


def update(creator_id: int, name: str = None, description: str = None) -> bool:
    """Update a creator."""
    conn_mgr = get_connection()
    
    with conn_mgr.get_connection() as conn:
        cursor = conn.cursor()
        
        updates = []
        params = []
        
        if name:
            updates.append("name = ?")
            params.append(name)
        if description:
            updates.append("description = ?")
            params.append(description)
        
        if not updates:
            return False
        
        updates.append("updated_at = CURRENT_TIMESTAMP")
        params.append(creator_id)
        
        cursor.execute(
            f"UPDATE creators SET {', '.join(updates)} WHERE id = ?",
            params
        )
        return cursor.rowcount > 0


def delete(creator_id: int) -> bool:
    """Delete a creator."""
    conn_mgr = get_connection()
    
    with conn_mgr.get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("DELETE FROM creators WHERE id = ?", (creator_id,))
        return cursor.rowcount > 0
