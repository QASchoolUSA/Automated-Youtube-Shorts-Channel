#!/bin/bash

# Automated YouTube Channel Setup Script
# This script helps you set up the application for first-time use

set -e

echo "🚀 Setting up Automated YouTube Channel..."
echo

# Check if Docker is installed
if ! command -v docker &> /dev/null; then
    echo "❌ Docker is not installed. Please install Docker Desktop first."
    echo "   Download from: https://www.docker.com/products/docker-desktop"
    exit 1
fi

# Check if Docker Compose is available
if ! command -v docker-compose &> /dev/null && ! docker compose version &> /dev/null; then
    echo "❌ Docker Compose is not available. Please install Docker Compose."
    exit 1
fi

echo "✅ Docker is installed and ready"

# Create necessary directories
echo "📁 Creating directories..."
mkdir -p data/videos logs config

# Check if config file exists
if [ ! -f "config/config.yaml" ]; then
    echo "❌ Configuration file not found at config/config.yaml"
    echo "   Please edit config/config.yaml and add your TikTok channel URLs"
else
    echo "✅ Configuration file found"
fi

# Check if YouTube credentials exist
if [ ! -f "config/youtube_credentials.json" ]; then
    echo "❌ YouTube credentials not found"
    echo "   Please follow these steps:"
    echo "   1. Go to Google Cloud Console (https://console.cloud.google.com/)"
    echo "   2. Create a new project or select existing one"
    echo "   3. Enable YouTube Data API v3"
    echo "   4. Create OAuth 2.0 credentials"
    echo "   5. Download credentials and save as config/youtube_credentials.json"
    echo "   6. Use config/youtube_credentials.json.template as reference"
else
    echo "✅ YouTube credentials found"
fi

# Check if authentication token exists
if [ ! -f "config/youtube_token.pickle" ]; then
    echo "⚠️  YouTube authentication token not found"
    echo "   After setting up credentials, run: python authenticate.py"
else
    echo "✅ YouTube authentication token found"
fi

# Build Docker image
echo "🐳 Building Docker image..."
if command -v docker-compose &> /dev/null; then
    docker-compose build
else
    docker compose build
fi

echo
echo "🎉 Setup complete!"
echo
echo "Next steps:"
echo "1. Edit config/config.yaml with your TikTok channel URLs"
echo "2. Add your YouTube API credentials to config/youtube_credentials.json"
echo "3. Run the application with: ./run.sh"
echo
echo "For daily use, simply run: ./run.sh"
echo