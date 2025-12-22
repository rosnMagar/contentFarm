"""
Viral Video Discovery Tool
Finds and ranks viral videos in a given niche by view count.
Can also fetch comments from top videos.
"""

import asyncio
import json
from typing import List

from viral import Video, discover_viral_videos, get_top_comments, Comment
from utils.logger import setup_logger

logger = setup_logger("main", level="INFO")


def print_videos(videos: List[Video], top_n: int = None) -> None:
    """Pretty print video results."""
    
    display_videos = videos[:top_n] if top_n else videos
    
    print("\n" + "=" * 70)
    print(f"VIRAL VIDEO RANKINGS ({len(display_videos)} videos)")
    print("=" * 70)
    
    if not display_videos:
        print("\nNo videos found.")
        return
    
    for i, video in enumerate(display_videos, 1):
        title_display = video.title[:55] + "..." if len(video.title) > 55 else video.title
        print(f"\n{i:2}. {title_display}")
        print(f"    {video.views_formatted} | {video.channel}")
        
        # Show upload date and view rate if available
        if video.uploaded:
            vpd = video.views_per_day
            if vpd:
                # Format views per day nicely
                if vpd >= 1_000_000:
                    vpd_str = f"{vpd / 1_000_000:.1f}M/day"
                elif vpd >= 1_000:
                    vpd_str = f"{vpd / 1_000:.1f}K/day"
                else:
                    vpd_str = f"{int(vpd)}/day"
                print(f"    📅 {video.uploaded} | 🚀 {vpd_str}")
            else:
                print(f"    📅 {video.uploaded}")
        
        if video.url:
            print(f"    {video.url}")
    
    print("\n" + "=" * 70)


def print_comments(video: Video, comments: List[Comment]) -> None:
    """Print top comments for a video."""
    print(f"\n--- Top Comments for: {video.title[:50]}... ---")
    for i, c in enumerate(comments, 1):
        text_preview = c.text[:100].replace('\n', ' ')
        votes_str = f"[{c.votes} likes]" if c.votes else ""
        print(f"  {i}. @{c.author}: {text_preview}... {votes_str}")


def export_results(videos: List[Video], filepath: str = "viral_results.json") -> None:
    """Export videos and comments to JSON file."""
    data = {
        "videos": [v.to_dict() for v in videos]
    }
    with open(filepath, "w") as f:
        json.dump(data, f, indent=2)
    logger.info(f"Exported {len(videos)} videos to {filepath}")


async def main():
    """Main entry point."""
    
    # Configuration
    SEARCH_QUERY = "this week's best ranking shorts"
    DEBUG_MODE = True
    TOP_N = 20  # Show top N videos
    FETCH_COMMENTS = True  # Whether to fetch comments from top videos
    COMMENTS_FOR_TOP_N = 3  # Fetch comments for top N videos
    COMMENTS_PER_VIDEO = 5  # Number of comments per video
    
    print("\n" + "=" * 70)
    print("VIRAL VIDEO DISCOVERY TOOL")
    print("=" * 70)
    print(f"Niche: {SEARCH_QUERY}")
    print("=" * 70)
    
    # Discover videos
    videos = await discover_viral_videos(
        keyword=SEARCH_QUERY,
        debug=DEBUG_MODE
    )
    
    # Print results
    print_videos(videos, top_n=TOP_N)
    
    # Fetch comments for top videos
    if FETCH_COMMENTS and videos:
        print("\n" + "=" * 70)
        print(f"FETCHING COMMENTS FOR TOP {COMMENTS_FOR_TOP_N} VIDEOS")
        print("=" * 70)
        
        for video in videos[:COMMENTS_FOR_TOP_N]:
            if video.url:
                comments = get_top_comments(video.url, top_n=COMMENTS_PER_VIDEO)
                if comments:
                    print_comments(video, comments)
    
    # Export to JSON
    export_results(videos)


if __name__ == "__main__":
    asyncio.run(main())
