#!/bin/bash

# Automated YouTube Channel Runner
# Run this script daily to download and upload one video

set -e

echo "🎬 Starting Automated YouTube Channel..."
echo "$(date '+%Y-%m-%d %H:%M:%S') - Starting daily run"
echo

# Check if configuration exists
if [ ! -f "config/config.yaml" ]; then
    echo "❌ Configuration file not found. Please run ./setup.sh first"
    exit 1
fi

if [ ! -f "config/youtube_credentials.json" ]; then
    echo "❌ YouTube credentials not found. Please add your API credentials"
    echo "   See config/youtube_credentials.json.template for reference"
    exit 1
fi

if [ ! -f "config/youtube_token.pickle" ]; then
    echo "❌ YouTube authentication token not found"
    echo "   Please run: python authenticate.py"
    echo "   This will authenticate with YouTube and create the required token"
    exit 1
fi

# Run the application
echo "🚀 Running application..."
echo

if command -v docker-compose &> /dev/null; then
    docker-compose up --build
else
    docker compose up --build
fi

echo
echo "✅ Daily run completed at $(date '+%Y-%m-%d %H:%M:%S')"
echo
echo "Check logs/automation.log for detailed information"
echo

# Show recent log entries
if [ -f "logs/automation.log" ]; then
    echo "📋 Recent log entries:"
    tail -n 10 logs/automation.log
fi