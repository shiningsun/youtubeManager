"""Manage podcast library for YouTube uploads"""

import os
import json
from typing import List, Dict, Optional
from datetime import datetime


class PodcastManager:
    """Scan and manage generated podcasts"""
    
    def __init__(self, base_dir: str = None):
        """Initialize with podcast directory path"""
        self.base_dir = base_dir or os.getenv("PODCAST_DIR", "E:\\artificalBrain\\outputs\\audio")
    
    def scan_podcasts(self) -> List[Dict]:
        """Scan for all podcasts with metadata"""
        podcasts = []
        
        if not os.path.exists(self.base_dir):
            print(f"Base directory does not exist: {self.base_dir}")
            return podcasts
        
        print(f"Scanning for podcasts in: {self.base_dir}")
        
        for podcast_dir in os.listdir(self.base_dir):
            podcast_path = os.path.join(self.base_dir, podcast_dir)
            
            if not os.path.isdir(podcast_path):
                continue
            
            # Look for metadata.json (required)
            metadata_path = os.path.join(podcast_path, "metadata.json")
            if not os.path.exists(metadata_path):
                continue
            
            # Look for generated video (required)
            # Videos are named: artificial_brain_{podcast_name}.mp4
            video_path = None
            
            # Try specific pattern first
            specific_pattern = os.path.join(podcast_path, f"artificial_brain_{podcast_dir}.mp4")
            
            if os.path.exists(specific_pattern):
                video_path = specific_pattern
            else:
                # Look for ANY .mp4 file
                try:
                    for filename in os.listdir(podcast_path):
                        if filename.endswith('.mp4'):
                            video_path = os.path.join(podcast_path, filename)
                            break
                except (PermissionError, OSError) as e:
                    print(f"Warning: Could not list files in {podcast_dir}: {e}")
                    continue
            
            if not video_path:
                continue
            
            # Load metadata
            with open(metadata_path, 'r') as f:
                metadata = json.load(f)
            
            # Get video file stats
            video_stat = os.stat(video_path)
            video_size_mb = video_stat.st_size / (1024 * 1024)
            
            # Get modified times
            video_modified = datetime.fromtimestamp(video_stat.st_mtime)
            
            podcasts.append({
                "podcast_name": podcast_dir,
                "metadata_path": metadata_path,
                "video_path": video_path,
                "metadata": metadata,
                "video_size_mb": round(video_size_mb, 2),
                "video_modified": video_modified.isoformat(),
                "uploaded": self.is_uploaded(podcast_dir),
                "youtube_url": self.get_youtube_url(podcast_dir)
            })
        
        # Sort by modified time (newest first)
        podcasts.sort(key=lambda x: x['video_modified'], reverse=True)
        return podcasts
    
    def is_uploaded(self, podcast_name: str) -> bool:
        """Check if podcast has been uploaded"""
        uploaded_file = os.path.join(
            self.base_dir,
            podcast_name,
            ".uploaded"
        )
        return os.path.exists(uploaded_file)
    
    def get_youtube_url(self, podcast_name: str) -> Optional[str]:
        """Get YouTube URL if uploaded"""
        uploaded_file = os.path.join(
            self.base_dir,
            podcast_name,
            ".uploaded"
        )
        
        if not os.path.exists(uploaded_file):
            return None
        
        try:
            with open(uploaded_file, 'r') as f:
                content = f.read()
                # First line should be YouTube URL
                return content.strip().split('\n')[0]
        except Exception:
            return None
    
    def mark_uploaded(self, podcast_name: str, youtube_url: str):
        """Mark podcast as uploaded"""
        uploaded_file = os.path.join(
            self.base_dir,
            podcast_name,
            ".uploaded"
        )
        with open(uploaded_file, 'w') as f:
            f.write(f"{youtube_url}\n{datetime.now().isoformat()}")
    
    def get_podcast_by_name(self, podcast_name: str) -> Optional[Dict]:
        """Get specific podcast details"""
        podcasts = self.scan_podcasts()
        for podcast in podcasts:
            if podcast['podcast_name'] == podcast_name:
                return podcast
        return None
