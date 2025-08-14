#!/usr/bin/env python3
"""
YouTube Authentication Script

Run this script on your host machine (outside Docker) to authenticate
with YouTube and generate the token file that Docker will use.
"""

import os
import pickle
from pathlib import Path

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build


SCOPES = [
    'https://www.googleapis.com/auth/youtube.upload',
    'https://www.googleapis.com/auth/youtube',
    'https://www.googleapis.com/auth/youtube.readonly'
]
CREDENTIALS_FILE = "config/youtube_credentials.json"
TOKEN_FILE = "config/youtube_token.pickle"


def authenticate():
    """Authenticate with YouTube and save token."""
    print("🔑 YouTube Authentication Setup")
    print("================================")
    
    # Check if credentials file exists
    if not os.path.exists(CREDENTIALS_FILE):
        print(f"❌ Credentials file not found: {CREDENTIALS_FILE}")
        print("Please follow the setup guide to create your YouTube API credentials.")
        return False
    
    creds = None
    
    # Load existing token if available
    if os.path.exists(TOKEN_FILE):
        print("📄 Found existing token file...")
        with open(TOKEN_FILE, 'rb') as token:
            creds = pickle.load(token)
    
    # If there are no (valid) credentials available, let the user log in
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            print("🔄 Refreshing expired credentials...")
            try:
                creds.refresh(Request())
                print("✅ Credentials refreshed successfully!")
            except Exception as e:
                print(f"❌ Failed to refresh credentials: {e}")
                creds = None
        
        if not creds:
            print("🌐 Starting OAuth flow...")
            print("A browser window will open for authentication.")
            
            flow = InstalledAppFlow.from_client_secrets_file(
                CREDENTIALS_FILE, SCOPES
            )
            creds = flow.run_local_server(port=8080)
            print("✅ Authentication completed!")
        
        # Save the credentials for future use
        print("💾 Saving authentication token...")
        with open(TOKEN_FILE, 'wb') as token:
            pickle.dump(creds, token)
    else:
        print("✅ Valid credentials already exist!")
    
    # Test the credentials by getting channel info
    print("🧪 Testing YouTube API access...")
    try:
        youtube = build('youtube', 'v3', credentials=creds)
        
        # Try multiple methods to find channels
        print("🔍 Searching for channels with 'mine=True'...")
        request = youtube.channels().list(
            part='snippet,statistics,status,contentDetails',
            mine=True
        )
        response = request.execute()
        
        channels_found = []
        if response.get('items'):
            print(f"✅ Found {len(response['items'])} channel(s) with 'mine=True':")
            print("="*60)
            for i, channel in enumerate(response['items'], 1):
                channel_title = channel['snippet']['title']
                channel_id = channel['id']
                subscriber_count = channel['statistics'].get('subscriberCount', 'N/A')
                video_count = channel['statistics'].get('videoCount', 'N/A')
                upload_status = channel.get('status', {}).get('privacyStatus', 'unknown')
                made_for_kids = channel.get('status', {}).get('madeForKids', False)
                
                print(f"📺 Channel {i}: {channel_title}")
                print(f"   ID: {channel_id}")
                print(f"   Subscribers: {subscriber_count}")
                print(f"   Videos: {video_count}")
                print(f"   Privacy Status: {upload_status}")
                print(f"   Made for Kids: {made_for_kids}")
                print()
                
                channels_found.append({
                    'title': channel_title,
                    'id': channel_id,
                    'subscribers': subscriber_count
                })
        else:
            print("⚠️  No channels found with 'mine=True'.")
        
        # Additional debugging: Try to get channel info by managedByMe
        print("🔍 Searching for channels with 'managedByMe=True'...")
        try:
            request2 = youtube.channels().list(
                part='snippet,statistics,status',
                managedByMe=True
            )
            response2 = request2.execute()
            
            if response2.get('items'):
                managed_channels = len(response2['items'])
                print(f"📋 Found {managed_channels} managed channel(s):")
                for channel in response2['items']:
                    title = channel['snippet']['title']
                    channel_id = channel['id']
                    # Check if this is a new channel not found in 'mine=True'
                    if not any(c['id'] == channel_id for c in channels_found):
                        print(f"   🆕 Additional managed channel: {title} (ID: {channel_id})")
                        print(f"       This channel might have restricted API access")
            else:
                print("   No additional managed channels found.")
        except Exception as e:
            print(f"   ⚠️  Could not check managed channels: {e}")
        
        print("\n" + "="*60)
        
        if not channels_found:
            print("❌ No channels found at all. This could mean:")
            print("   - You don't have a YouTube channel")
            print("   - You're signed into the wrong Google account")
            print("   - The channel has API access restrictions")
            print("   - The channel is suspended or has violations")
            print("\n💡 Try these steps:")
            print("   1. Go to studio.youtube.com and verify you can see your channel")
            print("   2. Check if there are any channel violations or restrictions")
            print("   3. Make sure you're signed into the correct Google account")
            print("   4. Try creating a test video upload manually in YouTube Studio")
            return False
        else:
            print(f"✅ Authentication successful! Found {len(channels_found)} accessible channel(s).")
            print("\n💡 If you're missing a specific channel:")
            print("   1. Verify the missing channel appears in studio.youtube.com")
            print("   2. Check if the channel has any upload restrictions")
            print("   3. Try signing out and back in with a different Google account")
            print("   4. Check if the channel was recently created (wait 24-48 hours)")
            
    except Exception as e:
        print(f"❌ Error testing API access: {e}")
        print("\n🔧 Debugging information:")
        print(f"   Error type: {type(e).__name__}")
        print(f"   Error details: {str(e)}")
        return False
    
    print("\n🎉 Authentication setup complete!")
    print("You can now run the Docker application with: ./run.sh")
    return True


if __name__ == "__main__":
    success = authenticate()
    if not success:
        exit(1)