# Google Sheets Data Recall

A small Python/Streamlit app that reads a publicly accessible Google Sheet and displays it as a searchable, filterable table.

## Requirements

- Python 3.10 or newer
- A Google Sheet shared as **Anyone with the link – Viewer**

No Google API key or service-account credentials are required. The app reads the sheet's CSV export endpoint.

## Run locally

```bash
# 1. Unzip the project and open a terminal in its folder
python -m venv .venv

# Windows PowerShell:
.venv\Scripts\Activate.ps1

# macOS / Linux:
source .venv/bin/activate

# 2. Install dependencies
pip install -r requirements.txt

# 3. Start the app
streamlit run app.py
```

Streamlit will print a local address, usually http://localhost:8501. Open it in your browser.

## Connect your sheet

1. Open the Google Sheet.
2. Choose **Share** → **General access** → **Anyone with the link** → **Viewer**.
3. Copy the spreadsheet URL.
4. Paste the URL into the app's **Data source** sidebar and click **Load / refresh sheet**.

The URL's `gid` selects the worksheet tab. If the URL has no `gid`, the first tab (`gid=0`) is used. You can also paste a spreadsheet ID; that uses `gid=0`.

## Features

- Search across every column
- Filter columns by values (for columns with up to 100 unique values)
- Text-contains filters for higher-cardinality columns
- Sort table columns by clicking their headers
- Download the currently filtered rows as CSV
- Refresh the source data; normal reads are cached for five minutes

## Troubleshooting

- **Access denied / HTTP error:** Confirm the sheet is shared with “Anyone with the link” as Viewer.
- **Wrong worksheet:** Copy the URL while the desired tab is selected; check the `gid` value.
- **No data / odd headers:** The first row of the selected tab should contain column names.
- **Very large sheets:** Streamlit loads the selected worksheet into memory. For very large datasets, consider pagination or a database-backed version.

## Privacy

The app does not write to or modify the Google Sheet. It reads the public CSV export and processes the data in the Streamlit app. Do not publish sensitive information in a sheet that is accessible to anyone with the link.
