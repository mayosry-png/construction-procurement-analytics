"""Turn the raw API pages into one tidy award-level table.

- de-duplicates awards that appear in more than one download slice or year
- keeps awards whose start date falls inside the two fiscal years pulled
- attaches FPDS competition fields for the awards in the detail sample
- writes data/processed/awards.csv (one row per prime contract award)

Run: python scripts/build_dataset.py
"""
import glob
import json
import os
import sys

import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(ROOT, "data", "raw")
OUT = os.path.join(ROOT, "data", "processed")
FY_MIN, FY_MAX = 2024, 2025

EXTENT = {
    "A": "Full and open competition", "B": "Not available for competition",
    "C": "Not competed", "D": "Full and open after exclusion of sources",
    "E": "Follow-on to competed action", "F": "Competed under SAP",
    "G": "Not competed under SAP", "CDO": "Competed under SAP",
    "NDO": "Not competed", "NP": "Not available for competition",
}


def load_pages():
    rows, seen = [], set()
    for fn in sorted(glob.glob(os.path.join(RAW, "pages", "*.json"))):
        with open(fn) as f:
            page = json.load(f)
        for r in page.get("results", []):
            gid = r.get("generated_internal_id")
            if not gid or gid in seen:
                continue
            seen.add(gid)
            rows.append({
                "award_key": gid,
                "award_id": r.get("Award ID"),
                "recipient_name": (r.get("Recipient Name") or "").strip(),
                "award_amount": r.get("Award Amount"),
                "description": r.get("Description"),
                "agency": r.get("Awarding Agency"),
                "sub_agency": r.get("Awarding Sub Agency"),
                "start_date": r.get("Start Date"),
                "end_date": r.get("End Date"),
                "naics_code": (r.get("NAICS") or {}).get("code"),
                "naics_desc": (r.get("NAICS") or {}).get("description"),
                "psc_code": (r.get("PSC") or {}).get("code"),
                "psc_desc": (r.get("PSC") or {}).get("description"),
                "state": r.get("Place of Performance State Code"),
                "award_type": r.get("Contract Award Type"),
            })
    return pd.DataFrame(rows)


def load_details():
    path = os.path.join(RAW, "details.jsonl")
    recs = []
    if os.path.exists(path):
        with open(path) as f:
            for line in f:
                try:
                    recs.append(json.loads(line))
                except Exception:
                    pass
    df = pd.DataFrame(recs)
    if df.empty:
        return df
    df = df.drop_duplicates("generated_internal_id").rename(
        columns={"generated_internal_id": "award_key"})
    df["offers"] = pd.to_numeric(df["number_of_offers_received"], errors="coerce")
    df["extent_label"] = df["extent_competed"].map(EXTENT).fillna(df["extent_competed"])
    df["set_aside"] = df["type_set_aside_description"].fillna("NO SET ASIDE USED")
    df["is_set_aside"] = ~df["set_aside"].str.upper().str.startswith("NO SET ASIDE")
    return df[["award_key", "offers", "extent_label", "set_aside", "is_set_aside",
               "solicitation_procedures", "small_business_competitive",
               "total_obligation", "base_and_all_options_value", "pop_start", "pop_end"]]


def main():
    os.makedirs(OUT, exist_ok=True)
    df = load_pages()
    print("rows after de-duplication:", len(df))
    df["start_date"] = pd.to_datetime(df["start_date"], errors="coerce")
    df["end_date"] = pd.to_datetime(df["end_date"], errors="coerce")
    df["award_amount"] = pd.to_numeric(df["award_amount"], errors="coerce")
    # fiscal year of the award's start date (US federal FY: Oct 1 - Sep 30)
    df["fiscal_year"] = df["start_date"].dt.year + (df["start_date"].dt.month >= 10)
    in_scope = df["fiscal_year"].between(FY_MIN, FY_MAX) & (df["award_amount"] > 0)
    print("awards starting inside FY%d-FY%d: %d (dropped %d)"
          % (FY_MIN, FY_MAX, in_scope.sum(), (~in_scope).sum()))
    df = df[in_scope].copy()

    df["duration_days"] = (df["end_date"] - df["start_date"]).dt.days
    df.loc[(df["duration_days"] < 0) | (df["duration_days"] > 365 * 25), "duration_days"] = pd.NA
    df["naics_sector"] = df["naics_code"].str[:4].map({
        "2361": "Residential buildings", "2362": "Commercial & institutional buildings",
        "2371": "Utility systems", "2372": "Land subdivision", "2373": "Highways & streets",
        "2379": "Heavy & civil engineering", "2381": "Foundation & structure",
        "2382": "Building equipment", "2383": "Building finishing", "2389": "Specialty trade, other",
    }).fillna("Construction, other")
    df["size_band"] = pd.cut(df["award_amount"],
                             [-1, 25e3, 100e3, 500e3, 2e6, 10e6, float("inf")],
                             labels=["< $25k", "$25k-$100k", "$100k-$500k",
                                     "$500k-$2M", "$2M-$10M", "> $10M"])

    det = load_details()
    if not det.empty:
        df = df.merge(det, on="award_key", how="left")
        print("awards with competition detail:", df["offers"].notna().sum())
    else:
        df["offers"] = pd.NA

    df = df.sort_values(["fiscal_year", "award_amount"], ascending=[True, False])
    path = os.path.join(OUT, "awards.csv")
    df.to_csv(path, index=False)
    df.to_csv(path + ".gz", index=False, compression="gzip")
    print("wrote", path, "and", path + ".gz", df.shape)

    # headline diagnostics
    for fy, g in df.groupby("fiscal_year"):
        print("FY%d: %d awards, $%.1fB total, median $%s"
              % (fy, len(g), g["award_amount"].sum() / 1e9, f"{g['award_amount'].median():,.0f}"))
    s = df.dropna(subset=["offers"])
    print("detail sample n=%d, single-offer share %.1f%%, median offers %.0f"
          % (len(s), 100 * (s["offers"] == 1).mean(), s["offers"].median()))


if __name__ == "__main__":
    main()
