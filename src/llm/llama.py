import os
import dotenv   
import aiohttp
import json

dotenv.load_dotenv()

from utils.logger import setup_logger

logger = setup_logger("llm", level="DEBUG")

OLLAMA_API_URL = f"{os.getenv('LLM_SERVER')}/api/chat"
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "llama3.1")


def _normalize_items(items: list) -> list:
    """
    Normalize field names from various LLM output formats to our expected format.
    Maps various field name variations to standard: name, handle, followers, description, profile_url
    """
    normalized = []
    
    # Field name mappings (source -> target)
    field_mappings = {
        # Name variations
        'channel_name': 'name',
        'channelName': 'name',
        'channel': 'name',
        'display_name': 'name',
        'displayName': 'name',
        'title': 'name',
        # Handle variations
        'channel_handle': 'handle',
        'channelHandle': 'handle',
        'user_handle': 'handle',
        'userHandle': 'handle',
        '@handle': 'handle',
        'username': 'handle',  # TikTok returns username with @
        # Follower variations
        'subscriber_count': 'followers',
        'subscriberCount': 'followers',
        'subscribers': 'followers',
        'follower_count': 'followers',
        'followerCount': 'followers',
        'followers_count': 'followers',  # TikTok format
        # Description variations
        'bio': 'description',
        'about': 'description',
        'tagline': 'description',
        # URL variations
        'url': 'profile_url',
        'channel_url': 'profile_url',
        'channelUrl': 'profile_url',
        'link': 'profile_url',
    }
    
    for item in items:
        if not isinstance(item, dict):
            continue
            
        normalized_item = {}
        for key, value in item.items():
            # Normalize the key
            normalized_key = field_mappings.get(key, key)
            normalized_item[normalized_key] = value
        
        # Format subscriber counts to string if they're numbers
        if 'followers' in normalized_item and isinstance(normalized_item['followers'], (int, float)):
            count = normalized_item['followers']
            if count >= 1_000_000:
                normalized_item['followers'] = f"{count/1_000_000:.1f}M subscribers"
            elif count >= 1_000:
                normalized_item['followers'] = f"{count/1_000:.0f}K subscribers"
            else:
                normalized_item['followers'] = f"{count} subscribers"
        
        normalized.append(normalized_item)
    
    logger.debug(f"Normalized {len(normalized)} items")
    return normalized


async def query_ollama(system_prompt: str, user_content: str, normalize: bool = True) -> list | dict:
    """
    Sends content to Ollama API with a system prompt for extraction.
    
    Args:
        system_prompt: Instructions for the model on what to extract
        user_content: The raw content (markdown) to analyze
        normalize: Whether to normalize field names (set False for videos)
    
    Returns:
        Parsed JSON (list or dict) from the model's response
    """
    
    payload = {
        "model": OLLAMA_MODEL,
        "stream": False,
        "format": "json",
        "options": {
            "temperature": 0.1,  # Low temperature for more consistent extraction
            "num_predict": 4096,  # Enough tokens for response
        },
        "messages": [
            {
                "role": "system",
                "content": system_prompt
            },
            {
                "role": "user",
                "content": f"Extract the requested information from this content:\n\n{user_content}"
            }
        ]
    }
    
    logger.debug(f"Calling Ollama API with model: {OLLAMA_MODEL}")
    logger.debug(f"Content length: {len(user_content)} chars")
    
    try:
        async with aiohttp.ClientSession() as session:
            async with session.post(OLLAMA_API_URL, json=payload, timeout=aiohttp.ClientTimeout(total=120)) as response:
                if response.status != 200:
                    error_text = await response.text()
                    logger.error(f"Ollama Error [{response.status}]: {error_text[:500]}")
                    return []
                
                result = await response.json()
                raw_content = result.get('message', {}).get('content', '{}')
                
                logger.debug(f"Raw LLM response (first 500 chars): {raw_content[:500]}")
                
                # Parse the JSON response
                parsed = json.loads(raw_content)
                
                logger.debug(f"Parsed type: {type(parsed)}, keys: {parsed.keys() if isinstance(parsed, dict) else 'N/A'}")
                
                # Handle case where model wraps array in an object
                if isinstance(parsed, dict):
                    # First, check common wrapper keys (direct list)
                    for key in ['channels', 'creators', 'results', 'data', 'items', 'users', 'accounts', 'rankings']:
                        if key in parsed and isinstance(parsed[key], list):
                            logger.debug(f"Unwrapped array from key: {key}")
                            return _normalize_items(parsed[key]) if normalize else parsed[key]
                    
                    # Check for nested structure like {data: {users: [...]}}
                    if 'data' in parsed and isinstance(parsed['data'], dict):
                        nested = parsed['data']
                        for key in ['users', 'creators', 'channels', 'items', 'results']:
                            if key in nested and isinstance(nested[key], list):
                                logger.debug(f"Unwrapped array from nested data.{key}")
                                return _normalize_items(nested[key]) if normalize else nested[key]
                    
                    # If not found, look for ANY key that contains a list of dicts
                    for key, value in parsed.items():
                        if isinstance(value, list) and len(value) > 0 and isinstance(value[0], dict):
                            logger.debug(f"Unwrapped array from dynamic key: {key}")
                            return _normalize_items(value) if normalize else value
                    
                    # Handle dict-of-dicts format: {"channel1": {...}, "channel2": {...}}
                    # Check if all values are dicts (could be channel1, channel2 pattern)
                    all_values_are_dicts = all(isinstance(v, dict) for v in parsed.values())
                    if all_values_are_dicts and len(parsed) > 0:
                        # Check if the values look like creator objects
                        first_value = list(parsed.values())[0]
                        if 'name' in first_value or 'channel_name' in first_value or 'title' in first_value:
                            logger.debug(f"Unwrapped dict-of-dicts with {len(parsed)} items")
                            items = list(parsed.values())
                            return _normalize_items(items) if normalize else items
                    
                    # If it's a single creator/video object, wrap in list
                    if 'name' in parsed or 'handle' in parsed or 'channel_name' in parsed or 'channel' in parsed or 'title' in parsed:
                        return _normalize_items([parsed]) if normalize else [parsed]
                
                if isinstance(parsed, list):
                    return _normalize_items(parsed) if normalize else parsed
                
                logger.debug(f"Returning parsed directly: {str(parsed)[:200]}")
                return parsed
                
    except json.JSONDecodeError as e:
        logger.error(f"JSON Parse Error: {e}")
        logger.debug(f"Raw content that failed: {raw_content[:1000]}")
        return []
    except aiohttp.ClientError as e:
        logger.error(f"Network Error: {e}")
        return []
    except Exception as e:
        logger.error(f"Unexpected Error: {e}")
        return []