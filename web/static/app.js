// YouTube Manager JavaScript

let currentPodcast = null;

// Initialize on page load
document.addEventListener('DOMContentLoaded', () => {
    checkAuthStatus();
    loadPodcasts();
});

// Check authentication status
async function checkAuthStatus() {
    try {
        const response = await fetch('/api/auth/status');
        const data = await response.json();
        updateAuthUI(data.connected);
    } catch (error) {
        console.error('Error checking auth status:', error);
        updateAuthUI(false);
    }
}

// Update authentication UI
function updateAuthUI(connected) {
    const authStatus = document.getElementById('auth-status');
    
    if (connected) {
        authStatus.innerHTML = `
            <div class="auth-status connected">
                <div>
                    <strong>✓ Connected to YouTube</strong>
                    <p style="margin: 5px 0 0 0;">Ready to upload podcasts</p>
                </div>
                <button class="btn btn-danger" onclick="disconnectAuth()">Disconnect</button>
            </div>
        `;
    } else {
        authStatus.innerHTML = `
            <div class="auth-status disconnected">
                <div>
                    <strong>Not connected to YouTube</strong>
                    <p style="margin: 5px 0 0 0;">Connect to upload podcasts</p>
                </div>
                <button class="btn btn-primary" onclick="startAuth()">Connect to YouTube</button>
            </div>
        `;
    }
}

// Start OAuth authentication
async function startAuth() {
    try {
        const response = await fetch('/api/auth/start');
        const data = await response.json();
        
        if (data.auth_url) {
            window.location.href = data.auth_url;
        } else {
            alert('Failed to start authentication');
        }
    } catch (error) {
        console.error('Error starting auth:', error);
        alert('Failed to start authentication');
    }
}

// Disconnect authentication
async function disconnectAuth() {
    if (!confirm('Are you sure you want to disconnect from YouTube?')) {
        return;
    }
    
    try {
        const response = await fetch('/api/auth/disconnect', {
            method: 'POST'
        });
        
        if (response.ok) {
            updateAuthUI(false);
        } else {
            alert('Failed to disconnect');
        }
    } catch (error) {
        console.error('Error disconnecting:', error);
        alert('Failed to disconnect');
    }
}

// Load podcasts
async function loadPodcasts() {
    const podcastList = document.getElementById('podcast-list');
    
    try {
        const response = await fetch('/api/podcasts');
        const data = await response.json();
        
        if (data.podcasts && data.podcasts.length > 0) {
            renderPodcasts(data.podcasts);
        } else {
            podcastList.innerHTML = `
                <div class="no-podcasts">
                    <p>No podcasts found</p>
                    <p style="margin-top: 10px; color: #999;">Generate podcasts in main app first</p>
                </div>
            `;
        }
    } catch (error) {
        console.error('Error loading podcasts:', error);
        podcastList.innerHTML = `
            <div class="error-message">
                Failed to load podcasts. Please try again.
            </div>
        `;
    }
}

// Render podcasts
function renderPodcasts(podcasts) {
    const podcastList = document.getElementById('podcast-list');
    
    podcastList.innerHTML = podcasts.map(podcast => {
        const statusClass = podcast.uploaded ? 'status-uploaded' : 'status-not-uploaded';
        const statusText = podcast.uploaded ? 'Uploaded' : 'Not Uploaded';
        
        const podcastData = podcast.metadata.podcast || {};
        const title = podcastData.title || 'Untitled';
        const description = podcastData.description || 'No description available';
        const duration = podcastData.duration_formatted || 'Unknown';
        
        return `
            <div class="podcast-card">
                <div class="podcast-header">
                    <h3 class="podcast-title">${escapeHtml(title)}</h3>
                    <span class="status-badge ${statusClass}">${statusText}</span>
                </div>
                
                <div class="podcast-meta">
                    <strong>Duration:</strong> ${escapeHtml(duration)}
                    <span style="margin: 0 10px;">|</span>
                    <strong>Size:</strong> ${podcast.video_size_mb} MB
                </div>
                
                <div class="podcast-description">
                    ${escapeHtml(description)}
                </div>
                
                <div class="podcast-actions">
                    ${podcast.uploaded ? `
                        <a href="${escapeHtml(podcast.youtube_url)}" target="_blank" class="btn btn-success">
                            View on YouTube
                        </a>
                    ` : `
                        <button class="btn btn-primary" onclick="openUploadModal('${escapeJsString(podcast.podcast_name)}', '${escapeJsString(podcast.video_path)}', '${escapeJsString(podcast.metadata_path)}')">
                            Upload to YouTube
                        </button>
                    `}
                </div>
            </div>
        `;
    }).join('');
}

