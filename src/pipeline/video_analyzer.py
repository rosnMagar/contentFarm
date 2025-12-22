"""
Video analyzer - Sends videos to AI backend for analysis.
"""

import os
from pathlib import Path
from typing import Optional, Dict, Any

import httpx
import dotenv

dotenv.load_dotenv()

from utils.logger import setup_logger

logger = setup_logger("video_analyzer", level="INFO")

# API server URL from environment
AI_SERVER = os.environ.get("AI_SERVER", "http://localhost:8000")


def analyze(
    video_path: str | Path,
    criteria: str = "",
    extract_timestamps: bool = True,
    use_audio: bool = True,
    debug: bool = False,
    timeout: float = 120.0
) -> Optional[Dict[str, Any]]:
    """
    Upload a video to the AI server for analysis.
    
    Args:
        video_path: Path to the local video file
        criteria: User criteria for matching (optional)
        extract_timestamps: Whether to extract timestamps
        use_audio: Whether to analyze audio
        debug: Enable debug mode
        timeout: Request timeout in seconds
    
    Returns:
        Analysis result dict or None on failure
        
        Result structure:
        {
            "success": True,
            "analysis": "JSON string with timestamps and reasons",  # Main result
            "verdict": {...},
            "chunks_of_interest": [{start, end, reason}, ...],
            "video_duration": 4.86,
            "error": None
        }
    """
    video_path = Path(video_path)
    
    if not video_path.exists():
        logger.error(f"Video file not found: {video_path}")
        return None
    
    url = f"{AI_SERVER}/analyze/upload"
    
    try:
        logger.info(f"Analyzing video: {video_path.name}")
        
        with open(video_path, "rb") as f:
            files = {"video": (video_path.name, f, "video/mp4")}
            data = {
                "user_criteria": criteria,
                "extract_timestamps": str(extract_timestamps).lower(),
                "use_audio": str(use_audio).lower(),
                "debug": str(debug).lower()
            }
            
            with httpx.Client(timeout=timeout) as client:
                response = client.post(url, files=files, data=data)
        
        if response.status_code != 200:
            logger.error(f"API error {response.status_code}: {response.text}")
            return None
        
        result = response.json()
        
        if result.get("success"):
            analysis = result.get("analysis", "")
            logger.info(f"Analysis complete ({len(analysis)} chars)")
        else:
            logger.warning(f"Analysis failed: {result.get('error')}")
        
        return result
        
    except httpx.TimeoutException:
        logger.error(f"Request timed out after {timeout}s")
        return None
    except httpx.ConnectError:
        logger.error(f"Could not connect to AI server: {AI_SERVER}")
        return None
    except Exception as e:
        logger.error(f"Analysis failed: {e}")
        return None


def is_server_available() -> bool:
    """Check if the AI server is reachable."""
    try:
        with httpx.Client(timeout=5.0) as client:
            response = client.get(f"{AI_SERVER}/health")
            return response.status_code == 200
    except:
        return False
