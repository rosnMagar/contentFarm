"""
YouTube comments operations.
"""

from typing import List, Dict, Any

from .client import get_client, extract_video_id, logger


def get_comments(video_id_or_url: str, max_results: int = 100) -> List[Dict[str, Any]]:
    """
    Get top comments for a video.
    Cost: 1 API unit per 100 comments
    
    Returns list of comment dicts with:
    - comment_id
    - text
    - author
    - author_channel_id
    - like_count
    - reply_count
    - published_at
    - is_pinned
    """
    video_id = extract_video_id(video_id_or_url) or video_id_or_url
    
    youtube = get_client()
    if not youtube:
        return []
    
    comments = []
    next_page_token = None
    
    try:
        while len(comments) < max_results:
            response = youtube.commentThreads().list(
                part="snippet",
                videoId=video_id,
                maxResults=min(100, max_results - len(comments)),
                order="relevance",  # Top comments first
                pageToken=next_page_token
            ).execute()
            
            for i, item in enumerate(response.get("items", [])):
                snippet = item["snippet"]
                top_comment = snippet["topLevelComment"]["snippet"]
                
                comments.append({
                    "comment_id": item["id"],
                    "video_id": video_id,
                    "text": top_comment["textDisplay"],
                    "author": top_comment["authorDisplayName"],
                    "author_channel_id": top_comment.get("authorChannelId", {}).get("value", ""),
                    "like_count": top_comment.get("likeCount", 0),
                    "reply_count": snippet.get("totalReplyCount", 0),
                    "published_at": top_comment["publishedAt"],
                    "is_pinned": i == 0 and snippet.get("isPublic", True),  # First comment might be pinned
                    "is_hearted": False  # Would need additional API call to check
                })
            
            next_page_token = response.get("nextPageToken")
            if not next_page_token:
                break
        
        logger.info(f"Fetched {len(comments)} comments for video {video_id}")
        return comments[:max_results]
        
    except Exception as e:
        error_str = str(e)
        if "commentsDisabled" in error_str:
            logger.warning(f"Comments disabled for video: {video_id}")
        else:
            logger.error(f"Failed to get comments for {video_id}: {e}")
        return []
