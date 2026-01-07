"""YouTube Manager Flask Application"""

import os
import json
import pickle
import logging
from flask import Flask, render_template, request, jsonify, session, redirect, url_for
from flask_cors import CORS

from config import Config
from src.oauth.handler import YouTubeOAuthHandler
from src.uploader.youtube_uploader import YouTubeUploader
from src.podcast.manager import PodcastManager

# Configure logging
logging.basicConfig(
    level=getattr(logging, Config.LOG_LEVEL),
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('logs/app.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# Create logs directory if it doesn't exist
os.makedirs('logs', exist_ok=True)

# Initialize Flask app
app = Flask(__name__, 
            template_folder='web/templates',
            static_folder='web/static')
app.secret_key = Config.SECRET_KEY
CORS(app)

# Initialize components
try:
    oauth_handler = YouTubeOAuthHandler()
    podcast_manager = PodcastManager(Config.PODCAST_DIR)
    logger.info("YouTube Manager initialized successfully")
except ValueError as e:
    logger.error(f"Failed to initialize YouTube Manager: {e}")
    oauth_handler = None
    podcast_manager = PodcastManager(Config.PODCAST_DIR)


# ==================== Web Routes ====================

@app.route('/')
def index():
    """Serve the main page"""
    return render_template('index.html')


# ==================== Authentication Routes ====================

@app.route('/api/auth/status', methods=['GET'])
def check_auth_status():
    """Check if user is authenticated with YouTube"""
    connected = bool(session.get('youtube_credentials'))
    return jsonify({"connected": connected})


@app.route('/api/auth/start', methods=['GET'])
def start_oauth():
    """Start OAuth flow"""
    if not oauth_handler:
        return jsonify({"error": "YouTube OAuth not configured"}), 503
    
    auth_url, state = oauth_handler.get_authorization_url()
    session['oauth_state'] = state
    return jsonify({"auth_url": auth_url})


@app.route('/api/auth/callback', methods=['GET'])
def oauth_callback():
    """OAuth callback from Google"""
    if not oauth_handler:
        return "YouTube OAuth not configured", 503

    # Verify state
    state = request.args.get('state')
    session_state = session.get('oauth_state')
    logger.info(f"OAuth callback - received state: {state}, session state: {session_state}")
    if state != session_state:
        logger.error(f"State mismatch - received: {state}, expected: {session_state}")
        return "Invalid state parameter", 400
    
    # Exchange code for credentials
    code = request.args.get('code')
    credentials = oauth_handler.exchange_code_for_credentials(code)
    
    # Store credentials in session
    session['youtube_credentials'] = pickle.dumps(credentials).hex()
    
    # Redirect to main page
    return redirect('/')


@app.route('/api/auth/disconnect', methods=['POST'])
def disconnect_auth():
    """Disconnect YouTube account"""
    session.pop('youtube_credentials', None)
    return jsonify({"message": "Disconnected"})


# ==================== Podcast Routes ====================

@app.route('/api/podcasts', methods=['GET'])
def list_podcasts():
    """List all podcasts ready for YouTube upload"""
    try:
        podcasts = podcast_manager.scan_podcasts()
        return jsonify({"podcasts": podcasts})
    except Exception as e:
        logger.error(f"Error listing podcasts: {e}")
        return jsonify({"error": str(e)}), 500


@app.route('/api/podcasts/mark-uploaded', methods=['POST'])
def mark_podcast_uploaded():
    """Mark podcast as uploaded"""
    data = request.json
    podcast_name = data.get('podcast_name')
    youtube_url = data.get('youtube_url')
    
    if not podcast_name or not youtube_url:
        return jsonify({"error": "podcast_name and youtube_url are required"}), 400
    
    try:
        podcast_manager.mark_uploaded(podcast_name, youtube_url)
        return jsonify({"message": "Podcast marked as uploaded"})
    except Exception as e:
        logger.error(f"Error marking podcast uploaded: {e}")
        return jsonify({"error": str(e)}), 500


# ==================== Upload Routes ====================

@app.route('/api/upload', methods=['POST'])
def upload_to_youtube():
    """Upload podcast to YouTube"""
    if not oauth_handler:
        return jsonify({"error": "YouTube OAuth not configured"}), 503
    
    # Check authentication
    creds_hex = session.get('youtube_credentials')
    if not creds_hex:
        return jsonify({"error": "Not authenticated with YouTube"}), 401
    
    credentials = pickle.loads(bytes.fromhex(creds_hex))
    
    # Refresh credentials if expired
    credentials = oauth_handler.refresh_credentials(credentials)
    session['youtube_credentials'] = pickle.dumps(credentials).hex()
    
    # Get request data
    data = request.json
    video_path = data.get('video_path')
    metadata_path = data.get('metadata_path')
    privacy_status = data.get('privacy_status', 'private')
    
    # Validate inputs
    if not video_path or not os.path.exists(video_path):
        return jsonify({"error": "Video file not found"}), 404
    
    if not metadata_path or not os.path.exists(metadata_path):
        return jsonify({"error": "Metadata file not found"}), 404
    
    # Load metadata
    try:
        with open(metadata_path, 'r') as f:
            metadata = json.load(f)
    except Exception as e:
        logger.error(f"Error loading metadata: {e}")
        return jsonify({"error": f"Failed to load metadata: {str(e)}"}), 500
    
    # Create YouTube service and uploader
    youtube_service = oauth_handler.get_youtube_service(credentials)
    uploader = YouTubeUploader(youtube_service)
    
    try:
        logger.info(f"Starting YouTube upload: {video_path}")
        
        result = uploader.upload_video(
            video_path,
            metadata,
            privacy_status
        )
        
        logger.info(f"YouTube upload successful: {result['video_url']}")
        
        # Mark podcast as uploaded
        podcast_name = os.path.basename(os.path.dirname(video_path))
        podcast_manager.mark_uploaded(podcast_name, result['video_url'])
        
        return jsonify(result), 201
    except Exception as e:
        import traceback
        error_trace = traceback.format_exc()
        logger.error(f"YouTube upload error: {str(e)}")
        logger.error(f"Error trace: {error_trace}")
        return jsonify({"error": f"Upload failed: {str(e)}", "trace": error_trace}), 500


# ==================== Error Handlers ====================

@app.errorhandler(404)
def not_found(error):
    """Handle 404 errors"""
    return jsonify({"error": "Not found"}), 404


@app.errorhandler(500)
def internal_error(error):
    """Handle 500 errors"""
    logger.error(f"Internal server error: {error}")
    return jsonify({"error": "Internal server error"}), 500


if __name__ == '__main__':
    logger.info(f"Starting YouTube Manager on {Config.HOST}:{Config.PORT}")
    logger.info(f"Podcast directory: {Config.PODCAST_DIR}")
    logger.info(f"Debug mode: {Config.DEBUG}")
    
    app.run(debug=Config.DEBUG, host=Config.HOST, port=Config.PORT)
