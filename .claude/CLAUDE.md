# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Information

- **Project Name**: k72
- **Client**: Ashley Knight (asheknight@gmail.com)
- **Status**: Active
- **Repository**: git@github.com:piatra-automation/k72.git
- **Main Branch**: master

## PIATRA Integration

This project uses PIATRA for client/project tracking. Configuration is stored in `.claude/piatra.json`.

## Architecture

This is a Google Sheets to static website generator deployed via GitHub Pages.

### Data Flow

1. Python script reads Google Sheets using credentials from `.env` file
2. Sheet data is converted to HTML via Python/Jinja templates
3. Generated HTML is published to the repository
4. GitHub Actions builds and deploys to GitHub Pages
5. Static site is served as mobile-friendly website

### Technology Stack

- **Language**: Python 3.10+
- **Dependency Management**: Poetry
- **Frontend**: Bootstrap 5 (responsive, mobile-first)
- **Templating**: Jinja2 with Markdown support
- **Deployment**: GitHub Pages via GitHub Actions
- **Credentials**: `.env` file (not committed) containing Google Sheets API keys and IDs
- **Dependencies**: gspread, google-auth, jinja2, python-dotenv, markdown

### Project Structure

```
k72/
├── generate.py              # Main script with sheet structure extraction
├── templates/
│   └── index.html.j2        # Bootstrap 5 responsive template
├── static/
│   └── images/
│       ├── pac.webp         # Background image
│       ├── logo.webp        # K72 logo (navbar + mobile hero)
│       └── cards/           # Card background images (card-01.png to card-10.png)
├── cache/                   # Cached Google Sheets data (gitignored)
│   └── sheets_data.json     # JSON cache of last fetch
├── docs/                    # Generated HTML output (includes copied static/)
├── .env.sample             # Environment variables template
├── Makefile                # Build commands
└── .github/workflows/
    └── deploy.yml          # GitHub Actions CI/CD
```

### Google Sheets Structure Conventions

All sheets follow this layout:
- Column A: Blank (formatting spacer)
- Row 1: Blank (formatting spacer)
- Cell B2: Sheet title (surrounded by ~ characters)
- Rows 3-5: Blank rows
- Row 6+: Data begins

**Sheet Naming:**
- Sheets starting with underscore (`_NAME`) are ignored and not processed
- Multi-part sheets use pattern `NAME_1`, `NAME_2`, etc. and are combined into single page `NAME`
  - All parts must be standard table sheets with data starting at row 6
  - Title and colors taken from first part (NAME_1)
  - Each part rendered as separate table on the combined page
  - Useful for splitting complex pages into easier-to-parse sections

**Note Tags:**
- Cells starting with `INFO:` are extracted and displayed at top of page in blue info box
- Cells starting with `WARN:` are extracted and displayed at top of page in yellow warning box
- Cells starting with `NOTE:` are extracted and displayed at bottom of page in notes section
- Rows containing note-tagged cells are removed from table data
- Multiple notes of same type are combined and displayed together
- Works in all sheet types: table, dual_table, multi_table

**Sheet Types:**
- **WELCOME**: Skipped, custom landing page generated instead (also used for color theming)
- **INTRO**: Markdown content rendered from cells
- **SHELL** (case-insensitive): Custom dual-table layout with special parsing
  - **SHELL SCHEDULE**: Weekly schedule with dates and badges
    - Row 6: Table titles
    - Row 8: Weekday headers (Monday-Sunday)
    - Row 34 (B34): Optional NOTE displayed before first week
    - Repeating pattern: Week title row, dates row, badge rows (multiple), blank separator
    - Badges displayed as list items under each date
    - Mobile: Tables centered with horizontal scroll, overflow on both sides
  - **CONVOY SCHEDULE**: Player assignments by group
    - 6 groups (G1-G6) with 3 players each (A, B, C)
    - Includes NOTE section and RESEARCH PLAN list
    - Mobile: Centered with horizontal scroll
