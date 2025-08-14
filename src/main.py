#!/usr/bin/env python3
"""
Automated YouTube Channel - Main Application

This application downloads TikTok videos and uploads them to YouTube
with duplicate prevention and tracking.
"""

import os
import sys
import logging
import yaml
import json
from datetime import datetime
from pathlib import Path

from database import VideoDatabase
from tiktok_downloader import TikTokDownloader
from youtube_uploader import YouTubeUploader
from utils import setup_logging, cleanup_old_files


class AutomatedYouTubeChannel:
    def __init__(self, config_path="config/config.yaml"):
        """Initialize the automated YouTube channel application."""
        self.config = self.load_config(config_path)
        self.setup_logging()
        
        # Initialize components
        self.db = VideoDatabase(self.config['database']['path'])
        self.tiktok_downloader = TikTokDownloader(self.config)
        self.youtube_uploader = YouTubeUploader(self.config)
        
        self.logger = logging.getLogger(__name__)
        
    def load_config(self, config_path):
        """Load configuration from YAML file."""
        try:
            with open(config_path, 'r') as file:
                return yaml.safe_load(file)
        except FileNotFoundError:
            print(f"Error: Configuration file {config_path} not found.")
            sys.exit(1)
        except yaml.YAMLError as e:
            print(f"Error parsing configuration file: {e}")
            sys.exit(1)
    
    def setup_logging(self):
        """Setup logging configuration."""
        log_config = self.config.get('app', {}).get('log_level', 'INFO')
        log_file = self.config.get('app', {}).get('log_file', 'logs/automation.log')
        setup_logging(log_config, log_file)
    
    def run(self):
        """Main application workflow."""
        self.logger.info("Starting Automated YouTube Channel application")
        
        try:
            # Check for new videos to download
            videos_to_process = self.config['app'].get('videos_per_run', 1)
            processed_count = 0
            
            for channel_url in self.config['tiktok']['channels']:
                if processed_count >= videos_to_process:
                    break
                    
                self.logger.info(f"Checking channel: {channel_url}")
                
                # Get latest videos from TikTok channel
                latest_videos = self.tiktok_downloader.get_latest_videos(channel_url)
                
                for video_info in latest_videos:
                    if processed_count >= videos_to_process:
                        break
                    
                    video_id = video_info.get('id')
                    
                    # Check if video already processed
                    if self.db.is_video_processed(video_id):
                        self.logger.info(f"Video {video_id} already processed, skipping")
                        continue
                    
                    # Download video
                    self.logger.info(f"Downloading video: {video_id}")
                    download_path = self.tiktok_downloader.download_video(video_info)
                    
                    if download_path:
                        # Upload to YouTube
                        self.logger.info(f"Uploading video to YouTube: {video_id}")
                        youtube_video_id = self.youtube_uploader.upload_video(
                            download_path, video_info
                        )
                        
                        if youtube_video_id:
                            # Mark as processed in database
                            self.db.add_processed_video(
                                tiktok_id=video_id,
                                youtube_id=youtube_video_id,
                                title=video_info.get('title', ''),
                                channel_url=channel_url,
                                file_path=download_path
                            )
                            
                            processed_count += 1
                            self.logger.info(f"Successfully processed video {video_id}")
                            
                            # Cleanup if configured
                            if self.config['app'].get('cleanup_after_upload', False):
                                try:
                                    # Remove main video file
                                    os.remove(download_path)
                                    self.logger.info(f"Cleaned up file: {download_path}")
                                    
                                    # Remove associated files (info.json, thumbnails)
                                    base_path = Path(download_path)
                                    base_name = base_path.stem
                                    parent_dir = base_path.parent
                                    
                                    # Find and remove all files with the same base name
                                    for file_path in parent_dir.glob(f"{base_name}.*"):
                                        if file_path != base_path:  # Don't try to remove the main file again
                                            try:
                                                os.remove(file_path)
                                                self.logger.info(f"Cleaned up associated file: {file_path}")
                                            except OSError as e:
                                                self.logger.warning(f"Failed to cleanup associated file {file_path}: {e}")
                                    
                                    # Also clean up channel info files (*.info.json files that are channel metadata)
                                    for info_file in parent_dir.glob("*.info.json"):
                                        try:
                                            # Check if it's a channel info file by reading its content
                                            with open(info_file, 'r') as f:
                                                content = f.read()
                                                if '"_type": "playlist"' in content and '"extractor_key": "TikTokUser"' in content:
                                                    os.remove(info_file)
                                                    self.logger.info(f"Cleaned up channel info file: {info_file}")
                                        except (OSError, json.JSONDecodeError) as e:
                                            self.logger.warning(f"Failed to cleanup channel info file {info_file}: {e}")
                                                
                                except OSError as e:
                                    self.logger.warning(f"Failed to cleanup file {download_path}: {e}")
                        else:
                            self.logger.error(f"Failed to upload video {video_id} to YouTube")
                    else:
                        self.logger.error(f"Failed to download video {video_id}")
            
            if processed_count == 0:
                self.logger.info("No new videos found to process")
            else:
                self.logger.info(f"Successfully processed {processed_count} video(s)")
                
            # Cleanup old files if configured
            cleanup_old_files(self.config)
            
        except Exception as e:
            self.logger.error(f"Application error: {e}", exc_info=True)
            return 1
        
        self.logger.info("Application completed successfully")
        return 0


def main():
    """Main entry point."""
    app = AutomatedYouTubeChannel()
    return app.run()


if __name__ == "__main__":
    sys.exit(main())