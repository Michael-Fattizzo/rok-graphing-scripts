import re
from urllib.parse import urlparse, parse_qs

import pandas as pd
import streamlit as st

st.set_page_config(page_title="Google Sheets Data Recall", page_icon="🔎", layout="wide")

def parse_sheet_url(value: str):
    value = value.strip()
    if not value:
        raise ValueError("Enter a Google Sheets URL or spreadsheet ID.")

    # Accept a spreadsheet ID on its own, or a standard Google Sheets URL.
    match = re.search(r"/spreadsheets/d/([a-zA-Z0-9-_]+)", value)
    if match:
        sheet_id = match.group(1)
        query = parse_qs(urlparse(value).query)
        gid = query.get("gid", ["0"])[0]
        return sheet_id, gid

    if re.fullmatch(r"[a-zA-Z0-9-_]{20,}", value):
        return value, "0"

    raise ValueError("That doesn't look like a Google Sheets URL or spreadsheet ID.")

@st.cache_data(ttl=300, show_spinner=False)
def load_sheet(sheet_id: str, gid: str):
    csv_url = (
        f"https://docs.google.com/spreadsheets/d/{sheet_id}/gviz/tq"
        f"?tqx=out:csv&gid={gid}"
    )
    df = pd.read_csv(csv_url)
    # Remove completely empty rows/columns and normalize column labels.
    df = df.dropna(how="all").dropna(axis=1, how="all")
    df.columns = [str(c).strip() or f"Column {i+1}" for i, c in enumerate(df.columns)]
    return df

st.title("🔎 Google Sheets Data Recall")
st.caption("Turn a public Google Sheet into a searchable, filterable reference table.")

with st.sidebar:
    st.header("Data source")
    sheet_url = st.text_input(
        "Google Sheets URL or spreadsheet ID",
        value=st.session_state.get("sheet_url", "https://docs.google.com/spreadsheets/d/1LlQYuGq0hu-XqVN6whBRcFh-6CQGfb2CgyaJlsWTx6E/edit?gid=0#gid=0"),
        placeholder="https://docs.google.com/spreadsheets/d/…/edit#gid=0",
        help="The spreadsheet must be viewable by anyone with the link.",
    )
    st.session_state["sheet_url"] = sheet_url
    load_clicked = st.button("Load / refresh sheet", type="primary", use_container_width=True)

if not sheet_url.strip():
    st.info("Paste the URL of a publicly accessible Google Sheet in the sidebar to get started.")
    st.markdown("""
    **How to make a sheet public**
    1. Open the spreadsheet in Google Sheets.
    2. Select **Share**.
    3. Under General access, choose **Anyone with the link – Viewer**.
    4. Copy the spreadsheet URL and paste it in the sidebar.
    """)
    st.stop()

try:
    sheet_id, gid = parse_sheet_url(sheet_url)
    if load_clicked:
        load_sheet.clear()
    with st.spinner("Loading spreadsheet…"):
        data = load_sheet(sheet_id, gid)
except Exception as exc:
    st.error(f"Could not load the spreadsheet: {exc}")
    st.caption("Check that the URL is correct, the selected tab exists, and the sheet is public.")
    st.stop()

if data.empty:
    st.warning("The selected sheet doesn't contain any data.")
    st.stop()

st.success(f"Loaded {len(data):,} records and {len(data.columns):,} columns.")
st.divider()

# Filters are applied to a copy, so the source data remains unchanged.
filtered = data.copy()

st.subheader("Find records")
search = st.text_input(
    "Search all columns",
    placeholder="Type a name, keyword, ID, phrase, or other detail…",
)
if search.strip():
    needle = search.strip().casefold()
    mask = filtered.astype("string").apply(
        lambda col: col.str.casefold().str.contains(needle, na=False, regex=False)
    ).any(axis=1)
    filtered = filtered[mask]

