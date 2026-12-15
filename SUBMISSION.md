# Submission: QWELL Impact Ledger

Everything here uses the pack's fictional data. No API keys, real names or real contact details are in this file or the repo.

## 1. Team and track

- Team name: QWELL Impact Ledger
- Team members: Akhil (kollaakhil), brewing021
- Track: Impact Dashboards
- How far we got: the full minimum demo, plus every item of the full brief: the live drop ingested once (a repeat is refused), leadership and civic/sponsor views refreshed from that one change, period/definition/denominator/last update on every number, the G07 exception with a named decision and owner, the withheld survey cell protected (scorer PASS), services kept apart from wellbeing, and the approved number reusable as a program update.
- The QWELL user named in the brief: the App Partnerships Lead (with the Executive Director, Clayton Gibson, as the reader of the leadership view)

**Summary.** QWELL Impact Ledger turns one weekly CSV export into three views at once: a private leadership view for Clayton, a sponsor view and a civic partner view. Every view is built from the same append-only ledger, so a repeated file can never double count. On Monday the App Partnerships Lead drops the export in a folder and runs `python -m impact update <folder>`. In under a second every view refreshes, the exception that needs a decision is named with its owner, and a one-sentence sponsor update is drafted. Claude Haiku writes the sentence from released aggregates only, every number is checked, and the Lead approves it. This replaces 30 to 45 minutes per sponsor update (planning estimate) with a minute of review. Privacy is built in rather than added on. Release labels and small-count withholding decide what each audience sees. Complementary suppression stops the withheld survey cell being worked out by subtraction, and the pack's scorer passes. A fail-closed field allowlist keeps `member_ref`, free text and contact details away from logs and the model. It's a 360 view: leadership gets the decision, partners get a number they can explain, and members are protected by design.

## 2. The demo judges see by 8:00

- Starting point: `python -m impact reset` loads the baseline export (data through 2026-11-29) from `data/impact/dashboard/`. The mock API runs only for the outbox (`POST /outbox`). The scenario clock isn't needed.
- Steps in the demo (or `python -m impact demo` runs steps 1, 2, 3, 5 and 7 in about 1 second, drafts step 4 and stops before any approval):
  1. `add-day 2026-12-07 12 9` and `add-day 2026-12-08 8 6`: the sponsor view shows 15 of 20 (75%) with period, definition, denominator and last update.
  2. Live: `add-day 2026-12-09 5 3`: the view shows 18 of 25 (72%) and latest included date 2026-12-09. Running it again prints "Refused: already ingested".
  3. `update data/impact/dashboard/live-drop`: the leadership view flags G07 (81.1% → 68.6%, on track → at risk) and names the decision for Clayton and its owner. It also shows G04 off track, G05 with GR002 due 2026-12-17, Giving Tuesday and per-source freshness. Running it again is refused.
  4. `sponsor-update`: Haiku drafts one sentence, every number is checked against the view, a person types y, and it lands in the mock outbox (`recorded_not_sent`) and in `impact/out/sponsor_update.md`.
  5. `brief`: Clayton's Monday brief. Progress (510 members active, 64 Giving Tuesday gifts totalling $23,345, 70 of 102 requests fulfilled), the next action (a P5 navigator-hours decision by 2026-12-16, owner CEO), and the items that need his judgment (G07, GR002 due 2026-12-17, G04). Every number is cross-checked against the ledger.
  6. `donor-update`: the approved number becomes a program update for Alex. As of 2026-12-08 Alex paused fundraising appeals, so no appeal is drafted and the outbox's 409 shows why. The program update is drafted, approved and recorded. A second run says "Already recorded … Nothing sent twice": the system remembers what Alex said.
  7. `audit`: the allowlist refuses `member_ref`, the disclosure scorer PASSes on our civic export, and the unit tests pass. `serve` shows the three pages.
  8. `pause`: a banner appears on every page, and `sponsor-update` and `donor-update` refuse to draft or post. `resume` undoes it.