// Escape HTML to prevent XSS
function escapeHtml(text) {
    const div = document.createElement('div');
    div.textContent = text;
    return div.innerHTML;
}

// Escape JavaScript string literal (escape backslashes and quotes)
function escapeJsString(text) {
    return text.replace(/\\/g, '\\\\').replace(/'/g, "\\'").replace(/"/g, '\\"');
}

// Open upload modal
function openUploadModal(podcastName, videoPath, metadataPath) {
    currentPodcast = {
        name: podcastName,
        videoPath: videoPath,
        metadataPath: metadataPath
    };
    
    const modal = document.getElementById('upload-modal');
    const uploadInfo = document.getElementById('upload-info');
    
    uploadInfo.innerHTML = `
        <p><strong>Podcast:</strong> ${escapeHtml(podcastName)}</p>
        <p><strong>Video:</strong> ${escapeHtml(videoPath)}</p>
        <p><strong>Metadata:</strong> ${escapeHtml(metadataPath)}</p>
    `;
    
    // Reset progress
    document.getElementById('upload-progress').classList.add('hidden');
    document.getElementById('upload-btn').disabled = false;
    
    modal.classList.add('show');
}

// Close modal
function closeModal() {
    const modal = document.getElementById('upload-modal');
    modal.classList.remove('show');
    currentPodcast = null;
}

// Confirm upload
async function confirmUpload() {
    if (!currentPodcast) {
        return;
    }
    
    const uploadBtn = document.getElementById('upload-btn');
    const progressSection = document.getElementById('upload-progress');
    const progressFill = document.getElementById('progress-fill');
    const uploadStatus = document.getElementById('upload-status');
    
    const privacyStatus = document.getElementById('privacy-status').value;
    
    // Disable button and show progress
    uploadBtn.disabled = true;
    progressSection.classList.remove('hidden');
    progressFill.style.width = '0%';
    progressFill.textContent = '0%';
    uploadStatus.textContent = 'Starting upload...';
    
    try {
        const response = await fetch('/api/upload', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({
                video_path: currentPodcast.videoPath,
                metadata_path: currentPodcast.metadataPath,
                privacy_status: privacyStatus
            })
        });
        
        // Simulate progress (since YouTube API doesn't provide progress)
        let progress = 0;
        const progressInterval = setInterval(() => {
            if (progress < 90) {
                progress += 10;
                progressFill.style.width = `${progress}%`;
                progressFill.textContent = `${progress}%`;
            }
        }, 1000);
        
        const data = await response.json();
        
        clearInterval(progressInterval);
        
        if (response.ok) {
            progressFill.style.width = '100%';
            progressFill.textContent = '100%';
            uploadStatus.textContent = 'Upload successful!';
            
            // Show success message
            setTimeout(() => {
                closeModal();
                loadPodcasts(); // Reload podcasts to show updated status
            }, 1500);
        } else {
            throw new Error(data.error || 'Upload failed');
        }
    } catch (error) {
        console.error('Upload error:', error);
        uploadStatus.textContent = `Upload failed: ${error.message}`;
        progressFill.style.background = '#dc3545';
        uploadBtn.disabled = false;
    }
}

// Escape HTML to prevent XSS
function escapeHtml(text) {
    const div = document.createElement('div');
    div.textContent = text;
    return div.innerHTML;
}

// Close modal on outside click
document.getElementById('upload-modal').addEventListener('click', (e) => {
    if (e.target.id === 'upload-modal') {
        closeModal();
    }
});
