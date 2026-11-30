# Project Document: Airbnb City Dashboard

## 1. Data quality findings

This document describes the current cleaning run on the **modified 100-market CSVs**, not the untouched AirROI download. Findings come from `clean/quality_report.json`. The source offers 950 markets; our selected subset spans six inhabited continents. Public downloads are market samples, not complete city inventories.

### Dataset sizes

| Dataset | Raw rows | Clean rows | Clean columns |
|---|---:|---:|---:|
| listings | 10,002 | 10,000 | 74 |
| past_rates | 118,011 | 118,011 | 15 |
| future_rates | 117,396 | 117,396 | 15 |
| reviews | 40,365 | 40,365 | 5 |

The clean datasets contain **285,772 rows total**. Listings originally had 272 columns because the modified spreadsheet export contained 198 unnamed columns. The additional two raw listing rows were malformed fragments, rather than usable properties.

### Confirmed problems and actions

| Finding | Evidence | Action |
|---|---|---|
| Truncated year | Past rates: `5/1/202` for listing `1169831198076704708` in Punta Cana | Corrected to `2026-05-01`. The same listing has April and June 2026 records, supporting the repair. |
| Two malformed listing fragments | Photo URLs occupy the market and listing ID fields; data also spills into unnamed columns | Excluded from clean listings and saved in `clean/review/listings_rejected_rows.csv`. |
| Export artifacts | 198 unnamed listing columns; some contain values only in the rejected fragments | Removed after quarantining those fragments. |
| Impossible occupancy | `ttm_adjusted_occupancy = 8.2`; `l90d_adjusted_occupancy = 2.4` | Replaced with missing values because occupancy must be between 0 and 1. |
| Impossible rating | `rating_value = 3007` | Replaced with missing because ratings must be between 0 and 5. |
| Wrong numeric types | `extra_guest_fee = TRUE`; `min_nights = Moderate` | Replaced with missing values and logged. |
| Invalid boolean values | Amenities text in `registration`; `243` in `single_fee_structure`; `CRC` in `exact_location`; `2` in `professional_management` | Unrecognized boolean values become missing and are logged. These may indicate shifted fields needing further investigation. |
| Damaged review record | Lisbon listing `349459` has date `1` and `[107375099]` in `num_reviews` | Invalid date and review count become missing. The row is retained for review; its month is not guessed. |

These findings do not establish whether corruption occurred at the provider or during spreadsheet editing/export. Several wrong-type values suggest column alignment problems; the current script does **not** reconstruct those rows automatically.

### Missing values

Missing values are retained rather than filled with zeros or averages. Counts below describe the **clean output**, including values made missing by validation.

| Field | Dataset | Missing |
|---|---|---:|
| `description` | listings | 1,003 |
| `guests` | listings | 1,508 |
| `bedrooms` | listings | 1,897 |
| `instant_book` | listings | 6,380 |
| `cohost_ids` | listings | 7,612 |
| `rating_overall` | listings | 231 |
| `currency` | listings | 2 |
| `booked_rate_avg` | past_rates | 44,875 |
| `booking_lead_time_avg` | past_rates | 49,441 |
| `length_of_stay_avg` | past_rates | 49,441 |
| `min_nights_avg` | past_rates | 2,331 |
| `booked_rate_avg` | future_rates | 98,064 |
| `booking_lead_time_avg` | future_rates | 101,376 |
| `length_of_stay_avg` | future_rates | 101,376 |
| `min_nights_avg` | future_rates | 13,067 |
| `date` | reviews | 1 |
| `num_reviews` | reviews | 1 |
| `reviewers` | reviews | 1 |

Some missing booking fields may be expected when there are no reservations. Their cause has not been confirmed for every row. Missing cohost fields may mean no cohost rather than a data error.

### Zeros and high values

- Past rates contain **44,875** zero-reservation rows; future rates contain **98,064**. The same counts have zero occupancy and revenue. These zeros were retained, not treated as missing automatically.
- Listings contain **2,903** zero cleaning fees, **8,372** zero extra-guest fees, and **1,553** zero bathroom values. A zero fee can be legitimate; zero bathrooms needs contextual review.
- High monetary values were flagged using `Q3 + 3 × IQR` for each field across the dataset. Values were retained. Counts are field-level flags, not unique suspicious records.
- Examples: historical `rate_avg` has **3,927** high-value flags; historical `revenue` has **4,538**; listings `ttm_avg_rate` has **313**.
- This global outlier screen does not adjust for city, property size, or currency. Especially for `native_*` amounts, flags can reflect different currency units rather than unusual properties.

### Checks that found no problems

For the current cleaned outputs:

