# Ramped Revenue: CRM on Pipedrive

`ramped-revenue.html` is the live CRM view. It reads deals, contacts, emails, activities and notes from
Pipedrive through the viewer's Pipedrive connector each time it opens, and writes back only when someone
clicks Save (deal stage/value/close date/status, new activities, notes, marking to-dos done).
The file contains no account data. Opened outside Claude, it shows a "connect Pipedrive" message.

Published at: https://claude.ai/artifact/EsvafdbexCJMiDjZsLY2oi (private until shared)

`ramped-revenue-demo.html` is the original clickable mockup with invented example data.

## Live version: how Pipedrive maps in

- Forecast category comes from each stage's probability: 85%+ is Commit, 75-84% Best case, lower is Pipeline.
- Deal checks (from the Lightning review) use real fields: Reason to call, Contract end date, Site type / Number of sites,
  2+ buyer contacts engaged, value, expected close date, next activity, buyer email in the last 14 days.
- The deal score adds and subtracts points for buyer emails, completed calls/meetings, multithreading, deal checks,
  next activity, past close date, time in stage and overdue activities. The Score tab shows each factor.
- Saving a deal into a Commit-probability stage requires an expected close date.
- Custom fields are looked up by name at load, so renaming one in Pipedrive drops it from the view.
- Forecast targets are stored in the viewer's browser only.

## Demo version

## Views

| View | What it does |
|---|---|
| Pipeline | Forecast category cards with at-risk totals, then one row per deal: score, warnings (hover), engaged contacts, 30-day activity timeline (rep vs. buyer touches, red flags ringed), next call, stage, Lightning review, amount, close date. Sortable and searchable. |
| Deal panel | Brief, Score (factor breakdown), Contacts (missing roles), Warnings, Activity feed, Stage gates (exit criteria with evidence; confirm AI-found evidence), Update CRM (enforces forecast rules). "Ask" box answers questions about the deal. |
| Forecast | Manager and rep calls (click to edit) against CRM roll-ups, target attainment, coverage and an AI projection. |
| Dashboards | Attainment, gap, coverage, pipeline created; weekly forecast trend; last-week pipeline waterfall; biggest deals at risk. |
| Calls | Call library and a call player with speaker tracks, transcript and an AI-scored discovery scorecard managers can override. |
| To-dos | AI-suggested follow-ups (no next meeting, follow up after a meeting, red-flag replies) plus sequence steps. |
| Team | Dialer calls, connect rate, connected outcomes, meetings, talk ratio, average call score. |

## Tied to the sales playbook

- Stages are the 5 buyer-agreement stages from `sales-training/02-closing.md` §2.1, and each stage's exit criteria appear in Stage gates.
- The Lightning review column uses the yes/no checks from `sales-training/04-templates-and-scorecards.md`.
- Forecast rules from §2.10 are enforced when saving: Commit needs S5, Best case needs S4, and deals with no next step and 14+ days of buyer silence are flagged as Omit.
- The call scorecard grades the discovery behaviors from the manual: PPO agenda, problem in the buyer's words, quantified impact, dated why-now, 5-Minute Drill, economic buyer.

## How "Ask" works

In the published artifact, questions go to Claude with the deal record as context (the viewer is asked to allow it).
Opened as a local file, or if AI access is declined, answers come from the deal record with simple rules.
