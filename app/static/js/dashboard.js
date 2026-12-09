// dashboard.js - Handles dashboard functionality for Road Accident Detection System

let currentPage = 1;
let totalPages = 1;
let eventSource = null;

// Initialize when page loads
document.addEventListener('DOMContentLoaded', function() {
    loadIncidents();
    loadStats();
    loadAlerts();
    connectSSE();
});

// Load incidents from API
async function loadIncidents(page = 1) {
    const statusFilter = document.getElementById('statusFilter').value;
    const sortBy = document.getElementById('sortBy').value;
    
    let url = `/api/incidents?page=${page}&limit=10&sort_by=${sortBy}`;
    if (statusFilter) {
        url += `&status=${statusFilter}`;
    }

    try {
        const response = await fetch(url);
        const data = await response.json();

        currentPage = data.page;
        totalPages = data.pages;

        displayIncidents(data.incidents);
        displayPagination(data.total, data.page, data.limit);

    } catch (error) {
        console.error('Error loading incidents:', error);
        showErrorMessage('Failed to load incidents');
    }
}

// Display incidents in table
function displayIncidents(incidents) {
    const tbody = document.getElementById('incidentTableBody');
    tbody.innerHTML = '';

    if (incidents.length === 0) {
        tbody.innerHTML = '<tr><td colspan="6" style="text-align: center; padding: 2rem;">No incidents found</td></tr>';
        return;
    }

    incidents.forEach(incident => {
        const row = document.createElement('tr');
        
        // Format timestamp
        const timestamp = new Date(incident.timestamp).toLocaleString();
        
        // Confidence badge
        const confidenceClass = getConfidenceClass(incident.confidence_score);
        const confidenceBadge = `<span class="confidence-badge ${confidenceClass}">${(incident.confidence_score * 100).toFixed(1)}%</span>`;
        
        // Status badge
        const statusBadge = `<span class="status-badge status-${incident.status}">${incident.status}</span>`;
        
        row.innerHTML = `
            <td>${timestamp}</td>
            <td>${incident.source_file}</td>
            <td>${incident.media_type}</td>
            <td>${confidenceBadge}</td>
            <td>${statusBadge}</td>
            <td>
                <button class="btn btn-primary btn-sm" onclick="viewIncident('${incident.id}')">View</button>
            </td>
        `;
        
        tbody.appendChild(row);
    });
}

// Get confidence class for badge
function getConfidenceClass(confidence) {
    if (confidence >= 0.8) return 'confidence-high';
    if (confidence >= 0.6) return 'confidence-medium';
    return 'confidence-low';
}

// Display pagination
function displayPagination(total, page, limit) {
    const pagination = document.getElementById('pagination');
    totalPages = Math.ceil(total / limit);
    
    let html = '';
    
    // Previous button
    html += `<button onclick="loadIncidents(${page - 1})" ${page <= 1 ? 'disabled' : ''}>Previous</button>`;
    
    // Page info
    html += `<span class="page-info">Page ${page} of ${totalPages}</span>`;
    
    // Next button
    html += `<button onclick="loadIncidents(${page + 1})" ${page >= totalPages ? 'disabled' : ''}>Next</button>`;
    
    pagination.innerHTML = html;
}

// View incident details
async function viewIncident(incidentId) {
    try {
        const response = await fetch(`/api/incidents/${incidentId}`);
        const data = await response.json();
        
        displayIncidentDetail(data);
        document.getElementById('incidentModal').classList.add('show');
        
    } catch (error) {
        console.error('Error loading incident detail:', error);
        showErrorMessage('Failed to load incident details');
    }
}

// Display incident detail in modal
function displayIncidentDetail(data) {
    const incident = data.incident;
    const detections = data.detections;
    
    let html = `
        <div class="incident-detail">
            <h3>Incident Information</h3>
            <p><strong>ID:</strong> ${incident.id}</p>
            <p><strong>Timestamp:</strong> ${new Date(incident.timestamp).toLocaleString()}</p>
            <p><strong>Source File:</strong> ${incident.source_file}</p>
            <p><strong>Media Type:</strong> ${incident.media_type}</p>
            <p><strong>Confidence:</strong> ${(incident.confidence_score * 100).toFixed(1)}%</p>
            <p><strong>Status:</strong> ${incident.status}</p>
            <p><strong>Model Version:</strong> ${incident.model_version || 'N/A'}</p>
    `;
    
    // Annotated media
    if (incident.annotated_media_path) {
        html += `
            <div class="media-container">
                <img src="/media/processed/${incident.annotated_media_path.split('/').pop()}" 
                     alt="Annotated detection" 
                     style="max-width: 100%; border-radius: 0.5rem;">
            </div>
        `;
    }
    
    // Detections
    if (detections && detections.length > 0) {
        html += '<h3>Detections</h3><ul>';
        detections.forEach(det => {
            html += `<li>${det.class_label}: ${(det.confidence * 100).toFixed(1)}% confidence</li>`;
        });
        html += '</ul>';
    }
    
    html += '</div>';
    
    document.getElementById('incidentDetail').innerHTML = html;
}

