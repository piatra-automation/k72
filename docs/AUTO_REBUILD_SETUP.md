# Automatic Rebuild Setup

This document explains how to set up automatic rebuilding when Google Sheets data changes.

## Current Setup

The GitHub Actions workflow (`.github/workflows/deploy.yml`) already supports:
- ✅ **Scheduled rebuilds**: Every 2 hours
- ✅ **Manual trigger**: Via GitHub Actions UI
- ✅ **Push to main**: Rebuilds on code changes
- ✅ **Webhook trigger**: Via repository_dispatch event

## Strategy Comparison

| Strategy | Update Speed | Complexity | Cost | Notes |
|----------|--------------|------------|------|-------|
| Scheduled (current) | 2 hours | Low | Free | Already configured |
| Google Apps Script Webhook | Real-time (30s debounce) | Medium | Free | Recommended for real-time |
| Manual trigger | Instant | Low | Free | Via GitHub Actions UI |
| Google Cloud Pub/Sub | Real-time | High | Paid | Overkill for this use case |

## Option 1: Scheduled Updates (Current)

**Already configured!** Rebuilds every 2 hours automatically.

**To change frequency:**
1. Edit `.github/workflows/deploy.yml`
2. Change cron expression in `schedule` section
3. Commit and push

**Common cron schedules:**
- Every hour: `0 * * * *`
- Every 2 hours: `0 */2 * * *`
- Every 15 minutes: `*/15 * * * *`
- Every 30 minutes: `*/30 * * * *`
- Daily at 6 AM: `0 6 * * *`

**Pros:**
- Simple, no setup needed
- Reliable
- No external dependencies

**Cons:**
- Delay between sheet edit and site update
- Uses GitHub Actions minutes even if no changes

## Option 2: Real-Time Webhook (Recommended)

Trigger rebuild immediately when sheet is edited.

### Setup Steps

#### 1. Create GitHub Personal Access Token

1. Go to https://github.com/settings/tokens
2. Click "Generate new token" → "Generate new token (classic)"
3. Name: `K72 Sheets Webhook`
4. Expiration: No expiration (or set custom)
5. Scopes: Check `repo` (full control of private repositories)
6. Click "Generate token"
7. **Copy the token** (you won't see it again)

#### 2. Add Apps Script to Google Sheet

1. Open your Google Sheet
2. Click **Extensions** → **Apps Script**
3. Delete the default code
4. Copy/paste code from `docs/google-apps-script-webhook.js`
5. Click **Save** (💾 icon)
6. Name the project: "K72 Webhook Trigger"

#### 3. Configure Script Properties

1. In Apps Script editor, click **⚙️ Settings** (left sidebar)
2. Scroll to **Script Properties**
3. Click **Add script property** and add these three:

   | Property | Value |
   |----------|-------|
   | `GITHUB_TOKEN` | (paste your GitHub token) |
   | `GITHUB_OWNER` | `piatra-automation` |
   | `GITHUB_REPO` | `k72` |

4. Click **Save script properties**

#### 4. Test the Webhook

1. In Apps Script editor, select `testWebhook` function from dropdown
2. Click **Run** (▶️ button)
3. First run will ask for permissions:
   - Click **Review Permissions**
   - Select your Google account
   - Click **Advanced** → **Go to K72 Webhook Trigger (unsafe)**
   - Click **Allow**
4. Check **Execution log** (bottom) - should say "Successfully triggered GitHub rebuild"
5. Go to your GitHub repo → **Actions** tab
6. You should see a workflow run triggered by `repository_dispatch`

#### 5. Create Trigger for Auto-Rebuild

1. In Apps Script editor, click **⏰ Triggers** (left sidebar, clock icon)
2. Click **+ Add Trigger** (bottom right)
3. Configure:
   - Choose function: `onEdit`
   - Deployment: `Head`
   - Event source: `From spreadsheet`
   - Event type: `On edit`
   - Failure notification: `Notify me daily`
4. Click **Save**
5. Grant permissions if asked

#### 6. Test End-to-End

1. Edit any cell in your Google Sheet
2. Wait 30 seconds (debounce period)
3. Check GitHub Actions - should see new workflow run
4. Wait ~2-3 minutes for deployment
5. Visit your GitHub Pages site - should see updated data

### Troubleshooting

**Webhook not triggering:**
- Check Apps Script execution log (Apps Script → Executions)
- Verify script properties are set correctly
- Check GitHub token hasn't expired
- Ensure trigger is installed (Triggers sidebar)

**Too many triggers:**
- Debounce is set to 30 seconds
- Multiple edits within 30s only trigger once
- Adjust `DEBOUNCE_MS` in script if needed

**Trigger fails:**
- Check Execution log for error messages
- Verify GitHub token has `repo` scope
- Check rate limits (GitHub API allows 5000 requests/hour)

## Option 3: Manual Trigger

**Immediate rebuild without waiting for schedule:**

1. Go to your GitHub repo
2. Click **Actions** tab
3. Click **Deploy to GitHub Pages** workflow (left sidebar)
4. Click **Run workflow** (right side)
5. Select branch: `master`
6. Click **Run workflow**

**Useful for:**
- Testing changes immediately
- One-off updates outside schedule
- Debugging deployment issues

## Monitoring

**View rebuild history:**
- GitHub repo → Actions tab
- Filter by workflow: "Deploy to GitHub Pages"
- See all runs, logs, and deployment status

**Check deployment status:**
- Settings → Pages
- Shows latest deployment time and URL
- Click "View deployment" to see live site

## Best Practice Recommendation

**Use both strategies:**
1. ✅ Enable real-time webhook for instant updates during active editing
2. ✅ Keep scheduled rebuild (every 2 hours) as backup
3. ✅ Manual trigger available for emergencies

This provides:
- Instant updates when editing sheets (webhook)
- Automatic recovery if webhook fails (scheduled)
- Manual override when needed (workflow_dispatch)

## Security Notes

- **GitHub Token**: Keep secure, never commit to repo
- **Apps Script**: Only you can access script properties
- **Repository**: Private or public, webhook works for both
- **Token Scope**: Only needs `repo` scope, no admin access
- **Rotation**: Rotate token periodically for security

## Cost

All strategies are **FREE**:
- GitHub Actions: 2,000 minutes/month free (Linux)
- Apps Script: Free tier sufficient for webhooks
- GitHub Pages: Free for public repos

**Estimated usage:**
- Scheduled (2 hours): ~360 runs/month, ~360 minutes
- Webhook: Variable, ~1 minute per rebuild
- Well within free tier limits
