#!/usr/bin/env python3
"""
Look up many sites at once (read-only).

    python3 quote-engine/batch_quote.py sites.json results.json

sites.json is a JSON list of objects with at least {"deal_id", "address"} (extra keys are kept).
results.json gets the same objects with a "quote" key holding site_quote.quote()'s answer.
Runs 4 lookups at a time to stay gentle on the free TxGIO and Census services.
"""
import json
import sys
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0, __file__.rsplit("/", 1)[0])
from site_quote import quote  # noqa: E402


def one(site):
    try:
        return {**site, "quote": quote(site["address"])}
    except Exception as e:
        return {**site, "quote": {"input": site["address"], "status": "error", "review_reasons": [f"Lookup failed: {e}"]}}


def main(src, dst):
    sites = json.load(open(src))
    with ThreadPoolExecutor(max_workers=4) as ex:
        out = list(ex.map(one, sites))
    json.dump(out, open(dst, "w"), indent=1)
    counts = {}
    for r in out:
        counts[r["quote"]["status"]] = counts.get(r["quote"]["status"], 0) + 1
    print(json.dumps(counts))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