with st.expander("Column filters", expanded=True):
    cols = st.columns(2)
    for i, column in enumerate(data.columns):
        series = data[column]
        non_null = series.dropna()
        unique_values = non_null.astype(str).unique()
        with cols[i % 2]:
            if 0 < len(unique_values) <= 100:
                options = sorted(unique_values.tolist(), key=str.casefold)
                selected = st.multiselect(
                    f"{column}", options, key=f"filter_{i}",
                    placeholder="All values"
                )
                if selected:
                    filtered = filtered[filtered[column].astype(str).isin(selected)]
            else:
                # Numeric/date-like columns get comparison operators; other columns
                # retain a case-insensitive contains filter.
                numeric = pd.to_numeric(non_null, errors="coerce")
                is_numeric = len(non_null) > 0 and numeric.notna().mean() >= 0.9

                parsed_dates = pd.to_datetime(non_null, errors="coerce")
                is_date = (
                    not is_numeric
                    and len(non_null) > 0
                    and parsed_dates.notna().mean() >= 0.9
                )

                if is_numeric:
                    st.caption("Numeric comparison")
                    op_col, val_col = st.columns([1, 1])
                    with op_col:
                        operator = st.selectbox(
                            f"Comparison for {column}",
                            ["Any", "Greater than (>)", "Greater than or equal (≥)",
                             "Less than (<)", "Less than or equal (≤)", "Equal to (=)",
                             "Not equal to (≠)", "Between"],
                            key=f"numeric_operator_{i}",
                        )
                    with val_col:
                        if operator == "Between":
                            lower = st.number_input(
                                f"{column} minimum", value=float(numeric.min()),
                                key=f"numeric_lower_{i}"
                            )
                            upper = st.number_input(
                                f"{column} maximum", value=float(numeric.max()),
                                key=f"numeric_upper_{i}"
                            )
                        elif operator != "Any":
                            target = st.number_input(
                                f"{column} comparison value",
                                value=float(numeric.median()),
                                key=f"numeric_target_{i}"
                            )
                    values = pd.to_numeric(filtered[column], errors="coerce")
                    if operator == "Greater than (>)":
                        filtered = filtered[values > target]
                    elif operator == "Greater than or equal (≥)":
                        filtered = filtered[values >= target]
                    elif operator == "Less than (<)":
                        filtered = filtered[values < target]
                    elif operator == "Less than or equal (≤)":
                        filtered = filtered[values <= target]
                    elif operator == "Equal to (=)":
                        filtered = filtered[values == target]
                    elif operator == "Not equal to (≠)":
                        filtered = filtered[values.notna() & (values != target)]
                    elif operator == "Between":
                        filtered = filtered[values.between(lower, upper, inclusive="both")]

                elif is_date:
                    st.caption("Date comparison")
                    date_ops = [
                        "Any", "After (>)", "On or after (≥)", "Before (<)",
                        "On or before (≤)", "On date (=)", "Between"
                    ]
                    operator = st.selectbox(
                        f"Date comparison for {column}",
                        date_ops,
                        key=f"date_operator_{i}",
                    )
                    if operator == "Between":
                        date_min = parsed_dates.min().date()
                        date_max = parsed_dates.max().date()
                        d1, d2 = st.columns(2)
                        with d1:
                            lower_date = st.date_input(
                                f"{column} start date", value=date_min,
                                key=f"date_lower_{i}"
                            )
                        with d2:
                            upper_date = st.date_input(
                                f"{column} end date", value=date_max,
                                key=f"date_upper_{i}"
                            )
                    elif operator != "Any":
                        target_date = st.date_input(
                            f"{column} comparison date",
                            value=parsed_dates.min().date(),
                            key=f"date_target_{i}"
                        )

                    values = pd.to_datetime(filtered[column], errors="coerce").dt.date
                    if operator == "After (>)":
                        filtered = filtered[values > target_date]
                    elif operator == "On or after (≥)":
                        filtered = filtered[values >= target_date]
                    elif operator == "Before (<)":
                        filtered = filtered[values < target_date]
                    elif operator == "On or before (≤)":
                        filtered = filtered[values <= target_date]
                    elif operator == "On date (=)":
                        filtered = filtered[values == target_date]
                    elif operator == "Between":
                        filtered = filtered[values.between(lower_date, upper_date, inclusive="both")]

                else:
                    value = st.text_input(f"Filter {column} contains", key=f"text_filter_{i}")
                    if value.strip():
                        filtered = filtered[
                            filtered[column].astype("string").str.contains(
                                value.strip(), case=False, na=False, regex=False
                            )
                        ]

m1, m2, m3 = st.columns(3)
m1.metric("Matching records", f"{len(filtered):,}")
m2.metric("Total records", f"{len(data):,}")
m3.metric("Columns", f"{len(data.columns):,}")

st.subheader("Results")
st.dataframe(
    filtered,
    use_container_width=True,
    hide_index=True,
    height=560,
)

with st.expander("Choose CSV columns", expanded=False):
    st.caption("Select the columns to include in the downloaded CSV. The table above will continue to show all columns.")
    export_columns = st.multiselect(
        "Columns to include",
        options=data.columns.tolist(),
        default=data.columns.tolist(),
        key="csv_export_columns",
        help="All columns are included by default. Clear the selection to exclude a column from the export.",
    )

if export_columns:
    csv_bytes = filtered.loc[:, export_columns].to_csv(index=False).encode("utf-8-sig")
    st.download_button(
        "⬇️ Download filtered results (CSV)",
        data=csv_bytes,
        file_name="google_sheets_filtered_results.csv",
        mime="text/csv",
    )
else:
    st.warning("Select at least one column to enable the CSV download.")

with st.expander("About this data"):
    st.write("**Spreadsheet ID:**", sheet_id)
    st.write("**Tab (gid):**", gid)
    st.write("**Last loaded:** Data is cached for up to five minutes. Use the refresh button to reload.")
