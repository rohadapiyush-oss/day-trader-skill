---
name: trader-scanner-india
description: >-
  Chart Scanner India. Scans NSE/BSE charts for setups: opening-range
  breakouts, flags, oversold bounces, on NIFTY 50, NIFTY 500 or the full NSE
  EQ-series universe. Builds the universe from NSE's own published equity and
  index lists (nseindia.com), runs a pre-market scan of daily closes (20-day
  closing-high breakout, bull flag, reclaimed the 20-day average, oversold,
  oversold bounce) and an intraday opening-range breakout scan on 5-minute
  bars, IST (9:15 AM-3:30 PM, no daylight saving), prices in INR, then writes
  trader/india/watchlist.json for trader-entry-india. Free Yahoo Finance data
  (SYMBOL.NS / SYMBOL.BO), bar by bar. A parallel, independent port of
  trader-scanner (the US chart scanner) for Indian markets: separate code,
  separate trader/india/ files, same rules. Use when the user says "scan NSE",
  "scan the Indian market", "find me NIFTY setups", "opening range breakouts
  on NSE", "scan NIFTY 50", "scan NIFTY 500", "what is breaking out on BSE",
  "build my India universe", or "what should I look at today" in an Indian-
  markets context.
argument-hint: "[universe|daily|orb] [--index nifty50|nifty500|all] [--exchange nse|bse]"
---

# trader-scanner-india

The India Chart Scanner is the first step of a day trade on NSE or BSE. It
reads thousands of free charts and lists the ones that match a rule. That is
all it does. A scan is a list of charts that match a rule, not a list of
stocks to buy, and a setup on a chart is not a prediction. It is a parallel,
independent port of `/trader-scanner` (the US version) for Indian markets:
separate code, separate `trader/india/` files, so the two can run side by
side without either one touching the other's data.

`${CLAUDE_SKILL_DIR}` below is this skill's folder (where this SKILL.md lives).

```bash
python3 "${CLAUDE_SKILL_DIR}/scan.py" universe                       # NSE lists -> trader/india/universe.txt
python3 "${CLAUDE_SKILL_DIR}/scan.py" universe --index nifty50       # NIFTY 50 only
python3 "${CLAUDE_SKILL_DIR}/scan.py" universe --index nifty500      # NIFTY 500 only
python3 "${CLAUDE_SKILL_DIR}/scan.py" daily                          # before the open -> trader/india/watchlist.json
python3 "${CLAUDE_SKILL_DIR}/scan.py" daily --symbols RELIANCE,TCS,INFY
python3 "${CLAUDE_SKILL_DIR}/scan.py" orb                            # after 9:30 AM IST -> trader/india/watchlist.json
python3 "${CLAUDE_SKILL_DIR}/scan.py" orb --at 9:45                  # cut the clock at 9:45 AM IST
python3 "${CLAUDE_SKILL_DIR}/scan.py" orb --exchange bse             # price the same symbols on BSE
```

Flags: `--index {nifty50,nifty500,all}` (universe), `--exchange {nse,bse}`
(daily/orb), `--min-price 50` and `--min-volume` (daily 100,000, orb 0),
`--or-minutes 15`, `--max-confirm 200` (orb stage 2), `--now "2026-10-19 9:45"`
(India time) to pin the clock, `--offline PATH` to read saved files,
`--no-write`, `--show N`, `--json`. Exit code 0 when the scan found
something, 1 when it found nothing or could not run.

## What it reads and writes

| file | what |
| --- | --- |
| `trader/india/universe.txt` | written by `universe`: one `SYMBOL\|Name` a line, read by `daily` and `orb` |
| `trader/india/watchlist.json` | written by `daily` and `orb`: `mode`, `market`, `exchange`, `as_of`, `universe`, `scanned`, `failed`, `hits[]`. trader-entry-india reads `hits[].symbol` |
| `trader/india/config.json` | read by `orb`: `no_entries_after` (default 15:00) |

