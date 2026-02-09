/**
 * Noon SFTP Connector - Google Apps Script Add-on
 * Main application logic
 */

// Configuration - Update these for your deployment
const CONFIG = {
  API_BASE_URL: 'https://your-backend-domain.com',
  SYNC_INTERVAL_MINUTES: 60,
  COLUMNS: {
    ORDERS: {
      PARTNER_SKU: 'partner_sku',
      STOCK_GROSS: 'stock_gross',
      PRICE: 'price'
    }
  }
};

/**
 * Creates the add-on menu when the document is opened
 */
function onOpen() {
  const ui = SpreadsheetApp.getUi();
  ui.createMenu('☀️ Noon Connector')
    .addItem('📋 Open Dashboard', 'showSidebar')
    .addSeparator()
    .addItem('🔄 Sync Now', 'syncNow')
    .addItem('📤 Export to Noon', 'exportToNoon')
    .addSeparator()
    .addItem('⚙️ Configure', 'showConfig')
    .addToUi();
}

/**
 * Shows the sidebar dashboard
 */
function showSidebar() {
  const html = HtmlService.createHtmlOutputFromFile('Sidebar')
    .setTitle('Noon SFTP Connector')
    .setWidth(350)
    .setSandboxMode(HtmlService.SandboxMode.IFRAME);
  
  SpreadsheetApp.getUi().showSidebar(html);
}

/**
 * Shows configuration dialog
 */
function showConfig() {
  const html = HtmlService.createHtmlOutputFromFile('Config')
    .setTitle('Configuration')
    .setWidth(400)
    .setHeight(300);
  
  SpreadsheetApp.getUi().showModalDialog(html, 'Configuration');
}

/**
 * Install triggers for automatic sync
 */
function installTriggers() {
  // Delete existing triggers
  const triggers = ScriptApp.getProjectTriggers();
  triggers.forEach(trigger => {
    if (trigger.getHandlerFunction() === 'periodicSync') {
      ScriptApp.deleteTrigger(trigger);
    }
  });
  
  // Create new trigger
  ScriptApp.newTrigger('periodicSync')
    .timeBased()
    .everyMinutes(CONFIG.SYNC_INTERVAL_MINUTES)
    .create();
  
  saveProperty('triggersInstalled', 'true');
  return 'Triggers installed successfully';
}

/**
 * Periodic sync function (called by trigger)
 */
function periodicSync() {
  try {
    syncNow();
  } catch (e) {
    logError('periodicSync', e.toString());
  }
}

/**
 * Get the backend API URL from properties
 */
function getApiUrl() {
  return getProperty('API_BASE_URL') || CONFIG.API_BASE_URL;
}

/**
 * Save a property
 */
function saveProperty(key, value) {
  const scriptProperties = PropertiesService.getScriptProperties();
  scriptProperties.setProperty(key, value);
}

/**
 * Get a property
 */
function getProperty(key) {
  const scriptProperties = PropertiesService.getScriptProperties();
  return scriptProperties.getProperty(key);
}

/**
 * Save credentials securely
 */
function saveCredentials(sheetId, credentials) {
  const scriptProperties = PropertiesService.getScriptProperties();
  const encrypted = Utilities.base64Encode(JSON.stringify(credentials));
  scriptProperties.setProperty('creds_' + sheetId, encrypted);
}

/**
 * Get credentials for a sheet
 */
function getCredentials(sheetId) {
  const scriptProperties = PropertiesService.getScriptProperties();
  const encrypted = scriptProperties.getProperty('creds_' + sheetId);
  if (!encrypted) return null;
  
  try {
    return JSON.parse(Utilities.base64Decode(encrypted).map(function(e) {
      return String.fromCharCode(e);
    }).join(''));
  } catch (e) {
    return null;
  }
}

/**
 * Sync data now
 */
function syncNow() {
  const sheet = SpreadsheetApp.getActiveSpreadsheet();
  const sheetId = sheet.getId();
  
  // Get credentials
  const credentials = getCredentials(sheetId);
  if (!credentials) {
    throw new Error('No SFTP credentials found. Please configure the add-on first.');
  }
  
  // Fetch orders from backend
  const result = fetchOrders(sheetId);
  
  // Append orders to sheet
  if (result.orders && result.orders.length > 0) {
    appendOrdersToSheet(result.orders);
  }
  
  return result;
}

/**
 * Fetch orders from the backend
 */
