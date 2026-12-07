"""Headline numbers, Power BI star-schema export and dashboard data.

Reads data/processed/awards.csv and writes:
  findings/metrics.json        machine-readable results
  findings/findings.md         the numbers as a short report
  dashboard/data.json          compact rows + dimension labels for the dashboard
  powerbi/*.csv                star schema (fact + dimensions)
  powerbi/measures.dax         DAX measures matching the dashboard KPIs
Run: python scripts/analysis.py
"""
import json
import os

import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data", "processed", "awards.csv")
if not os.path.exists(DATA):
    DATA += ".gz"
FIND = os.path.join(ROOT, "findings")
DASH = os.path.join(ROOT, "dashboard")
PBI = os.path.join(ROOT, "powerbi")


def pct(x):
    return round(float(x) * 100, 1)


def main():
    for d in (FIND, DASH, PBI):
        os.makedirs(d, exist_ok=True)
    df = pd.read_csv(DATA)
    df["award_amount"] = pd.to_numeric(df["award_amount"], errors="coerce")
    df = df.dropna(subset=["award_amount"])
    df = df[df["award_amount"] > 0]
    m = {"coverage": {}}

    m["coverage"] = {
        "awards": int(len(df)),
        "total_obligated_usd": round(float(df["award_amount"].sum()), 2),
        "fiscal_years": sorted(int(x) for x in df["fiscal_year"].unique()),
        "median_award_usd": round(float(df["award_amount"].median()), 2),
        "mean_award_usd": round(float(df["award_amount"].mean()), 2),
        "p90_award_usd": round(float(df["award_amount"].quantile(0.9)), 2),
        "largest_award_usd": round(float(df["award_amount"].max()), 2),
        "recipients": int(df["recipient_name"].nunique()),
        "agencies": int(df["agency"].nunique()),
        "states": int(df["state"].nunique()),
    }

    by_fy = df.groupby("fiscal_year").agg(awards=("award_amount", "size"),
                                          value=("award_amount", "sum"),
                                          median_usd=("award_amount", "median"))
    m["by_fiscal_year"] = [{"fiscal_year": int(k), "awards": int(v.awards),
                            "value_usd": round(float(v.value), 2),
                            "median_award_usd": round(float(v.median_usd), 2)}
                           for k, v in by_fy.iterrows()]

    # concentration
    s = df["award_amount"].sort_values(ascending=False).reset_index(drop=True)
    top1 = s.head(max(1, int(round(0.01 * len(s)))))
    top10pct = s.head(int(round(0.10 * len(s))))
    rec = df.groupby("recipient_name")["award_amount"].sum().sort_values(ascending=False)
    hhi = float(((rec / rec.sum()) ** 2).sum())
    m["concentration"] = {
        "top_1pct_of_awards_share_of_value": pct(top1.sum() / s.sum()),
        "top_10pct_of_awards_share_of_value": pct(top10pct.sum() / s.sum()),
        "top_10_recipients_share_of_value": pct(rec.head(10).sum() / rec.sum()),
        "recipients_with_awards": int(len(rec)),
        "recipient_hhi": round(hhi, 5),
    }

    # size distribution
    bands = df.groupby("size_band", observed=False)["award_amount"].agg(["size", "sum"])
    m["size_bands"] = [{"band": str(k), "awards": int(v["size"]),
                        "share_of_awards_pct": pct(v["size"] / len(df)),
                        "share_of_value_pct": pct(v["sum"] / df["award_amount"].sum())}
                       for k, v in bands.iterrows()]

    # agencies and states
    ag = df.groupby("agency")["award_amount"].agg(["size", "sum"]).sort_values("sum", ascending=False)
    m["top_agencies"] = [{"agency": k, "awards": int(v["size"]), "value_usd": round(float(v["sum"]), 2),
                          "share_of_value_pct": pct(v["sum"] / df["award_amount"].sum())}
                         for k, v in ag.head(10).iterrows()]
    st = df.groupby("state")["award_amount"].agg(["size", "sum"]).sort_values("sum", ascending=False)
    m["top_states"] = [{"state": k, "awards": int(v["size"]), "value_usd": round(float(v["sum"]), 2)}
                       for k, v in st.head(15).iterrows()]

    # competition (sample only)
    smp = df.dropna(subset=["offers"]).copy()
    smp["offers"] = pd.to_numeric(smp["offers"], errors="coerce")
    smp = smp.dropna(subset=["offers"])
    comp = {"sample_size": int(len(smp)),
            "sample_share_of_population_pct": pct(len(smp) / len(df)),
            "sample_value_share_pct": pct(smp["award_amount"].sum() / df["award_amount"].sum()),
            "single_offer_share_pct": pct((smp["offers"] == 1).mean()),
            "median_offers": float(smp["offers"].median()),
            "mean_offers": round(float(smp["offers"].mean()), 2)}
    bins = [(1, 1, "1 offer"), (2, 2, "2 offers"), (3, 5, "3-5 offers"),
            (6, 10, "6-10 offers"), (11, 10 ** 6, "11+ offers")]
    comp["offers_distribution"] = [
        {"bucket": label, "awards": int(((smp["offers"] >= lo) & (smp["offers"] <= hi)).sum()),
         "share_pct": pct(((smp["offers"] >= lo) & (smp["offers"] <= hi)).mean())}
        for lo, hi, label in bins]
    by_band = smp.groupby("size_band", observed=False).agg(n=("offers", "size"),
                                                           single=("offers", lambda x: (x == 1).mean()),
                                                           med=("offers", "median"))
    comp["by_size_band"] = [{"band": str(k), "sample_n": int(v.n),
                             "single_offer_share_pct": pct(v.single),
                             "median_offers": float(v.med)}
                            for k, v in by_band.iterrows() if v.n > 0]
    comp["by_fiscal_year"] = [{"fiscal_year": int(k), "sample_n": int(v["offers"].size),
                               "single_offer_share_pct": pct((v["offers"] == 1).mean()),
                               "median_offers": float(v["offers"].median())}
                              for k, v in smp.groupby("fiscal_year")]
    comp["extent_competed"] = [{"label": str(k), "awards": int(v),
                                "share_pct": pct(v / len(smp))}
                               for k, v in smp["extent_label"].value_counts().head(6).items()]
    comp["set_aside_share_of_awards_pct"] = pct(smp["is_set_aside"].mean())
    comp["set_aside_share_of_value_pct"] = pct(smp.loc[smp["is_set_aside"], "award_amount"].sum()
                                               / smp["award_amount"].sum())
    # does more competition mean a smaller award? compare medians, with sample n
    m["competition"] = comp

    # duration
    m["duration_median_days"] = (None if df["duration_days"].isna().all()
                                 else int(df["duration_days"].median()))

    with open(os.path.join(FIND, "metrics.json"), "w") as f:
        json.dump(m, f, indent=2)

    # ---------- dashboard payload: compact rows + dimension labels ----------
    ags = [a["agency"] for a in m["top_agencies"]]
    df["agency_g"] = np.where(df["agency"].isin(ags), df["agency"], "All other agencies")
    df["state_g"] = df["state"].fillna("Not reported")
    sectors = sorted(df["naics_sector"].dropna().unique())
    band_order = ["< $25k", "$25k-$100k", "$100k-$500k", "$500k-$2M", "$2M-$10M", "> $10M"]
    a_idx = {v: i for i, v in enumerate(sorted(df["agency_g"].unique()))}
    s_idx = {v: i for i, v in enumerate(sorted(df["state_g"].unique()))}
    n_idx = {v: i for i, v in enumerate(sectors)}
    b_idx = {v: i for i, v in enumerate(band_order)}
    rows = []
    for r in df.itertuples():
        rows.append([int(r.fiscal_year) - 2024, a_idx[r.agency_g], s_idx[r.state_g],
                     n_idx.get(r.naics_sector, -1), b_idx.get(str(r.size_band), -1),
                     round(float(r.award_amount), 2),
                     -1 if pd.isna(r.offers) else int(r.offers)])
    payload = {"rows": rows,
               "dims": {"agency": list(a_idx.keys()), "state": list(s_idx.keys()),
                        "naics": sectors, "size": band_order},
               "metrics": m}
    with open(os.path.join(DASH, "data.json"), "w") as f:
        json.dump(payload, f, separators=(",", ":"))

    # ---------- Power BI star schema ----------
    fact = pd.DataFrame({
        "award_key": df["award_key"], "award_id": df["award_id"],
        "date_key": pd.to_datetime(df["start_date"]).dt.strftime("%Y%m%d"),
        "agency_key": df["agency_g"], "sub_agency": df["sub_agency"],
        "state_key": df["state_g"], "naics_key": df["naics_code"],
        "size_band_key": df["size_band"].astype(str),
        "recipient_key": df["recipient_name"],
        "award_amount_usd": df["award_amount"].round(2),
        "duration_days": df["duration_days"],
        "offers_received": df["offers"],
        "extent_competed": df["extent_label"],
        "set_aside": df["set_aside"],
        "is_set_aside": df["is_set_aside"],
        "fiscal_year": df["fiscal_year"],
        "in_competition_sample": df["offers"].notna(),
    })
    fact.to_csv(os.path.join(PBI, "fact_awards.csv"), index=False)
    dim_date = pd.DataFrame({"date_key": pd.to_datetime(df["start_date"]).dt.strftime("%Y%m%d").unique()})
    dim_date["date"] = pd.to_datetime(dim_date["date_key"], format="%Y%m%d")
    dim_date["year"] = dim_date["date"].dt.year
    dim_date["month"] = dim_date["date"].dt.month
    dim_date["month_name"] = dim_date["date"].dt.strftime("%b")
    dim_date["fiscal_year"] = dim_date["year"] + (dim_date["month"] >= 10)
    dim_date["fiscal_quarter"] = "Q" + (((dim_date["month"] - 10) % 12) // 3 + 1).astype(str)
    dim_date.sort_values("date").to_csv(os.path.join(PBI, "dim_date.csv"), index=False)
    pd.DataFrame({"agency_key": sorted(df["agency_g"].unique())}).to_csv(
        os.path.join(PBI, "dim_agency.csv"), index=False)
    pd.DataFrame({"state_key": sorted(df["state_g"].unique())}).to_csv(
        os.path.join(PBI, "dim_state.csv"), index=False)
    naics = (df[["naics_code", "naics_desc", "naics_sector"]].dropna()
             .drop_duplicates("naics_code").rename(columns={"naics_code": "naics_key"}))
    naics.to_csv(os.path.join(PBI, "dim_naics.csv"), index=False)
    pd.DataFrame({"size_band_key": band_order}).to_csv(
        os.path.join(PBI, "dim_size_band.csv"), index=False)
    recs = (df.groupby("recipient_name")["award_amount"].agg(["size", "sum"]).reset_index()
            .rename(columns={"recipient_name": "recipient_key", "size": "awards",
                             "sum": "total_value_usd"}))
    recs.sort_values("total_value_usd", ascending=False).to_csv(
        os.path.join(PBI, "dim_recipient.csv"), index=False)

    write_findings(m)
    print(json.dumps({k: m[k] for k in ("coverage", "concentration", "competition")}, indent=2)[:2000])


def write_findings(m):
    c, k, comp = m["coverage"], m["concentration"], m["competition"]
    lines = []
    lines.append("# Headline findings\n")
    lines.append("Generated by `scripts/analysis.py` from `data/processed/awards.csv`. "
                 "Every number below is computed from the downloaded data, not estimated.\n")
    lines.append("## Coverage\n")
    lines.append(f"- {c['awards']:,} prime contract awards in construction NAICS (23xxxx) "
                 f"starting in US fiscal years {', '.join('FY%d' % y for y in c['fiscal_years'])}.")
    lines.append(f"- ${c['total_obligated_usd']/1e9:,.2f}B total award value; median award "
                 f"${c['median_award_usd']:,.0f}, mean ${c['mean_award_usd']:,.0f}.")
    lines.append(f"- {c['recipients']:,} distinct recipients, {c['agencies']} awarding agencies, "
                 f"{c['states']} place-of-performance codes.\n")
    lines.append("## Where the money is\n")
    lines.append(f"- The largest 1% of awards hold {k['top_1pct_of_awards_share_of_value']}% of all "
                 f"award value; the largest 10% hold {k['top_10pct_of_awards_share_of_value']}%.")
    lines.append(f"- The ten largest recipients hold {k['top_10_recipients_share_of_value']}% of value "
                 f"across {k['recipients_with_awards']:,} recipients (HHI {k['recipient_hhi']:.4f}).")
    for a in m["top_agencies"][:5]:
        lines.append(f"- {a['agency']}: {a['awards']:,} awards, ${a['value_usd']/1e9:,.2f}B "
                     f"({a['share_of_value_pct']}% of value).")
    lines.append("")
    lines.append("## Competition (random sample with FPDS detail)\n")
    lines.append(f"- Sample: {comp['sample_size']:,} awards ({comp['sample_share_of_population_pct']}% "
                 f"of the population, {comp['sample_value_share_pct']}% of its value).")
    lines.append(f"- {comp['single_offer_share_pct']}% received exactly one offer; median offers "
                 f"{comp['median_offers']:.0f}.")
    for b in comp["offers_distribution"]:
        lines.append(f"  - {b['bucket']}: {b['awards']:,} awards ({b['share_pct']}%)")
    lines.append(f"- Set-aside awards are {comp['set_aside_share_of_awards_pct']}% of sampled awards "
                 f"and {comp['set_aside_share_of_value_pct']}% of sampled value.")
    lines.append("")
    lines.append("## What this data cannot tell you\n")
    lines.append("- There is no government estimate in this dataset, so no discount-against-estimate "
                 "can be computed. Award value is the obligated amount, not a price against a budget.")
    lines.append("- Competition fields come from FPDS and are missing for many awards; the sample "
                 "measures what was reported, not what happened.")
    lines.append("- Awards are attributed to the fiscal year their period of performance starts, "
                 "which is not the year the money was spent.")
    lines.append("- Scope, site conditions and specification drive price far more than competition "
                 "does; nothing here is a benchmark price for a specific job.")
    with open(os.path.join(FIND, "findings.md"), "w") as f:
        f.write("\n".join(lines) + "\n")


if __name__ == "__main__":
    main()
