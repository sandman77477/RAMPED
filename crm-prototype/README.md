# Ramped Revenue: CRM prototype

A clickable, single-file prototype of a conversation-intelligence CRM for the RAMPED sales team.
All accounts, people and numbers are example data.

Live version: https://claude.ai/artifact/EsvafdbexCJMiDjZsLY2oi (private until shared)

To open it locally, open `ramped-revenue.html` in a browser.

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