- No exact duplicate rows were removed, and no conflicting `(market, listing_id)` listing keys or `(market, listing_id, date)` dated keys were found.
- No listing IDs appeared in multiple markets. The script nevertheless preserves market provenance rather than assuming every repeated ID is an error.
- All rate and review records matched a listing using `(market, listing_id)` after quarantine.
- All parsed dates were within the snapshot windows and on the first of a month. One review date remains missing because it could not be parsed.
- No rate rows had occupancy differing from `reserved_days / (reserved_days + vacant_days)` by more than 0.002.
- No rate row's reserved-plus-vacant total exceeded the number of days in its month.
- No CSV records had a field count different from their header. This check did not catch the two padded listing fragments, so key validation and unnamed-field checks were also necessary.
- Nonmissing reviewer values passed JSON-array validation. This does not verify that each reviewer ID is valid or that array lengths match review counts.

### Currency and category limitations

Currency codes are trimmed and uppercased; room type, listing type, and cancellation policy are lowercased with spaces/hyphens normalized to underscores. Category inventories are recorded in the report. These transformations do not prove that every category is semantically correct.

`native_*` monetary fields remain in local currency. No currency conversion was performed and no exchange rates were invented. Native values must not be summed or compared across currencies without conversion. The dashboard currently uses source standardized `rate_avg` and `revenue` fields, labels them in source units, and excludes native fields. The currency basis of standardized fields should be confirmed before labeling them as a specific currency.

## 2. Cleaning workflow

### Inputs and outputs

Raw input folder: `Team_KIT_CS133_Submission_100_Cities-MODIFIED/`.

`data_cleaning.py` writes the same four filenames into `clean/`:

- `clean/listings.csv`
- `clean/past_rates.csv`
- `clean/future_rates.csv`
- `clean/reviews.csv`

Additional outputs are `clean/quality_report.json` and rejected listing fragments under `clean/review/`. Original files are not overwritten.

### Steps performed

1. **Inspect CSV structure.** Read with Python's CSV parser and compare record widths against the header. Quoted commas and embedded newlines are handled by the parser.
2. **Read source values as strings.** This preserves large listing and host identifiers without floating-point rounding.
3. **Quarantine malformed records.** Require numeric listing IDs and market slugs. Records with populated unnamed fields are also quarantined. Save their original parsed values for investigation.
4. **Remove empty export columns.** Drop unnamed columns that are empty after quarantine.
5. **Normalize whitespace.** Trim fields except listing names/descriptions; convert empty strings to missing values.
6. **Validate dates and repair the confirmed typo.** Accept source `M/D/YY` and ISO dates, apply the evidence-backed May 2026 repair, and write ISO `YYYY-MM-DD` output. Unrecoverable dates become missing and are reported.
7. **Check snapshot classification.** Historical rates and reviews use August 2025–July 2026; future rates use August 2026–July 2027. These windows refer to the July 2026 snapshot, not today's date. Out-of-window/non-month-start dates are flagged, not automatically reassigned.
8. **Normalize boolean and categorical fields.** Recognize true/false, yes/no, and 1/0; log unknown boolean values before replacing them with missing. Standardize category casing and separators.
9. **Convert numeric fields.** Invalid text and infinite values become missing. Check nonnegative measures, occupancy in `[0, 1]`, ratings in `[0, 5]`, latitude in `[-90, 90]`, and longitude in `[-180, 180]`. Log invalid examples.
10. **Check relationships and consistency.** Check duplicate keys, cross-market IDs, listing joins, rate day totals, occupancy arithmetic, reviewer-array syntax, currency/category inventories, missingness, zeros, and high monetary values.
11. **Handle duplicates conservatively.** Remove exact duplicates only; report conflicting duplicate keys. Aggregation refuses conflicting keys until they are resolved.
12. **Write and verify outputs.** Write cleaned CSVs, read them back, and verify row counts and column names. Save the quality report.

## 3. Processing and dashboard responsibilities

`data_processing.py` reads `clean/` rather than editing raw data. If default clean files are absent, it invokes cleaning. After changing raw inputs or cleaning rules, run cleaning again explicitly to avoid stale outputs.

Monthly summaries group historical rates by market and date:

- Average daily rate: mean of observed `rate_avg` values.
- Average monthly revenue per listing: mean of observed `revenue` values.
- Sample listing count: distinct listing IDs in that market-month.
- Occupancy: sum of reserved days divided by sum of reserved-plus-vacant days. A zero denominator produces missing occupancy.

`app.py` renders city comparison bars and monthly trend lines. City bars average the monthly summary values, so occupancy bars are means of monthly occupancy rather than one pooled annual occupancy. Future rates and review activity are not yet charted. Future rates represent forward-looking information from the snapshot, not confirmed historical outcomes.

## 4. Remaining review work

- Investigate remaining listing field-alignment issues rather than treating missing-value conversion as a complete repair.
- Recover the damaged Lisbon review record only if an authoritative source establishes the correct date and count.
- Review missingness and zeros in context before choosing any imputation policy.
- Review monetary outliers within cities and comparable properties; convert native currencies before cross-currency analysis.
- Confirm standardized monetary units before assigning a currency symbol.
- Add semantic category validation and reviewer-ID/count consistency checks if needed.
- Treat results as descriptions of the sampled listings, not representative city-wide market estimates.

