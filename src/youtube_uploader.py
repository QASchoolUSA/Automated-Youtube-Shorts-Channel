#!/usr/bin/env python3
"""
YouTube video uploader module using Google API.
"""

import os
import logging
import pickle
from pathlib import Path
from datetime import datetime
import json

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError
from googleapiclient.http import MediaFileUpload


class YouTubeUploader:
    """YouTube video uploader using Google API."""
    
    SCOPES = ['https://www.googleapis.com/auth/youtube.upload']
    
    def __init__(self, config):
        """Initialize YouTube uploader with configuration."""
        self.config = config
        self.logger = logging.getLogger(__name__)
        self.credentials_file = "config/youtube_credentials.json"
        self.token_file = "config/youtube_token.pickle"
        
        # Initialize YouTube API service
        self.youtube_service = self._get_youtube_service()
    
    def _get_youtube_service(self):
        """Get authenticated YouTube API service."""
        creds = None
        
        # Load existing token
        if os.path.exists(self.token_file):
            with open(self.token_file, 'rb') as token:
                creds = pickle.load(token)
        
        # If there are no (valid) credentials available, let the user log in
        if not creds or not creds.valid:
            if creds and creds.expired and creds.refresh_token:
                try:
                    creds.refresh(Request())
                except Exception as e:
                    self.logger.warning(f"Failed to refresh credentials: {e}")
                    creds = None
            
            if not creds:
                if not os.path.exists(self.credentials_file):
                    self.logger.error(f"Credentials file not found: {self.credentials_file}")
                    self.logger.error("Please copy youtube_credentials.json.template to youtube_credentials.json and add your API credentials")
                    raise FileNotFoundError(f"YouTube credentials file not found: {self.credentials_file}")
                
                # In Docker environment, we can't run browser-based auth
                # User should run authenticate.py on host machine first
                self.logger.error("No valid YouTube authentication found.")
                self.logger.error("Please run 'python authenticate.py' on your host machine first.")
                self.logger.error("This will create the authentication token that Docker can use.")
                raise RuntimeError("YouTube authentication required. Run 'python authenticate.py' first.")
            
            # Save the credentials for the next run
            with open(self.token_file, 'wb') as token:
                pickle.dump(creds, token)
        
        return build('youtube', 'v3', credentials=creds)
    
    def _generate_title(self, video_info):
        """Generate YouTube title from TikTok video info."""
        youtube_config = self.config.get('youtube', {})
        upload_config = youtube_config.get('upload', {})
        
        title_template = upload_config.get('title_template', '{original_title} #Shorts')
        original_title = video_info.get('title', 'TikTok Video')
        
        # Clean up title
        original_title = original_title.strip()
        if len(original_title) > 80:  # Leave room for template additions
            original_title = original_title[:80] + "..."
        
        title = title_template.format(
            original_title=original_title,
            uploader=video_info.get('uploader', ''),
            date=datetime.now().strftime('%Y-%m-%d')
        )
        
        # YouTube title limit is 100 characters
        if len(title) > 100:
            title = title[:97] + "..."
        
        return title
    
    def _generate_description(self, video_info):
        """Generate YouTube description from TikTok video info."""
        youtube_config = self.config.get('youtube', {})
        upload_config = youtube_config.get('upload', {})
        
        description_template = upload_config.get('description_template', 'Original video from TikTok')
        
        # Get original description if available
        original_description = video_info.get('description', '')
        if original_description and len(original_description) > 200:
            original_description = original_description[:200] + "..."
        
        description = description_template.format(
            original_description=original_description,
            uploader=video_info.get('uploader', ''),
            upload_date=video_info.get('upload_date', ''),
            view_count=video_info.get('view_count', 0),
            like_count=video_info.get('like_count', 0)
        )
        
        # YouTube description limit is 5000 characters
        if len(description) > 5000:
            description = description[:4997] + "..."
        
        return description
    
    def _get_tags(self, video_info):
        """Get tags for YouTube video."""
        youtube_config = self.config.get('youtube', {})
        upload_config = youtube_config.get('upload', {})
        
        tags = upload_config.get('tags', ['shorts', 'tiktok'])
        
        # Add uploader as tag if available
        uploader = video_info.get('uploader')
        if uploader and uploader not in tags:
            tags.append(uploader.lower())
        
        # Limit to 500 characters total for all tags
        total_length = sum(len(tag) for tag in tags) + len(tags) - 1  # commas
        if total_length > 500:
            # Remove tags until under limit
            while tags and total_length > 500:
                removed_tag = tags.pop()
                total_length -= len(removed_tag) + 1
        
        return tags
    
    def upload_video(self, video_path, video_info):
        """Upload video to YouTube."""
        if not os.path.exists(video_path):
            self.logger.error(f"Video file not found: {video_path}")
            return None
        
        self.logger.info(f"Uploading video to YouTube: {video_path}")
        
        try:
            youtube_config = self.config.get('youtube', {})
            upload_config = youtube_config.get('upload', {})
            
            # Prepare video metadata
            title = self._generate_title(video_info)
            description = self._generate_description(video_info)
            tags = self._get_tags(video_info)
            
            body = {
                'snippet': {
                    'title': title,
                    'description': description,
                    'tags': tags,
                    'categoryId': str(upload_config.get('category_id', 24)),  # Entertainment
                    'defaultLanguage': 'en',
                    'defaultAudioLanguage': 'en'
                },
                'status': {
                    'privacyStatus': upload_config.get('privacy_status', 'public'),
                    'selfDeclaredMadeForKids': False,
                }
            }
            
            # Create media upload object
            media = MediaFileUpload(
                video_path,
                chunksize=-1,
                resumable=True,
                mimetype='video/*'
            )
            
            # Execute upload
            insert_request = self.youtube_service.videos().insert(
                part=','.join(body.keys()),
                body=body,
                media_body=media
            )
            
            response = self._resumable_upload(insert_request)
            
            if response:
                video_id = response.get('id')
                self.logger.info(f"Successfully uploaded video: {video_id}")
                self.logger.info(f"Video URL: https://www.youtube.com/watch?v={video_id}")
                return video_id
            else:
                self.logger.error("Upload failed - no response received")
                return None
                
        except HttpError as e:
            self.logger.error(f"HTTP error during upload: {e}")
            return None
        except Exception as e:
            self.logger.error(f"Unexpected error during upload: {e}")
            return None
    
    def _resumable_upload(self, insert_request):
        """Execute resumable upload with retry logic."""
        response = None
        error = None
        retry = 0
        max_retries = self.config.get('app', {}).get('max_retries', 3)
        
        while response is None:
            try:
                status, response = insert_request.next_chunk()
                if response is not None:
                    if 'id' in response:
                        self.logger.info(f"Upload completed: {response['id']}")
                    else:
                        self.logger.error(f"Upload failed with response: {response}")
                        return None
                elif status:
                    self.logger.info(f"Upload progress: {int(status.progress() * 100)}%")
                    
            except HttpError as e:
                if e.resp.status in [500, 502, 503, 504]:
                    error = f"Server error: {e.resp.status}"
                    retry += 1
                    if retry > max_retries:
                        self.logger.error(f"Max retries exceeded: {error}")
                        return None
                    
                    retry_delay = self.config.get('app', {}).get('retry_delay', 5)
                    self.logger.warning(f"Retrying upload in {retry_delay} seconds... (attempt {retry}/{max_retries})")
                    
                    import time
                    time.sleep(retry_delay)
                else:
                    self.logger.error(f"HTTP error: {e}")
                    return None
                    
            except Exception as e:
                self.logger.error(f"Unexpected error during upload: {e}")
                return None
        
        return response
    
    def get_channel_info(self):
        """Get information about the authenticated YouTube channel."""
        try:
            request = self.youtube_service.channels().list(
                part='snippet,statistics',
                mine=True
            )
            response = request.execute()
            
            if response.get('items'):
                channel = response['items'][0]
                return {
                    'id': channel['id'],
                    'title': channel['snippet']['title'],
                    'description': channel['snippet']['description'],
                    'subscriber_count': channel['statistics'].get('subscriberCount', 0),
                    'video_count': channel['statistics'].get('videoCount', 0),
                    'view_count': channel['statistics'].get('viewCount', 0)
                }
            else:
                self.logger.warning("No channel information found")
                return None
                
        except HttpError as e:
            self.logger.error(f"Error getting channel info: {e}")
            return None
    
    def delete_video(self, video_id):
        """Delete a video from YouTube (use with caution)."""
        try:
            self.youtube_service.videos().delete(id=video_id).execute()
            self.logger.info(f"Successfully deleted video: {video_id}")
            return True
            
        except HttpError as e:
            self.logger.error(f"Error deleting video {video_id}: {e}")
            return False