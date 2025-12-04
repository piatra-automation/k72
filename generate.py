#!/usr/bin/env python3
"""
Google Sheets to Static Site Generator
Reads data from Google Sheets and generates HTML using Jinja2 templates
"""

import os
import sys
import argparse
import json
from pathlib import Path
from dotenv import load_dotenv
import gspread
from google.oauth2.service_account import Credentials
from jinja2 import Environment, FileSystemLoader
import markdown
import re
import shutil


CACHE_DIR = Path("cache")
CACHE_FILE = CACHE_DIR / "sheets_data.json"


def save_cache(data, spreadsheet_id):
    """Save fetched sheets data to cache"""
    CACHE_DIR.mkdir(exist_ok=True)

    cache_data = {
        'spreadsheet_id': spreadsheet_id,
        'data': data
    }

    with open(CACHE_FILE, 'w', encoding='utf-8') as f:
        json.dump(cache_data, f, indent=2)

    print(f"✓ Saved data to cache: {CACHE_FILE}")


def load_cache(spreadsheet_id):
    """Load sheets data from cache"""
    if not CACHE_FILE.exists():
        print("✗ No cache file found")
        return None

    with open(CACHE_FILE, 'r', encoding='utf-8') as f:
        cache_data = json.load(f)

    # Verify cache is for the same spreadsheet
    if cache_data.get('spreadsheet_id') != spreadsheet_id:
        print("✗ Cache is for a different spreadsheet")
        return None

    print(f"✓ Loaded data from cache: {CACHE_FILE}")
    return cache_data.get('data')


def get_google_sheets_client():
    """Initialize and return Google Sheets client"""
    creds_file = os.getenv("GOOGLE_CREDENTIALS_FILE", "service-account-key.json")

    # Define the required scopes
    scopes = [
        "https://www.googleapis.com/auth/spreadsheets.readonly",
        "https://www.googleapis.com/auth/drive.readonly"
    ]

    # Load credentials
    credentials = Credentials.from_service_account_file(creds_file, scopes=scopes)

    # Create and return the client
    return gspread.authorize(credentials)


def rgb_to_hex(color_obj):
    """Convert Google Sheets color object to hex"""
    # Empty dict or None means no color specified
    if not color_obj or len(color_obj) == 0:
        return None

    # Google Sheets stores colors as 0.0-1.0 floats
    r = int(color_obj.get('red', 1.0) * 255)
    g = int(color_obj.get('green', 1.0) * 255)
    b = int(color_obj.get('blue', 1.0) * 255)

    # Return hex color
    return f'#{r:02x}{g:02x}{b:02x}'


def extract_theme_colors(sheets):
    """Extract color palette from WELCOME sheet for site theming"""
    welcome_sheet = None
    for sheet in sheets:
        if sheet['name'].upper() == 'WELCOME':
            welcome_sheet = sheet
            break

    if not welcome_sheet:
        return {
            'primary': '#0d6efd',
            'backgrounds': ['#ffffff'],
            'text_colors': ['#000000']
        }

    bg_colors = set()
    text_colors = set()

    # Collect unique colors from WELCOME sheet
    for row in welcome_sheet['cells']:
        for cell in row:
            if cell.get('bg_color'):
                bg_colors.add(cell['bg_color'])
            if cell.get('text_color'):
                text_colors.add(cell['text_color'])

    # Remove white/default colors
    bg_colors.discard('#ffffff')
    bg_colors.discard(None)
    text_colors.discard(None)

    bg_list = sorted(list(bg_colors))
    text_list = sorted(list(text_colors))

    # Choose primary color (prefer darker, more saturated colors)
    # Sort by luminance/brightness - darker colors first
    def get_luminance(hex_color):
        """Calculate relative luminance of a color"""
        hex_color = hex_color.lstrip('#')
        r, g, b = int(hex_color[0:2], 16), int(hex_color[2:4], 16), int(hex_color[4:6], 16)
        return (0.299 * r + 0.587 * g + 0.114 * b) / 255

    if bg_list:
        # Sort by luminance, darkest first
        bg_list_sorted = sorted(bg_list, key=get_luminance)
        # Use a darker color for primary (not the darkest, but second or third if available)
        if len(bg_list_sorted) >= 2:
            primary = bg_list_sorted[1]  # Second darkest
        else:
            primary = bg_list_sorted[0]
    else:
        primary = '#0d6efd'

    return {
        'primary': primary,
        'backgrounds': bg_list if bg_list else ['#ffffff'],
        'text_colors': text_list if text_list else ['#000000']
    }


