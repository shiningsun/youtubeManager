"""OAuth 2.0 handler for YouTube API"""

import os
import json
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import Flow
from googleapiclient.discovery import build


class YouTubeOAuthHandler:
    """Handle OAuth 2.0 flow for YouTube API"""
    
    def __init__(self):
        """Initialize OAuth handler with credentials from environment"""
        self.client_id = os.getenv("GOOGLE_CLIENT_ID")
        self.client_secret = os.getenv("GOOGLE_CLIENT_SECRET")
        self.redirect_uri = os.getenv("GOOGLE_REDIRECT_URI", "http://localhost:5001/api/auth/callback")
        
        if not all([self.client_id, self.client_secret]):
            raise ValueError("YouTube OAuth credentials not configured")
    
    def get_flow(self):
        """Create OAuth flow for authorization"""
        return Flow.from_client_config(
            {
                "web": {
                    "client_id": self.client_id,
                    "client_secret": self.client_secret,
                    "auth_uri": "https://accounts.google.com/o/oauth2/auth",
                    "token_uri": "https://oauth2.googleapis.com/token",
                    "redirect_uris": [self.redirect_uri]
                }
            },
            scopes=[
                "https://www.googleapis.com/auth/youtube.upload",
                "https://www.googleapis.com/auth/youtube"
            ]
        )
    
    def get_authorization_url(self):
        """Generate authorization URL for OAuth consent screen"""
        flow = self.get_flow()
        flow.redirect_uri = self.redirect_uri
        auth_url, state = flow.authorization_url(
            access_type='offline',
            include_granted_scopes='true',
            prompt='consent'
        )
        return auth_url, state
    
    def exchange_code_for_credentials(self, code):
        """Exchange authorization code for credentials"""
        flow = self.get_flow()
        flow.redirect_uri = self.redirect_uri
        flow.fetch_token(code=code)
        return flow.credentials
    
    def get_youtube_service(self, credentials):
        """Create YouTube API service"""
        return build('youtube', 'v3', credentials=credentials)
    
    def refresh_credentials(self, credentials):
        """Refresh expired credentials"""
        from google.auth.transport.requests import Request
        if credentials.expired:
            credentials.refresh(Request())
        return credentials
