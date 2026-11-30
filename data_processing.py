"""Load source CSVs and prepare historical city/month comparisons."""
from pathlib import Path
import pandas as pd

from data_cleaning import CLEAN_DIR, clean_all

DATA_DIR = CLEAN_DIR

def load_data(data_dir=DATA_DIR):
    """Load cleaned inputs; run cleaning once if the default outputs are missing."""
    data_dir = Path(data_dir)
    if data_dir == CLEAN_DIR and not all((data_dir / f'{kind}.csv').exists() for kind in ['listings', 'past_rates', 'future_rates', 'reviews']):
        clean_all()
    listings = pd.read_csv(data_dir / 'listings.csv', dtype={'listing_id': 'string'}, low_memory=False)
    rates = pd.read_csv(data_dir / 'past_rates.csv', dtype={'listing_id': 'string'})
    rates['date'] = pd.to_datetime(rates['date'], format='%Y-%m-%d', errors='coerce')
    keys = ['market', 'listing_id']
    if listings.duplicated(keys).any() or rates.duplicated(keys + ['date']).any():
        raise ValueError('Resolve conflicting duplicates reported in clean/quality_report.json before aggregation.')
    rates = rates.dropna(subset=['date']).copy()
    return listings, rates

def summarize_months(rates):
    """Occupancy weights days; other metrics average observed listing/month rows."""
    monthly = rates.groupby(['market', 'date'], as_index=False).agg(
        average_rate=('rate_avg', 'mean'), average_revenue=('revenue', 'mean'),
        reserved_days=('reserved_days', lambda x: x.sum(min_count=1)),
        vacant_days=('vacant_days', lambda x: x.sum(min_count=1)),
        listings=('listing_id', 'nunique'))
    days = monthly['reserved_days'] + monthly['vacant_days']
    monthly['occupancy'] = monthly['reserved_days'].div(days.where(days > 0))
    return monthly

if __name__ == '__main__':
    listings, rates = load_data()
    print(f'{len(listings):,} listings; {len(rates):,} historical rows; {rates.market.nunique()} markets')
    print(summarize_months(rates).head().to_string(index=False))
