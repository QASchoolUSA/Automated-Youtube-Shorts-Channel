#!/usr/bin/env python3
"""
Database module for tracking processed videos and preventing duplicates.
"""

import sqlite3
import logging
from datetime import datetime
from pathlib import Path


class VideoDatabase:
    """Database handler for video tracking."""
    
    def __init__(self, db_path):
        """Initialize database connection and create tables if needed."""
        self.db_path = db_path
        self.logger = logging.getLogger(__name__)
        
        # Ensure database directory exists
        Path(db_path).parent.mkdir(parents=True, exist_ok=True)
        
        # Initialize database
        self.init_database()
    
    def init_database(self):
        """Create database tables if they don't exist."""
        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()
                
                # Create processed_videos table
                cursor.execute("""
                    CREATE TABLE IF NOT EXISTS processed_videos (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        tiktok_id TEXT UNIQUE NOT NULL,
                        youtube_id TEXT,
                        title TEXT,
                        channel_url TEXT,
                        file_path TEXT,
                        processed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                        upload_status TEXT DEFAULT 'completed'
                    )
                """)
                
                # Create index for faster lookups
                cursor.execute("""
                    CREATE INDEX IF NOT EXISTS idx_tiktok_id 
                    ON processed_videos(tiktok_id)
                """)
                
                # Create failed_uploads table for retry logic
                cursor.execute("""
                    CREATE TABLE IF NOT EXISTS failed_uploads (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        tiktok_id TEXT NOT NULL,
                        title TEXT,
                        file_path TEXT,
                        error_message TEXT,
                        retry_count INTEGER DEFAULT 0,
                        last_attempt TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                        FOREIGN KEY (tiktok_id) REFERENCES processed_videos(tiktok_id)
                    )
                """)
                
                conn.commit()
                self.logger.info("Database initialized successfully")
                
        except sqlite3.Error as e:
            self.logger.error(f"Database initialization error: {e}")
            raise
    
    def is_video_processed(self, tiktok_id):
        """Check if a video has already been processed."""
        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()
                cursor.execute(
                    "SELECT 1 FROM processed_videos WHERE tiktok_id = ?",
                    (tiktok_id,)
                )
                return cursor.fetchone() is not None
                
        except sqlite3.Error as e:
            self.logger.error(f"Error checking video status: {e}")
            return False
    
    def add_processed_video(self, tiktok_id, youtube_id, title, channel_url, file_path):
        """Add a successfully processed video to the database."""
        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()
                cursor.execute("""
                    INSERT OR REPLACE INTO processed_videos 
                    (tiktok_id, youtube_id, title, channel_url, file_path, processed_at)
                    VALUES (?, ?, ?, ?, ?, ?)
                """, (
                    tiktok_id,
                    youtube_id,
                    title,
                    channel_url,
                    file_path,
                    datetime.now()
                ))
                conn.commit()
                self.logger.info(f"Added processed video: {tiktok_id} -> {youtube_id}")
                
        except sqlite3.Error as e:
            self.logger.error(f"Error adding processed video: {e}")
            raise
    
    def add_failed_upload(self, tiktok_id, title, file_path, error_message):
        """Add a failed upload for retry logic."""
        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()
                
                # Check if this failure already exists
                cursor.execute(
                    "SELECT retry_count FROM failed_uploads WHERE tiktok_id = ?",
                    (tiktok_id,)
                )
                result = cursor.fetchone()
                
                if result:
                    # Update existing failure
                    retry_count = result[0] + 1
                    cursor.execute("""
                        UPDATE failed_uploads 
                        SET retry_count = ?, error_message = ?, last_attempt = ?
                        WHERE tiktok_id = ?
                    """, (retry_count, error_message, datetime.now(), tiktok_id))
                else:
                    # Insert new failure
                    cursor.execute("""
                        INSERT INTO failed_uploads 
                        (tiktok_id, title, file_path, error_message, last_attempt)
                        VALUES (?, ?, ?, ?, ?)
                    """, (tiktok_id, title, file_path, error_message, datetime.now()))
                
                conn.commit()
                self.logger.info(f"Recorded failed upload: {tiktok_id}")
                
        except sqlite3.Error as e:
            self.logger.error(f"Error recording failed upload: {e}")
    
    def get_failed_uploads(self, max_retries=3):
        """Get failed uploads that haven't exceeded retry limit."""
        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()
                cursor.execute("""
                    SELECT tiktok_id, title, file_path, retry_count
                    FROM failed_uploads 
                    WHERE retry_count < ?
                    ORDER BY last_attempt ASC
                """, (max_retries,))
                
                return cursor.fetchall()
                
        except sqlite3.Error as e:
            self.logger.error(f"Error getting failed uploads: {e}")
            return []
    
    def get_processed_videos_count(self):
        """Get total count of processed videos."""
        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()
                cursor.execute("SELECT COUNT(*) FROM processed_videos")
                return cursor.fetchone()[0]
                
        except sqlite3.Error as e:
            self.logger.error(f"Error getting processed videos count: {e}")
            return 0
    
    def get_recent_videos(self, limit=10):
        """Get recently processed videos."""
        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()
                cursor.execute("""
                    SELECT tiktok_id, youtube_id, title, processed_at
                    FROM processed_videos 
                    ORDER BY processed_at DESC 
                    LIMIT ?
                """, (limit,))
                
                return cursor.fetchall()
                
        except sqlite3.Error as e:
            self.logger.error(f"Error getting recent videos: {e}")
            return []
    
    def cleanup_old_records(self, days_old=30):
        """Clean up old records to keep database size manageable."""
        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()
                
                # Clean up old failed uploads
                cursor.execute("""
                    DELETE FROM failed_uploads 
                    WHERE last_attempt < datetime('now', '-{} days')
                """.format(days_old))
                
                deleted_count = cursor.rowcount
                conn.commit()
                
                if deleted_count > 0:
                    self.logger.info(f"Cleaned up {deleted_count} old failed upload records")
                
        except sqlite3.Error as e:
            self.logger.error(f"Error cleaning up old records: {e}")