- **Dual-table sheets** (LDRS, FORT, LICH): Two side-by-side tables separated by blank column
  - Row 5 (index 5): Table titles for both tables
  - Row 7 (index 7): Column headers for each table
  - Row 8+ (index 8+): Data rows
  - Blank column separates the two tables
  - Mobile: Tables stack vertically with horizontal scroll, centered with overflow on both sides
- **Table sheets**: Tabular data with optional notes section at bottom

### Smart Template System

The `generate.py` script extracts structured data from each sheet:
- Detects sheet type (markdown vs table)
- Extracts title from B2 along with background and text color styling
- Extracts sheet background color from A1 for content area theming
- Skips blank formatting rows/columns
- Preserves all cell formatting (colors, fonts, bold, italic, merged cells)
- Separates table data from notes sections

Generated site features:
- **Logo integration**:
  - Uses `logo_b.png` for both desktop and mobile
  - Desktop/tablet: Logo positioned fixed in top-left corner (96px height, 0.25rem padding, outside navbar)
    - Navbar text offset to avoid logo overlap
    - Reduced navbar padding (0.25rem vertical) for compact appearance
  - Mobile: Logo hidden from fixed position, shown hero-style on HOME page (200px max width)
- **HOME page**: Card-based navigation with background images
  - Cards fixed at 183×288px (matching card image dimensions)
  - Cards use images from `static/images/cards/card-01.png` through `card-10.png`
  - Cycles through images if more than 10 sheets
  - 12px rounded borders with golden glow effect on hover (#fbbb07)
  - Title styled with WELCOME sheet colors: #fabb04 text with #0b5394 diffused shadow
  - Subtitle removed for cleaner card display
- **Navigation**:
  - Dropdown menu (background #8d7cc3, text #fbbb07)
  - Desktop: Arrow keys (←/→) navigate between sheets
  - Mobile: Swipe navigation disabled to allow horizontal scrolling of wide tables
  - Sheet names used in dropdown, titles in navbar
- Mobile-responsive Bootstrap layout with Oswald font
- Background image (pac.webp) with semi-transparent overlay (42.5% opacity)
- **Automatic theming**: Colors extracted from WELCOME sheet and individual sheets
  - Primary color from darker background colors
  - Sheet content background: #8d7cc3 (overridden by A1 cell color if present)
  - Sheet content has zero padding for edge-to-edge content
  - Sheet titles dynamically styled:
    - Colors extracted from B2 cell if present
    - Falls back to first table row header colors if B2 has no colors
    - Each sheet displays unique colors from its own data
  - Desktop: Navbar shows "K72 Realm - [Title]"
  - Mobile: Sheet titles hidden in content, navbar shows just "[Title]" to save space
- Markdown rendering for content sheets
- Formatted tables with preserved styling
  - **Automatic blank column removal**: Empty columns filtered out
- Sticky navbar with current sheet indicator and responsive title display
- Static files (images, etc.) automatically copied to docs/ during generation

## Development Commands

### Build and Generate

```bash
# Fetch from Google Sheets and regenerate (updates cache)
make regen

# Regenerate using cached data (faster, no API calls)
make regen-cache

# Direct invocation with cache flag
poetry run python generate.py --cache
```

**Caching System:**
- First run with `make regen` fetches from Google Sheets and saves to `cache/sheets_data.json`
- Subsequent runs with `make regen-cache` use cached data (faster, no API quota usage)
- Cache automatically falls back to fetching if invalid or missing
- Cache verifies spreadsheet ID matches
- Use `make clean-cache` to remove cached data

### Poetry Commands

```bash
# Install dependencies
poetry install

# Add a dependency
poetry add <package>

# Run Python script in poetry environment
poetry run python <script.py>
```

### Cleaning

```bash
# Remove generated HTML files
make clean

# Remove cached Google Sheets data
make clean-cache
```

## Configuration

### Required Environment Variables

Create a `.env` file (use `.env.sample` as template) with:

- Google Sheets API credentials
- Spreadsheet ID
- Other configuration values

The `.env` file is gitignored and must never be committed.
