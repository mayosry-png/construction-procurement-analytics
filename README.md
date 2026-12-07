# US federal construction contracts: competition and concentration

A data analysis of **57,220 prime contract awards** in construction (NAICS 23xxxx)
that started in US fiscal years 2024-2025, worth
**$97.4B** in obligated value. Built from the public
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
| Awards in scope | 57,220 |
| Total obligated value | $97.44B |
| Median award | $103,083 |
| Mean award | $1,702,827 |
| 90th percentile award | $2,075,137 |
| Largest single award | $2,579.9M |
| Distinct recipients | 10,288 |
| Top 1% of awards, share of all value | 53.2% |
| Top 10% of awards, share of all value | 86.5% |
| Top 10 recipients, share of all value | 17.1% |
| Single-offer share (random sample, n=1,103) | 35.0% |
| Median offers received (same sample) | 2 |

FY2024: 30,203 awards, $49.53B,
median $106,043.
FY2025: 27,017 awards, $47.91B,
median $100,063.

## What the data says

1. **The money is far more concentrated than the paperwork.** Awards under $25k are
   26.0% of all awards but only 0.2% of the value;
   awards over $10M are 2.5% of awards and 67.5% of the value.
   The largest 1% of awards alone carry 53.2% of all dollars.
2. **A small number of firms hold a large share of the work.** The ten largest recipients across
   10,288 recipients take 17.1% of the value
   (recipient HHI 0.0052 - concentrated, but not a monopoly).
3. **Agency mix decides the shape of the market.** Department of Defense alone is
   65.9% of the value (29,464 awards, $64.17B),
   followed by Department of Homeland Security at 8.5%.
4. **One in three awards had a single offer.** In the sample, 35.0% of awards
   received exactly one offer; 35.0% got one, 15.3% got two,
   and 3.6% drew eleven or more. Median offers: 2.
5. **Small awards are the least competitive.** Single-offer share runs
   46.8% for awards under $25k against
   26.1% for awards of $2M-$10M. Small jobs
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
  so the competition numbers come from a random sample of 1,103 awards
  (1.9% of awards, 3.2% of value).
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
(NAICS 23xxxx)، للسنوات المالية 2024 و2025: **57,220 عقد**
بقيمة إجمالية **97.4 مليار دولار**. البيانات مسحوبة من واجهات USAspending.gov المفتوحة، ومفيش
أي بيانات مُصنّعة: كل رقم في الملف بيتحسب من السجلات المنزّلة عن طريق `scripts/analysis.py`.

**السؤال اللي بيهم شركة مقاولات:** فين الفلوس، وكام واحد بيتنافس عليها؟

**أهم الأرقام:**
- متوسط العقد (الوسيط) 103,083 دولار، وأكبر عقد 2,579.9 مليون دولار.
- أكبر 1% من العقود بتاخد **53.2%** من إجمالي القيمة، وأكبر 10% بتاخد
  86.5%. يعني الفلوس مركزة جدًا في عدد قليل من العقود الكبيرة.
- أكبر 10 شركات من إجمالي 10,288 شركة بياخدوا 17.1% من القيمة.
- **35.0% من العقود في العينة استلمت عرض واحد بس** (وسيط عدد العروض 2).
- العقود الصغيرة (أقل من 25 ألف دولار) هي الأقل منافسة: نسبة العرض الواحد فيها
  46.8% مقابل 26.1%
  في العقود من 2 إلى 10 مليون دولار. دي بالظبط المساحة اللي شركة صغيرة تقدر تنافس فيها.

**الطريقة:** تحميل كل عقود البناء لكل سنة مالية على حِدة (الـAPI بيقف عند 50 ألف نتيجة للاستعلام
الواحد، فالتنزيل مقسّم على شرائح قيمة العقد)، إزالة التكرار، ثم حساب المؤشرات. بيانات المنافسة
(عدد العروض، نوع المنافسة، set-aside) مش موجودة في نتائج البحث، فبتتسحب لعينة عشوائية من
1,103 عقد من نقطة تفاصيل العقد.

**حدود لازم تتقال بصراحة:**
- مفيش "تقدير حكومي" (government estimate) في البيانات، فمينفعش نحسب خصم مقابل الميزانية.
- قيمة العقد هي المبلغ المُلتزم به (obligated) وليست السعر النهائي للشغل.
- بيانات المنافسة ناقصة لجزء من العقود، والأرقام مبنية على عينة عشوائية (هامش خطأ حوالي ±2-3 نقطة).
- السنة المالية هنا معناها سنة بداية مدة التنفيذ، مش سنة الصرف.
- الأرقام دي مش مرجع لتسعير شغل معيّن: طبيعة الموقع والمواصفات بتأثر في السعر أكتر بكتير من عدد المتقدمين.

**الداشبورد:** افتح `dashboard/index.html` في أي متصفح، شغال أوفلاين، وفيه فلترة بالسنة والجهة
ومكان التنفيذ، وكل رسم بياني بيتحدث لوحده. وفي مجلد `powerbi/` ملفات star schema ومعادلات DAX
جاهزة لإعادة بناء نفس التقارير في Power BI Desktop.
