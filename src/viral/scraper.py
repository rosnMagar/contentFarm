"""
Viral video scraper - discovers and ranks YouTube videos by views.
Uses crawl4ai's JsonCssExtractionStrategy for clean, maintainable extraction.
"""

import json
import os
import re
from typing import List

from crawl4ai import AsyncWebCrawler, JsonCssExtractionStrategy, CrawlerRunConfig

from .models import Video
from .prompts import get_youtube_search_url
from utils.logger import setup_logger

logger = setup_logger("viral", level="INFO")


# Schema for extracting YouTube video data using CSS selectors
YOUTUBE_VIDEO_SCHEMA = {
    "name": "YouTube Videos",
    "baseSelector": "ytd-video-renderer, ytd-reel-item-renderer, ytd-rich-item-renderer",
    "fields": [
        {"name": "title", "selector": "#video-title, h3 a, #title-wrapper h3", "type": "text"},
        {"name": "url", "selector": "#video-title, a#thumbnail, a.ytd-thumbnail", "type": "attribute", "attribute": "href"},
        {"name": "views", "selector": "#metadata-line span:first-child, .inline-metadata-item", "type": "text"},
        {"name": "uploaded", "selector": "#metadata-line span:nth-child(2)", "type": "text"},
        {"name": "channel", "selector": "#channel-name a, ytd-channel-name a, .ytd-channel-name a", "type": "text"},
    ]
}


async def discover_viral_videos(
    keyword: str,
    debug: bool = False
) -> List[Video]:
    """
    Discover viral videos for a given keyword/niche.
    
    Uses crawl4ai's JsonCssExtractionStrategy for structured extraction,
    with regex fallback for markdown parsing.
    
    Args:
        keyword: The niche/topic to search for
        debug: Save raw content for inspection
    
    Returns:
        List of Video objects sorted by view count (highest first)
    """
    
    search_url = get_youtube_search_url(keyword)
    
    logger.info(f"Searching for viral videos: '{keyword}'")
    logger.info(f"URL: {search_url}")
    
    # Set up extraction strategy
    extraction_strategy = JsonCssExtractionStrategy(YOUTUBE_VIDEO_SCHEMA)
    config = CrawlerRunConfig(extraction_strategy=extraction_strategy)
    
    async with AsyncWebCrawler(verbose=False) as crawler:
        result = await crawler.arun(url=search_url, config=config, bypass_cache=True)
        
        if not result.success:
            logger.error("Failed to crawl YouTube")
            return []
        
        videos = []
        
        # Method 1: Try CSS extraction first (cleaner, more reliable for core data)
        if result.extracted_content:
            try:
                extracted_data = json.loads(result.extracted_content)
                videos = _parse_css_extracted_data(extracted_data)
                logger.info(f"CSS extraction found {len(videos)} videos")
            except json.JSONDecodeError:
                logger.warning("Failed to parse CSS extracted content")
        
        # Method 2: Enrich with markdown parsing (gets upload dates)
        if result.markdown:
            markdown_videos = _extract_from_markdown(result.markdown)
            
            if videos:
                # Merge upload dates from markdown into CSS-extracted videos
                videos = _enrich_with_upload_dates(videos, markdown_videos)
                logger.info(f"Enriched videos with upload dates from markdown")
            else:
                # Use markdown videos as fallback
                videos = markdown_videos
                logger.info(f"Regex extraction found {len(videos)} videos")
        
        # Debug: Save raw content
        if debug:
            _save_debug_content(keyword, search_url, result, videos)
        
        # Deduplicate and sort by views
        videos = _deduplicate_videos(videos)
        videos.sort(key=lambda v: v.views_count, reverse=True)
        
        logger.info(f"Found {len(videos)} unique videos")
    
    return videos


def _parse_css_extracted_data(data: List[dict]) -> List[Video]:
    """Parse videos from CSS-extracted data."""
    videos = []
    
    for item in data:
        title = item.get("title", "").strip()
        url = item.get("url", "")
        views = item.get("views", "")
        uploaded = item.get("uploaded", "")
        channel = item.get("channel", "") or "Unknown"
        
        # Skip invalid entries
        if not title or len(title) < 3:
            continue
        if "views" in title.lower():
            continue
        
        # Normalize URL
        if url and not url.startswith("http"):
            url = f"https://www.youtube.com{url}"
        
        videos.append(Video(
            title=title,
            views=views,
            channel=channel,
            uploaded=uploaded if uploaded else None,
            url=url if url else None
        ))
    
    return videos


