/**
 * Noon SFTP Connector - Sidebar JavaScript
 * Handles UI interactions and API calls
 */

// Global state
let credentialsVisible = false;
let dashboardData = null;

/**
 * Initialize the sidebar
 */
$(document).ready(function() {
  loadDashboard();
});

/**
 * Load dashboard data
 */
function loadDashboard() {
  showLoading(true);
  
  google.script.run
    .withSuccessHandler(function(data) {
      showLoading(false);
      dashboardData = data;
      renderDashboard(data);
    })
    .withFailureHandler(function(error) {
      showLoading(false);
      showToast('Error: ' + error);
    })
    .getDashboardData();
}

/**
 * Render dashboard based on data
 */
function renderDashboard(data) {
  if (data.isConfigured) {
    $('#not-configured').addClass('hidden');
    $('#configured').removeClass('hidden');
    
    // Update credentials display
    if (data.credentials) {
      $('#sftp-host').text(data.credentials.host);
      $('#sftp-username').text(data.credentials.username);
      $('#sftp-password').text(data.credentials.password);
      $('#sftp-inbound').text(data.credentials.directory_inbound);
      $('#sftp-outbound').text(data.credentials.directory_outbound);
    }
    
    // Update last sync
    if (data.lastSync) {
      $('#last-sync').text(formatTimeAgo(data.lastSync));
    }
    
    // Render activity logs
    renderActivityLogs(data.syncLogs);
    
  } else {
    $('#not-configured').removeClass('hidden');
    $('#configured').addClass('hidden');
  }
}

/**
 * Render activity logs
 */
function renderActivityLogs(logs) {
  const container = $('#activity-list');
  
  if (!logs || logs.length === 0) {
    container.html('<p class="empty-state">No recent activity</p>');
    return;
  }
  
  let html = '';
  logs.forEach(function(log) {
    const statusClass = log.status === 'completed' ? 'badge-success' : 
                        log.status === 'failed' ? 'badge-danger' : 'badge-warning';
    
    const typeIcon = log.type === 'outbound' ? 'upload' : 'download';
    
    html += '<div class="activity-item">';
    html += '<span class="material-icons activity-icon">' + typeIcon + '</span>';
    html += '<div class="activity-info">';
    html += '<span class="activity-type">' + (log.type === 'outbound' ? 'Export' : 'Import') + '</span>';
    html += '<span class="activity-time">' + formatTimeAgo(log.timestamp) + '</span>';
    html += '</div>';
    html += '<span class="badge ' + statusClass + '">' + log.status + '</span>';
    html += '</div>';
  });
  
  container.html(html);
}

/**
 * Show configuration dialog
 */
function showConfig() {
  google.script.run
    .withSuccessHandler(function(regions) {
      showConfigDialog(regions);
    })
    .withFailureHandler(function(error) {
      showToast('Error: ' + error);
    })
    .getNoonRegions();
}

/**
 * Show configuration dialog
 */
function showConfigDialog(regions) {
  const dialogHtml = `
    <div class="config-dialog">
      <div class="form-group">
        <label>Backend API URL</label>
        <input type="text" id="config-api-url" placeholder="https://your-server.com" />
      </div>
      <div class="form-group">
        <label>Noon Region</label>
        <select id="config-region">
          ${regions.map(function(r) {
            return '<option value="' + r.id + '">' + r.name + '</option>';
          }).join('')}
        </select>
      </div>
      <div class="form-actions">
        <button class="btn btn-secondary" onclick="closeConfig()">Cancel</button>
        <button class="btn btn-primary" onclick="saveConfig()">Configure</button>
      </div>
    </div>
  `;
  
  const dialog = $('<div class="dialog-overlay"></div>');
  dialog.html(dialogHtml);
  $('body').append(dialog);
  
  // Pre-fill current API URL
  if (dashboardData && dashboardData.credentials && dashboardData.credentials.host) {
    // Extract API URL from host
  }
}

/**
 * Save configuration
 */
function saveConfig() {
  const apiUrl = $('#config-api-url').val().trim();
  const region = $('#config-region').val();
  
  if (!apiUrl) {
    showToast('Please enter API URL');
    return;
  }
  
  showLoading(true);
  
  google.script.run
    .withSuccessHandler(function(result) {
      showLoading(false);
      closeConfig();
      
      if (result.success) {
        showToast('Configuration saved successfully!');
        loadDashboard();
      } else {
        showToast('Error: ' + result.error);
      }
    })
    .withFailureHandler(function(error) {
      showLoading(false);
      showToast('Error: ' + error);
    })
    .configureAddon({
      apiUrl: apiUrl,
      region: region
    });
}

