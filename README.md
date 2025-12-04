# K72 - Google Sheets to GitHub Pages

Static site generator that converts Google Sheets data into a mobile-friendly HTML website deployed via GitHub Pages.

## Architecture

```
Google Sheets → Python Script → Jinja2 Templates → HTML → GitHub Pages
```

The system:
1. Reads data from a Google Sheets spreadsheet using the Google Sheets API
2. Converts the data to HTML using Jinja2 templates
3. Publishes the generated HTML to GitHub Pages via CI/CD
4. Automatically refreshes daily (configurable via GitHub Actions schedule)

## Prerequisites

- Python 3.10+
- [Poetry](https://python-poetry.org/docs/#installation) for dependency management
- Google Cloud service account with Sheets API access
- GitHub repository with Pages enabled

## Setup

### 1. Install Dependencies

```bash
make install
# or
poetry install
```

### 2. Google Sheets API Setup

1. Create a Google Cloud project at [console.cloud.google.com](https://console.cloud.google.com)
2. Enable the Google Sheets API
3. Create a service account and download the credentials JSON file
4. Save the credentials file as `service-account-key.json` in the project root
5. Share your Google Sheets spreadsheet with the service account email

### 3. Configure Environment Variables

```bash
cp .env.sample .env
```

Edit `.env` and set:
- `SPREADSHEET_ID`: The ID from your Google Sheets URL
- `GOOGLE_CREDENTIALS_FILE`: Path to your credentials file (default: `service-account-key.json`)
- `SHEET_NAME`: (Optional) Specific sheet name, defaults to first sheet
- `OUTPUT_DIR`: (Optional) Output directory, defaults to `docs`

### 4. GitHub Secrets Configuration

Add these secrets to your GitHub repository (Settings → Secrets and variables → Actions):

- `GOOGLE_CREDENTIALS`: Contents of your `service-account-key.json` file
- `SPREADSHEET_ID`: Your Google Sheets spreadsheet ID
- `SHEET_NAME`: (Optional) Sheet name to read

### 5. Enable GitHub Pages

1. Go to repository Settings → Pages
2. Set Source to "GitHub Actions"
3. Save

## Usage

### Local Development

Generate the site locally:

```bash
make regen
```

This pulls the latest data from Google Sheets and generates HTML in the `docs/` directory.

### Automated Deployment

The site automatically rebuilds and deploys when:

- Code is pushed to `master` branch
- Scheduled every 2 hours (configurable in `.github/workflows/deploy.yml`)
- Sheet is edited (via Google Apps Script webhook - optional, see setup docs)
- Manually triggered via GitHub Actions

**📘 For automatic rebuilds on sheet edits, see [docs/AUTO_REBUILD_SETUP.md](docs/AUTO_REBUILD_SETUP.md)**

## Project Structure

```
k72/
├── .github/
│   └── workflows/
│       └── deploy.yml          # GitHub Actions workflow
├── docs/                       # Generated HTML (GitHub Pages source)
├── templates/
│   └── index.html.j2           # Jinja2 HTML template
├── generate.py                 # Main generation script
├── .env.sample                 # Environment variables template
├── .gitignore
├── Makefile
├── pyproject.toml              # Poetry configuration
└── README.md
```

## Customization

### Modify the HTML Template

Edit `templates/index.html.j2` to customize the appearance and layout.

### Change Update Frequency

Edit `.github/workflows/deploy.yml` and modify the `schedule` cron expression:

```yaml
schedule:
  - cron: '0 6 * * *'  # Daily at 6 AM UTC
```

### Add Multiple Pages

Create additional templates in `templates/` and modify `generate.py` to generate multiple HTML files.

## Development Commands

```bash
make install    # Install dependencies
make regen      # Regenerate site from Google Sheets
make clean      # Remove generated files
make help       # Show available commands
```

## Troubleshooting

### Authentication Errors

- Verify your service account credentials file is valid
- Ensure the spreadsheet is shared with your service account email
- Check that Google Sheets API is enabled in your Google Cloud project

### Build Failures

- Check GitHub Actions logs for detailed error messages
- Verify all GitHub secrets are properly configured
- Ensure `.env.sample` matches required environment variables

### No Data Displayed

- Verify `SPREADSHEET_ID` is correct
- Check that sheet has data in the first row (headers)
- Confirm sheet permissions allow service account access

## License

MIT
