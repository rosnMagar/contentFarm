from urllib.parse import quote_plus
from .base import Platform


class TikTokPlatform(Platform):
    """TikTok platform scraper."""
    
    name = "tiktok"
    
    def get_search_url(self, keyword: str) -> str:
        # TikTok search URL with user filter
        encoded_keyword = quote_plus(keyword)
        return f"https://www.tiktok.com/search/user?q={encoded_keyword}"
    
    def get_base_url(self) -> str:
        return "https://www.tiktok.com"
    
    def get_extraction_prompt(self) -> str:
        return """You are a precise data extraction assistant. Your task is to find TikTok creator information from the provided markdown content.

## TASK
Extract TikTok user accounts from the search results. Look for patterns like:
- Display names
- @usernames (always start with @)
- Follower counts (e.g., "1.5M Followers", "500K followers")
- Bio text or descriptions
- Verification badges

## OUTPUT FORMAT
Return a JSON array of objects. Each object should have:
{
  "name": "Creator display name",
  "handle": "@username",
  "followers": "follower count as shown",
  "description": "bio text if visible",
  "profile_url": "https://www.tiktok.com/@username"
}

## EXAMPLE OUTPUT
[
  {
    "name": "Charli D'Amelio",
    "handle": "@charlidamelio",
    "followers": "155M Followers",
    "description": "don't you dare 💕",
    "profile_url": "https://www.tiktok.com/@charlidamelio"
  },
  {
    "name": "Khaby Lame",
    "handle": "@khaby.lame",
    "followers": "162M Followers",
    "description": null,
    "profile_url": "https://www.tiktok.com/@khaby.lame"
  }
]

## RULES
1. Extract UP TO 10 creators maximum
2. Skip videos, sounds, and hashtags - only extract USER accounts
3. If information is not visible, use null
4. Only return the JSON array, no other text
5. The handle should always include the @ symbol"""
