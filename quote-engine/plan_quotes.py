#!/usr/bin/env python3
"""
Decide which deals may receive an automatic site quote (read-only planning step).

    python3 quote-engine/plan_quotes.py deals.json orgs.json linked.json plan.json [--persons persons.json]

deals.json   Pipedrive getDeals (open), include_fields products_count, files_count, email_messages_count,
             custom_fields incl. "Number of sites" (raw tool output or a plain list of deals)
orgs.json    Pipedrive getOrganizations (raw tool output or list)
linked.json  {"deal_ids": [...], "evidence": {"<deal_id>": "why"}, "auto_ids": [...]}
             deal_ids/evidence: deals whose notes (other than auto-quote notes), files, emails or fields mention a
             quote / proposal / estimate / pricing / SOW / bid; auto_ids: deals carrying a [RAMPED auto-quote] note
             (collected by the run, see RUNBOOK.md)
persons.json optional getPersons output; used when a deal's organization was deleted
--site-level site_level_quotes.json (default: next to this script) {"<deal_id>": "why"}: deals whose quote is known
             to cover only that deal's own site, so it does not hold back the company's other sites

Writes plan.json: {"quote": [{deal_id, title, address, company}], "skip": [{deal_id, title, reason}]}

HARD RULE: a site that has ever had a quote, or anything quote-like linked to it, is never quoted or changed.
Multi-site rules:
  - one quote per site address, on the deal for that site only;
  - corporate / umbrella deals (company HQ record, "Program"/"Corporate"/"[XXX-ACCT]" deals, or deals covering
    several sites) never get a single-site quote;
  - if any deal of the same company has a quote or proposal written by a person, none of that company's other
    sites are auto-quoted (a district or company proposal may already cover them). Auto-quotes, "could not quote"
    notes and deals listed in site_level_quotes.json are site-level: they only hold back their own deal and parcel;
  - a deal covering several sites ("Number of sites" > 1) is listed for a person to split into site deals.
"""
import json
import os
import re
import sys

QUOTE_WORDS = re.compile(r"\b(quotes?|proposals?|estimates?|pricing|price sheet|sow|bids?|agreement)\b", re.I)
SALES_PIPELINES = {"Sales", "Prospecting"}
QUOTE_STAGES = re.compile(r"quote|sow|agreement|contract|proposal", re.I)
UMBRELLA_TITLE = re.compile(r"\b(program|corporate|enterprise|national|all (sites|branches|locations))\b|\[[A-Z]{2,6}-ACCT\]", re.I)
STREET = re.compile(r"^\s*\d+[A-Za-z]?\s+\S")
GENERIC = set("texas houston dallas austin american national southern northern united first big gulf south north west east "
              "central city best quality premier pro general international global advanced superior allied total one".split())


def load(path):
    d = json.load(open(path))
    if isinstance(d, list) and d and isinstance(d[0], dict) and "type" in d[0] and "text" in d[0]:
        d = json.loads(d[0]["text"])
    if isinstance(d, dict) and "data" in d:
        d = d["data"]
    return d


def org_root(n):
    x = re.sub(r"\[.*?\]", "", str(n or "").lower())
    prev = None
    while prev != x:
        prev, x = x, re.sub(r"\([^()]*\)", "", x)
    x = re.split(r"\s+[-–—|:]\s+|\s#\d", x)[0].replace("&", " and ")
    x = re.sub(r"[^a-z0-9 ]", " ", x)
    x = re.sub(r"\b(inc|incorporated|llc|ltd|limited|co|company|corp|corporation|lp|llp|plc|the|holdings?|group)\b", " ", x)
    return " ".join(x.split())


def is_branch_name(n):
    return bool(re.search(r"[(\[#]|\s[-–—]\s", str(n or "")))


def company_keys(orgs):
    """Same grouping as Spark: normalized name, scoped branch codes, name prefixes, acronyms, known parents."""
    ids = list(orgs)
    parent = {i: i for i in ids}

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def union(a, b):
        a, b = find(a), find(b)
        if a != b:
            parent[b] = a

    def by(fn):
        seen = {}
        for i in ids:
            k = fn(i)
            if not k:
                continue
            if k in seen:
                union(seen[k], i)
            else:
                seen[k] = i
    name = {i: orgs[i]["name"] for i in ids}
    by(lambda i: org_root(name[i]) or None)
    code = lambda n: (re.search(r"\[([A-Za-z]{2,6})-[^\]]*\]", n) or [None, None])[1]
    by(lambda i: ("code:" + code(name[i]).upper() + ":" + (org_root(name[i]).split() or [""])[0]) if code(name[i]) else None)
    by_root = {}
    for i in ids:
        by_root.setdefault(org_root(name[i]), i)
    for i in ids:
        w = org_root(name[i]).split()
        for n in range(len(w) - 1, 0, -1):
            pre = " ".join(w[:n])
            if pre in by_root and not (n == 1 and (pre in GENERIC or len(pre) < 3)):
                union(by_root[pre], i)
                break
    skip = {"DFW", "USA", "US", "TX", "HOU", "ATX", "LLC", "INC", "THE", "A"}
    by(lambda i: ("acr:" + m.group(1)) if (m := re.match(r"^([A-Z]{2,5})\b", name[i].strip())) and m.group(1) not in skip else None)
    by(lambda i: "parent:qxo" if re.match(r"^(beacon|qxo)\b", org_root(name[i])) else None)
    return {i: find(i) for i in ids}


def addr_of(org):
    a = (org or {}).get("address")
    if isinstance(a, dict):
        a = a.get("value") or a.get("formatted_address")
    return (a or "").strip()


