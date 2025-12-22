"""
Cross-Platform Creator Discovery Tool
Finds similar creators across YouTube, Instagram, and TikTok.
Also discovers popular videos in a niche ranked by views.
"""

import asyncio
import json
import logging
from typing import List, Optional
from crawl4ai import AsyncWebCrawler

from platforms import Platform, YouTubePlatform, InstagramPlatform
from platforms.base import Creator, Video
from llm.llama import query_ollama
from utils.logger import get_logger, setup_logger

# Set up loggers with DEBUG level
logger = setup_logger("discovery", level="DEBUG")
setup_logger("llm", level="DEBUG")


# Platform registry (TikTok removed due to bot detection)
PLATFORMS = {
    "youtube": YouTubePlatform(),
    "instagram": InstagramPlatform(),
}


def _construct_profile_url(platform: Platform, handle: str, name: str) -> str | None:
    """Construct a profile URL from handle/name when LLM doesn't provide one."""
    from urllib.parse import quote
    
    # Clean up handle - remove @ if present for URL construction
    clean_handle = handle.lstrip('@') if handle else None
    
    if not clean_handle:
        return None
    
    # Replace spaces with URL-safe format
    url_handle = quote(clean_handle, safe='')
    
    # URL patterns for each platform
    if platform.name == "youtube":
        # YouTube uses @handle format
        return f"https://www.youtube.com/@{url_handle}"
    elif platform.name == "instagram":
        return f"https://www.instagram.com/{url_handle}/"
    elif platform.name == "tiktok":
        return f"https://www.tiktok.com/@{url_handle}"
    
    return None


async def discover_creators(
    keyword: str,
    verbose: bool = True,
    debug: bool = False,
    check_instagram: bool = True
) -> dict[str, List[Creator]]:
    """
    Discover content creators matching a keyword.
    
    Uses YouTube as the primary source, then enriches creators by checking
    if they have Instagram profiles with the same handle.
    
    Args:
        keyword: The niche/topic to search for (e.g., "cooking tutorials", "fitness")
        verbose: Whether to print progress
        debug: Save raw markdown files for inspection
        check_instagram: Whether to check for Instagram profiles using YouTube handles
    
    Returns:
        Dictionary mapping platform names to lists of discovered creators
    """
    
    results = {"youtube": [], "instagram": []}
    
    async with AsyncWebCrawler(verbose=False) as crawler:
        # Step 1: Discover creators on YouTube (primary source)
        youtube = PLATFORMS["youtube"]
        logger.info(f"Searching YOUTUBE for '{keyword}'...")
        
        try:
            youtube_creators = await _scrape_platform(crawler, youtube, keyword, verbose, debug)
            
            # Deduplicate by handle
            seen_handles = set()
            unique_creators = []
            for creator in youtube_creators:
                if creator.handle not in seen_handles:
                    seen_handles.add(creator.handle)
                    unique_creators.append(creator)
            youtube_creators = unique_creators
            
            results["youtube"] = youtube_creators
            logger.info(f"Found {len(youtube_creators)} unique creators on YouTube")
        except Exception as e:
            logger.error(f"Error scraping YouTube: {e}")
            return results
        
        # Step 2: Check if YouTube creators have Instagram profiles
        if check_instagram and youtube_creators:
            logger.info(f"Checking Instagram profiles for {len(youtube_creators)} creators...")
            
            instagram_creators = []
            for creator in youtube_creators:
                handle = creator.handle.lstrip('@')
                if not handle or handle == "Unknown":
                    continue
                
                instagram_url = f"https://www.instagram.com/{handle}/"
                
                try:
                    result = await crawler.arun(url=instagram_url, bypass_cache=True)
                    
                    # Check if profile exists (Instagram returns 200 even for non-existent profiles,
                    # but the page content will differ)
                    if result.success and "Page Not Found" not in result.markdown:
                        # Extract basic info from Instagram page
                        ig_creator = Creator(
                            name=creator.name,
                            handle=f"@{handle}",
                            platform="instagram",
                            followers=None,  # Would need parsing
                            description=None,
                            profile_url=instagram_url
                        )
                        instagram_creators.append(ig_creator)
                        logger.info(f"  Found Instagram: @{handle}")
                    else:
                        logger.debug(f"  No Instagram for @{handle}")
                        
                except Exception as e:
                    logger.debug(f"  Error checking @{handle}: {e}")
            
            results["instagram"] = instagram_creators
            logger.info(f"Found {len(instagram_creators)} Instagram profiles")
    
    return results


