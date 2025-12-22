from urllib.parse import quote_plus
from .base import Platform


class YouTubePlatform(Platform):
    """YouTube platform scraper."""
    
    name = "youtube"
    
    def get_search_url(self, keyword: str) -> str:
        # sp=EgIQAg%3D%3D filters results to show only Channels
        encoded_keyword = quote_plus(keyword)
        return f"https://www.youtube.com/results?search_query={encoded_keyword}&sp=EgIQAg%3D%3D"
    
    def get_video_search_url(self, keyword: str) -> str:
        """Get URL to search for videos (not channels)."""
        encoded_keyword = quote_plus(keyword)
        # No sp parameter = all results (videos appear first)
        return f"https://www.youtube.com/results?search_query={encoded_keyword}"
    
    def get_base_url(self) -> str:
        return "https://www.youtube.com"
    
    def get_extraction_prompt(self) -> str:
        return """You are a precise data extraction assistant. Extract YouTube channel information from the markdown.

## CRITICAL: Extract the @handle from URLs
The markdown contains URL patterns like:
- `(https://www.youtube.com/@JesseJokes)` → handle is `@JesseJokes`
- `(https://www.youtube.com/@KevinLangue)` → handle is `@KevinLangue`

## OUTPUT FORMAT (JSON array)
[
  {
    "name": "Display Name",
    "handle": "@exact_handle_from_url",
    "followers": "subscriber count",
    "description": "channel description"
  }
]

## EXAMPLE - Given markdown:
`[ Kevin Langue Kevin Langue  @KevinLangue•4.13M subscribers all in a days work. ](https://www.youtube.com/@KevinLangue)`

## EXAMPLE OUTPUT:
[
  {
    "name": "Kevin Langue",
    "handle": "@KevinLangue",
    "followers": "4.13M subscribers",
    "description": "all in a days work."
  }
]

## RULES
1. ALWAYS extract the @handle from the YouTube URL (after youtube.com/)
2. The handle MUST start with @ and have NO SPACES
3. Extract UP TO 10 channels
4. Skip navigation links (Home, Shorts, Subscribe buttons, etc.)
5. Return ONLY the JSON array"""

    def get_video_extraction_prompt(self) -> str:
        """Prompt for extracting video information."""
        return """You are a precise data extraction assistant. Extract YouTube VIDEO information from the markdown.

## TASK
Extract videos from YouTube search results. Look for:
- Video titles
- View counts (e.g., "1.5M views", "500K views")
- Channel names
- Video URLs (patterns like /watch?v=...)
- Upload time (e.g., "2 days ago", "1 month ago")

## OUTPUT FORMAT (JSON array)
[
  {
    "title": "Video Title",
    "views": "view count as shown",
    "channel": "Channel Name",
    "uploaded": "upload time",
    "url": "/watch?v=VIDEO_ID"
  }
]

## EXAMPLE OUTPUT:
[
  {
    "title": "Ranking Every Dog Breed",
    "views": "2.5M views",
    "channel": "Ranking Master",
    "uploaded": "3 weeks ago",
    "url": "/watch?v=abc123"
  },
  {
    "title": "Top 10 Funniest Dog Moments",
    "views": "1.2M views", 
    "channel": "Funny Pets",
    "uploaded": "1 month ago",
    "url": "/watch?v=xyz789"
  }
]

## RULES
1. Extract UP TO 15 videos
2. Skip ads and sponsored content
3. Skip channel results - only extract VIDEO results
4. Views must include the number and "views" text
5. Return ONLY the JSON array, no other text"""