// Close modal
function closeModal() {
    document.getElementById('incidentModal').classList.remove('show');
}

// Load statistics
async function loadStats() {
    try {
        const response = await fetch('/api/incidents/stats/summary');
        const stats = await response.json();
        
        document.getElementById('totalIncidents').textContent = stats.total_incidents;
        document.getElementById('pendingCount').textContent = stats.by_status.pending || 0;
        document.getElementById('confirmedCount').textContent = stats.by_status.confirmed || 0;
        document.getElementById('avgConfidence').textContent = `${(stats.average_confidence * 100).toFixed(1)}%`;
        
    } catch (error) {
        console.error('Error loading stats:', error);
    }
}

// Load alerts
async function loadAlerts() {
    try {
        const response = await fetch('/api/alerts?limit=10&unread_only=true');
        const data = await response.json();
        
        displayAlerts(data.alerts);
        updateAlertCount(data.alerts.length);
        
    } catch (error) {
        console.error('Error loading alerts:', error);
    }
}

// Display alerts in panel
function displayAlerts(alerts) {
    const alertList = document.getElementById('alertList');
    alertList.innerHTML = '';
    
    if (alerts.length === 0) {
        alertList.innerHTML = '<div style="padding: 1rem; text-align: center; color: #64748b;">No new alerts</div>';
        return;
    }
    
    alerts.forEach(alert => {
        const alertItem = document.createElement('div');
        alertItem.className = `alert-item ${alert.is_read ? '' : 'unread'}`;
        alertItem.onclick = () => viewIncident(alert.incident_id);
        
        alertItem.innerHTML = `
            <div class="alert-item-title">New Incident Detected</div>
            <div class="alert-item-detail">
                Confidence: ${(alert.incident.confidence_score * 100).toFixed(1)}%<br>
                ${new Date(alert.created_at).toLocaleString()}
            </div>
        `;
        
        alertList.appendChild(alertItem);
    });
}

// Update alert count badge
function updateAlertCount(count) {
    const badge = document.getElementById('alertCount');
    badge.textContent = count;
    badge.style.display = count > 0 ? 'inline' : 'none';
}

// Toggle alert panel
function toggleAlertPanel() {
    const panel = document.getElementById('alertPanel');
    panel.classList.toggle('show');
}

// Mark all alerts as read
async function markAllRead() {
    try {
        await fetch('/api/alerts/mark-all-read', { method: 'POST' });
        loadAlerts();
    } catch (error) {
        console.error('Error marking alerts as read:', error);
    }
}

// Connect to SSE for real-time alerts
function connectSSE() {
    if (eventSource) {
        eventSource.close();
    }
    
    eventSource = new EventSource('/api/sse/alerts');
    
    eventSource.addEventListener('new_alert', (event) => {
        const data = JSON.parse(event.data);
        console.log('New alert:', data);
        
        // Reload alerts and stats
        loadAlerts();
        loadStats();
        
        // Show notification
        showNotification('New incident detected!', `Confidence: ${(data.confidence * 100).toFixed(1)}%`);
    });
    
    eventSource.addEventListener('alert_read', () => {
        loadAlerts();
    });
    
    eventSource.onerror = (error) => {
        console.error('SSE error:', error);
        // Reconnect after 5 seconds
        setTimeout(connectSSE, 5000);
    };
}

// Show notification
function showNotification(title, message) {
    // Create notification element
    const notification = document.createElement('div');
    notification.className = 'alert alert-info';
    notification.style.cssText = 'position: fixed; top: 100px; right: 20px; z-index: 3000; min-width: 300px;';
    notification.innerHTML = `<strong>${title}</strong><br>${message}`;
    
    document.body.appendChild(notification);
    
    // Remove after 5 seconds
    setTimeout(() => {
        notification.remove();
    }, 5000);
}

// Show error message
function showErrorMessage(message) {
    showAlert('error', message);
}

// Show alert
function showAlert(type, message) {
    const alertDiv = document.createElement('div');
    alertDiv.className = `alert alert-${type}`;
    alertDiv.style.cssText = 'position: fixed; top: 20px; right: 20px; z-index: 3000;';
    alertDiv.textContent = message;
    
    document.body.appendChild(alertDiv);
    
    setTimeout(() => {
        alertDiv.remove();
    }, 5000);
}

// Close modal on outside click
window.onclick = function(event) {
    const modal = document.getElementById('incidentModal');
    if (event.target === modal) {
        closeModal();
    }
}
