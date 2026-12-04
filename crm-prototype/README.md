# RAMPED Revenue: CRM on Pipedrive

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

## Outlook email → CRM updates

Pipedrive already syncs the team's Outlook mailboxes, so the page reads Outlook through the Pipedrive connector
(no separate Microsoft connector is installed on the account).

- **Inbox** view: Outlook threads from the last 45 days with a customer on them, matched to a deal by the people and
  companies Pipedrive linked to each email, then by email domain. One click (or "Link all") attaches threads to their deal.
- **Suggest updates from email** (Inbox, or the deal's Email tab): Claude reads the newest emails on the deal (quoted
  replies and signatures stripped) and proposes stage, value, close date, status / lost reason, Reason to call, current
  provider, contract end date, number of sites, site type, lead source, a next activity, new buyer contacts and a note.
  Each proposal shows the quote it came from and a confidence level.
- Suggestions are checked against Pipedrive's allowed stages and options; anything that doesn't fit is dropped.
  Low-confidence items start unchecked. Nothing is written until someone clicks Apply.
- "Suggest updates for all" walks every open deal with new email since its last review. The last-reviewed time is kept
  in the viewer's browser.
- New contacts are added to the deal's organization; Pipedrive's connector can't add them as deal participants.

## Mobile and the contact scanner

The layout is built for phones first: a bottom tab bar (Today, Deals, Inbox, To-dos, More), card lists instead of
wide tables, full-screen deal and form views, and a "+" button for **Add new** (Log activity with AI, Contact scanner, Contact, Meeting or call, Activity).

- **Today**: your activities due today with a check-off circle and tap-to-call, plus overdue, unread email and
  "no next step" counters. Activity times are converted from Pipedrive's UTC to the phone's time zone.
- **Contact scanner**: take a photo of a business card (opens the phone camera) and Claude reads name, title,
  company, email, phone, website and address into the form. Everything stays editable.
- **Duplicate check**: the email (or phone) is searched in Pipedrive first. If the person exists, the default is to
  add the note to that contact instead of creating another. The company is matched to an existing organization or
  created new.
