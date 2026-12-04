#!/usr/bin/env python3
"""
List branch managers that Prospector filed under a parent company but who have no branch site deal yet (read-only).

    python3 quote-engine/branch_candidates.py notes.json persons.json deals.json candidates.json

notes.json    every getNotes page for the parent org ids in enterprise_parents.json (a list of the raw payloads, or of notes)
persons.json  getPersons for the same org ids (raw payloads or a list of people)
deals.json    all deals, any status (getDeals; used to skip people who are already the contact on a deal)

A candidate is a person at a parent org whose Prospector note gives a branch-level title and a Texas location, who is
not the contact on any deal, and who has no "[RAMPED branch builder]" note yet (that marker means a site was already
created for them or they are waiting for Drew to pick between several branches).
"""
import html
import json
import re
import sys

HERE = __file__.rsplit("/", 1)[0]
MARK = "[RAMPED branch builder]"


def items(path):
    d = json.load(open(path))
    out = []
    for x in d if isinstance(d, list) else [d]:
        if isinstance(x, dict) and "data" in x and ("success" in x or "additional_data" in x):
            out.extend(x.get("data") or [])
        else:
            out.append(x)
    return [x for x in out if isinstance(x, dict)]


def field(text, label):
    m = re.search(r"<b>\s*" + label + r":\s*</b>\s*([^<]+)", text, re.I)
    return html.unescape(m.group(1)).strip() if m else None


def org_id(x):
    o = x.get("org_id")
    return o.get("value") if isinstance(o, dict) else o


def main(notes_p, persons_p, deals_p, out_p):
    cfg = json.load(open(HERE + "/enterprise_parents.json"))
    parent_of = {oid: p for p in cfg["parents"] for oid in p["org_ids"]}
    titles = re.compile(cfg["branch_titles"], re.I)
    notes, persons, deals = items(notes_p), items(persons_p), items(deals_p)
    on_deal = {d.get("person_id") for d in deals if not d.get("is_deleted")}
    on_deal |= {(d.get("person_id") or {}).get("value") for d in deals if isinstance(d.get("person_id"), dict)}
    marked = {n.get("person_id") for n in notes if MARK in (n.get("content") or "")}
    info = {}
    for n in notes:
        c = n.get("content") or ""
        pid = n.get("person_id")
        if pid and "Prospector" in c:
            info[pid] = {"title": field(c, "Title"), "location": field(c, "Location"), "closest_office": field(c, "Closest office")}
    out, skipped = [], {"not branch title": 0, "not in Texas": 0, "already on a deal": 0, "already handled": 0, "no Prospector note": 0}
    seen = set()
    for p in persons:
        pid, oid = p.get("id"), org_id(p)
        if pid in seen or oid not in parent_of or p.get("is_deleted"):
            continue
        seen.add(pid)
        i = info.get(pid)
        if not i:
            skipped["no Prospector note"] += 1
            continue
        if not titles.search(i["title"] or ""):
            skipped["not branch title"] += 1
            continue
        if not re.search(r"\bTexas\b", i["location"] or ""):
            skipped["not in Texas"] += 1
            continue
        if pid in on_deal:
            skipped["already on a deal"] += 1
            continue
        if pid in marked:
            skipped["already handled"] += 1
            continue
        city = (i["location"] or "").split(",")[0].strip()
        par = parent_of[oid]
        out.append({"person_id": pid, "name": p.get("name"), "parent_org_id": oid, "company": par["company"], "code": par["code"],
                    "locator": par["locator"], "title": i["title"], "city": city, "location": i["location"],
                    "metro_area": bool(re.search(r"metroplex|metro|area", city, re.I))})
    json.dump({"candidates": out, "skipped": skipped}, open(out_p, "w"), indent=1)
    print(f"{len(out)} candidates; skipped {skipped}")


if __name__ == "__main__":
    if len(sys.argv) != 5:
        sys.exit(__doc__)
    main(*sys.argv[1:])
