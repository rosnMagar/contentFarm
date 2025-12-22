from urllib.parse import quote_plus
from .base import Platform


class InstagramPlatform(Platform):
    """Instagram platform scraper using Google search."""
    
    name = "instagram"
    
    def get_search_url(self, keyword: str) -> str:
        # Instagram doesn't have public search, so we use Google
        encoded_keyword = quote_plus(f'{keyword} instagram creator OR influencer site:instagram.com')
        return f"https://www.google.com/search?q={encoded_keyword}"
    
    def get_base_url(self) -> str:
        return "https://www.instagram.com"
    
    def get_extraction_prompt(self) -> str:
        return """You are a precise data extraction assistant. Your task is to find Instagram creator profiles from Google search results.

## TASK
Extract Instagram profile information from Google search results that link to instagram.com. Look for:
- Profile names and display names
- @usernames in URLs like instagram.com/username
- Follower counts if mentioned in snippets
- Bio descriptions from search snippets

## OUTPUT FORMAT
Return a JSON array of objects. Each object should have:
{
  "name": "Display name or profile title",
  "handle": "@username",
  "followers": "follower count if mentioned",
  "description": "bio or snippet text",
  "profile_url": "https://www.instagram.com/username/"
}

## EXAMPLE OUTPUT
[
  {
    "name": "The Rock",
    "handle": "@therock",
    "followers": "400M followers",
    "description": "Actor, Producer, and former WWE Champion",
    "profile_url": "https://www.instagram.com/therock/"
  },
  {
    "name": "Gordon Ramsay",
    "handle": "@gordongram",
    "followers": "20M followers",
    "description": "Chef, Restaurateur, TV Personality",
    "profile_url": "https://www.instagram.com/gordongram/"
  }
]

## RULES
1. Extract UP TO 10 profiles maximum
2. Only include results that are actual Instagram profile pages
3. Extract username from URLs like instagram.com/USERNAME/
4. Skip hashtag pages, explore pages, or non-profile results
5. If follower count isn't visible, use null
6. Only return the JSON array, no other text"""