## 5. Reproduce the pipeline

From the repository folder, after installing `requirements.txt`:

```sh
source .venv/bin/activate
python data_cleaning.py
python data_processing.py
python app.py
```

The date repair, cleaned row counts and schemas, two-row quarantine, dashboard page response, and callbacks for all metrics and empty selections were verified during implementation. These checks establish that the current pipeline runs; they do not resolve every reported quality issue.

## Appendix: complete missing-value counts

These counts are generated from the current quality report. Fields without missing values are omitted.

| Dataset | Field | Missing values |
|---|---|---:|
| listings | `amenities` | 4 |
| listings | `baths` | 3 |
| listings | `bedrooms` | 1,897 |
| listings | `beds` | 112 |
| listings | `cancellation_policy` | 3 |
| listings | `checkin_time` | 2,050 |
| listings | `checkout_time` | 1,522 |
| listings | `cleaning_fee` | 112 |
| listings | `cohost_ids` | 7,612 |
| listings | `cohost_names` | 7,612 |
| listings | `cover_photo_url` | 12 |
| listings | `currency` | 2 |
| listings | `description` | 1,003 |
| listings | `exact_location` | 980 |
| listings | `extra_guest_fee` | 445 |
| listings | `guest_favorite` | 996 |
| listings | `guests` | 1,508 |
| listings | `host_id` | 2 |
| listings | `host_name` | 8 |
| listings | `instant_book` | 6,380 |
| listings | `l90d_adjusted_occupancy` | 3 |
| listings | `l90d_adjusted_revpar` | 2 |
| listings | `l90d_adjusted_revpar_native` | 2 |
| listings | `l90d_available_days` | 2 |
| listings | `l90d_avg_length_of_stay` | 2 |
| listings | `l90d_avg_min_nights` | 2 |
| listings | `l90d_avg_rate` | 2 |
| listings | `l90d_avg_rate_native` | 2 |
| listings | `l90d_blocked_days` | 2 |
| listings | `l90d_occupancy` | 2 |
| listings | `l90d_reserved_days` | 2 |
| listings | `l90d_revenue` | 2 |
| listings | `l90d_revenue_native` | 2 |
| listings | `l90d_revpar` | 2 |
| listings | `l90d_revpar_native` | 2 |
| listings | `l90d_total_days` | 3 |
| listings | `latitude` | 2 |
| listings | `longitude` | 2 |
| listings | `min_nights` | 3 |
| listings | `num_reviews` | 24 |
| listings | `photo_urls` | 977 |
| listings | `photos_count` | 12 |
| listings | `professional_management` | 115 |
| listings | `rating_accuracy` | 231 |
| listings | `rating_checkin` | 231 |
| listings | `rating_cleanliness` | 231 |
| listings | `rating_communication` | 231 |
| listings | `rating_location` | 231 |
| listings | `rating_overall` | 231 |
| listings | `rating_value` | 232 |
| listings | `registration` | 5 |
| listings | `single_fee_structure` | 640 |
| listings | `superhost` | 2 |
| listings | `ttm_adjusted_occupancy` | 3 |
| listings | `ttm_adjusted_revpar` | 2 |
| listings | `ttm_adjusted_revpar_native` | 2 |
| listings | `ttm_available_days` | 2 |
| listings | `ttm_avg_length_of_stay` | 2 |
| listings | `ttm_avg_min_nights` | 2 |
| listings | `ttm_avg_rate` | 2 |
| listings | `ttm_avg_rate_native` | 2 |
| listings | `ttm_blocked_days` | 2 |
| listings | `ttm_occupancy` | 2 |
| listings | `ttm_reserved_days` | 2 |
| listings | `ttm_revenue` | 2 |
| listings | `ttm_revenue_native` | 2 |
| listings | `ttm_revpar` | 2 |
| listings | `ttm_revpar_native` | 2 |
| listings | `ttm_total_days` | 2 |
| past_rates | `booked_rate_avg` | 44,875 |
| past_rates | `booking_lead_time_avg` | 49,441 |
| past_rates | `length_of_stay_avg` | 49,441 |
| past_rates | `min_nights_avg` | 2,331 |
| past_rates | `native_booked_rate_avg` | 44,875 |
| future_rates | `booked_rate_avg` | 98,064 |
| future_rates | `booking_lead_time_avg` | 101,376 |
| future_rates | `length_of_stay_avg` | 101,376 |
| future_rates | `min_nights_avg` | 13,067 |
| future_rates | `native_booked_rate_avg` | 98,064 |
| reviews | `date` | 1 |
| reviews | `num_reviews` | 1 |
| reviews | `reviewers` | 1 |