def _extract_from_markdown(raw_content: str) -> List[Video]:
    """Extract videos from markdown using regex."""
    videos = []
    
    # Pattern: Videos with view counts and upload dates combined
    # Example: "355K views 8 months ago"
    # Matches: ### [Title](url)\n[Channel]\n...\n•\n•\nVIEWS TIME_AGO
    pattern = r'''
        \#\#\#\s*\[\s*([^\]]+)\s*\]                              # Title
        \((https://www\.youtube\.com[^)]+)\)                     # URL
        [^\n]*\n                                                 # Rest of title line
        \[([^\]]+)\]                                             # Channel name
        [^\n]*\n                                                 # Rest of channel line
        [^\n]*\n                                                 # Channel display name
        •\n•\n                                                   # Bullet separators
        ([0-9,.]+[KMB]?\s*views?)\s+                            # Views (required)
        (\d+\s+(?:second|minute|hour|day|week|month|year)s?\s+ago)  # Upload date (required)
    '''
    
    for match in re.finditer(pattern, raw_content, re.IGNORECASE | re.VERBOSE):
        title = match.group(1).strip()
        url = match.group(2)
        channel = match.group(3).strip() if match.group(3) else "Unknown"
        views = match.group(4).strip()
        uploaded = match.group(5).strip() if match.group(5) else None
        
        if title and "views" not in title.lower() and len(title) > 3:
            videos.append(Video(
                title=title,
                views=views,
                channel=channel,
                uploaded=uploaded,
                url=url
            ))
    
    # Simple fallback pattern for shorts
    simple_pattern = r'\[([^\]]+)\]\(https://www\.youtube\.com(/shorts/[a-zA-Z0-9_-]+)[^)]*\)[^\n]*\n([0-9,.]+[KMB]?\s*views?)'
    
    for match in re.finditer(simple_pattern, raw_content, re.IGNORECASE):
        title = match.group(1).strip()
        url_path = match.group(2)
        views = match.group(3).strip()
        
        if title and "views" not in title.lower() and len(title) > 3:
            videos.append(Video(
                title=title,
                views=views,
                channel="Unknown",
                url=f"https://www.youtube.com{url_path}"
            ))
    
    return videos


def _enrich_with_upload_dates(css_videos: List[Video], markdown_videos: List[Video]) -> List[Video]:
    """Merge upload dates from markdown-extracted videos into CSS-extracted videos."""
    
    # Create lookup by URL and title
    md_by_url = {}
    md_by_title = {}
    
    for mv in markdown_videos:
        if mv.url:
            # Normalize URL for matching
            url_key = mv.url.split("?")[0].rstrip("/")
            md_by_url[url_key] = mv
        if mv.title:
            md_by_title[mv.title.lower().strip()] = mv
    
    # Enrich CSS videos with upload dates
    enriched = []
    for cv in css_videos:
        # Try to find matching markdown video
        matched = None
        
        if cv.url:
            url_key = cv.url.split("?")[0].rstrip("/")
            matched = md_by_url.get(url_key)
        
        if not matched and cv.title:
            matched = md_by_title.get(cv.title.lower().strip())
        
        # If matched and has upload date, copy it
        if matched and matched.uploaded and not cv.uploaded:
            cv = Video(
                title=cv.title,
                views=cv.views,
                channel=cv.channel,
                uploaded=matched.uploaded,
                url=cv.url
            )
        
        enriched.append(cv)
    
    # Also add any markdown videos not in CSS results
    css_urls = {v.url.split("?")[0].rstrip("/") for v in css_videos if v.url}
    css_titles = {v.title.lower().strip() for v in css_videos if v.title}
    
    for mv in markdown_videos:
        url_key = mv.url.split("?")[0].rstrip("/") if mv.url else None
        title_key = mv.title.lower().strip() if mv.title else None
        
        if url_key not in css_urls and title_key not in css_titles:
            enriched.append(mv)
    
    return enriched


def _deduplicate_videos(videos: List[Video]) -> List[Video]:
    """Remove duplicate videos based on URL or normalized title."""
    seen_urls = set()
    seen_titles = set()
    unique_videos = []
    
    for video in videos:
        # Dedupe by URL first
        if video.url and video.url in seen_urls:
            continue
        
        # Then by normalized title
        norm_title = video.title.lower().strip()
        if norm_title in seen_titles:
            continue
        
        if video.url:
            seen_urls.add(video.url)
        seen_titles.add(norm_title)
        unique_videos.append(video)
    
    return unique_videos


def _save_debug_content(keyword: str, search_url: str, result, videos: List[Video]) -> None:
    """Save debug content for inspection."""
    debug_dir = os.path.join(os.path.dirname(__file__), "..", "..", "debug")
    os.makedirs(debug_dir, exist_ok=True)
    
    # Save markdown
    debug_path = os.path.join(debug_dir, "debug_videos_raw.md")
    with open(debug_path, "w") as f:
        f.write(f"# YouTube Video Search: {keyword}\n")
        f.write(f"URL: {search_url}\n\n")
        f.write(result.markdown or "No markdown content")
    
    # Save extracted JSON
    if result.extracted_content:
        json_path = os.path.join(debug_dir, "debug_css_extracted.json")
        with open(json_path, "w") as f:
            try:
                data = json.loads(result.extracted_content)
                json.dump(data, f, indent=2)
            except:
                f.write(result.extracted_content)
    
    logger.info(f"Saved debug content to {debug_dir}")
