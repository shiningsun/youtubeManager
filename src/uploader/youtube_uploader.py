"""YouTube video uploader with metadata"""

import os
import logging
from typing import Dict, List
from googleapiclient.http import MediaFileUpload

logger = logging.getLogger(__name__)


class YouTubeUploader:
    """Upload podcasts to YouTube with full metadata"""
    
    def __init__(self, youtube_service):
        self.youtube = youtube_service
    
    def clean_title(self, title: str) -> str:
        """Remove stage directions and clean title"""
        logger.info(f"Original title: {title}")
        
        # Remove speaker labels
        title = title.replace("##HOST (SHINING)##", "")
        title = title.replace("##HOST##", "")
        title = title.replace("##SHINING##", "")
        # Remove stage directions
        title = title.replace("**", "")
        # Clean up
        title = " ".join(title.split())  # Normalize spaces
        
        # Fallback if title is empty or just whitespace
        if not title.strip():
            logger.warning("Title is empty after cleaning, using fallback")
            title = "The Artificial Brain Podcast"
        
        # Truncate if too long (YouTube limit: 100 chars)
        result = title[:97] + "..." if len(title) > 100 else title
        logger.info(f"Cleaned title: {result}")
        return result
    
    def format_description(self, metadata: Dict) -> str:
        """Format metadata for YouTube description"""
        podcast = metadata.get('podcast', {})
        sources = metadata.get('sources', [])
        
        # Get title and description from podcast object
        description_text = (
            podcast.get('description', '') or
            metadata.get('description', '') or
            metadata.get('podcast_description', '') or
            ''
        )
        
        # Build description
        desc_lines = [
            f"🎙️ **{podcast.get('series', 'The Artificial Brain')}**",
            f"Hosted by: {podcast.get('host', 'Shining')}",
            f"Duration: {podcast.get('duration_formatted', 'N/A')}",
            "",
            ""
        ]
        
        # Add description if it exists
        if description_text and description_text.strip():
            desc_lines.append(description_text)
            desc_lines.append("")
        
        # Add sources/references
        if sources:
            desc_lines.append("📚 **Sources & References:**")
            desc_lines.append("")
            
            references = [s for s in sources if s.get('type') == 'reference']
            for ref in references[:5]:  # Limit to top 5
                source_title = ref.get('title', 'Unknown')
                desc_lines.append(f"• {source_title}")
                if ref.get('description'):
                    desc_lines.append(f"  {ref['description'][:100]}...")
                desc_lines.append("")
        
        # Subscribe line
        desc_lines.append("🔔 **Subscribe** for more AI and tech discussions!")
        
        return "\n".join(desc_lines)
    
    def generate_tags(self, metadata: Dict) -> List[str]:
        """Generate YouTube tags from metadata"""
        podcast = metadata.get('podcast', {})
        sources = metadata.get('sources', [])
        
        tags = []
        
        # Add series and host
        tags.append(podcast.get('series', 'Artificial Intelligence'))
        tags.append(podcast.get('host', 'Shining'))
        tags.append('Podcast')
        
        # Extract keywords from topic
        topic = podcast.get('topic', '')
        topic_words = [w for w in topic.split() if len(w) > 3]
        tags.extend(topic_words[:5])
        
        # Extract keywords from sources
        source_titles = " ".join([s.get('title', '') for s in sources])
        keywords = ['AI', 'technology', 'machine learning', 'deep learning', 'LLM', 'GPT', 'ChatGPT']
        
        for kw in keywords:
            if kw.lower() in source_titles.lower():
                tags.append(kw)
        
        # Deduplicate and limit
        unique_tags = list(set(tags))
        return unique_tags[:15]  # Max 15 tags
    
    def format_timestamps(self, sections: List[Dict]) -> str:
        """Format sections as YouTube timestamps"""
        if not sections:
            return ""
        
        timestamp_lines = ["🕒 **Timestamps:**"]
        
        for section in sections:
            if section.get('type') in ['content', None]:
                title = section.get('title', 'Unknown')
                time = section.get('timestamp_formatted', '0:00')
                timestamp_lines.append(f"{time} - {title}")
        
        return "\n".join(timestamp_lines) if len(timestamp_lines) > 1 else ""
    
    def upload_video(
        self,
        video_path: str,
        metadata: Dict,
        privacy_status: str = 'public'
    ) -> Dict:
        """
        Upload video to YouTube
        
        Args:
            video_path: Path to video file
            metadata: Podcast metadata dict
            privacy_status: 'public', 'private', or 'unlisted'
            
        Returns:
            Dict with video ID and URL
        """
        if not os.path.exists(video_path):
            raise FileNotFoundError(f"Video not found: {video_path}")
        
        logger.info(f"Metadata received: {metadata}")
        
        # Prepare metadata
        podcast = metadata.get('podcast', {})
        title_raw = podcast.get('title', '')
        
        # Clean title
        title = self.clean_title(title_raw)
        logger.info(f"Cleaned title: '{title}'")
        
        description = self.format_description(metadata)
        logger.info(f"Formatted description length: {len(description)}")
        
        tags = self.generate_tags(metadata)
        logger.info(f"Generated tags: {tags}")
        
        timestamps = self.format_timestamps(metadata.get('sections', []))
        logger.info(f"Formatted timestamps length: {len(timestamps)}")
        
        # Add timestamps to description
        full_description = description
        if timestamps and len(timestamps.strip()) > 0:
            full_description = description + "\n\n" + timestamps
            logger.info(f"Added timestamps to description")
        
        # Prepare upload request body
        body = {
            'snippet': {
                'title': title,
                'description': full_description,
                'tags': tags,
                'categoryId': '28'  # Science & Technology
            },
            'status': {
                'privacyStatus': privacy_status,
                'selfDeclaredMadeForKids': False,
                'embeddable': True,
                'license': 'creativeCommon'
            }
        }
        
        # Create media upload
        media = MediaFileUpload(
            video_path,
            chunksize=-1,
            resumable=True
        )
        
        # Execute upload
        logger.info(f"Starting YouTube upload: {title}")
        
        request = self.youtube.videos().insert(
            part='snippet,status',
            body=body,
            media_body=media
        )
        
        response = request.execute()
        
        video_id = response['id']
        video_url = f"https://www.youtube.com/watch?v={video_id}"
        
        logger.info(f"Upload successful: {video_url}")
        
        return {
            'video_id': video_id,
            'video_url': video_url,
            'title': title,
            'status': 'uploaded'
        }
