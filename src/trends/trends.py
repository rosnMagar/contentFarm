"""
Google Trends integration for keyword analysis.
Uses pytrends with graceful degradation - if trends fails, operations continue.
"""

import time
from dataclasses import dataclass
from typing import List, Optional, Dict, Any
from datetime import datetime

from utils.logger import setup_logger

logger = setup_logger("trends", level="INFO")

# Lazy import to handle missing pytrends gracefully
_pytrends_available = None
_TrendReq = None


def _ensure_pytrends():
    """Lazy load pytrends to handle import errors gracefully."""
    global _pytrends_available, _TrendReq
    
    if _pytrends_available is None:
        try:
            from pytrends.request import TrendReq
            _TrendReq = TrendReq
            _pytrends_available = True
        except ImportError:
            logger.warning("pytrends not installed. Run: pip install pytrends")
            _pytrends_available = False
    
    return _pytrends_available


@dataclass
class TrendData:
    """Represents trend analysis for a keyword."""
    keyword: str
    interest_score: int  # 0-100, relative interest
    trend_direction: str  # "rising", "stable", "declining"
    related_queries: List[str]
    rising_queries: List[str]
    timestamp: datetime
    
    def to_dict(self) -> dict:
        return {
            "keyword": self.keyword,
            "interest_score": self.interest_score,
            "trend_direction": self.trend_direction,
            "related_queries": self.related_queries,
            "rising_queries": self.rising_queries,
            "timestamp": self.timestamp.isoformat()
        }


def analyze_keyword(
    keyword: str,
    timeframe: str = "today 3-m",
    geo: str = "",
    retries: int = 2
) -> Optional[TrendData]:
    """
    Analyze a keyword using Google Trends.
    
    Args:
        keyword: The keyword to analyze
        timeframe: Time range (e.g., "today 3-m", "today 12-m", "now 7-d")
        geo: Geographic region (e.g., "US", "GB", "" for worldwide)
        retries: Number of retry attempts on failure
    
    Returns:
        TrendData object or None if analysis fails
    """
    if not _ensure_pytrends():
        return None
    
    for attempt in range(retries + 1):
        try:
            pytrends = _TrendReq(hl='en-US', tz=360)
            
            # Build payload
            pytrends.build_payload([keyword], timeframe=timeframe, geo=geo)
            
            # Get interest over time
            interest_df = pytrends.interest_over_time()
            
            if interest_df.empty:
                logger.warning(f"No trend data found for '{keyword}'")
                return None
            
            # Calculate interest score (average of recent values)
            recent_values = interest_df[keyword].tail(4).tolist()
            interest_score = int(sum(recent_values) / len(recent_values))
            
            # Determine trend direction
            if len(interest_df) >= 8:
                early_avg = interest_df[keyword].head(4).mean()
                late_avg = interest_df[keyword].tail(4).mean()
                
                if late_avg > early_avg * 1.2:
                    trend_direction = "rising"
                elif late_avg < early_avg * 0.8:
                    trend_direction = "declining"
                else:
                    trend_direction = "stable"
            else:
                trend_direction = "unknown"
            
            # Get related queries
            related_queries = []
            rising_queries = []
            
            try:
                related = pytrends.related_queries()
                if keyword in related and related[keyword]:
                    if related[keyword].get('top') is not None:
                        related_queries = related[keyword]['top']['query'].head(10).tolist()
                    if related[keyword].get('rising') is not None:
                        rising_queries = related[keyword]['rising']['query'].head(10).tolist()
            except Exception as e:
                logger.debug(f"Could not get related queries: {e}")
            
            logger.info(f"Analyzed '{keyword}': score={interest_score}, trend={trend_direction}")
            
            return TrendData(
                keyword=keyword,
                interest_score=interest_score,
                trend_direction=trend_direction,
                related_queries=related_queries,
                rising_queries=rising_queries,
                timestamp=datetime.now()
            )
            
        except Exception as e:
            if attempt < retries:
                wait_time = (attempt + 1) * 2
                logger.warning(f"Trends request failed, retrying in {wait_time}s: {e}")
                time.sleep(wait_time)
            else:
                logger.error(f"Failed to analyze '{keyword}' after {retries + 1} attempts: {e}")
                return None
    
    return None


def compare_keywords(
    keywords: List[str],
    timeframe: str = "today 3-m",
    geo: str = ""
) -> Optional[Dict[str, int]]:
    """
    Compare multiple keywords' relative interest.
    
    Args:
        keywords: List of keywords to compare (max 5)
        timeframe: Time range
        geo: Geographic region
    
    Returns:
        Dict mapping keyword to interest score, or None on failure
    """
    if not _ensure_pytrends():
        return None
    
    if len(keywords) > 5:
        logger.warning("Google Trends only supports 5 keywords at a time. Truncating.")
        keywords = keywords[:5]
    
    try:
        pytrends = _TrendReq(hl='en-US', tz=360)
        pytrends.build_payload(keywords, timeframe=timeframe, geo=geo)
        
        interest_df = pytrends.interest_over_time()
        
        if interest_df.empty:
            return None
        
        # Get average interest for each keyword
        result = {}
        for kw in keywords:
            if kw in interest_df.columns:
                result[kw] = int(interest_df[kw].mean())
        
        logger.info(f"Compared {len(keywords)} keywords: {result}")
        return result
        
    except Exception as e:
        logger.error(f"Failed to compare keywords: {e}")
        return None


def get_trending_searches(geo: str = "united_states") -> Optional[List[str]]:
    """
    Get today's trending searches.
    
    Args:
        geo: Country (e.g., "united_states", "united_kingdom")
    
    Returns:
        List of trending search terms, or None on failure
    """
    if not _ensure_pytrends():
        return None
    
    try:
        pytrends = _TrendReq(hl='en-US', tz=360)
        trending = pytrends.trending_searches(pn=geo)
        
        if trending.empty:
            return None
        
        result = trending[0].tolist()[:20]
        logger.info(f"Found {len(result)} trending searches")
        return result
        
    except Exception as e:
        logger.error(f"Failed to get trending searches: {e}")
        return None