def extract_notes_from_table(table_data):
    """Extract INFO:, WARN:, and NOTE: tagged cells from table data

    Returns tuple: (filtered_table_data, info_notes, warn_notes, bottom_notes)
    """
    info_notes = []
    warn_notes = []
    bottom_notes = []
    filtered_data = []

    for row in table_data:
        # Check if any cell in row contains a note tag
        row_has_note = False
        for cell in row:
            value = cell['value'].strip()
            if value.startswith('INFO:'):
                info_notes.append(value[5:].strip())
                row_has_note = True
            elif value.startswith('WARN:'):
                warn_notes.append(value[5:].strip())
                row_has_note = True
            elif value.startswith('NOTE:'):
                bottom_notes.append(value[5:].strip())
                row_has_note = True

        # Only keep row if it doesn't contain note tags
        if not row_has_note:
            filtered_data.append(row)

    return filtered_data, info_notes, warn_notes, bottom_notes


def remove_blank_columns(table_data):
    """Remove columns where all cells are blank"""
    if not table_data:
        return table_data

    # Find max column count
    max_cols = max(len(row) for row in table_data) if table_data else 0
    if max_cols == 0:
        return table_data

    # Check which columns are entirely blank
    blank_columns = set(range(max_cols))

    for row in table_data:
        for col_idx in range(len(row)):
            if row[col_idx]['value'].strip():
                blank_columns.discard(col_idx)

    # If no blank columns, return original
    if not blank_columns:
        return table_data

    # Remove blank columns from all rows
    filtered_data = []
    for row in table_data:
        filtered_row = [cell for col_idx, cell in enumerate(row) if col_idx not in blank_columns]
        filtered_data.append(filtered_row)

    return filtered_data


def extract_dual_table_structure(cells, title, sheet_bg_color, title_bg_color, title_text_color):
    """Extract dual-table structure where two tables are side-by-side separated by blank column"""

    # Row 5 (index 5) contains the table titles
    # Row 7 (index 7) contains the column headers
    # Row 8+ (index 8+) contains the data

    table1_title = ""
    table2_title = ""

    if len(cells) > 5:
        row5 = cells[5]
        # Find non-empty cells in row 5 for table titles
        for i, cell in enumerate(row5):
            val = cell['value'].strip()
            if val and not table1_title:
                table1_title = val
            elif val and table1_title:
                table2_title = val
                break

    # Find the split column (blank column between tables)
    # Look at header row (row 7, index 7) to find blank columns
    split_col = None
    if len(cells) > 7:
        header_row = cells[7]
        found_first_table = False
        for i, cell in enumerate(header_row):
            if i == 0:  # Skip column A
                continue
            if cell['value'].strip():
                found_first_table = True
            elif found_first_table and not cell['value'].strip():
                # Found blank column after first table
                # Check a few more columns to find where second table starts
                for j in range(i+1, len(header_row)):
                    if header_row[j]['value'].strip():
                        split_col = j
                        break
                break

    # Extract table 1 (left side)
    table1_data = []
    if len(cells) > 7 and split_col:
        for row_idx in range(7, len(cells)):
            row = cells[row_idx]
            row_data = [cell for cell in row[1:split_col]]  # Skip column A, up to split
            # Only include rows with at least one non-empty cell
            if any(cell['value'].strip() for cell in row_data):
                table1_data.append(row_data)

    # Extract table 2 (right side)
    table2_data = []
    if len(cells) > 7 and split_col:
        for row_idx in range(7, len(cells)):
            row = cells[row_idx]
            row_data = [cell for cell in row[split_col:]]  # From split to end
            # Only include rows with at least one non-empty cell
            if any(cell['value'].strip() for cell in row_data):
                table2_data.append(row_data)

    # Extract notes from both tables
    table1_data, table1_info, table1_warn, table1_notes = extract_notes_from_table(table1_data)
    table2_data, table2_info, table2_warn, table2_notes = extract_notes_from_table(table2_data)

    # Combine notes from both tables
    info_notes = table1_info + table2_info
    warn_notes = table1_warn + table2_warn
    bottom_notes = table1_notes + table2_notes

    # Remove blank columns from each table
    table1_data = remove_blank_columns(table1_data)
    table2_data = remove_blank_columns(table2_data)

    return {
        'type': 'dual_table',
        'title': title,
        'table1_title': table1_title,
        'table1_data': table1_data,
        'table2_title': table2_title,
        'table2_data': table2_data,
        'info_notes': info_notes,
        'warn_notes': warn_notes,
        'notes': bottom_notes,
        'sheet_bg_color': sheet_bg_color,
        'title_bg_color': title_bg_color,
        'title_text_color': title_text_color
    }


