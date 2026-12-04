# Automatic site quotes: runbook

What the scheduled job does on every run, in order. It uses the Pipedrive connector for CRM reads and
writes, and `quote-engine/*.py` for the free TxGIO parcel lookup (no API keys).

Quote formula: **exterior property-line length of the site's parcel (feet) × $90** = rough estimate (deliberately conservative).

## Hard rules (never break these)

1. **Never change, replace, or add to an existing quote.** A site is only quoted if it has *never* had a
   quote, proposal, estimate, pricing, SOW or bid of any kind. "Linked in any way" counts:
   - the deal has line items (products), a value above $0, or any file attached;
   - the deal is in a stage named like Quote / SOW / Agreement / Contract / Proposal;
   - any note, title or custom field on the deal mentions quote(s), proposal(s), estimate(s), pricing,
     price sheet, SOW, bid(s) or agreement (whole words; "quoted" in a news story or "estimated" losses don't count);
   - any email on the deal (Pipedrive's synced Outlook mail) has one of those words in its subject;
   - the deal already carries the note marker `[RAMPED auto-quote]` (success or "could not quote").
2. **One quote per site, on that site's own deal.** Never put one site's footage on another site, on the
   company's corporate/umbrella deal, or on all of a company's sites.
3. **Company-level quotes cover their sites.** If any deal of the same company (Spark's grouping: ABC Supply
   and all its branches are one company) has a quote, proposal or value *written by a person*, none of that
   company's other sites are auto-quoted; a district or corporate proposal may already include them.
   Site-level quotes do not hold back sibling sites, only their own deal and parcel:
   - this tool's own `[RAMPED auto-quote]` quotes and "could not quote" notes;
   - deals listed in `site_level_quotes.json` (a person has confirmed the quote covers only that site, or a
     company proposal has been split into one price per branch deal, e.g. ABC Supply's Houston district).
   When a company proposal is split site by site, record each branch's price on its own deal (never an
   umbrella quote) with a `[RAMPED proposal record]` note, and add those deals plus the proposal's deal to
   `site_level_quotes.json`. Never touch a branch that already had its own quote (e.g. ABC Stafford's $132K).
4. **Corporate / umbrella deals never get a site quote**: titles with Program / Corporate / Account /
   `[XXX-ACCT]`, the company's HQ record without a street address, or any deal whose "Number of sites" > 1.
   Deals covering several sites are flagged so a person can split them into one deal per site address.
5. **One parcel, one quote.** If two deals share an address or a TxGIO parcel, quote only the first.
6. **Only `status: ok` results are written.** `needs_review`, `not_found`, `bad_address` and `error` results
   get a single explanatory note (with the marker) and no quote.
7. Only open deals in the **Sales** and **Prospecting** pipelines are considered.

## Steps

1. `getAccountContext` -> save pipelines `{id: name}` and stages `{id: name}` to `pipelines.json`, `stages.json`.
2. `getDeals` with `status: ["open"]`, `limit: 500`,
   `include_fields: ["products_count","files_count","notes_count","email_messages_count"]` and the
   "Number of sites" custom field -> `deals.json` (page with the cursor until done).
3. `getOrganizations` `limit: 500` -> `orgs.json`. `getPersons` `limit: 500` -> `persons.json`
   (used when a deal points at a deleted organization).
4. Build `linked.json` (`{"deal_ids": [...], "evidence": {"id": "why"}, "auto_ids": [...]}`):
   - `searchDeals` with `status: open`, `fields: ["notes","title","custom_fields"]` for each of: quote,
     proposal, estimate, pricing, SOW, bid, agreement. Keep a deal in `deal_ids` only if its title, field or
     a note *other than a `[RAMPED auto-quote]` note* matches the whole-word rule above.
   - `searchDeals` for `RAMPED auto-quote` (`fields: ["notes"]`): every deal with a note containing
     `[RAMPED auto-quote]` goes in `auto_ids` (skipped itself; does not hold back its company).
     Search results show only some of a deal's notes (on Dec 4, 22 of 176 marked deals had no marker in the
     snippet), so also add every deal id from earlier runs' write logs, and before any write in steps 8-9 call
     `getNotes` for that deal and skip it if any note contains `[RAMPED auto-quote]` or a quote word.
   - For deals that would otherwise be quoted and have `email_messages_count > 0`: `getDealMailMessages`
     (no body); add the deal if any subject matches the words above.
5. `python3 quote-engine/plan_quotes.py deals.json orgs.json linked.json plan.json --persons persons.json --pipelines pipelines.json --stages stages.json`
6. `python3 quote-engine/batch_quote.py <plan.quote as a sites list> results.json` (read-only TxGIO lookups).
7. Drop any result whose `parcel.prop_id` + county already appears in an earlier result or in an existing
   `[RAMPED auto-quote]` note (rule 5).
8. For each `status: ok` result, on that result's own deal only:
   - `addDealProduct`: `id` = deal, `product_id` = the "Electric Fence" product, `item_price` = 90,
     `quantity` = `linear_ft`, `comments` = `Auto-quote · <address> · TxGIO parcel <prop_id> (<county> CAD) ·
     owner <owner> · <acres> ac · exterior property line <linear_ft> ft × $90`.
   - `addNote` on the deal: `[RAMPED auto-quote] <date>` + address, parcel ID, owner, acres, linear feet,
     $90/ft, total, map link, and "Rough estimate from the parcel's full property line; the fenced yard may be
     smaller. Built automatically from TxGIO StratMap land parcels."
9. For each other status: `addNote` once: `[RAMPED auto-quote] could not quote <address>: <review_reasons>`.
10. End with a short summary: quoted (deal, address, ft, $), skipped with reason counts, needs review.

## Files

- `site_quote.py` — address -> TxGIO address point -> parcel (identify) -> exterior feet -> price.
- `batch_quote.py` — runs `site_quote` over a list, 4 at a time.
- `plan_quotes.py` — applies the rules above to the Pipedrive data and lists what may be quoted.

Network hosts used: `feature.geographic.texas.gov` (TxGIO), `geocoding.geo.census.gov` (Census geocoder).
