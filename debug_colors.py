#!/usr/bin/env python3
"""
Debug script to inspect color metadata from Google Sheets
"""

import os
import json
from dotenv import load_dotenv
import gspread
from google.oauth2.service_account import Credentials

load_dotenv()

creds_file = os.getenv("GOOGLE_CREDENTIALS_FILE", "service-account-key.json")
spreadsheet_id = os.getenv("SPREADSHEET_ID")

scopes = [
    "https://www.googleapis.com/auth/spreadsheets.readonly",
    "https://www.googleapis.com/auth/drive.readonly"
]

credentials = Credentials.from_service_account_file(creds_file, scopes=scopes)
client = gspread.authorize(credentials)

spreadsheet = client.open_by_key(spreadsheet_id)

# Fetch with explicit fields to include formatting
sheet_metadata = spreadsheet.fetch_sheet_metadata({
    'includeGridData': True
})

# Look at first sheet
sheet = sheet_metadata.get('sheets', [])[0]
print(f"Sheet title: {sheet.get('properties', {}).get('title')}")
print(f"Number of data blocks: {len(sheet.get('data', []))}")

grid_data = sheet.get('data', [{}])[0]
row_data = grid_data.get('rowData', [])
print(f"Number of rows with data: {len(row_data)}\n")

print("=== First 5 rows, first 5 cells ===\n")

for row_idx, row in enumerate(row_data[:5]):
    print(f"Row {row_idx}:")
    for col_idx, cell in enumerate(row.get('values', [])[:5]):
        cell_format = cell.get('effectiveFormat', {})
        bg_color = cell_format.get('backgroundColor')
        text_format = cell_format.get('textFormat', {})
        fg_color = text_format.get('foregroundColor')

        print(f"  Cell [{row_idx},{col_idx}]:")
        print(f"    Background: {json.dumps(bg_color, indent=6)}")
        print(f"    Foreground: {json.dumps(fg_color, indent=6)}")
        print(f"    Font: {text_format.get('fontFamily', 'N/A')}, {text_format.get('fontSize', 'N/A')}pt")
        print()