def extract_shell_structure(cells, title, sheet_bg_color, title_bg_color, title_text_color):
    """Extract the special dual-table structure from SHELL sheet"""

    # SHELL SCHEDULE (columns B-I, starting row 8)
    # Row 8 = weekday headers
    # Subsequent rows alternate between: week title, dates, badge rows (multiple), blank rows

    # Check for note in B34 (row index 33)
    shell_schedule_note = None
    if len(cells) > 33 and len(cells[33]) > 1:
        note_val = cells[33][1]['value'].strip()
        if note_val.startswith('NOTE:'):
            shell_schedule_note = note_val

    shell_schedule = {
        'weeks': [],
        'note': shell_schedule_note
    }

    current_week = None
    row_idx = 7  # Row 8 (0-indexed as 7)

    # Skip weekday header row
    if row_idx < len(cells):
        row_idx += 1

    while row_idx < len(cells):
        row = cells[row_idx]

        # Check if this is a week title row (text in column B spanning multiple columns)
        if row_idx + 1 < len(cells) and len(row) > 1:
            week_title = row[1]['value'].strip()

            # Check if next row has dates
            next_row = cells[row_idx + 1] if row_idx + 1 < len(cells) else []
            has_dates = False
            if len(next_row) > 1:
                # Look for date pattern
                for col_idx in range(1, min(8, len(next_row))):
                    val = next_row[col_idx]['value'].strip()
                    if val and ('Nov' in val or 'Dec' in val or 'Jan' in val or 'Feb' in val or
                               'Mar' in val or 'Apr' in val or 'May' in val or 'Jun' in val or
                               'Jul' in val or 'Aug' in val or 'Sep' in val or 'Oct' in val):
                        has_dates = True
                        break

            if week_title and has_dates:
                # This is a week title
                current_week = {
                    'title': week_title,
                    'dates': [],
                    'badges': {}  # date -> list of badges
                }
                shell_schedule['weeks'].append(current_week)
                row_idx += 1  # Move to dates row

                # Extract dates
                if row_idx < len(cells):
                    date_row = cells[row_idx]
                    for col_idx in range(1, 8):  # B through H (Mon-Sun)
                        if col_idx < len(date_row):
                            date_val = date_row[col_idx]['value'].strip()
                            current_week['dates'].append({
                                'value': date_val,
                                'badges': [],
                                'col': col_idx,
                                'cell': date_row[col_idx]
                            })

                row_idx += 1  # Move to first badge row

                # Collect badge rows until we hit a blank row or next week
                while row_idx < len(cells):
                    badge_row = cells[row_idx]
                    is_blank = True

                    for col_idx in range(1, 8):
                        if col_idx < len(badge_row):
                            badge_val = badge_row[col_idx]['value'].strip()
                            if badge_val:
                                is_blank = False
                                # Add badge to corresponding date
                                date_idx = col_idx - 1
                                if date_idx < len(current_week['dates']):
                                    current_week['dates'][date_idx]['badges'].append({
                                        'value': badge_val,
                                        'cell': badge_row[col_idx]
                                    })

                    if is_blank:
                        break

                    row_idx += 1

                continue

        row_idx += 1

    # CONVOY SCHEDULE (columns J-L, starting row 8)
    # Groups of 3 rows: G#. / A. name / B. name / C. name
    convoy_schedule = {
        'groups': []
    }

    row_idx = 7  # Row 8 (0-indexed as 7)
    convoy_note = None
    research_plan = []

    while row_idx < len(cells):
        row = cells[row_idx]

        if len(row) > 9:  # Column J exists
            col_j = row[9]['value'].strip()
            col_k = row[10]['value'].strip() if len(row) > 10 else ''

            # Check for group header (G#.)
            if col_j.startswith('G') and '.' in col_j:
                group = {
                    'number': col_j.replace('.', '').strip(),
                    'players': []
                }

                # Extract A, B, C players
                if col_k.startswith('A.'):
                    group['players'].append(col_k[2:].strip())

                # B player (next row)
                if row_idx + 1 < len(cells):
                    next_row = cells[row_idx + 1]
                    if len(next_row) > 10:
                        player_b = next_row[10]['value'].strip()
                        if player_b.startswith('B.'):
                            group['players'].append(player_b[2:].strip())

                # C player (row after that)
                if row_idx + 2 < len(cells):
                    next_row2 = cells[row_idx + 2]
                    if len(next_row2) > 10:
                        player_c = next_row2[10]['value'].strip()
                        if player_c.startswith('C.'):
                            group['players'].append(player_c[2:].strip())

                convoy_schedule['groups'].append(group)
                row_idx += 3
                continue

            # Check for NOTE
            if col_j.startswith('NOTE:'):
                convoy_note = col_j
                row_idx += 1
                continue

            # Check for RESEARCH PLAN
            if col_j == 'RESEARCH PLAN:':
                row_idx += 1
                # Collect research items
                while row_idx < len(cells):
                    research_row = cells[row_idx]
                    if len(research_row) > 9:
                        research_item = research_row[9]['value'].strip()
                        if research_item:
                            research_plan.append(research_item)
                    row_idx += 1
                break

        row_idx += 1

    return {
        'type': 'shell',
        'title': title or 'K72 SHELL',
        'shell_schedule': shell_schedule,
        'convoy_schedule': convoy_schedule,
        'convoy_note': convoy_note,
        'research_plan': research_plan,
        'sheet_bg_color': sheet_bg_color,
        'title_bg_color': title_bg_color,
        'title_text_color': title_text_color
    }


