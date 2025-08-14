#!/bin/bash

# Status checker for Automated YouTube Channel
# Shows current status, recent activity, and system health

echo "📊 Automated YouTube Channel - Status Report"
echo "Generated at: $(date '+%Y-%m-%d %H:%M:%S')"
echo "================================================"
echo

# Check if configuration exists
echo "🔧 Configuration Status:"
if [ -f "config/config.yaml" ]; then
    echo "  ✅ Configuration file found"
else
    echo "  ❌ Configuration file missing"
fi

if [ -f "config/youtube_credentials.json" ];
then
    echo "  ✅ YouTube credentials found"
else
    echo "  ❌ YouTube credentials missing"
    echo "     Please add your API credentials to config/youtube_credentials.json"
fi

if [ -f "config/youtube_token.pickle" ];
then
    echo "  ✅ YouTube authentication token found"
else
    echo "  ❌ YouTube authentication token missing"
    echo "     Please run: python authenticate.py"
fi
echo

# Check database status
echo "💾 Database Status:"
if [ -f "data/database.db" ]; then
    echo "  ✅ Database file found"
    
    # Try to get database stats using sqlite3 if available
    if command -v sqlite3 &> /dev/null; then
        processed_count=$(sqlite3 data/database.db "SELECT COUNT(*) FROM processed_videos;" 2>/dev/null || echo "N/A")
        failed_count=$(sqlite3 data/database.db "SELECT COUNT(*) FROM failed_uploads;" 2>/dev/null || echo "N/A")
        echo "  📈 Processed videos: $processed_count"
        echo "  ❌ Failed uploads: $failed_count"
        
        # Get most recent video
        recent_video=$(sqlite3 data/database.db "SELECT title, processed_at FROM processed_videos ORDER BY processed_at DESC LIMIT 1;" 2>/dev/null || echo "")
        if [ ! -z "$recent_video" ]; then
            echo "  🎬 Most recent: $recent_video"
        fi
    else
        echo "  ℹ️  Install sqlite3 for detailed database stats"
    fi
else
    echo "  ⚠️  Database file not found (will be created on first run)"
fi
echo

# Check video files
echo "🎥 Video Files:"
video_count=$(find data/videos -name "*.mp4" -o -name "*.webm" -o -name "*.mkv" 2>/dev/null | wc -l | tr -d ' ')
echo "  📁 Downloaded videos: $video_count"

if [ "$video_count" -gt 0 ]; then
    total_size=$(du -sh data/videos 2>/dev/null | cut -f1 || echo "N/A")
    echo "  💽 Total size: $total_size"
fi
echo

# Check logs
echo "📋 Log Status:"
if [ -f "logs/automation.log" ]; then
    echo "  ✅ Log file found"
    log_size=$(du -sh logs/automation.log 2>/dev/null | cut -f1 || echo "N/A")
    echo "  📏 Log size: $log_size"
    
    echo "  📝 Recent log entries (last 5):"
    tail -n 5 logs/automation.log 2>/dev/null | sed 's/^/     /' || echo "     No recent entries"
else
    echo "  ⚠️  Log file not found"
fi
echo

# Check Docker status
echo "🐳 Docker Status:"
if command -v docker &> /dev/null; then
    if docker info &> /dev/null; then
        echo "  ✅ Docker is running"
        
        # Check if our image exists
        if docker images | grep -q "automated-youtube-channel"; then
            echo "  ✅ Application image built"
        else
            echo "  ⚠️  Application image not built (run ./setup.sh)"
        fi
    else
        echo "  ❌ Docker is not running"
    fi
else
    echo "  ❌ Docker not installed"
fi
echo

# Check disk space
echo "💾 Disk Space:"
disk_info=$(df -h . 2>/dev/null | tail -1)
if [ ! -z "$disk_info" ]; then
    available=$(echo $disk_info | awk '{print $4}')
    used_percent=$(echo $disk_info | awk '{print $5}')
    echo "  💽 Available space: $available"
    echo "  📊 Disk usage: $used_percent"
    
    # Warning if less than 1GB free
    available_gb=$(echo $available | sed 's/G.*//' | sed 's/M.*/0/' | sed 's/K.*/0/')
    if [ "$available_gb" -lt 1 ] 2>/dev/null; then
        echo "  ⚠️  Warning: Low disk space!"
    fi
else
    echo "  ❓ Could not determine disk usage"
fi
echo

# System recommendations
echo "💡 Recommendations:"

# Check if setup is complete
if [ ! -f "config/config.yaml" ] || [ ! -f "config/youtube_credentials.json" ]; then
    echo "  🔧 Run ./setup.sh to complete initial setup"
fi

# Check if authentication is needed
if [ ! -f "config/youtube_token.pickle" ]; then
    echo "  🔑 Run ./run.sh to complete YouTube authentication"
fi

# Check if any videos are available
if [ "$video_count" -eq 0 ] 2>/dev/null; then
    echo "  🎬 No videos downloaded yet - run ./run.sh to start"
fi

# Check log file size
if [ -f "logs/automation.log" ]; then
    log_size_bytes=$(stat -f%z logs/automation.log 2>/dev/null || stat -c%s logs/automation.log 2>/dev/null || echo 0)
    if [ "$log_size_bytes" -gt 10485760 ] 2>/dev/null; then  # 10MB
        echo "  🗂️  Log file is large (>10MB) - consider archiving old logs"
    fi
fi

echo
echo "================================================"
echo "Status report complete. Run ./run.sh to process videos."
echo