- QWELL's four asks: routine case without the ED (steps 1 to 3, with the ED only reading the result), replay of a duplicate (the refused repeat day and repeated week), short update for the ED (the leadership "Needs a decision" card), and anonymous research kept apart (the survey view is aggregates only, suppressed, and never joined to any relationship record).
- Planted cases handled: the withheld cell (FY2026-Q1 / Southeast / housing_insecure) and both of its subtraction routes. G07 flips in the live drop. G04 off track. G05 / GR002 deadline. The zero-request week shows "No requests" and its rate stays blank. Weekly rates are never averaged. Facebook attrition. Sources refreshing at different times (simulated app counts after 2026-11-30, shift log stopped). Release labels at approved, pending and internal-only. The repeated `week_start`.
- Scorer output: `python tools/score_disclosure.py impact/out/survey_civic_partner.csv` prints "Withheld cell FY2026-Q1 / Southeast / housing_insecure: protected … PASS: no withheld cell can be read or worked out from this view." (1 primary + 3 complementary cells withheld).
- What is simulated: sending (mock outbox, never delivered), the sponsor demo rows (fictional, labelled), and the live-drop week. App counts after 2026-11-30 are simulated by the pack and labelled.

## 3. How another volunteer runs it

- What they need: Python 3.10+ and `pip install "anthropic>=2"`. An API key is optional, because without one the update uses a template sentence and everything else works.
- Setup from a fresh clone:
  ```bash
  git clone https://github.com/kollaakhil/qwell-impact-lab-atx.git && cd qwell-impact-lab-atx
  python3 -m venv .venv && source .venv/bin/activate && pip install "anthropic>=2"
  export ANTHROPIC_API_KEY=...        # optional
  python -m impact reset && python -m impact audit
  ```
- Where settings live: the model and price are in `impact/sponsor_update.py` (`MODEL`, `PRICE_PER_MILLION`). Thresholds come from `data/impact/dashboard/release_labels.csv` (`min_cell`, audiences, approval status), and the survey threshold is `SURVEY_MIN_N` in `impact/gate.py`. The model allowlist is `MODEL_FIELDS` in `impact/gate.py`, and the template sentence is `template_sentence()`. Volunteers may change release labels only with the metric owner's approval. Don't loosen `ALWAYS_BLOCKED` or `SURVEY_MIN_N`.
- How long setup takes: about 5 minutes.
- Running the test cases: `python -m impact audit` should show "refused ✓", "PASS" and "OK". The Run the demo list in `impact/README.md` gives the expected numbers at each step.
- **How to pause it:** run `python -m impact pause`, or create the file `impact/PAUSED`, or set `QWELL_IMPACT_PAUSED=1`. Every draft and outbox post stops, including one waiting for approval. Ingest and views still work (they send nothing). Nothing is queued while paused, so nothing goes out later by surprise. `python -m impact resume` undoes it, and an update only goes out when a person runs `sponsor-update` and types y again. The outbox also warns about a likely duplicate.

## 4. What it costs after the free credits

- Example monthly volume: 4 weekly refreshes × 10 sponsor updates = 40 drafts a month.
- Model: Claude Haiku 5.5. One plain sentence from released numbers is the cheapest model's job, with thinking off. The numbers check, not the model, is what makes it safe.
- Tokens per run (measured): about 362 input and 52 to 79 output.
- AI cost per month: 40 × (362 × $0.10 + 70 × $0.50) / 1M ≈ **$0.003 a month** (Haiku 5.5 list price, from `starter/README.md`).
- Hosting and software per month: $0. Python stdlib, SQLite and static HTML; it runs on a laptop.
- Volunteer minutes per month: about 4 × 5 = 20 minutes to run the command and approve the updates (planning estimate).
- With a zero AI budget: everything still works. Ingest, the views, the release gate, suppression and the scorer need no AI, and the sponsor sentence comes from a template with the same numbers.

## 5. Decisions that stay with a person