def extract_sheet_structure(sheet_name, cells, raw_data):
    """Extract structured data from a sheet based on its layout"""

    # Skip WELCOME sheet
    if sheet_name.upper() == 'WELCOME':
        return {
            'type': 'welcome',
            'skip': True
        }

    # Extract title from B2 (cell[1][1]) and its styling
    title = ''
    title_bg_color = None
    title_text_color = None
    if len(cells) > 1 and len(cells[1]) > 1:
        title = cells[1][1]['value'].strip()
        title_bg_color = cells[1][1].get('bg_color')
        title_text_color = cells[1][1].get('text_color')

    # Extract background color from A1 for sheet-content background
    sheet_bg_color = None
    if len(cells) > 0 and len(cells[0]) > 0:
        sheet_bg_color = cells[0][0].get('bg_color')

    # INTRO sheet - markdown content
    if sheet_name.upper() == 'INTRO':
        # Collect all non-empty cells as content blocks
        content_blocks = []
        for row in cells[5:]:  # Skip first 5 rows (blank, title, 3 blanks)
            for cell in row[1:]:  # Skip column A
                if cell['value'].strip():
                    content_blocks.append(cell['value'])

        return {
            'type': 'markdown',
            'title': title or sheet_name,
            'content': content_blocks,
            'sheet_bg_color': sheet_bg_color,
            'title_bg_color': title_bg_color,
            'title_text_color': title_text_color
        }

    # SHELL sheet - custom dual table layout
    if sheet_name.upper() == 'SHELL':
        return extract_shell_structure(cells, title, sheet_bg_color, title_bg_color, title_text_color)

    # Dual-table sheets (LDRS, FORT, LICH)
    if sheet_name.upper() in ['LDRS', 'FORT', 'LICH']:
        return extract_dual_table_structure(cells, title, sheet_bg_color, title_bg_color, title_text_color)

    # Table sheets (ALLIS, RULES, etc.)
    # Data starts at row 6 (index 5), column B (index 1)
    table_data = []

    if len(cells) > 5:
        # Collect all data rows
        data_rows = cells[5:]  # Skip first 5 rows

        for row in data_rows:
            row_data = [cell for cell in row[1:]]  # Skip column A

            # Include row if it has any non-empty cell
            if any(cell['value'].strip() for cell in row_data):
                table_data.append(row_data)

    # Extract notes from table data
    table_data, info_notes, warn_notes, bottom_notes = extract_notes_from_table(table_data)

    # Remove blank columns
    table_data = remove_blank_columns(table_data)

    # If title colors weren't found in B2, extract from first table row header
    if (not title_bg_color or not title_text_color) and table_data:
        first_row = table_data[0]
        for cell in first_row:
            cell_bg = cell.get('bg_color')
            cell_text = cell.get('text_color')
            # Use first cell that has both background and text color
            if cell_bg and cell_text:
                if not title_bg_color:
                    title_bg_color = cell_bg
                if not title_text_color:
                    title_text_color = cell_text
                break

    return {
        'type': 'table',
        'title': title or sheet_name,
        'data': table_data,
        'info_notes': info_notes,
        'warn_notes': warn_notes,
        'notes': bottom_notes,
        'sheet_bg_color': sheet_bg_color,
        'title_bg_color': title_bg_color,
        'title_text_color': title_text_color
    }