def main(argv):
    deals = load(argv[0])
    orgs = {o["id"]: o for o in load(argv[1])}
    linked = json.load(open(argv[2]))
    out_path = argv[3]
    persons = {}
    if "--persons" in argv:
        persons = {p["id"]: p for p in load(argv[argv.index("--persons") + 1])}
    pipelines = {}
    if "--pipelines" in argv:
        pipelines = json.load(open(argv[argv.index("--pipelines") + 1]))  # {"<pipeline_id>": "name"}
    stages = {}
    if "--stages" in argv:
        stages = json.load(open(argv[argv.index("--stages") + 1]))  # {"<stage_id>": "name"}
    linked_ids = {int(x) for x in linked.get("deal_ids", [])}
    evidence = {int(k): v for k, v in linked.get("evidence", {}).items()}
    auto_ids = {int(x) for x in linked.get("auto_ids", [])}
    sl_path = argv[argv.index("--site-level") + 1] if "--site-level" in argv else \
        os.path.join(os.path.dirname(os.path.abspath(__file__)), "site_level_quotes.json")
    site_level = {int(k) for k in json.load(open(sl_path))} if os.path.exists(sl_path) else set()

    comp = company_keys(orgs)
    members = {}
    for oid, c in comp.items():
        members.setdefault(c, []).append(oid)

    def org_for(d):
        if d.get("org_id") in orgs:
            return d["org_id"]
        p = persons.get(d.get("person_id"))
        if p and p.get("org_id") in orgs:
            return p["org_id"]
        return None

    deal_org = {d["id"]: org_for(d) for d in deals}
    # companies with a quote/proposal/value written by a person on any deal
    # (auto-quotes and known site-level quotes hold back only their own deal and parcel)
    hot_company = {}
    for d in deals:
        o = deal_org[d["id"]]
        if o is None or d["id"] in site_level:
            continue
        c = comp[o]
        why = None
        if d["id"] in auto_ids and d["id"] not in linked_ids:
            continue
        if d["id"] in linked_ids:
            why = evidence.get(d["id"], "quote or proposal mentioned on a deal")
        elif (d.get("products_count") or 0) > 0:
            why = "a deal already has quote line items"
        elif (d.get("value") or 0) > 0:
            why = "a deal already has a value"
        if why and c not in hot_company:
            hot_company[c] = f"{d['title']}: {why}"

    plan = {"quote": [], "skip": []}
    seen_addr = {}
    for d in sorted(deals, key=lambda x: x["id"]):
        did, title = d["id"], d.get("title") or ""
        o = deal_org[did]
        org = orgs.get(o)
        addr = addr_of(org)
        cf = d.get("custom_fields") or {}
        sites = None
        for v in cf.values():
            if isinstance(v, (int, float)) and v > 1:
                sites = v
        c = comp.get(o)
        multi_loc = c is not None and len(members.get(c, [])) > 1

        def skip(reason):
            plan["skip"].append({"deal_id": did, "title": title, "address": addr, "reason": reason})

        pname = pipelines.get(str(d.get("pipeline_id")))
        sname = stages.get(str(d.get("stage_id")), "")
        if d.get("status") != "open":
            skip("deal is not open"); continue
        if pipelines and pname not in SALES_PIPELINES:
            skip(f"pipeline '{pname}' is not a sales pipeline"); continue
        if did in linked_ids:
            skip("already quoted or linked: " + evidence.get(did, "quote/proposal mentioned")); continue
        if did in auto_ids:
            skip("already quoted or linked: has [RAMPED auto-quote] note"); continue
        if did in site_level:
            skip("already quoted or linked: site-level quote on record (site_level_quotes.json)"); continue
        if (d.get("products_count") or 0) > 0:
            skip("already has line items (a quote)"); continue
        if (d.get("value") or 0) > 0:
            skip("already has a value (treated as quoted)"); continue
        if (d.get("files_count") or 0) > 0:
            skip("has files attached (could be a quote); a person should check"); continue
        if sname and QUOTE_STAGES.search(sname):
            skip(f"in stage '{sname}'"); continue
        if c in hot_company:
            skip("company already has a quote or proposal (" + hot_company[c] + "); sites under it are not auto-quoted"); continue
        if UMBRELLA_TITLE.search(title) or (org and multi_loc and not is_branch_name(org["name"]) and not STREET.match(addr)):
            skip("corporate / umbrella deal; site quotes go on each location's own deal"); continue
        if sites:
            skip(f"deal covers {int(sites)} sites; split it into one deal per site address so each gets its own quote"); continue
        if not org:
            skip("no organization (or it was deleted), so no site address"); continue
        if not STREET.match(addr):
            skip(f"organization address has no street ('{addr or 'blank'}'); add the site's street address"); continue
        key = re.sub(r"[^a-z0-9]", "", addr.lower().split(", usa")[0])
        if key in seen_addr:
            skip(f"same address as deal {seen_addr[key]}; quote it once, on one deal"); continue
        seen_addr[key] = did
        plan["quote"].append({"deal_id": did, "title": title, "address": addr, "org_id": o, "person_id": d.get("person_id"),
                              "company": org["name"] if org else ""})
    json.dump(plan, open(out_path, "w"), indent=1)
    reasons = {}
    for s in plan["skip"]:
        r = s["reason"].split(":")[0].split("(")[0].strip()
        reasons[r] = reasons.get(r, 0) + 1
    print(json.dumps({"quote": len(plan["quote"]), "skip": len(plan["skip"]), "skip_reasons": reasons}, indent=1))


if __name__ == "__main__":
    main(sys.argv[1:])
