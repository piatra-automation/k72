/**
 * Google Apps Script to trigger GitHub Pages rebuild on sheet edit
 *
 * Setup Instructions:
 * 1. Open your Google Sheet
 * 2. Extensions → Apps Script
 * 3. Paste this code
 * 4. Set Script Properties:
 *    - GITHUB_TOKEN: Your GitHub Personal Access Token (classic) with repo scope
 *    - GITHUB_OWNER: piatra-automation
 *    - GITHUB_REPO: k72
 * 5. Save and create a trigger:
 *    - Trigger: onEdit
 *    - Event type: On edit
 *    - Failure notification: Daily
 *
 * To set Script Properties:
 * - Click Settings (gear icon) → Script Properties → Add property
 */

// Debounce time in milliseconds (wait this long before triggering)
const DEBOUNCE_MS = 30000; // 30 seconds

// Property key for last trigger time
const LAST_TRIGGER_KEY = 'last_webhook_trigger';

/**
 * Trigger on any edit to the sheet
 */
function onEdit(e) {
  // Get script properties
  const props = PropertiesService.getScriptProperties();
  const githubToken = props.getProperty('GITHUB_TOKEN');
  const githubOwner = props.getProperty('GITHUB_OWNER');
  const githubRepo = props.getProperty('GITHUB_REPO');

  if (!githubToken || !githubOwner || !githubRepo) {
    Logger.log('Missing configuration. Please set GITHUB_TOKEN, GITHUB_OWNER, and GITHUB_REPO in Script Properties.');
    return;
  }

  // Debounce: only trigger if enough time has passed since last trigger
  const lastTrigger = props.getProperty(LAST_TRIGGER_KEY);
  const now = new Date().getTime();

  if (lastTrigger && (now - parseInt(lastTrigger)) < DEBOUNCE_MS) {
    Logger.log('Debounced: too soon since last trigger');
    return;
  }

  // Update last trigger time
  props.setProperty(LAST_TRIGGER_KEY, now.toString());

  // Trigger GitHub Actions workflow via repository_dispatch
  triggerGitHubRebuild(githubToken, githubOwner, githubRepo);
}

/**
 * Trigger GitHub Actions workflow via repository_dispatch API
 */
function triggerGitHubRebuild(token, owner, repo) {
  const url = `https://api.github.com/repos/${owner}/${repo}/dispatches`;

  const payload = {
    event_type: 'sheet-updated',
    client_payload: {
      timestamp: new Date().toISOString(),
      trigger: 'google-sheets-edit'
    }
  };

  const options = {
    method: 'post',
    headers: {
      'Authorization': `Bearer ${token}`,
      'Accept': 'application/vnd.github.v3+json',
      'Content-Type': 'application/json'
    },
    payload: JSON.stringify(payload),
    muteHttpExceptions: true
  };

  try {
    const response = UrlFetchApp.fetch(url, options);
    const statusCode = response.getResponseCode();

    if (statusCode === 204) {
      Logger.log('Successfully triggered GitHub rebuild');
    } else {
      Logger.log(`Failed to trigger rebuild. Status: ${statusCode}, Response: ${response.getContentText()}`);
    }
  } catch (error) {
    Logger.log(`Error triggering GitHub rebuild: ${error}`);
  }
}

/**
 * Manual test function - run this to test the webhook
 */
function testWebhook() {
  const props = PropertiesService.getScriptProperties();
  const githubToken = props.getProperty('GITHUB_TOKEN');
  const githubOwner = props.getProperty('GITHUB_OWNER');
  const githubRepo = props.getProperty('GITHUB_REPO');

  if (!githubToken || !githubOwner || !githubRepo) {
    Logger.log('Missing configuration. Please set GITHUB_TOKEN, GITHUB_OWNER, and GITHUB_REPO in Script Properties.');
    return;
  }

  Logger.log('Testing webhook...');
  triggerGitHubRebuild(githubToken, githubOwner, githubRepo);
  Logger.log('Check GitHub Actions tab to see if workflow was triggered');
}
