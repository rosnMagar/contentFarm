"""
Comment fetching for YouTube videos.
"""

from typing import List, Optional
from dataclasses import dataclass, asdict
from youtube_comment_downloader import YoutubeCommentDownloader

from utils.logger import setup_logger

logger = setup_logger("comments", level="INFO")


@dataclass
class Comment:
    """Represents a YouTube comment."""
    author: str
    text: str
    votes: int = 0
    time: str = None
    
    def to_dict(self) -> dict:
        return asdict(self)


def get_video_comments(
    video_url: str,
    max_comments: int = 100,
    sort_by: int = 0  # 0 = top comments, 1 = newest
) -> List[Comment]:
    """
    Fetch comments from a YouTube video.
    
    Args:
        video_url: Full YouTube video URL
        max_comments: Maximum number of comments to fetch
        sort_by: 0 for top comments, 1 for newest
    
    Returns:
        List of Comment objects
    """
    
    logger.info(f"Fetching comments from: {video_url}")
    
    try:
        downloader = YoutubeCommentDownloader()
        raw_comments = downloader.get_comments_from_url(video_url, sort_by=sort_by)
        
        comments = []
        for i, c in enumerate(raw_comments):
            if i >= max_comments:
                break
            
            comments.append(Comment(
                author=c.get('author', 'Unknown'),
                text=c.get('text', ''),
                votes=c.get('votes', 0),
                time=c.get('time', None)
            ))
        
        logger.info(f"Fetched {len(comments)} comments")
        return comments
        
    except Exception as e:
        logger.error(f"Error fetching comments: {e}")
        return []


def get_top_comments(
    video_url: str,
    top_n: int = 10
) -> List[Comment]:
    """Get top N most liked comments from a video."""
    comments = get_video_comments(video_url, max_comments=100, sort_by=0)
    # Sort by votes and return top N
    comments.sort(key=lambda c: c.votes, reverse=True)
    return comments[:top_n]
