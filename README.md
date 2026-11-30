# Airbnb Dashboard

CS 133 dashboard project using Plotly and AirROI Airbnb market data.

## Dataset

The `Team_KIT_CS133_Submission_100_Cities-MODIFIED/` folder contains:

- `listings.csv`: property attributes and performance summaries
- `past_rates.csv`: historical monthly rates and occupancy
- `future_rates.csv`: forward-looking monthly calendar data
- `reviews.csv`: monthly review activity
- `Team_KIT_CS133_Dataset_Selection.pdf`: dataset description

Source: https://www.airroi.com/data-portal/markets/

AirROI public downloads contain market samples. Source download metadata
identifies the data license as CC BY-NC 4.0; retain attribution and check
licensing before commercial use or redistribution.

## Run locally

```sh
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python app.py
```

Open http://127.0.0.1:8050. Select markets and a metric to compare city samples
and historical monthly trends. Clear the market selector to reset the charts.

- `data_cleaning.py` writes the four original filenames into `clean/`, plus
  `clean/quality_report.json`. Run it again after changing raw data.
- `data_processing.py` reads cleaned files and calculates monthly aggregates.
- `app.py` displays the interactive Plotly Dash dashboard.

```sh
python data_cleaning.py
python data_processing.py
python app.py
```

Cleaning repairs `5/1/202` to `2026-05-01` after confirming adjacent months
for the same listing. It preserves IDs as strings, normalizes categories and
booleans, removes empty export columns and exact duplicates, and replaces
invalid numeric values with missing values. Malformed listing rows are saved
under `clean/review/` instead of entering the cleaned dataset. Raw CSVs remain
unchanged. Missing values, conflicting duplicates, snapshot date windows,
unmatched listing IDs, overlapping markets, invalid reviewer arrays, currency
categories, day totals, outliers and retained zeros are recorded in the report.
Zeros and plausible high values are not automatically errors. Native currency
fields are preserved without inventing exchange rates; charts use standardized
source fields in source units. Conflicting duplicate keys block aggregation.
Cleaning runs automatically if the default clean files do not exist. After
editing the raw files or cleaning rules, rerun cleaning to refresh outputs.
