"""
Database utilities and stats.
"""

from typing import Dict, Any, List

from .connection import get_connection


def get_stats() -> Dict[str, int]:
    """Get record counts for all tables."""
    conn_mgr = get_connection()
    
    with conn_mgr.get_connection() as conn:
        cursor = conn.cursor()
        
        stats = {}
        tables = ["creators", "channels", "videos", "comments", "searches", "trends", "niches"]
        
        for table in tables:
            cursor.execute(f"SELECT COUNT(*) FROM {table}")
            stats[table] = cursor.fetchone()[0]
        
        return stats


def execute_query(query: str, params: tuple = ()) -> List[Dict[str, Any]]:
    """Execute a custom SQL query."""
    conn_mgr = get_connection()
    
    with conn_mgr.get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(query, params)
        
        try:
            return [dict(row) for row in cursor.fetchall()]
        except:
            return []


def vacuum():
    """Optimize database file size."""
    conn_mgr = get_connection()
    
    with conn_mgr.get_connection() as conn:
        conn.execute("VACUUM")
