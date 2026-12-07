# Power BI handoff

Everything needed to rebuild the dashboard in Power BI Desktop. The `.pbix` itself is not
in the repo because it can only be produced on Windows with Power BI Desktop installed.

## What is here

| File | Rows | What it is |
|---|---|---|
| `fact_awards.csv` | one per award | the fact table: award value, offers received, set-aside flag, keys |
| `dim_date.csv` | one per start date | calendar with fiscal year and fiscal quarter |
| `dim_agency.csv` | awarding agency (top 10 + "All other agencies") | |
| `dim_state.csv` | place of performance | |
| `dim_naics.csv` | NAICS code, description, subsector | |
| `dim_size_band.csv` | award size bands, in order | |
| `dim_recipient.csv` | recipient, award count, total value | |
| `measures.dax` | | every DAX measure used by the dashboard |

## Build it in Power BI Desktop (about 10 minutes)

1. **Get data > Text/CSV** for each file in this folder. In the preview, click
   *Transform Data* and set `award_amount_usd` to Decimal Number, `date_key` to Text,
   `offers_received` to Whole Number, `is_set_aside` and `in_competition_sample` to True/False.
2. In `dim_date`, set the data type of `date` to Date and mark it as a date table
   (*Table tools > Mark as date table*). Set `date_key` in the fact table to Text so it joins.
3. **Model view** - create these relationships (all one-to-many, single direction,
   from dimension to fact):
   - `dim_date[date_key]` -> `fact_awards[date_key]`
   - `dim_agency[agency_key]` -> `fact_awards[agency_key]`
   - `dim_state[state_key]` -> `fact_awards[state_key]`
   - `dim_naics[naics_key]` -> `fact_awards[naics_key]`
   - `dim_size_band[size_band_key]` -> `fact_awards[size_band_key]`
   - `dim_recipient[recipient_key]` -> `fact_awards[recipient_key]`
4. **New measure** for each block in `measures.dax` (Modeling > New measure).
5. **Build the page** to match the HTML dashboard:
   - Card visuals: `Awards`, `Total Award Value`, `Median Award`, `Top 1% Awards Value Share`,
     `Single Offer Share %`, `Median Offers`.
   - Clustered column: `Total Award Value` by `dim_date[fiscal_year]`.
   - Bar chart: `Total Award Value` by `dim_agency[agency_key]`, sorted descending.
   - Bar chart: `Total Award Value` by `dim_state[state_key]`, top 12 by value.
   - Clustered column: `Awards` and `Total Award Value` by `dim_size_band[size_band_key]`.
     To plot both shares, add `DIVIDE([Awards], CALCULATE([Awards], ALL(dim_size_band)))`
     and the equivalent value share measure.
   - Column chart: `Single Offer Share %` by `dim_size_band[size_band_key]`, with the sample
     count as a tooltip (`Sample Awards`).
   - Line chart: `Total Award Value` by `dim_date[date]` for the cumulative concentration view,
     or use a scatter of award value by rank if you prefer the exact curve.
6. **Slicers**: `dim_date[fiscal_year]`, `dim_agency[agency_key]`, `dim_state[state_key]`.
7. Add a text box with the caveats from the root README. The competition measures are only
   meaningful on the sample: always put `in_competition_sample = TRUE` in the filter for them,
   which the measures already do.

## Two things that will bite you

- **Do not average award values across size bands** and call it a market rate. The distribution is
  extremely skewed: the mean is ~16x the median.
- **The competition measures are sample-based.** If you remove the `in_competition_sample` filter
  from a visual, blanks in `offers_received` will silently drag the share down.