- **Required note**: Save stays disabled until there is a note about the prospect or the conversation (at least 15
  characters of your own words; the quick-insert labels don't count). The note is saved on the contact, and on the
  related deal if one is chosen. A follow-up activity is scheduled by default (can be turned off).
- **Log activity with AI** (first item under "+"): talk or type what happened ("Just talked with Darren at ABC Mount
  Houston, he wants pricing by Friday, call him Tuesday"). Claude reads it against every open deal (title, company,
  main contact, pipeline and stage) and every open Pipedrive project, then fills in a review screen. The review shows:
  - the deal it picked, how sure it is and the words that pointed there, with one-tap chips for other likely deals
    (e.g. other branches of the same company);
  - the project: the AI's pick, or the deal's only linked open project. The project field shows only when there are
    open projects;
  - the contact, matched by name among the people at that company in Pipedrive;
  - the type, whether it already happened, date and time, subject, call outcome and a cleaned-up note, with your
    original words added underneath (can be turned off);
  - a follow-up activity when you named a next step;
  - a "check before saving" list of anything unclear.

  **Existing deal or new deal.** A switch at the top of the review picks between logging on an existing deal and
  creating a new one. The AI chooses new when the words describe a new prospect, company, site or branch that no open
  deal covers. One deal per site: a new yard of a company with other deals is a new deal. "New deal" shows:
  - the deal name, styled like the existing deal titles;
  - the company: an existing Pipedrive organization when the name matches (searched by name, and again when you type
    one), otherwise "New company";
  - the contact: someone already at that company, someone found by the email that was said, or "New contact" with
    name, title, email and phone;
  - the pipeline and stage, plus the value and expected close date when they were said;
  - an "Already in Pipedrive?" box listing open deals that look like the same company, so you can tap one and log
    on it instead of making a duplicate.

  On save, the page creates (each once, even if you retry after an error) the company, then the contact, then the
  deal (`addOrganization`, `addPerson`, `addDeal`), and then logs the activity and any follow-up on the new deal.
  "Create a new deal instead" also appears under an unsure match.

  When the AI is unsure, no deal is selected and Save stays off until you pick one, choose "No deal" or switch to New deal. Every field
  can be changed. **Nothing is written to Pipedrive until you tap "Looks right · Log in Pipedrive"**, which saves the
  activity (and the follow-up) with `addActivity` on the chosen deal, project, contact and company. "Edit and sort
  again" goes back to your words, and "Fill in the form instead" opens the plain Activity form with your words in the note.
  Speech-to-text uses Claude's dictation in Chrome on a computer and in the Claude desktop app. On phones, use the
  keyboard's microphone.
- **Voice notes**: a Dictate button appears where Claude supports dictation (Chrome on desktop and the Claude desktop
  app). On phones, the keyboard's microphone types the note as you speak.
- If the note fails to save after the contact was created, the form stays open and offers to save the note again.
- The card photo is not stored in Pipedrive; this connector has no file upload.

## Spark

One row per **company**, not per branch, for every company with an open deal (filter by pipeline and owner). Branch
decisions are almost never made locally for RAMPED's product, so all locations roll up into one line, and activity at
any location counts for the company.

**How locations are grouped** (checked against all 409 organizations in Pipedrive: 409 records → 241 companies, e.g.
ABC Supply 50 locations, SRS 25, Heritage Landscape Supply 19, Texas First Rentals 12, Mustang Cat 9, United Rentals 5):

1. Same name once the location is removed: text in parentheses, `[CODE-123]` tags, ` - Location` suffixes, `#123`
   store numbers and Inc/LLC/Co/Corp are ignored ("ABC Supply Co. (Stafford) [ABC-177]" = "ABC Supply Co. Inc.").
2. Same branch code prefix *and* same first word (`[MC-…]` Mustang Cat; White Cap and Warren Cat both use WC and stay apart).
3. One name is the start of another ("QXO Inc" + "QXO Building Products", "Sunbelt Rentals" + "Sunbelt Rentals Power & HVAC").
   Generic first words (Texas, Houston, United, First…) don't trigger this.
4. Same leading acronym (SRS Distribution + SRS Building Products).
5. Known parent companies: Beacon → QXO.
6. People at different records sharing a company email domain. Placeholder addresses (`noemail@placeholder.invalid`,
   `.example`, `.test`, no-reply) are ignored, so prospects without a real email never merge.
7. A name that contains a multi-location company's name ("Stafford ABC Supply Co" → ABC Supply).
8. Deals whose organization was deleted or never set use the organization of the deal's contact, then the contact's
   company email domain (any @abcsupply.com contact lands on ABC Supply), then the deal title ("ABC Supply Co
   (Stafford)" with no organization or contact still lands on ABC Supply).
9. Manual: the "N locations" link on a row lists every location, lets you separate one (and put it back), add another
   company to this one, or return to automatic grouping. These choices are shared through the page's database.

**Main contact** defaults to the contact on the company's corporate deal, then any person at the corporate record
(the one without a location in its name), when the company has several locations, otherwise the primary contact on the lead deal. Example: all ABC locations show
Jacob Calteux (ABC Supply Co. Inc.), not the Stafford branch manager.

The champion / main contact (see below) and the four channels: Pipedrive's own logged calls, emails and tasks are
not used; each column comes only from the sources below.

| Column | Source | Counts as done when |
|---|---|---|
| In-Person | Business card scans; Outlook calendar | Someone at the company had a business card scanned (Pipedrive's mobile scanner note "Mobile scan <date>", or this app's scanner), or an Outlook calendar meeting at a physical address (not Teams/Zoom/Meet/a link) has happened. An Outlook email subject that mentions a site walk or visit shows "Maybe · confirm". |
| Email | Outlook (synced to Pipedrive) | "Chain started" when mail has gone both ways; otherwise "Sent, no reply", "They wrote, no reply sent" or "No email". |
| Phone | Teams; Outlook calendar | Count of Teams meetings and calls the prospect booked (an outside attendee is the organizer), from calendar events synced to Pipedrive with their attendee lists. Upcoming ones show as "Call booked". Events whose subject starts with CANCELLED are ignored. |
| LinkedIn | LinkedIn connections export; LinkedIn emails in Outlook | The contact is in the viewer's LinkedIn connections (matched by email, then first + last name), or an "…accepted your invitation" email from LinkedIn arrived in Outlook. "Unknown" until an export is added. |

- LinkedIn has no API or connector that lets other apps read a member's connections, so the viewer uploads LinkedIn's
  official export once (Settings & Privacy → Data privacy → Get a copy of your data → Connections → Connections.csv).
  It is stored privately under the viewer's own account in the page's database (`data/users/<id>/`); teammates see
  only the resulting status. Re-upload to refresh.
- **Editing:** every cell has a pencil. Choose a value (or a call count for Phone), add an optional note, and save.
  Edits are stored in the page's shared database (`spark/<company>`), marked "Edited", show who changed them and
  when, and override the automatic value until someone picks "Use automatic value". If the database is unavailable,
  edits are saved on that device only.
- Rows are sorted A–Z by company by default (also: biggest gaps first, deal value).
- Tiles at the top show coverage per channel (using edited values); tap one to list the companies missing it.
- **Champion / main contact** is editable too, once per company. A **second contact** (e.g. a district manager) can be added. The list labels each person Corporate or with their location and can be filtered. The
  pencil lists everyone already tied to the company (deal contacts, other Pipedrive people at the organization,
  business-card scans, people on its Outlook threads) or takes "Someone else" with a name and email. A role/title and
  note can be added. The choice is shared like other Spark edits and also feeds LinkedIn matching. When the chosen
  person is a Pipedrive contact and the company has a single location, an optional checkbox also makes them the primary
  contact on the lead deal in Pipedrive.

## Accounts (enterprise hierarchy)

Parent company → districts → branches, with value rolled up at every level. Built for multi-site accounts like
ABC Supply, QXO, Heritage Landscape Supply, United Rentals and Builders FirstSource.

- **Which companies show:** any company with a parent record plus at least one branch (grouped exactly as Spark
  groups them, see above), or with a corporate `[XXX-ACCT]` deal. Cards are sorted by value and show open pipeline,
  weighted, won, how many locations are in the pipeline or won, how many are quoted, and the next booked step.
- **Parent:** the company's record without a location in its name ("ABC Supply Co. Inc."), preferring the one that
  holds the `[XXX-ACCT]` program deal. The Parent record menu changes it.
- **Districts** start from each branch's city (the Pipedrive address, else the city in the branch name) mapped to a
  Texas metro: Houston, Dallas–Fort Worth, Austin, Central Texas, San Antonio, East Texas, Beaumont & Golden Triangle,
  Coastal Bend, Rio Grande Valley & Laredo, West Texas; out of state uses the state name. Each branch row has a District
  menu (including "New district…") and each district can be renamed. "Automatic districts" undoes all of it.
- **Corporate & program deals** are deals on the parent record (program/umbrella deals, or a site deal someone filed
  on the corporate record). They count in the enterprise total but not in location coverage. A deal on the corporate
  record whose title names a city ("ABC Supply Co (Stafford)") is placed in that city's district.
- **Inside an account:** totals (open, weighted, won, % of locations covered, quoted), a "Where every location stands"
  chart (each location counted once at its furthest open stage, or Won / Lost / No deal yet; tap a bar to filter), then
  each district with its own totals, a won / in pipeline / lost bar, and one row per branch: stage, value, next step,
  contact, quoted or not. Tap a branch to open its deal. "Manage locations" opens the same location editor as Spark.
- Filters: pipeline (default all pipelines except Commission Payouts, so paid commissions don't double count) and owner.
- Parent and district choices are stored in the page's shared database (`sparkcfg/accounts`), so the whole team sees
  the same hierarchy; without the database they are saved on that device.
- Pipedrive's own parent/child link between organizations (Related organizations) isn't available through the
  Pipedrive connector, so this page keeps its own hierarchy and never changes Pipedrive. Set it in Pipedrive by hand if
  you want Pipedrive's "Related open deals" counts to match.

## Calendar

Each person's own Outlook calendar, read and written through Pipedrive. Everyone who opens the page signs in with their
own Pipedrive connector, so "My calendar" is always the viewer's.

- **Where the events come from.** Pipedrive's two-way Calendar Sync copies Outlook meetings into Pipedrive activities
  (with attendees, location and Teams links) and pushes activities made in Pipedrive back to Outlook. Each user turns it
  on once in Pipedrive under Settings, then Calendar sync.
- **Views.** Day, Week, Month and List, with a red line for the current time. Phones get Day, List and Month. Pick My
  calendar, a teammate's, or Everyone, and show all activities or only meetings and calls. The top search box filters it.
- **Adding an event.** Use "New event", click an empty time slot, use "Meeting or call" in the + menu, or "book a meeting"
  on a deal. Fields: title, type, whose calendar, date, start, length or all day, and where (Microsoft Teams with an
  optional link, in person with an address, or phone). Invite teammates (team calls), Pipedrive contacts, or any email
  address. Add a deal, an agenda that goes on the invite (`public_description`), a private note and busy/free.
- **Invites.** Saved with `addActivity`, with `attendees`. Pipedrive syncs the event to the owner's Outlook, and Outlook
  sends the invitations. Teammates are invited by their Pipedrive user ID.
- **Event details.** Time, place, a Join button for Teams links, who's invited and their responses, the deal, the agenda
  and the note, plus Edit (`updateActivity`) and Mark done. Meetings organized by someone outside RAMPED aren't edited
  here, because changes to those belong in Outlook.
- **Times.** Pipedrive stores activity times in UTC. The page converts to and from the viewer's local time.

## Brand

Colors and type follow the RAMPED logo: lime `#E0FF00`, near-black `#0B0B0B`, off-white `#F4F4EE`, gray `#9A9A94`,
Poppins for headings. In light mode lime is used for fills and highlights only; text and links stay near-black for contrast.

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
