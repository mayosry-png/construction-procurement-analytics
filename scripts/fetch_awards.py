"""Fetch prime contract awards for construction NAICS (23xxxx) from USAspending.gov.

Why the slices: the award search API refuses page numbers past the 50,000th
result of a single query, so each fiscal year is downloaded in award-amount
bands, each comfortably under that cap. Records on a band boundary can appear
in two bands; build_dataset.py de-duplicates on the award's internal id.

Usage: python scripts/fetch_awards.py FY2025 [--budget 90]
Re-running skips pages already on disk, so an interrupted download resumes.
Source: https://api.usaspending.gov  (public, no key, no rate limit advertised)
"""
import json
import os
import sys
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor

API = "https://api.usaspending.gov/api/v2/search/spending_by_award/"
COUNT_API = "https://api.usaspending.gov/api/v2/search/spending_by_award_count/"
FIELDS = [
    "Award ID", "Recipient Name", "Award Amount", "Description", "Awarding Agency",
    "Awarding Sub Agency", "Start Date", "End Date", "NAICS", "PSC",
    "Place of Performance State Code", "Contract Award Type",
]
AWARD_TYPES = ["A", "B", "C", "D"]
PAGE_SIZE = 100
BANDS = [
    {"lower_bound": 0, "upper_bound": 100000},
    {"lower_bound": 100000, "upper_bound": 1000000},
    {"lower_bound": 1000000, "upper_bound": 10000000},
    {"lower_bound": 10000000},
]
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PAGES = os.path.join(ROOT, "data", "raw", "pages")


def filters_for(fy, band=None):
    f = {
        "award_type_codes": AWARD_TYPES,
        "naics_codes": ["23"],
        "time_period": [{"start_date": "%d-10-01" % (fy - 1), "end_date": "%d-09-30" % fy}],
    }
    if band is not None:
        f["award_amounts"] = [BANDS[band]]
    return f


def post(url, payload, timeout=90):
    body = json.dumps(payload).encode()
    req = urllib.request.Request(url, data=body, headers={"Content-Type": "application/json"})
    last = None
    for attempt in range(5):
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            last = e
            if e.code in (400, 422):
                raise
            time.sleep(1.5 * (attempt + 1))
        except Exception as e:  # timeouts, resets
            last = e
            time.sleep(1.5 * (attempt + 1))
    raise last


def path_for(fy, band, page):
    return os.path.join(PAGES, "fy%d_b%d_p%04d.json" % (fy, band, page))


def main():
    fy = int(sys.argv[1].replace("FY", ""))
    budget = float(sys.argv[sys.argv.index("--budget") + 1]) if "--budget" in sys.argv else 90.0
    os.makedirs(PAGES, exist_ok=True)

    jobs = []
    for band in range(len(BANDS)):
        total = post(COUNT_API, {"filters": filters_for(fy, band), "subawards": False})["results"]["contracts"]
        npages = (total + PAGE_SIZE - 1) // PAGE_SIZE
        print("FY%d band%d: %d awards, %d pages" % (fy, band, total, npages), flush=True)
        for p in range(1, npages + 1):
            if not os.path.exists(path_for(fy, band, p)):
                jobs.append((band, p))
    print("  %d pages to fetch" % len(jobs), flush=True)

    start = time.time()
    rows = [0]
    failed = []

    def work(job):
        band, page = job
        if time.time() - start > budget:
            return
        try:
            d = post(API, {"filters": filters_for(fy, band), "fields": FIELDS,
                           "page": page, "limit": PAGE_SIZE, "subawards": False})
        except Exception as e:
            failed.append((band, page, str(e)[:120]))
            return
        tmp = path_for(fy, band, page) + ".tmp"
        with open(tmp, "w") as f:
            json.dump(d, f)
        os.replace(tmp, path_for(fy, band, page))
        rows[0] += len(d.get("results", []))

    with ThreadPoolExecutor(max_workers=16) as ex:
        list(ex.map(work, jobs))

    left = sum(1 for band in range(len(BANDS)) for p in range(1, 1000)
               if not os.path.exists(path_for(fy, band, p)))
    print("  wrote %d rows in %.0fs; failed pages: %d; page files on disk: %d"
          % (rows[0], time.time() - start, len(failed), len(os.listdir(PAGES))), flush=True)
    if failed:
        print("  first failures:", failed[:3], flush=True)


if __name__ == "__main__":
    main()
