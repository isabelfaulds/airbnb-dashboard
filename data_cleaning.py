"""Clean raw AirROI CSVs into clean/ and record quality findings for review.

Run: python data_cleaning.py. Raw files are never overwritten.
"""
from pathlib import Path
import csv
import json
import pandas as pd

ROOT = Path(__file__).resolve().parent
RAW_DIR = ROOT / 'Team_KIT_CS133_Submission_100_Cities-MODIFIED'
CLEAN_DIR = ROOT / 'clean'
KINDS = ('listings', 'past_rates', 'future_rates', 'reviews')
BOOLS = {'superhost', 'registration', 'instant_book', 'professional_management', 'guest_favorite', 'exact_location', 'single_fee_structure'}
CATEGORIES = {'room_type', 'listing_type', 'cancellation_policy', 'currency'}
TEXT = {'market', 'listing_id', 'listing_name', 'description', 'cover_photo_url', 'photo_urls', 'host_id', 'host_name', 'cohost_ids', 'cohost_names', 'amenities', 'checkin_time', 'checkout_time', 'reviewers', 'date'}
WINDOWS = {'past_rates': ('2025-08-01', '2026-07-01'), 'future_rates': ('2026-08-01', '2027-07-01'), 'reviews': ('2025-08-01', '2026-07-01')}

def examples(df, mask):
    return df.loc[mask, [c for c in ['market', 'listing_id', 'date'] if c in df]].head(5).astype(str).to_dict('records')

