"""Fetch FPDS competition fields for a random sample of the downloaded awards.

The award-search API does not carry competition fields; the per-award endpoint
does. So the pipeline samples awards at random (seeded, reproducible) and pulls
their detail records: offers received, extent competed, set-aside, solicitation
procedure, contract value, period of performance.

Usage: python scripts/fetch_details.py --n 3000 [--budget 90]
Writes data/raw/details.jsonl (one JSON object per award), resumable.
"""
import json
import os
import random
import sys
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PAGES = os.path.join(ROOT, "data", "raw", "pages")
OUT = os.path.join(ROOT, "data", "raw", "details.jsonl")
DETAIL = "https://api.usaspending.gov/api/v2/awards/%s/"
KEEP = ("number_of_offers_received", "extent_competed", "type_set_aside",
        "type_set_aside_description", "solicitation_procedures",
        "small_business_competitive", "cost_or_pricing_data",
        "domestic_or_foreign_entity", "multi_year_contract", "sea_transportation")


def load_population():
    """Awards in the analysis population, read back from data/processed/awards.csv."""
    import csv
    path = os.path.join(ROOT, "data", "processed", "awards.csv")
    if not os.path.exists(path):
        path += ".gz"
    pop = []
    with open(path) as f:
        for r in csv.DictReader(f):
            pop.append({"generated_internal_id": r["award_key"]})
    return pop


def fetch(gid):
    req = urllib.request.Request(DETAIL % gid, headers={"Accept": "application/json"})
    for attempt in range(4):
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return None
            time.sleep(1.0 * (attempt + 1))
        except Exception:
            time.sleep(1.0 * (attempt + 1))
    return None


def main():
    n = int(sys.argv[sys.argv.index("--n") + 1]) if "--n" in sys.argv else 3000
    budget = float(sys.argv[sys.argv.index("--budget") + 1]) if "--budget" in sys.argv else 90.0
    pop = load_population()
    print("population:", len(pop), flush=True)

    done = set()
    if os.path.exists(OUT):
        with open(OUT) as f:
            for line in f:
                try:
                    done.add(json.loads(line)["generated_internal_id"])
                except Exception:
                    pass
    print("details already fetched:", len(done), flush=True)

    random.seed(20261208)
    sample = random.sample(pop, min(n, len(pop)))
    todo = [r for r in sample if r["generated_internal_id"] not in done]
    print("to fetch:", len(todo), flush=True)

    start = time.time()
    written = [0]
    lock = __import__("threading").Lock()

    def work(row):
        if time.time() - start > budget:
            return
        gid = row["generated_internal_id"]
        d = fetch(gid)
        if d is None:
            return
        tcd = d.get("latest_transaction_contract_data") or {}
        rec = {"generated_internal_id": gid, "award_id": row.get("Award ID")}
        for k in KEEP:
            rec[k] = tcd.get(k)
        rec["total_obligation"] = d.get("total_obligation")
        rec["base_and_all_options_value"] = d.get("base_and_all_options_value")
        pp = d.get("period_of_performance") or {}
        rec["pop_start"] = pp.get("start_date")
        rec["pop_end"] = pp.get("potential_end_date") or pp.get("end_date")
        rec["awarding_agency"] = (d.get("awarding_agency") or {}).get("toptier_agency", {}).get("name")
        rec["recipient_name"] = (d.get("recipient") or {}).get("recipient_name")
        rec["naics"] = tcd.get("naics")
        rec["psc"] = tcd.get("product_or_service_code")
        rec["pop_state"] = (d.get("place_of_performance") or {}).get("state_code")
        with lock:
            with open(OUT, "a") as f:
                f.write(json.dumps(rec) + "\n")
            written[0] += 1

    with ThreadPoolExecutor(max_workers=16) as ex:
        list(ex.map(work, todo))
    print("wrote %d detail records in %.0fs" % (written[0], time.time() - start), flush=True)


if __name__ == "__main__":
    main()