async def _scrape_platform(
    crawler: AsyncWebCrawler,
    platform: Platform,
    keyword: str,
    verbose: bool,
    debug: bool = False
) -> List[Creator]:
    """Scrape a single platform for creators."""
    
    search_url = platform.get_search_url(keyword)
    
    if verbose:
        logger.info(f"Crawling: {search_url}")
    
    result = await crawler.arun(url=search_url, bypass_cache=True)
    
    if not result.success:
        raise Exception(f"Failed to crawl {platform.name}")
    
    raw_content = result.markdown[:15000]  # Limit to avoid token limits
    
    if verbose:
        logger.info(f"Extracted {len(raw_content)} chars. Analyzing with LLM...")
    
    # Debug: Save raw markdown for inspection
    if debug:
        debug_file = f"debug_{platform.name}_raw.md"
        with open(debug_file, "w") as f:
            f.write(f"# Raw Markdown from {platform.name}\n")
            f.write(f"URL: {search_url}\n\n")
            f.write(result.markdown)
        logger.debug(f"Saved raw markdown to {debug_file}")
    
    # Get platform-specific extraction prompt
    prompt = platform.get_extraction_prompt()
    
    # Query LLM to extract structured data
    extracted = await query_ollama(prompt, raw_content)
    
    # Convert to Creator objects
    creators = []
    if isinstance(extracted, list):
        for item in extracted:
            try:
                name = item.get("name", "Unknown")
                handle = item.get("handle", name)
                
                # Construct profile_url if not provided
                profile_url = item.get("profile_url")
                if not profile_url and handle:
                    profile_url = _construct_profile_url(platform, handle, name)
                
                creator = Creator(
                    name=name,
                    handle=handle,
                    platform=platform.name,
                    followers=item.get("followers") or item.get("subscribers"),
                    description=item.get("description"),
                    profile_url=profile_url
                )
                creators.append(creator)
            except Exception as e:
                if verbose:
                    logger.warning(f"Error parsing creator: {e}")
    
    return creators


async def discover_videos(
    keyword: str,
    verbose: bool = True,
    debug: bool = False
) -> List[Video]:
    """
    Discover popular videos for a given keyword/niche, ranked by views.
    
    Args:
        keyword: The niche/topic to search for
        verbose: Whether to print progress
        debug: Save raw markdown files for inspection
    
    Returns:
        List of Video objects sorted by view count (highest first)
    """
    
    youtube = YouTubePlatform()
    videos = []
    
    async with AsyncWebCrawler(verbose=False) as crawler:
        search_url = youtube.get_video_search_url(keyword)
        
        logger.info(f"Searching for videos: '{keyword}'...")
        
        if verbose:
            logger.info(f"Crawling: {search_url}")
        
        result = await crawler.arun(url=search_url, bypass_cache=True)
        
        if not result.success:
            logger.error("Failed to crawl YouTube videos")
            return []
        
        raw_content = result.markdown[:20000]  # Videos need more content
        
        if verbose:
            logger.info(f"Extracted {len(raw_content)} chars. Analyzing with LLM...")
        
        # Debug: Save raw markdown for inspection
        if debug:
            debug_file = "debug_youtube_videos_raw.md"
            with open(debug_file, "w") as f:
                f.write(f"# Raw Markdown from YouTube video search\n")
                f.write(f"URL: {search_url}\n\n")
                f.write(result.markdown)
            logger.debug(f"Saved raw markdown to {debug_file}")
        
        # Get video extraction prompt
        prompt = youtube.get_video_extraction_prompt()
        
        # Query LLM for extraction (don't normalize - videos have different fields)
        extracted = await query_ollama(prompt, raw_content, normalize=False)
        
        # Convert to Video objects
        if isinstance(extracted, list):
            for item in extracted:
                try:
                    video_url = item.get("url", "")
                    if video_url and not video_url.startswith("http"):
                        video_url = f"https://www.youtube.com{video_url}"
                    
                    # Handle field names (normalization converts title→name)
                    # If there's a channel field, then name is the title
                    # If no channel, then name might be channel
                    name_field = item.get("name")
                    channel_field = item.get("channel")
                    title_field = item.get("title")
                    
                    if title_field:
                        video_title = title_field
                    elif name_field and channel_field:
                        video_title = name_field
                    else:
                        video_title = name_field or "Unknown"
                    
                    video_channel = channel_field or "Unknown"
                    
                    video = Video(
                        title=video_title,
                        views=item.get("views", "0 views"),
                        channel=video_channel,
                        platform="youtube",
                        uploaded=item.get("uploaded"),
                        url=video_url
                    )
                    videos.append(video)
                except Exception as e:
                    if verbose:
                        logger.warning(f"Error parsing video: {e}")
        
        # Sort by view count (highest first)
        videos.sort(key=lambda v: v.views_count, reverse=True)
        
        logger.info(f"Found {len(videos)} videos")
    
    return videos


