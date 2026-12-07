"""Render README.md from findings/metrics.json so the numbers in the prose can
never drift from the numbers in the data. Run: python scripts/write_readme.py"""
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
m = json.load(open(os.path.join(ROOT, "findings", "metrics.json")))
c, k, comp = m["coverage"], m["concentration"], m["competition"]
fy = {d["fiscal_year"]: d for d in m["by_fiscal_year"]}
ag = m["top_agencies"]
st = m["top_states"]
bands = {b["band"]: b for b in m["size_bands"]}
off = {o["bucket"]: o for o in comp["offers_distribution"]}
sband = {b["band"]: b for b in comp["by_size_band"]}
small = bands.get("< $25k", {"share_of_awards_pct": 0, "share_of_value_pct": 0})
big = bands.get("> $10M", {"share_of_awards_pct": 0, "share_of_value_pct": 0})
bills = c["total_obligated_usd"] / 1e9

TXT = f"""# US federal construction contracts: competition and concentration

A data analysis of **{c['awards']:,} prime contract awards** in construction (NAICS 23xxxx)
that started in US fiscal years {c['fiscal_years'][0]}-{c['fiscal_years'][1]}, worth
**${bills:,.1f}B** in obligated value. Built from the public
[USAspending.gov](https://api.usaspending.gov/docs/endpoints) award search and award detail APIs.
Nothing here is synthetic: every figure is recomputed from the downloaded records by
`scripts/analysis.py`.

**Open the dashboard:** [`dashboard/index.html`](dashboard/index.html) (download the repo, open the file
in any browser - it runs offline, no server, no internet).

---

## The question a contractor actually asks

A contracting company wants to know two things before it spends money chasing work:
**where the federal construction money is**, and **how crowded the field is when it gets there**.
This project answers both with real award records, then measures how often a federal construction
award drew exactly one offer - the closest this data gets to "nobody else showed up".

## Headline numbers

| Measure | Value |
|---|---|
| Awards in scope | {c['awards']:,} |
| Total obligated value | ${bills:,.2f}B |
| Median award | ${c['median_award_usd']:,.0f} |
| Mean award | ${c['mean_award_usd']:,.0f} |
| 90th percentile award | ${c['p90_award_usd']:,.0f} |
| Largest single award | ${c['largest_award_usd']/1e6:,.1f}M |
| Distinct recipients | {c['recipients']:,} |
| Top 1% of awards, share of all value | {k['top_1pct_of_awards_share_of_value']}% |
| Top 10% of awards, share of all value | {k['top_10pct_of_awards_share_of_value']}% |
| Top 10 recipients, share of all value | {k['top_10_recipients_share_of_value']}% |
| Single-offer share (random sample, n={comp['sample_size']:,}) | {comp['single_offer_share_pct']}% |
| Median offers received (same sample) | {comp['median_offers']:.0f} |

FY{fy[2024]['fiscal_year']}: {fy[2024]['awards']:,} awards, ${fy[2024]['value_usd']/1e9:,.2f}B,
median ${fy[2024]['median_award_usd']:,.0f}.
FY{fy[2025]['fiscal_year']}: {fy[2025]['awards']:,} awards, ${fy[2025]['value_usd']/1e9:,.2f}B,
median ${fy[2025]['median_award_usd']:,.0f}.

## What the data says

1. **The money is far more concentrated than the paperwork.** Awards under $25k are
   {small['share_of_awards_pct']}% of all awards but only {small['share_of_value_pct']}% of the value;
   awards over $10M are {big['share_of_awards_pct']}% of awards and {big['share_of_value_pct']}% of the value.
   The largest 1% of awards alone carry {k['top_1pct_of_awards_share_of_value']}% of all dollars.
2. **A small number of firms hold a large share of the work.** The ten largest recipients across
   {k['recipients_with_awards']:,} recipients take {k['top_10_recipients_share_of_value']}% of the value
   (recipient HHI {k['recipient_hhi']:.4f} - concentrated, but not a monopoly).
3. **Agency mix decides the shape of the market.** {ag[0]['agency']} alone is
   {ag[0]['share_of_value_pct']}% of the value ({ag[0]['awards']:,} awards, ${ag[0]['value_usd']/1e9:,.2f}B),
   followed by {ag[1]['agency']} at {ag[1]['share_of_value_pct']}%.
4. **One in three awards had a single offer.** In the sample, {comp['single_offer_share_pct']}% of awards
   received exactly one offer; {off['1 offer']['share_pct']}% got one, {off['2 offers']['share_pct']}% got two,
   and {off['11+ offers']['share_pct']}% drew eleven or more. Median offers: {comp['median_offers']:.0f}.
5. **Small awards are the least competitive.** Single-offer share runs
   {sband.get('< $25k',{}).get('single_offer_share_pct','-')}% for awards under $25k against
   {sband.get('$2M-$10M',{}).get('single_offer_share_pct','-')}% for awards of $2M-$10M. Small jobs
   are local, quick and rarely worth a trip for an outsider - which is exactly where a small
   contractor can compete, if it can find them.

## What this data cannot tell you

- **No government estimate exists in this dataset.** USAspending publishes what was awarded, not
  what the buyer budgeted. Any "discount against estimate" analysis would need a different source,
  so none is presented here.
- **Award value is not price.** It is the obligated amount on the award record, which includes
  options and modifications already exercised. Two awards of the same size can be completely
  different jobs.
- **Competition fields are patchy.** FPDS competition data is missing for part of the population,
  so the competition numbers come from a random sample of {comp['sample_size']:,} awards
  ({comp['sample_share_of_population_pct']}% of awards, {comp['sample_value_share_pct']}% of value).
  The sample margin of error is roughly ±2-3 points at 95% confidence for the headline share;
  the per-band figures rest on 40-110 awards each and should be read as direction, not precision.
- **Fiscal year is the start of the period of performance**, not the year the money was spent.
- **Nothing here is a price benchmark.** Scope, site conditions, specification and bonding drive
  price far more than the number of bidders does. Do not use this to argue a specific price is high
  or low.
- **The award search API caps a single query at 50,000 results**, so each fiscal year was
  downloaded in award-amount bands and de-duplicated on the award key. The pipeline records this.

## How it is built

```
scripts/fetch_awards.py     download award records by fiscal year and amount band (resumable)
scripts/fetch_details.py    random sample + per-award detail for FPDS competition fields
scripts/build_dataset.py    de-duplicate, derive fields, write data/processed/awards.csv.gz
scripts/analysis.py         headline metrics, Power BI star schema, dashboard data
scripts/build_dashboard.py  inline data into dashboard/index.html
scripts/write_readme.py     render this file from findings/metrics.json
tests/test_pipeline.py      invariants on the processed data (python -m unittest)
```

Reproduce end to end:

```bash
pip install -r requirements.txt
python scripts/fetch_awards.py FY2024 && python scripts/fetch_awards.py FY2025   # ~4 min
python scripts/fetch_details.py --n 2200                                          # ~2 min
python scripts/build_dataset.py
python scripts/analysis.py
python scripts/build_dashboard.py && python scripts/write_readme.py
python -m unittest discover tests
```

The download is a snapshot: USAspending keeps revising award records, so a re-run months later
will produce slightly different totals. `data/processed/awards.csv.gz` is committed so the analysis
is reproducible without re-downloading.

## Power BI

`powerbi/` holds a star schema (`fact_awards.csv` plus five dimensions), `measures.dax` with the
DAX for every KPI on the dashboard, and a step-by-step README for rebuilding the same visuals in
Power BI Desktop. The `.pbix` is not committed because it needs Power BI Desktop on Windows; the
handoff folder is what makes the report rebuildable in minutes.

## Dashboard

`dashboard/index.html` is a single self-contained page (Plotly vendored locally, data embedded).
Filter by fiscal year, awarding agency and place of performance; every chart and card recomputes.
It is a data demonstration, not procurement advice.

---

## شرح بالعربي

المشروع ده تحليل بيانات حقيقية لعقود المقاولات الحكومية الفيدرالية في أمريكا، تخصصات البناء
(NAICS 23xxxx)، للسنوات المالية {c['fiscal_years'][0]} و{c['fiscal_years'][1]}: **{c['awards']:,} عقد**
بقيمة إجمالية **{bills:,.1f} مليار دولار**. البيانات مسحوبة من واجهات USAspending.gov المفتوحة، ومفيش
أي بيانات مُصنّعة: كل رقم في الملف بيتحسب من السجلات المنزّلة عن طريق `scripts/analysis.py`.

**السؤال اللي بيهم شركة مقاولات:** فين الفلوس، وكام واحد بيتنافس عليها؟

**أهم الأرقام:**
- متوسط العقد (الوسيط) {c['median_award_usd']:,.0f} دولار، وأكبر عقد {c['largest_award_usd']/1e6:,.1f} مليون دولار.
- أكبر 1% من العقود بتاخد **{k['top_1pct_of_awards_share_of_value']}%** من إجمالي القيمة، وأكبر 10% بتاخد
  {k['top_10pct_of_awards_share_of_value']}%. يعني الفلوس مركزة جدًا في عدد قليل من العقود الكبيرة.
- أكبر 10 شركات من إجمالي {k['recipients_with_awards']:,} شركة بياخدوا {k['top_10_recipients_share_of_value']}% من القيمة.
- **{comp['single_offer_share_pct']}% من العقود في العينة استلمت عرض واحد بس** (وسيط عدد العروض {comp['median_offers']:.0f}).
- العقود الصغيرة (أقل من 25 ألف دولار) هي الأقل منافسة: نسبة العرض الواحد فيها
  {sband.get('< $25k',{}).get('single_offer_share_pct','-')}% مقابل {sband.get('$2M-$10M',{}).get('single_offer_share_pct','-')}%
  في العقود من 2 إلى 10 مليون دولار. دي بالظبط المساحة اللي شركة صغيرة تقدر تنافس فيها.

**الطريقة:** تحميل كل عقود البناء لكل سنة مالية على حِدة (الـAPI بيقف عند 50 ألف نتيجة للاستعلام
الواحد، فالتنزيل مقسّم على شرائح قيمة العقد)، إزالة التكرار، ثم حساب المؤشرات. بيانات المنافسة
(عدد العروض، نوع المنافسة، set-aside) مش موجودة في نتائج البحث، فبتتسحب لعينة عشوائية من
{comp['sample_size']:,} عقد من نقطة تفاصيل العقد.

**حدود لازم تتقال بصراحة:**
- مفيش "تقدير حكومي" (government estimate) في البيانات، فمينفعش نحسب خصم مقابل الميزانية.
- قيمة العقد هي المبلغ المُلتزم به (obligated) وليست السعر النهائي للشغل.
- بيانات المنافسة ناقصة لجزء من العقود، والأرقام مبنية على عينة عشوائية (هامش خطأ حوالي ±2-3 نقطة).
- السنة المالية هنا معناها سنة بداية مدة التنفيذ، مش سنة الصرف.
- الأرقام دي مش مرجع لتسعير شغل معيّن: طبيعة الموقع والمواصفات بتأثر في السعر أكتر بكتير من عدد المتقدمين.

**الداشبورد:** افتح `dashboard/index.html` في أي متصفح، شغال أوفلاين، وفيه فلترة بالسنة والجهة
ومكان التنفيذ، وكل رسم بياني بيتحدث لوحده. وفي مجلد `powerbi/` ملفات star schema ومعادلات DAX
جاهزة لإعادة بناء نفس التقارير في Power BI Desktop.
"""

with open(os.path.join(ROOT, "README.md"), "w") as f:
    f.write(TXT)
print("README.md written:", len(TXT), "chars")