/**
 * Close configuration dialog
 */
function closeConfig() {
  $('.dialog-overlay').remove();
}

/**
 * Toggle credentials visibility
 */
function toggleCredentials() {
  credentialsVisible = !credentialsVisible;
  
  const passwordEl = $('#sftp-password');
  const iconEl = $('#toggle-icon');
  
  if (credentialsVisible) {
    passwordEl.removeClass('masked');
    iconEl.text('visibility_off');
  } else {
    passwordEl.addClass('masked');
    iconEl.text('visibility');
  }
}

/**
 * Copy credentials to clipboard
 */
function copyCredentials() {
  const credentials = {
    host: $('#sftp-host').text(),
    port: 22,
    username: $('#sftp-username').text(),
    password: $('#sftp-password').text(),
    inbound: $('#sftp-inbound').text(),
    outbound: $('#sftp-outbound').text()
  };
  
  const text = `Host: ${credentials.host}
Port: ${credentials.port}
Username: ${credentials.username}
Password: ${credentials.password}
Inbound: ${credentials.inbound}
Outbound: ${credentials.outbound}`;
  
  navigator.clipboard.writeText(text).then(function() {
    showToast('Credentials copied to clipboard!');
  }).catch(function() {
    showToast('Failed to copy');
  });
}

/**
 * Test connection
 */
function testConnection() {
  showLoading(true);
  
  google.script.run
    .withSuccessHandler(function(result) {
      showLoading(false);
      
      if (result.success) {
        showToast('Connection successful! Noon can now connect to your SFTP folder.');
      } else {
        showToast('Error: ' + result.error);
      }
    })
    .withFailureHandler(function(error) {
      showLoading(false);
      showToast('Error: ' + error);
    })
    .testConnection();
}

/**
 * Sync now - fetch orders from Noon
 */
function syncNow() {
  showLoading(true, 'Fetching orders from Noon...');
  
  google.script.run
    .withSuccessHandler(function(result) {
      showLoading(false);
      
      if (result.success) {
        let message = 'Fetched ' + (result.orders_fetched || 0) + ' orders';
        if (result.files_processed) {
          message += ' from ' + result.files_processed + ' files';
        }
        showToast(message);
        loadDashboard();
      } else {
        showToast('Sync failed: ' + (result.error || 'Unknown error'));
      }
    })
    .withFailureHandler(function(error) {
      showLoading(false);
      showToast('Error: ' + error);
    })
    .syncNow();
}

/**
 * Export data to Noon
 */
function exportToNoon() {
  showLoading(true, 'Exporting to Noon...');
  
  google.script.run
    .withSuccessHandler(function(result) {
      showLoading(false);
      
      if (result.success) {
        showToast('Exported ' + result.record_count + ' items. Noon will process shortly.');
        loadDashboard();
      } else {
        showToast('Export failed: ' + (result.error || 'Unknown error'));
      }
    })
    .withFailureHandler(function(error) {
      showLoading(false);
      showToast('Error: ' + error);
    })
    .exportToNoon();
}

/**
 * Open logs sheet
 */
function openLogsSheet() {
  google.script.run.openLogsSheet();
}

/**
 * Uninstall / Disconnect
 */
function uninstall() {
  if (confirm('Are you sure you want to disconnect? This will deactivate your SFTP credentials.')) {
    showLoading(true);
    
    google.script.run
      .withSuccessHandler(function() {
        showLoading(false);
        showToast('Disconnected successfully');
        loadDashboard();
      })
      .withFailureHandler(function(error) {
        showLoading(false);
        showToast('Error: ' + error);
      })
      .disconnectAddon();
  }
}

/**
 * Show loading overlay
 */
function showLoading(show, message) {
  const loading = $('#loading');
  
  if (show) {
    loading.removeClass('hidden');
    if (message) {
      loading.find('p').text(message);
    }
  } else {
    loading.addClass('hidden');
  }
}

/**
 * Show toast notification
 */
function showToast(message) {
  const toast = $('#toast');
  const messageEl = $('#toast-message');
  
  messageEl.text(message);
  toast.removeClass('hidden');
  
  setTimeout(function() {
    toast.addClass('hidden');
  }, 3000);
}

/**
 * Format time ago
 */
function formatTimeAgo(timestamp) {
  const date = new Date(timestamp);
  const now = new Date();
  const diff = Math.floor((now - date) / 1000);
  
  if (diff < 60) return 'Just now';
  if (diff < 3600) return Math.floor(diff / 60) + ' min ago';
  if (diff < 86400) return Math.floor(diff / 3600) + ' hours ago';
  return date.toLocaleDateString();
}