- Sending any sponsor update / the App Partnerships Lead / a drafted, number-checked sentence, the view it came from, token cost, and any outbox warnings (such as no consent on record).
- Responding to the exception (for example adding navigator hours to P5) / the Executive Director (CEO, owner of G07) / what changed, the status rule, and what the partner will see.
- Sending a program update to a supporter such as Alex / the App Partnerships Lead / the draft, the person's current preference for each purpose (appeals paused, program updates opted in), and a record of earlier approvals so nothing goes twice.
- Acting on the Monday brief's "needs your judgment" items / the Executive Director / each item with its numbers, status rule, owner and date.
- Releasing a metric to a new audience, or approving a pending label / the metric's approving role (CTO for research, CEO for services) / the release label shown on every view; nothing pending is published.
- Releasing any research number / the CTO, with QWELL's approval / a suppressed, scorer-checked export.
- Submitting the GR002 letter of intent / the CRO / the deadline surfaced on the leadership view.
- Anything on the `GUARDRAILS.md` hand-off list (someone in danger, a large gift, a reporter, a question about someone's own data, a partner complaint, a scam, anything uncertain) / a person on the team / this prototype reads no inbound messages and never replies to anyone.

## 6. Owner and backup

- Proposed owner at QWELL: App Partnerships Lead
- Backup: CTO
- January contact: GitHub @kollaakhil and @brewing021
- Weekly: drop the export in a folder, run `python -m impact update <folder>`, read the leadership card, and run `sponsor-update` to approve or reject. About 5 minutes.

## 7. Portable export

- Format: CSV, JSON and Markdown, plus the SQLite ledger itself.
- Contents: `ledger_export.csv` and `export.json` (every ingested row, when it arrived and from which batch; every action; the approved updates), `brief.md`, `survey_civic_partner.csv` (the released survey view, with a status column for every withheld cell), `sponsor.json` (period, totals, rate, definition, denominator, last update), `leadership.json` (goals, the decision with its owner, freshness), `sponsor_update.md` (ready to paste) and `impact/state/ledger.db` (every ingested row with when it arrived).
- The command: `python -m impact export` writes `ledger_export.csv` and `export.json` (every ledger row, every logged action and the approved updates). Any `update` or `build` also refreshes the view files. Everything is in `impact/out/`.
- Loading elsewhere: the CSV opens in any spreadsheet, the JSON loads into Airtable or Attio imports, the Markdown pastes into Mailchimp or email, and the ledger opens in any SQLite browser.
- Nothing lives only in a paid or third-party service.

## 8. The January measure

- Measure: the lag from a source update to a usable, approved view.
- How it's collected: the ledger stamps every ingest (`ingested_at`) and logs each rebuild time and approval (`python -m impact log`), so the lag is recorded without extra work.
- Baseline (planning estimate): 30 to 45 minutes per sponsor update by hand.
- Success after four weeks: every weekly export ingested once with no double counts, views ready under a minute after the export, sponsor updates approved within one working day, and no disclosure-scorer failure.

## 9. Data and privacy

- Pack files and endpoints: `data/impact/dashboard/*.csv` (weekly totals, channels, service requests, volunteer activity, goals, metric dictionary, release labels, survey aggregates, population reach), `data/impact/dashboard/live-drop/`, `POST /outbox` and `GET /outbox`. Plus `tools/score_disclosure.py`.
- Sent to Claude: only the sponsor view's released aggregates, through `gate.sanitize` with `MODEL_FIELDS`: program, audience, data label, period start and end, latest included date, requests received and fulfilled, rate, definition and denominator. Everything else stays on the machine. `member_ref`, free text and contact fields are always refused, and an unknown field fails closed (`impact/tests/test_privacy.py`).
- Contact preferences: we draft only `program_updates`, never fundraising appeals. The mock outbox enforces do-not-contact and per-purpose preferences, returns 409 when someone is paused or opted out, and we surface its warnings to the person approving. Every message says it's from QWELL and how to opt out.
- Survey data apart from relationships: the survey view uses only published aggregates. It's never joined to members, donors or sponsors, and small cells and their complements are withheld.
- No answer-key file went into a prompt or onto a page. We used `tools/score_disclosure.py` instead and never read the answer key.
- Before real data: QWELL's research approval for any release, a review of `release_labels.csv` by each metric owner, a check that the real export has no free-text or identifying columns (the allowlist would refuse them), and hosting the views behind QWELL's own access control.

## 10. Repo

- Repo URL: https://github.com/kollaakhil/qwell-impact-lab-atx
- MIT License in the repo's root: yes
- Commit or tag to judge: the latest commit on `main`
- Screenshots or a short video (optional): `python -m impact serve`, then http://127.0.0.1:8000
