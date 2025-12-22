"""
Test file for YouTube API features.
Run: python test_youtube.py

Make sure to set your API key first:
    export YOUTUBE_API_KEY="your-api-key"
"""

import os
import sys
import dotenv

dotenv.load_dotenv()

# Check for API key
if not os.environ.get("YOUTUBE_API_KEY"):
    print("=" * 60)
    print("ERROR: No YouTube API key found!")
    print("=" * 60)
    print()
    print("Set your API key:")
    print("  export YOUTUBE_API_KEY='your-api-key-here'")
    print()
    print("Get a free API key at:")
    print("  1. Go to https://console.cloud.google.com/")
    print("  2. Create a project")
    print("  3. Enable 'YouTube Data API v3'")
    print("  4. Create credentials -> API key")
    print()
    sys.exit(1)

from youtube import (
    configure_api_key,
    get_video_metrics,
    get_videos_metrics,
    get_channel_top_videos,
    get_channel_info,
    check_quota_status,
    extract_video_id,
    extract_channel_id
)


def test_quota():
    """Test if API quota is available."""
    print("\n" + "=" * 60)
    print("TEST: Quota Status")
    print("=" * 60)
    
    status = check_quota_status()
    if status and status.get("quota_available"):
        print("✅ API quota available")
        return True
    else:
        print(f"❌ Quota issue: {status}")
        return False


def test_single_video():
    """Test getting metrics for a single video."""
    print("\n" + "=" * 60)
    print("TEST: Single Video Metrics (1 unit)")
    print("=" * 60)
    
    # Famous video for testing
    video_url = "https://www.youtube.com/watch?v=dQw4w9WgXcQ"
    
    print(f"Fetching: {video_url}")
    metrics = get_video_metrics(video_url)
    
    if metrics:
        print(f"✅ Title: {metrics.title}")
        print(f"   Views: {metrics.view_count:,}")
        print(f"   Likes: {metrics.like_count:,}")
        print(f"   Published: {metrics.published_at.strftime('%Y-%m-%d')}")
        print(f"   Age: {metrics.age_days} days")
        print(f"   Views/day: {metrics.views_per_day:,.0f}")
        print(f"   Engagement: {metrics.engagement_rate}%")
        return True
    else:
        print("❌ Failed to get video metrics")
        return False


def test_batch_videos():
    """Test getting metrics for multiple videos."""
    print("\n" + "=" * 60)
    print("TEST: Batch Video Metrics (1 unit for up to 50 videos)")
    print("=" * 60)
    
    video_urls = [
        "https://www.youtube.com/watch?v=dQw4w9WgXcQ",  # Rick Astley
        "https://www.youtube.com/watch?v=9bZkp7q19f0",  # Gangnam Style
        "https://www.youtube.com/watch?v=kJQP7kiw5Fk",  # Despacito
    ]
    
    print(f"Fetching {len(video_urls)} videos...")
    metrics_list = get_videos_metrics(video_urls)
    
    if metrics_list:
        print(f"✅ Got {len(metrics_list)} videos")
        for m in metrics_list:
            print(f"   - {m.title[:40]}... | {m.view_count:,} views")
        return True
    else:
        print("❌ Failed to get batch metrics")
        return False


def test_channel_info():
    """Test getting channel information."""
    print("\n" + "=" * 60)
    print("TEST: Channel Info (1 unit)")
    print("=" * 60)
    
    # Test with a well-known channel
    channel = "@MrBeast"
    
    print(f"Fetching info for: {channel}")
    info = get_channel_info(channel)
    
    if info:
        print(f"✅ Channel: {info['title']}")
        print(f"   Subscribers: {info['subscriber_count']:,}")
        print(f"   Total videos: {info['video_count']:,}")
        print(f"   Total views: {info['view_count']:,}")
        return True
    else:
        print("❌ Failed to get channel info")
        return False


def test_channel_top_videos():
    """Test getting top videos from a channel."""
    print("\n" + "=" * 60)
    print("TEST: Channel Top Videos (~3 units)")
    print("=" * 60)
    
    channel = "@RankerBanker"
    
    print(f"Fetching top 5 videos from: {channel}")
    top_videos = get_channel_top_videos(channel, max_videos=50, top_n=5)
    
    if top_videos:
        print(f"✅ Got {len(top_videos)} top videos:")
        for i, v in enumerate(top_videos, 1):
            print(f"   {i}. {v.title[:45]}...")
            print(f"      {v.view_count:,} views | {v.views_per_day:,.0f}/day | {v.age_days} days old")
        return True
    else:
        print("❌ Failed to get top videos")
        return False


def main():
    print("=" * 60)
    print("YOUTUBE API TEST SUITE")
    print("=" * 60)
    
    # Configure API key
    configure_api_key()
    
    results = []
    
    # Run tests
    results.append(("Quota Status", test_quota()))
    
    if results[0][1]:  # Only continue if quota is available
        results.append(("Single Video", test_single_video()))
        results.append(("Batch Videos", test_batch_videos()))
        results.append(("Channel Info", test_channel_info()))
        results.append(("Channel Top Videos", test_channel_top_videos()))
    
    # Summary
    print("\n" + "=" * 60)
    print("TEST SUMMARY")
    print("=" * 60)
    
    passed = sum(1 for _, r in results if r)
    total = len(results)
    
    for name, passed_test in results:
        status = "✅ PASS" if passed_test else "❌ FAIL"
        print(f"  {status} - {name}")
    
    print()
    print(f"Results: {passed}/{total} tests passed")
    print()
    
    # Estimate units used
    if len(results) > 1:
        units = 1 + 1 + 1 + 1 + 3  # quota + single + batch + channel info + top videos
        print(f"Estimated API units used: ~{units}")
        print(f"Remaining daily quota: ~{10000 - units}")


if __name__ == "__main__":
    main()