def group_multi_part_sheets(sheets):
    """Group sheets with naming pattern NAME_1, NAME_2, etc. into multi-part sheets"""
    import re

    # Pattern to match NAME_N where N is a number
    pattern = re.compile(r'^(.+)_(\d+)$')

    # Group sheets by base name
    groups = {}
    standalone_sheets = []

    for sheet in sheets:
        match = pattern.match(sheet['name'])
        if match:
            base_name = match.group(1)
            part_num = int(match.group(2))

            if base_name not in groups:
                groups[base_name] = []
            groups[base_name].append((part_num, sheet))
        else:
            standalone_sheets.append(sheet)

    # Create multi-part sheet structures
    result_sheets = standalone_sheets.copy()

    for base_name, parts in groups.items():
        # Sort by part number
        parts.sort(key=lambda x: x[0])

        # Get title and colors from first part
        first_sheet = parts[0][1]
        first_structure = first_sheet['structure']

        # Collect all table data and notes from parts
        tables = []
        all_info_notes = []
        all_warn_notes = []
        all_bottom_notes = []

        for part_num, sheet in parts:
            structure = sheet['structure']
            if structure.get('type') == 'table' and structure.get('data'):
                # Use individual sheet title if different from first part, otherwise use "Part N"
                part_title = structure.get('title', base_name)
                first_title = first_structure.get('title', base_name)

                if part_title == first_title or part_title == base_name:
                    display_title = f"{first_title} - Part {part_num}"
                else:
                    display_title = part_title

                tables.append({
                    'title': display_title,
                    'data': structure['data']
                })

                # Collect notes from this part
                all_info_notes.extend(structure.get('info_notes', []))
                all_warn_notes.extend(structure.get('warn_notes', []))
                all_bottom_notes.extend(structure.get('notes', []))

        # Create multi-part structure
        multi_structure = {
            'type': 'multi_table',
            'title': first_structure.get('title', base_name),
            'tables': tables,
            'info_notes': all_info_notes,
            'warn_notes': all_warn_notes,
            'notes': all_bottom_notes,
            'sheet_bg_color': first_structure.get('sheet_bg_color'),
            'title_bg_color': first_structure.get('title_bg_color'),
            'title_text_color': first_structure.get('title_text_color'),
            'skip': False
        }

        # Create merged sheet
        result_sheets.append({
            'name': base_name,
            'cells': first_sheet['cells'],
            'merges': first_sheet['merges'],
            'raw_data': first_sheet['raw_data'],
            'structure': multi_structure
        })

    return result_sheets