def print_videos(videos: List[Video]) -> None:
    """Pretty print video results."""
    
    print("\n" + "=" * 60)
    print("VIDEO RANKING BY VIEWS")
    print("=" * 60)
    
    if not videos:
        print("\nNo videos found.")
        return
    
    for i, video in enumerate(videos, 1):
        print(f"\n  {i}. {video.title}")
        print(f"     Views: {video.views}")
        print(f"     Channel: {video.channel}")
        if video.uploaded:
            print(f"     Uploaded: {video.uploaded}")
        if video.url:
            print(f"     URL: {video.url}")
    
    print("\n" + "=" * 60)

def print_results(results: dict[str, List[Creator]]) -> None:
    """Pretty print the discovery results."""
    
    print("\n" + "=" * 60)
    print("CREATOR DISCOVERY RESULTS")
    print("=" * 60)
    
    total = 0
    for platform, creators in results.items():
        print(f"\n{platform.upper()} ({len(creators)} creators)")
        print("-" * 40)
        
        for i, creator in enumerate(creators, 1):
            print(f"  {i}. {creator.name}")
            if creator.handle != creator.name:
                print(f"     Handle: {creator.handle}")
            if creator.followers:
                print(f"     Followers: {creator.followers}")
            if creator.description:
                desc = creator.description[:80] + "..." if len(creator.description) > 80 else creator.description
                print(f"     Bio: {desc}")
            if creator.profile_url:
                print(f"     URL: {creator.profile_url}")
            print()
        
        total += len(creators)
    
    print("=" * 60)
    print(f"Total: {total} creators across {len(results)} platforms")
    print("=" * 60)


def export_to_json(results: dict[str, List[Creator]], filepath: str = "creators.json") -> None:
    """Export results to JSON file."""
    
    export_data = {
        platform: [c.to_dict() for c in creators]
        for platform, creators in results.items()
    }
    
    with open(filepath, "w") as f:
        json.dump(export_data, f, indent=2)
    
    logger.info(f"Exported results to {filepath}")


async def main():
    """Main entry point."""
    
    # Configuration
    TARGET_NICHE = "this week's best ranking shorts"
    DEBUG_MODE = True  # Set to True to save raw markdown files for inspection
    
    # What to discover
    DISCOVER_CREATORS = True
    DISCOVER_VIDEOS = True
    CHECK_INSTAGRAM = True  # Only applies if DISCOVER_CREATORS is True
    
    logger.info("Cross-Platform Creator Discovery Tool")
    logger.info(f"Target Niche: {TARGET_NICHE}")
    if DEBUG_MODE:
        logger.info("Debug mode enabled - raw markdown will be saved")
    
    all_results = {}
    
    # Discover creators
    if DISCOVER_CREATORS:
        logger.info("\n=== DISCOVERING CREATORS ===")
        logger.info("Strategy: YouTube first, then check Instagram handles")
        
        creator_results = await discover_creators(
            keyword=TARGET_NICHE,
            verbose=True,
            debug=DEBUG_MODE,
            check_instagram=CHECK_INSTAGRAM
        )
        
        # Convert to dict for JSON serialization
        all_results["creators"] = {
            platform: [c.to_dict() for c in creators]
            for platform, creators in creator_results.items()
        }
        print_results(creator_results)
    
    # Discover videos ranked by views
    if DISCOVER_VIDEOS:
        logger.info("\n=== DISCOVERING POPULAR VIDEOS ===")
        
        videos = await discover_videos(
            keyword=TARGET_NICHE,
            verbose=True,
            debug=DEBUG_MODE
        )
        
        all_results["videos"] = [v.to_dict() for v in videos]
        print_videos(videos)
    
    # Export everything to JSON
    with open("discovery_results.json", "w") as f:
        json.dump(all_results, f, indent=2)
    logger.info("Exported all results to discovery_results.json")


if __name__ == "__main__":
    asyncio.run(main())