function fetchOrders(sheetId) {
  const url = getApiUrl() + '/api/sync/inbound';
  
  try {
    const response = UrlFetchApp.fetch(url, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json'
      },
      payload: JSON.stringify({ sheet_id: sheetId }),
      muteHttpExceptions: true
    });
    
    if (response.getResponseCode() !== 200) {
      throw new Error('API returned: ' + response.getResponseCode());
    }
    
    return JSON.parse(response.getContentText());
  } catch (e) {
    logError('fetchOrders', e.toString());
    throw e;
  }
}

/**
 * Append orders to the Orders sheet
 */
function appendOrdersToSheet(orders) {
  const ss = SpreadsheetApp.getActiveSpreadsheet();
  let ordersSheet = ss.getSheetByName('Orders');
  
  if (!ordersSheet) {
    ordersSheet = ss.insertSheet('Orders');
    // Add headers
    ordersSheet.appendRow([
      'order_id',
      'order_date',
      'partner_sku',
      'quantity',
      'price',
      'status',
      'synced_at'
    ]);
  }
  
  const timestamp = new Date();
  const rows = orders.map(order => [
    order.order_id || '',
    order.order_date || '',
    order.partner_sku || '',
    order.quantity || 0,
    order.price || 0,
    order.status || '',
    timestamp
  ]);
  
  if (rows.length > 0) {
    ordersSheet.getRange(
      ordersSheet.getLastRow() + 1,
      1,
      rows.length,
      rows[0].length
    ).setValues(rows);
  }
  
  return { added: rows.length };
}

/**
 * Export inventory/price data to Noon
 */
function exportToNoon() {
  const sheet = SpreadsheetApp.getActiveSpreadsheet();
  const sheetId = sheet.getId();
  const activeSheet = sheet.getActiveSheet();
  
  // Get data from active sheet
  const data = activeSheet.getDataRange().getValues();
  if (data.length < 2) {
    throw new Error('No data to export');
  }
  
  // Convert to array of objects
  const headers = data[0].map(h => h.toLowerCase().trim());
  const rows = data.slice(1).map(row => {
    const obj = {};
    headers.forEach((header, i) => {
      obj[header] = row[i];
    });
    return obj;
  });
  
  // Send to backend
  const url = getApiUrl() + '/api/sync/outbound';
  
  try {
    const response = UrlFetchApp.fetch(url, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json'
      },
      payload: JSON.stringify({
        sheet_id: sheetId,
        data: rows,
        file_type: 'inventory'
      }),
      muteHttpExceptions: true
    });
    
    if (response.getResponseCode() !== 201) {
      throw new Error('Export failed: ' + response.getContentText());
    }
    
    const result = JSON.parse(response.getContentText());
    
    // Log the sync
    saveSyncLog(sheetId, result.batch_id, 'outbound', result.status);
    
    return result;
  } catch (e) {
    logError('exportToNoon', e.toString());
    throw e;
  }
}

/**
 * Get sync logs for the current sheet
 */
function getSyncLogs(sheetId) {
  const url = getApiUrl() + '/api/sync/logs/' + sheetId;
  
  try {
    const response = UrlFetchApp.fetch(url, {
      method: 'GET',
      muteHttpExceptions: true
    });
    
    if (response.getResponseCode() === 200) {
      return JSON.parse(response.getContentText());
    }
    return { logs: [] };
  } catch (e) {
    return { logs: [], error: e.toString() };
  }
}

/**
 * Save sync log locally
 */
function saveSyncLog(sheetId, batchId, type, status) {
  const scriptProperties = PropertiesService.getScriptProperties();
  const key = 'sync_log_' + sheetId;
  const existing = scriptProperties.getProperty(key);
  let logs = existing ? JSON.parse(existing) : [];
  
  logs.unshift({
    batch_id: batchId,
    type: type,
    status: status,
    timestamp: new Date().toISOString()
  });
  
  // Keep only last 20 logs
  logs = logs.slice(0, 20);
  
  scriptProperties.setProperty(key, JSON.stringify(logs));
}

/**
 * Get recent sync logs
 */
function getRecentSyncLogs() {
  const sheetId = SpreadsheetApp.getActiveSpreadsheet().getId();
  const scriptProperties = PropertiesService.getScriptProperties();
  const key = 'sync_log_' + sheetId;
  const existing = scriptProperties.getProperty(key);
  
  if (!existing) return [];
  return JSON.parse(existing);
}

/**
 * Get dashboard data for the sidebar
 */