def fetch_all_sheets_data(client, spreadsheet_id):
    """Fetch data and formatting from all sheets in the spreadsheet"""
    spreadsheet = client.open_by_key(spreadsheet_id)

    # Fetch spreadsheet with formatting metadata - must include grid data
    sheet_metadata = spreadsheet.fetch_sheet_metadata({
        'includeGridData': True
    })
    all_sheets = []

    for sheet in sheet_metadata.get('sheets', []):
        sheet_properties = sheet.get('properties', {})
        sheet_id = sheet_properties.get('sheetId')
        sheet_title = sheet_properties.get('title')

        # Skip sheets starting with underscore
        if sheet_title.startswith('_'):
            continue

        # Get the worksheet
        worksheet = spreadsheet.worksheet(sheet_title)

        # Get all values
        data = worksheet.get_all_values()

        # Skip empty sheets
        if not data:
            continue

        # Get grid data with formatting
        grid_data = sheet.get('data', [{}])[0]
        row_data = grid_data.get('rowData', [])
        merges = sheet.get('merges', [])

        # Build cells with formatting - use data as primary source
        formatted_cells = []
        for row_idx, data_row in enumerate(data):
            formatted_row = []

            # Get formatting for this row if available
            format_row = None
            if row_idx < len(row_data):
                format_row = row_data[row_idx]

            for col_idx, cell_value in enumerate(data_row):
                # Default formatting
                cell_info = {
                    'value': cell_value,
                    'bold': False,
                    'italic': False,
                    'font_size': 10,
                    'font_family': 'Arial',
                    'bg_color': None,
                    'text_color': None,
                }

                # Overlay formatting if available
                if format_row:
                    format_cells = format_row.get('values', [])
                    if col_idx < len(format_cells):
                        cell_format = format_cells[col_idx].get('effectiveFormat', {})
                        text_format = cell_format.get('textFormat', {})
                        bg_color = cell_format.get('backgroundColor')
                        fg_color = text_format.get('foregroundColor') if text_format else None

                        cell_info.update({
                            'bold': text_format.get('bold', False) if text_format else False,
                            'italic': text_format.get('italic', False) if text_format else False,
                            'font_size': text_format.get('fontSize', 10) if text_format else 10,
                            'font_family': text_format.get('fontFamily', 'Arial') if text_format else 'Arial',
                            'bg_color': rgb_to_hex(bg_color) if bg_color else None,
                            'text_color': rgb_to_hex(fg_color) if fg_color else None,
                        })

                formatted_row.append(cell_info)
            formatted_cells.append(formatted_row)

        # Process merges
        merge_info = []
        for merge in merges:
            merge_info.append({
                'start_row': merge.get('startRowIndex', 0),
                'end_row': merge.get('endRowIndex', 0),
                'start_col': merge.get('startColumnIndex', 0),
                'end_col': merge.get('endColumnIndex', 0),
            })

        # Extract structured data based on sheet type
        structure = extract_sheet_structure(sheet_title, formatted_cells, data)

        all_sheets.append({
            'name': sheet_title,
            'cells': formatted_cells,
            'merges': merge_info,
            'raw_data': data,
            'structure': structure
        })

    # Group multi-part sheets (e.g., QUAD_1, QUAD_2 -> QUAD)
    all_sheets = group_multi_part_sheets(all_sheets)

    return all_sheets