These are separate files from the US skills' `trader/universe.txt`,
`trader/watchlist.json` and `trader/config.json` -- running both scanners
never clobbers either one's data.

## The universe

`universe` downloads NSE's own published lists: the EQ-series equity master
(`nsearchives.nseindia.com/content/equities/EQUITY_L.csv`) and, for
`--index`, the NIFTY 50 / NIFTY 500 constituent lists from the same archive.
The rule:

1. Keep rows whose `SERIES` column is `EQ` -- NSE's own series code for
   normal, intraday-tradable equity. This already drops the `BE`/`BZ`
   trade-for-trade series, which settle on delivery only and cannot be
   day-traded; on NSE's Dec 2026 file that drops 179 BE and 33 BZ names out
   of 2,641 rows, keeping 2,429.
2. `--index nifty50` / `nifty500` narrows that to the symbols on the matching
   NSE index list (`ind_nifty50list.csv` / `ind_nifty500list.csv`). `--index
   all` (the default) keeps every EQ symbol.

NSE's CDN silently drops (not a 403, just a hang to timeout) a request whose
User-Agent does not look like a desktop browser, confirmed live against
these exact URLs -- the tool sends a normal browser User-Agent for these
public, unauthenticated CSV downloads only (its Yahoo requests keep the
pack's own honest, identifying User-Agent).

BSE is not scraped separately: BSE's public scrip-list API is unofficial and
far less stable than NSE's own CSVs. Instead, `--exchange bse` on `daily`/
`orb` asks Yahoo for the same NSE-sourced symbol under its `.BO` suffix --
this works for the large majority of NIFTY 50/500 names, which are
cross-listed on BSE, and fails cleanly (reported, not silently) for the
handful that are NSE-only.

## The daily scan (before the open)

Yahoo's spark endpoint returns closes for 20 symbols a request. Liquidity
comes from the spark meta: last price at least `--min-price` (₹50) and last
session's volume at least `--min-volume` (100,000 shares). Run it before the
open or after the close: during the session the volume is the day's so far,
and today's daily bar is left out until the 3:30 PM close.

Setups, from daily closes only -- identical math to `/trader-scanner`, the
US twin, so this satisfies "volume breakout, momentum and trend analysis"
with the same rules proven there:

| setup | the rule on closes |
| --- | --- |
| `breakout_20d` | the last close is above every close of the 20 sessions before it |
| `bull_flag` | up more than 10 % over the 10 sessions before the last 5, then the last 5 closes inside a 5 % range |
| `reclaim_ma20` | the close before was under its 20-day average, the last close is above it |
| `oversold` | RSI 14 (Wilder) under 30 |
| `oversold_bounce` | RSI 14 was under 30 yesterday and today closed up |

Hits are listed most traded first (price times volume).

## The opening-range breakout scan (during the session)

The opening range is the first `--or-minutes` (15) of the session: the 9:15,
9:20 and 9:25 five-minute bars. A hit is the first completed 5-minute bar to
CLOSE above the range high, at that bar's close time.

1. Stage 1, every symbol: spark closes of today's 5-minute bars, 20 a
   request. A chart goes on only if a completed bar after the range closed
   at or above the highest close of the range (a necessary condition, so no
   breakout is lost).
2. Stage 2, each candidate: the v8 chart with real highs and lows, one
   request each, at most `--max-confirm` (200) of them, most traded first.
   `--max-confirm 0` checks them all.

A chart is usable only when every 5-minute bar from 9:15 to the cutoff is
there; a missing bar means a halt or a thin stock. Before 9:30 AM, on a
weekend or NSE holiday, after the close, or after `no_entries_after` (an
expired setup) it prints one plain line and writes nothing.

## Data and limits

- Yahoo's chart and spark endpoints are free, unofficial and can lag, exactly
  as for the US skills. Bars are 5-minute bars, bar by bar, never tick by
  tick. query2 first, query1 on a 429 or 5xx, one retry after a 5-second wait
  on a 429.
- NSE symbols can carry characters a bare URL query string treats specially
  -- M&M is a real NIFTY 50 name -- so every symbol is percent-encoded before
  it reaches Yahoo.
- Partial results are said as partial: never round a partial scan up to "the
  whole market."

## Holidays and special sessions

`NSE_HOLIDAYS` and `BSE_HOLIDAYS` carry the full published 2026 trading-holiday
calendar, read directly from each exchange's own official source, not a
third party:

- NSE: Circular NSE/CMTR/71775, dated December 12, 2025 --
  `https://nsearchives.nseindia.com/content/circulars/CMTR71775.pdf`.
- BSE: the official "Trading Holidays" page --
  `https://www.bseindia.com/markets/MarketInfo/ListofHoliday.aspx`.

The two lists are the same 15 dates except one: BSE also observes **MCGM
Election Day** (Jan 15, 2026), a Mumbai civic-body election closure NSE does
not list. `--exchange nse`/`bse` on `daily`/`orb` picks which calendar
`trading_day()`/`session()` consult, so a BSE scan correctly treats Jan 15,
2026 as closed even though NSE is open.

**Diwali Muhurat Trading** -- a special, differently-timed live session,
usually on an otherwise-non-trading Sunday -- is tracked separately in
`MUHURAT_TRADING` (2026: Sunday Nov 8, continuous trading 14:20-15:30 IST,
preopen 14:05-14:20; source: NSE Circular NSE/CMTR/76941, dated October 19,
2026). It is deliberately kept out of the regular `trading_day()`/`session()`
check: it is not a holiday (the market trades), and its hours don't fit the
9:15 opening-range math below, so `orb`/`daily` correctly report that date as
"no regular session" rather than silently computing a range against the
wrong clock. If a user asks about trading on that date, say plainly that a
special Muhurat session runs instead, with its real hours, rather than just
"the market is closed."

**2027 is not in `CALENDAR_YEARS`.** Neither exchange had published its 2027
trading-holiday circular as of this writing (each publishes in December, for
the year ahead) -- confirmed by checking for one directly, not assumed.
Fetch each exchange's own circular once it exists and add it to the
corresponding dict; do not estimate or carry over 2026's dates.

## Steps

1. Once in a while: `scan.py universe` (or `--index nifty50` / `nifty500` for
   a narrower universe).
2. Before the open: `scan.py daily`. Tell the user the counts (fetched,
   liquid, scanned, hits) and the top few by setup.
3. After 9:30 AM IST: `scan.py orb`. Tell the user how many usable charts
   broke their range and when, and that a later hit is closer to the price
   now.
4. The user picks one chart. Hand it on: `/trader-entry-india TICKER` (the
   entry bar by bar), then `/trader-exit-india TICKER` (stop, target, R:R).
   Never pick for them.

## Rules

- Say what was scanned: how many symbols, how many charts came back, how many
  were usable, and the time of the data, in IST.
- Say "matched a rule", never "a buy", "a winner" or "a good trade".
- Never print a P&L, a return or a profit figure.
- A hit is stale once the price has moved on. Re-run before acting on it.
- Prices are in ₹ (INR), grouped lakh/crore style (₹12,34,567.89), not the
  Western thousands style.

## What it never does

It never places, sizes or checks an order, never says which stock to buy,
never calls data real time, and never promises that a setup works.

## Safety

- Education and tooling, not financial advice. A PASS is a rules check, not a recommendation.
- Paper trading by default (`"paper": true`). Going live is the user's own decision, in their own config.
- Nothing in this pack places an order on its own, and never without the user's explicit yes for
  that exact order plus an "Allow once" on Claude's own permission card.
- No options, margin, short selling or leverage unless the user explicitly asks and confirms.
- Broker keys live in environment variables or the Claude Desktop config, never in the chat.
