-- Content Farm Database Schema
-- SQLite with proper referential integrity

-- ================================================================
-- CREATORS - Top level entity (a person/brand)
-- ================================================================
CREATE TABLE IF NOT EXISTS creators (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    description TEXT,
    notes TEXT,  -- User notes
    analysis TEXT,  -- LLM analysis result (JSON)
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- ================================================================
-- CHANNELS - A creator's presence on a platform
-- ================================================================
CREATE TABLE IF NOT EXISTS channels (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    channel_id TEXT UNIQUE NOT NULL,
    platform TEXT NOT NULL DEFAULT 'youtube',
    title TEXT NOT NULL,
    custom_url TEXT,
    subscriber_count INTEGER DEFAULT 0,
    video_count INTEGER DEFAULT 0,
    total_view_count INTEGER DEFAULT 0,
    description TEXT,
    thumbnail_url TEXT,
    country TEXT,
    
    -- Top video reference
    top_video_id TEXT,
    
    -- LLM Analysis fields
    analysis TEXT,  -- JSON: content style, posting frequency, niche, etc.
    analysis_date TIMESTAMP,
    
    -- Metadata
    created_at TIMESTAMP,  -- When channel was created on platform
    discovered_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    
    -- Relations
    creator_id INTEGER,
    FOREIGN KEY (creator_id) REFERENCES creators(id) ON DELETE SET NULL,
    FOREIGN KEY (top_video_id) REFERENCES videos(video_id) ON DELETE SET NULL
);

-- ================================================================
-- VIDEOS - Belongs to exactly one channel
-- ================================================================
CREATE TABLE IF NOT EXISTS videos (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    video_id TEXT UNIQUE NOT NULL,
    title TEXT NOT NULL,
    description TEXT,
    
    -- Metrics
    view_count INTEGER DEFAULT 0,
    like_count INTEGER DEFAULT 0,
    comment_count INTEGER DEFAULT 0,
    
    -- Content info
    published_at TIMESTAMP,
    duration TEXT,  -- ISO 8601 (PT1H2M3S)
    duration_seconds INTEGER,  -- For easier querying
    url TEXT,
    thumbnail_url TEXT,
    tags TEXT,  -- JSON array
    category_id TEXT,
    is_short BOOLEAN DEFAULT FALSE,
    
    -- Local file (downloaded video)
    local_file_id TEXT,  -- UUID filename (e.g., "abc123.mp4")
    
    -- LLM Analysis fields
    analysis TEXT,  -- JSON: hook analysis, content breakdown, etc.
    analysis_date TIMESTAMP,
    
    -- Discovery metadata
    discovered_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    search_query TEXT,
    source TEXT DEFAULT 'crawl4ai',
    
    -- Relations
    channel_id TEXT NOT NULL,
    FOREIGN KEY (channel_id) REFERENCES channels(channel_id) ON DELETE CASCADE
);

-- ================================================================
-- COMMENTS - Belongs to exactly one video
-- ================================================================
CREATE TABLE IF NOT EXISTS comments (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    comment_id TEXT UNIQUE,
    text TEXT NOT NULL,
    author TEXT,
    author_channel_id TEXT,
    like_count INTEGER DEFAULT 0,
    reply_count INTEGER DEFAULT 0,
    is_pinned BOOLEAN DEFAULT FALSE,
    is_hearted BOOLEAN DEFAULT FALSE,
    sentiment TEXT,  -- positive, negative, neutral (from analysis)
    published_at TIMESTAMP,
    collected_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    
    -- Relations
    video_id TEXT NOT NULL,
    FOREIGN KEY (video_id) REFERENCES videos(video_id) ON DELETE CASCADE
);

-- ================================================================
-- SEARCHES - Track search history
-- ================================================================
CREATE TABLE IF NOT EXISTS searches (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    query TEXT NOT NULL,
    source TEXT DEFAULT 'youtube',
    videos_found INTEGER DEFAULT 0,
    searched_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- ================================================================
-- TRENDS - Track keyword trends over time
-- ================================================================
CREATE TABLE IF NOT EXISTS trends (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    keyword TEXT NOT NULL,
    interest_score INTEGER,
    trend_direction TEXT,  -- rising, stable, declining
    related_queries TEXT,  -- JSON array
    rising_queries TEXT,   -- JSON array
    geo TEXT DEFAULT '',  -- Geographic region
    recorded_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- ================================================================
-- NICHES - Track profitable content niches
-- ================================================================
CREATE TABLE IF NOT EXISTS niches (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT UNIQUE NOT NULL,
    description TEXT,
    keywords TEXT,  -- JSON array of related keywords
    avg_views INTEGER DEFAULT 0,
    avg_engagement REAL DEFAULT 0,
    video_count INTEGER DEFAULT 0,
    top_channels TEXT,  -- JSON array of channel IDs
    status TEXT DEFAULT 'active',  -- active, saturated, declining, emerging
    analysis TEXT,  -- LLM analysis of niche potential
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- ================================================================
-- INDEXES
-- ================================================================
CREATE INDEX IF NOT EXISTS idx_channels_platform ON channels(platform);
CREATE INDEX IF NOT EXISTS idx_channels_creator ON channels(creator_id);
CREATE INDEX IF NOT EXISTS idx_channels_subs ON channels(subscriber_count);
CREATE INDEX IF NOT EXISTS idx_videos_channel ON videos(channel_id);
CREATE INDEX IF NOT EXISTS idx_videos_published ON videos(published_at);
CREATE INDEX IF NOT EXISTS idx_videos_views ON videos(view_count);
CREATE INDEX IF NOT EXISTS idx_videos_query ON videos(search_query);
CREATE INDEX IF NOT EXISTS idx_videos_short ON videos(is_short);
CREATE INDEX IF NOT EXISTS idx_comments_video ON comments(video_id);
CREATE INDEX IF NOT EXISTS idx_comments_likes ON comments(like_count);
CREATE INDEX IF NOT EXISTS idx_trends_keyword ON trends(keyword);
CREATE INDEX IF NOT EXISTS idx_niches_status ON niches(status);