def clean_all(raw_dir=RAW_DIR, clean_dir=CLEAN_DIR):
    raw_dir, clean_dir = Path(raw_dir), Path(clean_dir)
    clean_dir.mkdir(parents=True, exist_ok=True)
    report = {'snapshot': 'July 2026', 'policy': 'Missing and invalid numeric values remain missing; zeros and plausible outliers are retained. Conflicting duplicates are flagged, not silently removed. No exchange rates are invented.', 'datasets': {}}
    tables = {}
    for kind in KINDS:
        path = raw_dir / f'{kind}.csv'
        with path.open(newline='', encoding='utf-8-sig') as f:
            reader = csv.reader(f); header = next(reader)
            malformed = [n for n, row in enumerate(reader, 2) if len(row) != len(header)]
        df = pd.read_csv(path, dtype='string', encoding='utf-8-sig')
        info = {'input_rows': len(df), 'csv_field_count_mismatch_lines': malformed[:20], 'csv_field_count_mismatch_count': len(malformed)}
        extra = [c for c in df if c.startswith('Unnamed:')]
        info['nonempty_unnamed_columns'] = {c: int(df[c].notna().sum()) for c in extra if df[c].notna().any()}
        invalid_key = (~df['listing_id'].str.fullmatch(r'\d+', na=False) |
                       ~df['market'].str.fullmatch(r'[a-z0-9]+(?:-[a-z0-9]+)*', na=False))
        nonempty_extra = df[extra].notna().any(axis=1) if extra else pd.Series(False, index=df.index)
        rejected = invalid_key | nonempty_extra
        info['malformed_rows_quarantined'] = int(rejected.sum())
        if rejected.any():
            review_dir = clean_dir / 'review'
            review_dir.mkdir(exist_ok=True)
            df.loc[rejected].to_csv(review_dir / f'{kind}_rejected_rows.csv', index=False)
        df = df.loc[~rejected].copy()
        removed = [c for c in extra if df[c].isna().all()]
        df = df.drop(columns=removed)
        info['empty_columns_removed'] = len(removed)
        for c in df:
            if c not in {'description', 'listing_name'}:
                df[c] = df[c].str.strip().replace('', pd.NA)
        missing_key = df[['market', 'listing_id']].isna().any(axis=1)
        info['missing_key_rows_excluded'] = int(missing_key.sum())
        info['missing_key_examples'] = examples(df, missing_key)
        df = df.loc[~missing_key].copy()
        if 'date' in df:
            dates = pd.to_datetime(df.date, format='%m/%d/%y', errors='coerce')
            iso = pd.to_datetime(df.date, format='%Y-%m-%d', errors='coerce')
            dates = dates.fillna(iso)
            # The damaged year is confirmed by the same listing's April/June 2026 records.
            target = (df.market == 'punta-cana-dominican-republic') & (df.listing_id == '1169831198076704708') & (df.date == '5/1/202')
            info['date_repairs'] = []
            if target.any():
                peers = dates[(df.market == 'punta-cana-dominican-republic') & (df.listing_id == '1169831198076704708')]
                if pd.Timestamp('2026-04-01') not in peers.values or pd.Timestamp('2026-06-01') not in peers.values:
                    raise ValueError('Date repair requires surrounding April/June 2026 records.')
                dates.loc[target] = pd.Timestamp('2026-05-01')
                info['date_repairs'].append({'from': '5/1/202', 'to': '2026-05-01', 'rows': int(target.sum()), 'reason': 'Same listing has adjacent April and June 2026 records.'})
            invalid = dates.isna()
            info['invalid_date_rows'] = int(invalid.sum())
            start, end = map(pd.Timestamp, WINDOWS[kind])
            outside = dates.notna() & (~dates.between(start, end) | (dates.dt.day != 1))
            info['dates_outside_snapshot_window'] = int(outside.sum())
            info['date_issue_examples'] = examples(df, invalid | outside)
            df['date'] = dates.dt.strftime('%Y-%m-%d').astype('string')
        for c in BOOLS & set(df):
            normalized = df[c].str.lower()
            mapped = normalized.map({'true': 'true', 'false': 'false', 'yes': 'true', 'no': 'false', '1': 'true', '0': 'false'})
            info.setdefault('unrecognized_boolean_values', {})[c] = sorted(df.loc[df[c].notna() & mapped.isna(), c].unique().tolist())
            df[c] = mapped.astype('string')
        for c in CATEGORIES & set(df):
            df[c] = df[c].str.upper() if c == 'currency' else df[c].str.lower().str.replace(r'[\s-]+', '_', regex=True)
        info['numeric_issues'] = {}
        for c in set(df) - TEXT - BOOLS - CATEGORIES - set(extra):
            original = df[c]; numeric = pd.to_numeric(original, errors='coerce')
            invalid = original.notna() & (numeric.isna() | numeric.isin([float('inf'), -float('inf')]))
            impossible = numeric < 0
            if 'occupancy' in c: impossible |= numeric > 1
            if c.startswith('rating_'): impossible |= numeric > 5
            if c == 'latitude': impossible = numeric.abs() > 90
            if c == 'longitude': impossible = numeric.abs() > 180
            flagged = invalid | impossible.fillna(False)
            if flagged.any():
                info['numeric_issues'][c] = {'invalid_text_or_nonfinite': int(invalid.sum()), 'outside_valid_range': int(impossible.fillna(False).sum()), 'examples': original[flagged].head(5).tolist()}
            df[c] = numeric.mask(flagged)
            if any(s in c for s in ['rate', 'price', 'revenue']):
                valid = df[c].dropna(); q1, q3 = valid.quantile([.25, .75]) if len(valid) else (0, 0)
                info.setdefault('high_value_outliers_retained', {})[c] = int((valid > q3 + 3 * (q3 - q1)).sum()) if q3 > q1 else 0
        if {'reserved_days', 'vacant_days', 'occupancy'}.issubset(df.columns):
            days = df.reserved_days + df.vacant_days
            calculated = df.reserved_days.div(days.where(days > 0))
            info['occupancy_disagreement_rows'] = int(((calculated - df.occupancy).abs() > .002).sum())
            dates_check = pd.to_datetime(df.date, errors='coerce')
            info['day_totals_exceed_month'] = int((days > dates_check.dt.days_in_month).sum())
        if 'reviewers' in df:
            def valid_array(value):
                if pd.isna(value): return True
                try: return isinstance(json.loads(value), list)
                except (ValueError, TypeError): return False
            info['invalid_reviewer_arrays'] = int((~df.reviewers.map(valid_array)).sum())
        keys = ['market', 'listing_id'] + (['date'] if 'date' in df else [])
        info['exact_duplicate_rows_removed'] = int(df.duplicated().sum())
        df = df.drop_duplicates()
        duplicate_keys = df.duplicated(keys, keep=False)
        info['conflicting_duplicate_key_rows'] = int(duplicate_keys.sum())
        info['conflicting_duplicate_examples'] = examples(df, duplicate_keys)
        info['missing_values'] = {c: int(n) for c, n in df.isna().sum().items() if n}
        info['zero_values_retained'] = {c: int((df[c] == 0).sum()) for c in df.select_dtypes(include='number') if (df[c] == 0).any()}
        info['category_values'] = {c: sorted(df[c].dropna().unique().tolist()) for c in (CATEGORIES & set(df))}
        info['output_rows'] = len(df); info['output_columns'] = len(df.columns)
        tables[kind] = df; report['datasets'][kind] = info
    listings = tables['listings']
    known = pd.MultiIndex.from_frame(listings[['market', 'listing_id']])
    overlap = listings.groupby('listing_id').market.nunique()
    report['listing_ids_in_multiple_markets_retained'] = int((overlap > 1).sum())
    report['currency_policy'] = 'Retain currency and native_* fields. Do not aggregate native currency amounts across currencies; dashboard uses standardized source rate/revenue fields in source units.'
    for kind, df in tables.items():
        if kind != 'listings':
            unmatched = ~pd.MultiIndex.from_frame(df[['market', 'listing_id']]).isin(known)
            report['datasets'][kind]['unmatched_listing_rows_retained'] = int(unmatched.sum())
            report['datasets'][kind]['unmatched_listing_examples'] = examples(df, unmatched)
        df.to_csv(clean_dir / f'{kind}.csv', index=False)
        check = pd.read_csv(clean_dir / f'{kind}.csv', dtype='string')
        assert len(check) == len(df) and list(check.columns) == list(df.columns)
    (clean_dir / 'quality_report.json').write_text(json.dumps(report, indent=2, default=str) + '\n')
    return report

if __name__ == '__main__':
    report = clean_all()
    for name, findings in report['datasets'].items():
        print(f"{name}: {findings['input_rows']:,} -> {findings['output_rows']:,} rows; {findings['output_columns']} columns")
    print(f'Cleaned CSVs and quality_report.json: {CLEAN_DIR}')
