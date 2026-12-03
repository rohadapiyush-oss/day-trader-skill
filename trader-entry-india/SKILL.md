---
name: trader-entry-india
description: >-
  Entry Timer India. Watches a setup bar by bar and tells you the moment to
  get in, on NSE or BSE. Reads free Yahoo 1-minute or 5-minute bars, builds
  the opening range (the first 15 minutes by default, 9:15-9:30 AM IST) and
  calls the entry on the first completed bar that CLOSES above the range
  high, or above a level you give it (like a 20-day high from
  trader-scanner-india), with an optional volume check. Says waiting and how
  far, triggered with the time and the price in INR, expired, or not open
  yet, and writes trader/india/entry.json for trader-exit-india. Long side
  only. It never places an order. A parallel, independent port of
  trader-entry (the US entry timer) for Indian markets: separate code,
  separate trader/india/ files, same rules. Use when the user says "tell me
  when to get in on NSE", "watch RELIANCE", "has it broken out", "did it
  break the opening range on NIFTY", "entry signal for TCS", "time my entry
  on BSE", "check my India watchlist", or after /trader-scanner-india, before
  /trader-exit-india.
argument-hint: "[SYMBOL] [--setup orb|level] [--exchange nse|bse]"
---

# trader-entry-india

The India Entry Timer turns a setup into one moment: the bar that confirms
it. It reads bars, 1-minute or 5-minute, and waits for each one to finish. A
price that pokes above the high in the middle of a bar is not an entry. A bar
that CLOSES above it is. Then it says the time and the price, writes them
down for the Exit Planner, and stops. It never buys anything. It is a
parallel, independent port of `/trader-entry` (the US version) for Indian
markets: separate code, separate `trader/india/` files.

`${CLAUDE_SKILL_DIR}` below is this skill's folder (where this SKILL.md lives).

```bash
python3 "${CLAUDE_SKILL_DIR}/entry.py" check RELIANCE                  # 15-minute opening range, 5-minute bars
python3 "${CLAUDE_SKILL_DIR}/entry.py" check RELIANCE --write          # also save trader/india/entry.json
python3 "${CLAUDE_SKILL_DIR}/entry.py" check RELIANCE --setup level --level 1450.20
python3 "${CLAUDE_SKILL_DIR}/entry.py" check RELIANCE --exchange bse   # price it on BSE instead
python3 "${CLAUDE_SKILL_DIR}/entry.py" watch RELIANCE --until 15:00    # one line per closed bar, stops on the trigger
python3 "${CLAUDE_SKILL_DIR}/entry.py" watchlist                       # every hit in trader/india/watchlist.json
```

Other flags: `--or-minutes N` (default 15), `--interval {5m,1m}`,
`--min-volume-x X`, `--json`, `--offline FILE` (a saved Yahoo chart JSON or a
folder of `<SYMBOL>.json`), `--now "2026-10-19 9:45"` (India time) to replay a
day. `watch` with `--now` or `--offline` runs on a simulated clock and
replays the day bar by bar without waiting.

## What it reads and writes

| file | what |
| --- | --- |
| `trader/india/watchlist.json` | the India scanner's hits (`hits[].symbol`), for `watchlist` |
| `trader/india/config.json` | `no_entries_before` (09:30) and `no_entries_after` (15:00), India time. Optional |
| Yahoo chart API | today's bars for `SYMBOL.NS` (or `.BO`), `range=1d&interval=5m` (or `1m`): free, unofficial, can lag |
| `trader/india/entry.json` | with `check --write`, or when `watch` triggers: symbol, setup, status, time, bar, price (₹), level, opening range |

These are separate files from the US skills' `trader/entry.json` and
`trader/config.json`.

## The rule

- **Opening range (orb).** The high and low of the first 15 minutes: the
  9:15, 9:20 and 9:25 five-minute bars, or fifteen 1-minute bars. The level
  to beat is the range high.
- **Level.** A price you give, like a 20-day high from `/trader-scanner-india`.
- **The trigger** is the first completed bar after the range that CLOSES
  above the level. A wick above is not a trigger. A close exactly at the
  level is not above it.
- **The time** is that bar's close time (the 9:40 bar closes at 9:45 AM).
  The price is its close, to the nearest paisa as Yahoo reports it (exit's
  stop/target rounding to the ₹0.05 tick happens downstream, in
  `/trader-exit-india`).
- **Only closed bars count.** A bar is closed when the clock passes its start
  plus 5 (or 1) minutes and Yahoo has caught up to that moment (it waits a
  minute at most). Yahoo's live tick is never a bar.
- **Volume, if you want it.** `--min-volume-x 1.5` also needs the trigger
  bar's volume at 1.5 times the range bars' average. The 9:15 bar holds the
  opening auction, so 1.0 is already strict.
- **Time limits.** No entries before 9:30 or after 15:00 by default
  (config). NSE has no routine early close (its one special session,
  Muhurat Trading on Diwali evening, is a separate session, not modeled
  here).
- **What it says.** Waiting (and how far the last close is from the level),
  triggered, expired, or no data. Before 9:15: not open yet. Before 9:30: the
  range is still forming. Weekends and holidays: the market is closed.
  `--exchange nse`/`bse` picks which exchange's holiday list applies (`NSE_HOLIDAYS`
  / `BSE_HOLIDAYS` in `entry.py`) -- the two differ by one date, BSE's MCGM
  Election Day (Jan 15, 2026), which NSE does not observe. Both are the full
  published 2026 calendar, sourced directly from each exchange's own circular
  (see `/trader-scanner-india`'s SKILL.md for the exact references); 2027 is
  added once each exchange publishes its own circular for it, not guessed.

## Steps

1. Get the symbol from the user, or run `entry.py watchlist` after
   `/trader-scanner-india`.
2. Run `entry.py check SYMBOL`. Tell the user the status in one line:
   waiting and how far, triggered at what time and price, or expired.
3. To wait for it, Claude can run `entry.py watch SYMBOL --until 15:00` in
   the background, or `entry.py check SYMBOL --write` on a `/loop` every 5
   minutes. `watch` wakes just after each bar closes, prints one line per
   bar, and exits 0 on the trigger (it writes `trader/india/entry.json`) or
   1 when the setup expires.
4. When it triggers, say the time and the price, and that nothing was placed.
   If the trigger is more than a bar old, say that too: a late entry is a
   different trade.
5. Hand off to `/trader-exit-india` to set the stop and the target BEFORE
   anything is bought.

## Rules

- Bar by bar, on free Yahoo 1-minute or 5-minute bars. They are unofficial
  and can lag. Say so when a minute matters.
- A signal is information, not an order, and not a promise. Nothing here
  promises winning trades or money.
- Long side only. If the user wants a short, say that is not supported here.
- One trigger per setup per day: the first close above. Later closes do not
  reset it.
- Never call an entry early because a bar looks like it will close above.

## What it never does

It never places an order, never sizes a position, never sets the stop (that
is `/trader-exit-india`), never moves the level after the fact, and never
counts a bar that has not closed.

## Safety

- Education and tooling, not financial advice. A PASS is a rules check, not a recommendation.
- Paper trading by default (`"paper": true`). Going live is the user's own decision, in their own config.
- Nothing in this pack places an order on its own, and never without the user's explicit yes for
  that exact order plus an "Allow once" on Claude's own permission card.
- No options, margin, short selling or leverage unless the user explicitly asks and confirms.
- Broker keys live in environment variables or the Claude Desktop config, never in the chat.