def copy_static_files(output_dir="docs"):
    """Copy static files to output directory"""
    static_src = Path("static")
    static_dst = Path(output_dir) / "static"

    if static_src.exists():
        # Remove existing static directory in output
        if static_dst.exists():
            shutil.rmtree(static_dst)

        # Copy static directory
        shutil.copytree(static_src, static_dst)
        print(f"✓ Copied static files to {static_dst}")


def generate_html(sheets, template_name="index.html.j2", output_file="docs/index.html"):
    """Generate HTML from data using Jinja2 template"""
    # Set up Jinja2 environment
    env = Environment(loader=FileSystemLoader('templates'), autoescape=False)

    # Add enumerate to Jinja2 globals
    env.globals['enumerate'] = enumerate

    # Add markdown filter
    md = markdown.Markdown(extensions=['extra', 'nl2br'])
    env.filters['markdown'] = lambda text: md.convert(text)

    # Extract theme colors from WELCOME sheet
    theme = extract_theme_colors(sheets)
    print(f"✓ Extracted theme colors: primary={theme['primary']}, backgrounds={len(theme['backgrounds'])}, text_colors={len(theme['text_colors'])}")

    template = env.get_template(template_name)

    # Render template with data
    html_content = template.render(sheets=sheets, theme=theme)

    # Ensure output directory exists
    output_path = Path(output_file)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    # Write HTML file
    with open(output_file, 'w', encoding='utf-8') as f:
        f.write(html_content)

    print(f"✓ Generated {output_file}")


def main():
    """Main execution function"""
    # Parse command-line arguments
    parser = argparse.ArgumentParser(description='Generate static site from Google Sheets')
    parser.add_argument('--cache', action='store_true',
                       help='Use cached data instead of fetching from Google Sheets')
    args = parser.parse_args()

    # Load environment variables
    load_dotenv()

    # Get configuration from environment
    spreadsheet_id = os.getenv("SPREADSHEET_ID")
    output_dir = os.getenv("OUTPUT_DIR", "docs")

    if not spreadsheet_id:
        raise ValueError("SPREADSHEET_ID not set in .env file")

    sheets = None

    # Use cache if requested
    if args.cache:
        print("Using cached data...")
        sheets = load_cache(spreadsheet_id)

        if not sheets:
            print("Cache not available or invalid, fetching from Google Sheets...")
            args.cache = False  # Fall back to fetching

    # Fetch from Google Sheets if not using cache
    if not args.cache:
        print("Fetching data from Google Sheets...")

        # Get Google Sheets client
        client = get_google_sheets_client()

        # Fetch all sheets data
        sheets = fetch_all_sheets_data(client, spreadsheet_id)

        total_rows = sum(len(sheet['cells']) for sheet in sheets)
        total_merges = sum(len(sheet['merges']) for sheet in sheets)
        print(f"✓ Fetched {len(sheets)} sheets with {total_rows} total rows and {total_merges} merged cells")

        # Save to cache
        save_cache(sheets, spreadsheet_id)

    # Generate HTML
    output_file = f"{output_dir}/index.html"
    generate_html(sheets, output_file=output_file)

    # Copy static files
    copy_static_files(output_dir)

    print("\n✓ Site generation complete!")


if __name__ == "__main__":
    main()