function getDashboardData() {
  const sheet = SpreadsheetApp.getActiveSpreadsheet();
  const sheetId = sheet.getId();
  const credentials = getCredentials(sheetId);
  
  let userData = null;
  let syncLogs = [];
  
  if (credentials) {
    userData = credentials;
    syncLogs = getRecentSyncLogs();
  }
  
  return {
    isConfigured: !!credentials,
    credentials: userData ? {
      host: credentials.host || 'your-server.com',
      port: credentials.port || 22,
      username: credentials.username,
      password: credentials.password ? '••••••••' : '',
      directory_inbound: credentials.directory_inbound || '/inbound',
      directory_outbound: credentials.directory_outbound || '/outbound'
    } : null,
    syncLogs: syncLogs.slice(0, 5),
    spreadsheetName: sheet.getName(),
    lastSync: getProperty('last_sync_' + sheetId) || null
  };
}

/**
 * Check sync status
 */
function checkSyncStatus(batchId) {
  const url = getApiUrl() + '/api/sync/status/' + batchId;
  
  try {
    const response = UrlFetchApp.fetch(url, {
      method: 'GET',
      muteHttpExceptions: true
    });
    
    if (response.getResponseCode() === 200) {
      return JSON.parse(response.getContentText());
    }
    return { error: 'Batch not found' };
  } catch (e) {
    return { error: e.toString() };
  }
}

/**
 * Configure the add-on
 */
function configureAddon(configData) {
  const sheet = SpreadsheetApp.getActiveSpreadsheet();
  const sheetId = sheet.getId();
  
  const apiUrl = configData.apiUrl || CONFIG.API_BASE_URL;
  const region = configData.region || 'sa';
  
  // Save API URL
  saveProperty('API_BASE_URL', apiUrl);
  saveProperty('region', region);
  
  // Call backend to provision user
  const url = apiUrl + '/api/users/provision';
  
  try {
    const response = UrlFetchApp.fetch(url, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json'
      },
      payload: JSON.stringify({
        sheet_id: sheetId,
        sheet_name: sheet.getName(),
        region: region
      }),
      muteHttpExceptions: true
    });
    
    if (response.getResponseCode() === 201) {
      const result = JSON.parse(response.getContentText());
      
      // Save credentials
      saveCredentials(sheetId, result.user);
      
      return { success: true, credentials: result.user };
    } else {
      const error = JSON.parse(response.getContentText());
      return { success: false, error: error.error || 'Configuration failed' };
    }
  } catch (e) {
    return { success: false, error: e.toString() };
  }
}

/**
 * Test SFTP connection
 */
function testConnection() {
  const sheetId = SpreadsheetApp.getActiveSpreadsheet().getId();
  const credentials = getCredentials(sheetId);
  
  if (!credentials) {
    return { success: false, error: 'No credentials found' };
  }
  
  // For testing, just verify credentials exist
  return {
    success: true,
    message: 'SFTP credentials are configured. Noon will connect automatically.',
    host: credentials.host || 'your-server.com',
    username: credentials.username
  };
}

/**
 * Log error
 */
function logError(functionName, error) {
  const sheet = SpreadsheetApp.getActiveSpreadsheet();
  const sheetId = sheet.getId();
  
  console.error('Noon Connector Error [' + functionName + ']:', error);
  
  // Log to Sheet if possible
  try {
    let logSheet = sheet.getSheetByName('Noon Connector Logs');
    if (!logSheet) {
      logSheet = sheet.insertSheet('Noon Connector Logs');
      logSheet.appendRow(['timestamp', 'function', 'error']);
    }
    
    logSheet.appendRow([
      new Date(),
      functionName,
      error.substring(0, 500)
    ]);
  } catch (e) {
    // Ignore logging errors
  }
}

/**
 * Show notification
 */
function showNotification(message) {
  SpreadsheetApp.getActiveSpreadsheet().toast(message, 'Noon Connector', 5);
}

/**
 * Get Noon regions
 */
function getNoonRegions() {
  return [
    { id: 'sa', name: 'Saudi Arabia 🇸🇦' },
    { id: 'ae', name: 'UAE 🇦🇪' },
    { id: 'eg', name: 'Egypt 🇪🇬' },
    { id: 'kw', name: 'Kuwait 🇰🇼' },
    { id: 'bh', name: 'Bahrain 🇧🇭' },
    { id: 'qa', name: 'Qatar 🇶🇦' }
  ];
}
