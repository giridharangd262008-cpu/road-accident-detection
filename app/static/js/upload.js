// upload.js - Handles file upload functionality for Road Accident Detection System

let selectedFile = null;
let uploadId = null;
let statusCheckInterval = null;

// Initialize when page loads
document.addEventListener('DOMContentLoaded', function() {
    initializeUploadArea();
});

// Initialize drag and drop upload area
function initializeUploadArea() {
    const uploadArea = document.getElementById('uploadArea');
    const fileInput = document.getElementById('fileInput');

    // Click to select file
    uploadArea.addEventListener('click', () => fileInput.click());

    // File input change
    fileInput.addEventListener('change', handleFileSelect);

    // Drag and drop events
    uploadArea.addEventListener('dragover', (e) => {
        e.preventDefault();
        uploadArea.classList.add('dragover');
    });

    uploadArea.addEventListener('dragleave', () => {
        uploadArea.classList.remove('dragover');
    });

    uploadArea.addEventListener('drop', (e) => {
        e.preventDefault();
        uploadArea.classList.remove('dragover');
        
        if (e.dataTransfer.files.length > 0) {
            handleFileSelect({ target: { files: e.dataTransfer.files } });
        }
    });
}

// Handle file selection
function handleFileSelect(event) {
    const file = event.target.files[0];
    if (!file) return;

    // Validate file type
    const allowedTypes = ['.mp4', '.avi', '.mov', '.jpg', '.jpeg', '.png'];
    const fileExt = '.' + file.name.split('.').pop().toLowerCase();
    
    if (!allowedTypes.includes(fileExt)) {
        showAlert('error', 'Invalid file type. Please upload video (mp4, avi, mov) or image (jpg, jpeg, png) files.');
        return;
    }

    // Validate file size
    const maxSize = fileExt in ['.mp4', '.avi', '.mov'] ? 500 * 1024 * 1024 : 20 * 1024 * 1024;
    if (file.size > maxSize) {
        const maxMB = maxSize / (1024 * 1024);
        showAlert('error', `File size exceeds ${maxMB}MB limit.`);
        return;
    }

    // Store selected file
    selectedFile = file;

    // Show file info
    document.getElementById('selectedFile').style.display = 'block';
    document.getElementById('fileName').textContent = file.name;
    document.getElementById('fileSize').textContent = formatFileSize(file.size);

    // Enable upload button
    document.getElementById('uploadBtn').disabled = false;

    // Hide any previous alerts
    hideAlert();
}

// Clear selected file
function clearFile() {
    selectedFile = null;
    document.getElementById('fileInput').value = '';
    document.getElementById('selectedFile').style.display = 'none';
    document.getElementById('uploadBtn').disabled = true;
    hideAlert();
}

// Upload file to server
async function uploadFile() {
    if (!selectedFile) {
        showAlert('error', 'Please select a file first.');
        return;
    }

    const formData = new FormData();
    formData.append('file', selectedFile);

    // Show upload progress
    document.getElementById('uploadProgress').style.display = 'block';
    document.getElementById('uploadBtn').disabled = true;

    try {
        // Upload file
        const response = await fetch('/api/upload', {
            method: 'POST',
            body: formData
        });

        if (!response.ok) {
            const error = await response.json();
            throw new Error(error.detail || 'Upload failed');
        }

        const result = await response.json();
        uploadId = result.upload_id;

        // Show processing status
        document.getElementById('uploadProgress').style.display = 'none';
        document.getElementById('processingStatus').style.display = 'block';
        
        // Start checking processing status
        checkProcessingStatus();

    } catch (error) {
        console.error('Upload error:', error);
        showAlert('error', `Upload failed: ${error.message}`);
        document.getElementById('uploadBtn').disabled = false;
    }
}

// Check processing status
async function checkProcessingStatus() {
    if (!uploadId) return;

    try {
        const response = await fetch(`/api/upload/${uploadId}`);
        const status = await response.json();

        // Update status display
        updateStatusDisplay(status);

        if (status.status === 'completed') {
            // Processing complete
            document.getElementById('statusIcon').textContent = '✅';
            document.getElementById('statusText').textContent = 'Processing Complete!';
            document.getElementById('statusDetail').textContent = 'Incident detected and recorded.';
            
            showAlert('success', 'File processed successfully! Check the dashboard for results.');
            
            // Stop checking
            if (statusCheckInterval) {
                clearInterval(statusCheckInterval);
            }

            // Redirect to dashboard after 3 seconds
            setTimeout(() => {
                window.location.href = '/';
            }, 3000);

        } else if (status.status === 'failed') {
            // Processing failed
            document.getElementById('statusIcon').textContent = '❌';
            document.getElementById('statusText').textContent = 'Processing Failed';
            document.getElementById('statusDetail').textContent = status.error_message || 'Unknown error';
            
            showAlert('error', `Processing failed: ${status.error_message}`);
            
            // Stop checking
            if (statusCheckInterval) {
                clearInterval(statusCheckInterval);
            }
        } else {
            // Still processing
            document.getElementById('statusIcon').textContent = '⏳';
            document.getElementById('statusText').textContent = 'Processing...';
            document.getElementById('statusDetail').textContent = `Progress: ${status.progress}%`;
        }

    } catch (error) {
        console.error('Status check error:', error);
    }
}

// Update status display
function updateStatusDisplay(status) {
    const progressFill = document.getElementById('progressFill');
    const progressText = document.getElementById('progressText');

    if (status.progress !== undefined) {
        progressFill.style.width = `${status.progress}%`;
        progressText.textContent = `Progress: ${status.progress}%`;
    }
}

// Show alert message
function showAlert(type, message) {
    const alertDiv = document.getElementById('alertMessage');
    alertDiv.className = `alert alert-${type}`;
    alertDiv.textContent = message;
    alertDiv.style.display = 'block';

    // Auto-hide after 5 seconds for success messages
    if (type === 'success') {
        setTimeout(hideAlert, 5000);
    }
}

// Hide alert message
function hideAlert() {
    const alertDiv = document.getElementById('alertMessage');
    alertDiv.style.display = 'none';
}

// Format file size
function formatFileSize(bytes) {
    if (bytes === 0) return '0 Bytes';
    const k = 1024;
    const sizes = ['Bytes', 'KB', 'MB', 'GB'];
    const i = Math.floor(Math.log(bytes) / Math.log(k));
    return parseFloat((bytes / Math.pow(k, i)).toFixed(2)) + ' ' + sizes[i];
}

// Start status checking interval
statusCheckInterval = setInterval(checkProcessingStatus, 2000);
