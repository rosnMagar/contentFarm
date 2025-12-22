"""
Trends module - Google Trends integration for keyword analysis.
"""

from .trends import (
    TrendData,
    analyze_keyword,
    compare_keywords,
    get_trending_searches
)

__all__ = [
    "TrendData",
    "analyze_keyword",
    "compare_keywords",
    "get_trending_searches"
]
