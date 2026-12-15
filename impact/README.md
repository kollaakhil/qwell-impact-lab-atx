# QWELL Impact Ledger (Track 3: Impact Dashboards)

**One weekly change in, every audience's view out, with nothing private able to leak.**

Each Monday, QWELL's App Partnerships Lead drops the weekly CSV export into a folder and runs one command. The command ingests the export exactly once and rebuilds three views from the same append-only ledger. It drafts a checked one-sentence sponsor update for the Lead to approve, and it writes a Markdown update ready to paste into an email. This replaces 30 to 45 minutes of gathering tallies, checking definitions and writing by hand (the team's planning estimate). The command rebuilds every view in under a second.

## The 360 view: one change, three audiences

| Who | What they get | How it's protected |
|---|---|---|
| **Leadership** (Clayton, Executive Director) | Private view: all 10 goals with previous → current values, the exception that needs a decision (G07 81.1% → 68.6%, at risk), the decision and its owner, the G05 grant deadline (GR002 due 2026-12-17), services kept apart from wellbeing outcomes, and how fresh each source is | Private; never leaves QWELL |
| **Sponsors and partners** | Sponsor view: received, fulfilled and rate ("18 of 25 (72%)") with period, definition, denominator and last update, plus a one-sentence update a person approved | Release labels, counts under `min_cell` shown as "withheld", not 0; daily rows aren't shown, so a small day can't be worked out from the total |
| **Members** (the people behind the numbers) | Their small groups can't be singled out | Survey complementary suppression (passes `tools/score_disclosure.py`), a fail-closed field allowlist before anything reaches a log or model, and no contact details |

The approved number can also be reused as a track 2 **program update** (`purpose: program_updates`). That purpose is separate from fundraising appeals, so the update still reaches someone like Alex, who paused appeals but kept program updates.

## Run the demo

From the repo root, with Python 3.10 or newer:

```bash
source .venv/bin/activate              # or: python3 -m venv .venv && .venv/bin/pip install "anthropic>=2"
set -a; source .env; set +a            # optional: ANTHROPIC_API_KEY. Without it the update uses a template ($0)
python mock-api/server.py              # in a second terminal: needed only for the outbox step

python -m impact reset                 # empty ledger + baseline export (data through 2026-11-29)

# Minimum demo: the sponsor question
python -m impact add-day 2026-12-07 12 9
python -m impact add-day 2026-12-08 8 6        # 15 of 20 (75%)
python -m impact add-day 2026-12-09 5 3        # 18 of 25 (72%), latest included date 2026-12-09
python -m impact add-day 2026-12-09 5 3        # Refused: already ingested, nothing double counted

# The Monday command: this week's export, once
python -m impact update data/impact/dashboard/live-drop   # G07 flips to at risk; decision + owner printed
python -m impact update data/impact/dashboard/live-drop   # Refused: repeated week_start

python -m impact brief                 # Clayton's Monday brief: progress, next action, needs-your-judgment
python -m impact sponsor-update        # Claude drafts, every number checked, you type y, mock outbox
python -m impact donor-update          # same number as Alex's program update; appeals paused → 409; replay → "already recorded"
python -m impact audit                 # allowlist test, disclosure scorer, unit tests
python -m impact serve                 # http://127.0.0.1:8000: leadership, sponsor, civic partner
python -m impact pause                 # stops every draft and outbox post; `resume` to undo
python -m impact log                   # what happened, when (aggregates only)
python -m impact export                # portable CSV + JSON of the ledger, events and approved updates
python -m impact demo                  # the whole story in ~1 s for the 8:20 demo; stops before approvals
```

Outputs land in `impact/out/`: `leadership.html/.json`, `sponsor.html/.json`, `civic.html`, `survey_civic_partner.csv` (the scored export), `sponsor_update.md` (ready to paste) and `approved_update.json`.

## How it works

- `impact/ledger.py`: an append-only SQLite ledger. Rows are keyed by (source, key), for example `service_requests_weekly` + `2026-11-30`. A repeated key refuses the whole batch, and database triggers block UPDATE and DELETE.
- `impact/gate.py`: the only path to an external view or a model. `release()` applies the release labels (approved and audience-listed only) and `min_cell`. `sanitize()` is a fail-closed field allowlist: `member_ref`, free text and contact fields are always refused. `suppress_survey()` withholds cells under 10 respondents, then a rectangle of complementary cells, then audits itself the way the pack's scorer does.
- `impact/views.py`: builds all three views from the ledger. Each number carries its period, definition, denominator and last source update.
- `impact/sponsor_update.py`: Claude Haiku 5.5 sees only the sponsor view's released aggregates. Any number not on the view, more than one sentence, or an API problem means it falls back to a template. A person approves at the terminal, and then the update goes to the mock outbox (`program_updates`, with an opt-out line) and is never delivered.
- `impact/brief.py`: the Executive Director's Monday brief. It has no model; every number comes from the ledger and is cross-checked before the brief is written.
- `impact/donor_update.py`: turns the approved number into a track 2 program update. It reads `GET /contact-preferences` per purpose (Alex: program updates opted in, fundraising appeals paused on 2026-12-08), never drafts an appeal, and records each approval in the ledger so a replay can't send twice.
- `impact/tests/`: tests that a disallowed field is refused, small counts are withheld not zeroed, internal-only measures never leave, and no hidden survey cell can be recovered.

## The modern app (React)

```bash
python mock-api/server.py          # in one terminal
python -m impact demo              # builds the ledger and impact/out/data/*.json
python -m impact serve             # open http://127.0.0.1:8000/app/
```

`impact/app/` is the built app, committed, so a fresh clone needs no Node or network. To change it:
`cd web && npm install && npm run build`. The app reads only `impact/out/data/*.json`, which
`python -m impact export-views` writes through the same release gate and suppression as the static views.
Served by `python -m impact serve`, leadership gets decision buttons and an action queue; nothing reaches the
mock outbox until a person clicks Approve, a replay sends nothing twice, and `python -m impact pause` blocks every action.
The sponsor's exported page never contains staff controls.

### Using QWELL's real weekly export

The numbers shown today are the Impact Lab's sample data (the event rules require synthetic data). To see real
figures, export the same CSV files in the same shape (`service_requests_weekly.csv`, `weekly_operating_totals.csv`,
`volunteer_activity_weekly.csv`, `channel_reach_weekly.csv`, `goals.csv`; columns are checked and a clear error names
anything missing) into one folder and run:

```bash
rm -rf impact/state impact/out         # a fresh ledger with no sample rows (reset would reload the sample baseline)
python -m impact update /path/to/export-folder
python -m impact export-views          # rebuild the app's data through the release gate
```

Actions (decision buttons, action queue, sponsor approval in the app) are off by default. Start the server with
`IMPACT_ACTIONS=1 python -m impact serve` to turn them on.

### How the leadership widgets are ordered

Every goal (goals file) and every grant application still being prepared (grants file) is a widget. The order comes
only from the data: off track first, then at risk, then grant applications by nearest deadline, then on-track goals
closest to their target. "Needs attention now" holds goals that aren't on track and applications due within 21 days
of the report date (the same rule the grants goal uses). Each widget's line ("Below the 75% goal by 6.4 pts",
"Due in 11 days") is computed from the same numbers. `impact/tests/test_app_data.py` checks the order.
