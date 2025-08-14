#!/usr/bin/env python3
"""
TikTok video downloader module using yt-dlp.
"""

import os
import logging
import yt_dlp
from pathlib import Path
from datetime import datetime
import re


class TikTokDownloader:
    """TikTok video downloader using yt-dlp."""
    
    def __init__(self, config):
        """Initialize TikTok downloader with configuration."""
        self.config = config
        self.logger = logging.getLogger(__name__)
        self.download_dir = Path("data/videos")
        self.download_dir.mkdir(parents=True, exist_ok=True)
        
        # Configure yt-dlp options
        self.ydl_opts = self._get_ydl_options()
    
    def _get_ydl_options(self):
        """Get yt-dlp configuration options."""
        tiktok_config = self.config.get('tiktok', {})
        download_options = tiktok_config.get('download_options', {})
        
        return {
            'format': 'best[ext=mp4]/best',
            'outtmpl': str(self.download_dir / '%(id)s.%(ext)s'),
            'writeinfojson': True,
            'writethumbnail': True,
            'writesubtitles': False,
            'writeautomaticsub': False,
            'ignoreerrors': True,
            'no_warnings': False,
            'extractaudio': False,
            'audioformat': 'mp3',
            'embed_subs': False,
            'writesubtitles': False,
            'allsubtitles': False,
            'listsubtitles': False,
            'subtitlesformat': 'best',
            'subtitleslangs': ['en'],
            'match_filter': self._duration_filter,
            'cookiefile': None,
            'user_agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'referer': 'https://www.tiktok.com/',
            'http_headers': {
                'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
                'Accept-Language': 'en-us,en;q=0.5',
                'Accept-Encoding': 'gzip, deflate',
                'DNT': '1',
                'Connection': 'keep-alive',
                'Upgrade-Insecure-Requests': '1',
            },
        }
    
    def _duration_filter(self, info_dict):
        """Filter videos by duration."""
        if not info_dict or not isinstance(info_dict, dict):
            return None
            
        duration = info_dict.get('duration')
        if duration is None:
            return None
        
        try:
            download_options = self.config.get('tiktok', {}).get('download_options', {})
            min_duration = download_options.get('min_duration', 10)
            max_duration = download_options.get('max_duration', 300)
            
            if duration < min_duration:
                return f"Video too short: {duration}s < {min_duration}s"
            if duration > max_duration:
                return f"Video too long: {duration}s > {max_duration}s"
            
            return None
        except Exception as e:
            self.logger.warning(f"Error in duration filter: {e}")
            return None
    
    def _sanitize_filename(self, filename):
        """Sanitize filename for safe storage."""
        # Remove or replace invalid characters
        filename = re.sub(r'[<>:"/\\|?*]', '_', filename)
        filename = re.sub(r'\s+', '_', filename)
        return filename[:100]  # Limit length
    
    def get_latest_videos(self, channel_url, limit=5):
        """Get latest videos from a TikTok channel."""
        self.logger.info(f"Fetching latest videos from: {channel_url}")
        
        try:
            # Configure yt-dlp for listing videos
            list_opts = self.ydl_opts.copy()
            list_opts.update({
                'quiet': True,
                'no_warnings': True,
                'extract_flat': True,
                'playlistend': limit,
            })
            
            self.logger.debug(f"yt-dlp options: {list_opts}")
            
            with yt_dlp.YoutubeDL(list_opts) as ydl:
                # Extract video information
                self.logger.debug(f"Extracting info from: {channel_url}")
                info = ydl.extract_info(channel_url, download=False)
                self.logger.debug(f"Extracted info type: {type(info)}, keys: {list(info.keys()) if info else 'None'}")
                
                if info is None:
                    self.logger.warning(f"No information extracted from {channel_url} - channel may be inaccessible")
                    return []
                
                if 'entries' in info and info['entries'] is not None:
                    videos = []
                    entries = info['entries']
                    if entries:  # Check if entries is not None and not empty
                        for entry in entries[:limit]:
                            if entry and isinstance(entry, dict):
                                video_info = {
                                    'id': entry.get('id'),
                                    'title': entry.get('title', 'Unknown Title'),
                                    'url': entry.get('url') or entry.get('webpage_url'),
                                    'uploader': entry.get('uploader'),
                                    'upload_date': entry.get('upload_date'),
                                    'duration': entry.get('duration'),
                                    'view_count': entry.get('view_count'),
                                    'like_count': entry.get('like_count'),
                                    'description': entry.get('description', ''),
                                }
                                videos.append(video_info)
                    
                    self.logger.info(f"Found {len(videos)} videos from {channel_url}")
                    return videos
                else:
                    # Single video
                    video_info = {
                        'id': info.get('id'),
                        'title': info.get('title', 'Unknown Title'),
                        'url': info.get('webpage_url'),
                        'uploader': info.get('uploader'),
                        'upload_date': info.get('upload_date'),
                        'duration': info.get('duration'),
                        'view_count': info.get('view_count'),
                        'like_count': info.get('like_count'),
                        'description': info.get('description', ''),
                    }
                    return [video_info]
                    
        except Exception as e:
            self.logger.error(f"Error fetching videos from {channel_url}: {e}")
            self.logger.debug(f"Full error details: {type(e).__name__}: {str(e)}", exc_info=True)
            return []
    
    def download_video(self, video_info):
        """Download a single video."""
        video_id = video_info.get('id')
        video_url = video_info.get('url')
        
        if not video_url:
            self.logger.error(f"No URL found for video {video_id}")
            return None
        
        self.logger.info(f"Downloading video: {video_id}")
        
        try:
            # Create a custom output template for this specific video
            safe_title = self._sanitize_filename(video_info.get('title', 'unknown'))
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            
            custom_opts = self.ydl_opts.copy()
            custom_opts['outtmpl'] = str(self.download_dir / f"{video_id}_{timestamp}_{safe_title}.%(ext)s")
            
            with yt_dlp.YoutubeDL(custom_opts) as ydl:
                # Download the video
                ydl.download([video_url])
                
                # Find the downloaded file
                downloaded_files = list(self.download_dir.glob(f"{video_id}_{timestamp}_{safe_title}.*"))
                video_files = [f for f in downloaded_files if f.suffix.lower() in ['.mp4', '.webm', '.mkv']]
                
                if video_files:
                    video_path = str(video_files[0])
                    self.logger.info(f"Successfully downloaded: {video_path}")
                    return video_path
                else:
                    self.logger.error(f"Downloaded file not found for video {video_id}")
                    return None
                    
        except Exception as e:
            self.logger.error(f"Error downloading video {video_id}: {e}")
            return None
    
    def get_video_info(self, video_url):
        """Get detailed information about a specific video."""
        try:
            info_opts = {
                'quiet': True,
                'no_warnings': True,
            }
            
            with yt_dlp.YoutubeDL(info_opts) as ydl:
                info = ydl.extract_info(video_url, download=False)
                return info
                
        except Exception as e:
            self.logger.error(f"Error getting video info for {video_url}: {e}")
            return None
    
    def cleanup_temp_files(self):
        """Clean up temporary files and failed downloads."""
        try:
            # Remove .part files (incomplete downloads)
            part_files = list(self.download_dir.glob("*.part"))
            for part_file in part_files:
                try:
                    part_file.unlink()
                    self.logger.info(f"Removed incomplete download: {part_file}")
                except OSError as e:
                    self.logger.warning(f"Failed to remove {part_file}: {e}")
            
            # Remove .ytdl files
            ytdl_files = list(self.download_dir.glob("*.ytdl"))
            for ytdl_file in ytdl_files:
                try:
                    ytdl_file.unlink()
                    self.logger.info(f"Removed temp file: {ytdl_file}")
                except OSError as e:
                    self.logger.warning(f"Failed to remove {ytdl_file}: {e}")
                    
        except Exception as e:
            self.logger.error(f"Error during cleanup: {e}")