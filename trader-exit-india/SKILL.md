---
name: trader-exit-india
description: >-
  Exit Planner India. Sets your stop and your target before you enter, on
  NSE or BSE, so you know when to get out. Reads the entry from
  trader-entry-india (or a price you give), puts the stop at the opening-
  range midpoint by default (or the range low, your price, a percent, or a
  multiple of the ATR), rounds it DOWN to the nearest 5-paise NSE tick, and
  sets the target at 2R (or 1R, or your price). Refuses a stop at or above
  the entry, a target at or below it, or a stop too tight to survive the
  spread, and says why. Writes trader/india/plan.json. Long side only. A
  parallel, independent port of trader-exit (the US exit planner) for Indian
  markets: separate code, separate trader/india/ files, same rules, prices
  in INR. Use when the user says "where's my stop on RELIANCE", "set my stop
  and target in rupees", "plan the exit for TCS", "when do I get out",
  "stop loss on NSE", "what's my R", "risk reward in INR", or right after
  /trader-entry-india triggers.
argument-hint: "plan|show [--stop or-mid|or-low|price:X|pct:X|atr:K] [--target 2R|1R|price:X]"
---

# trader-exit-india

The India Exit Planner sets the stop and the target BEFORE you enter, so you
know when you are out, win or lose. It is a parallel, independent port of
`/trader-exit` (the US version) for Indian markets: separate code, separate
`trader/india/` files, same math, prices in ₹ (INR) rounded to NSE's own tick
size.

`${CLAUDE_SKILL_DIR}` below is this skill's folder (where this SKILL.md lives).

```bash
python3 "${CLAUDE_SKILL_DIR}/exit.py" plan                                  # from trader/india/entry.json: or-mid stop, 2R target
python3 "${CLAUDE_SKILL_DIR}/exit.py" plan --stop or-mid --target 1R --write
python3 "${CLAUDE_SKILL_DIR}/exit.py" plan --symbol RELIANCE --entry 1420.50 --or-high 1418.00 --or-low 1408.00
python3 "${CLAUDE_SKILL_DIR}/exit.py" plan --stop atr:1.5 --offline RELIANCE.json
python3 "${CLAUDE_SKILL_DIR}/exit.py" plan --symbol TCS --entry 3190.25 --setup level --stop pct:1
python3 "${CLAUDE_SKILL_DIR}/exit.py" show                                  # the current trader/india/plan.json
```

## What it reads and writes

| file | what |
| --- | --- |
| `trader/india/entry.json` | the triggered entry (symbol, price, opening range), from `/trader-entry-india` |
| `trader/india/config.json` | `flat_by` (default 15:20) and `min_reward_risk`, optional |
| Yahoo chart API | the session's bars, for an `atr:K` stop only |
| `trader/india/plan.json` | written by `plan --write`: entry, stop, target, risk, reward:risk, flat_by, all in ₹ |

These are separate files from the US skills' `trader/entry.json`,
`trader/config.json` and `trader/plan.json`.

## The tick: 5 paise, not 1

NSE's standard tick size is ₹0.05, not ₹0.01. Every stop and target here
rounds to the nearest 5 paise -- a long's stop rounds DOWN (away from the
entry), a target rounds to the nearest tick (half up). This is the one place
the India plan differs numerically from the US plan's cent-rounding, beyond
the currency symbol itself. (A handful of low-priced NSE stocks trade at a
finer tick; this tool does not special-case them -- use `--stop price:X` /
`--target price:X` if that matters for a specific symbol.)

## Stops and targets

Stops:
- `or-mid` the opening-range midpoint (the default for an orb entry)
- `or-low` the opening-range low
- `price:X` your price
- `pct:X` X percent under the entry
- `atr:K` K times the 14-bar ATR under the entry, on the session's bars up to
  the entry bar (`--offline FILE` or Yahoo)
- A level setup has no opening-range default: give a stop.

Targets:
- `2R` (default), `1R`, `1.5R` ... entry + R x risk, where risk = entry - stop
- `price:X` your price

Refused, with the reason: a stop at or above the entry, a target at or below
it, a risk under 0.05% of the price (too tight to survive the spread -- this
default is carried over from the US version and is worth validating against
real NSE spreads before trusting it blindly), an `entry.json` that has not
triggered (unless you give `--entry`), a short (this pack plans longs only).

`flat_by` (default 15:20, or `"flat_by"` in `trader/india/config.json`): out
by then, win or lose -- 15:20 is 10 minutes before the 15:30 close. NSE has
no routine early close: its one special session, Muhurat Trading on Diwali
evening, is a different session entirely, not a shortened one, and is not
modeled here. `"min_reward_risk"` in the config only warns here; a
risk-management skill would enforce it.

Holidays: `--exchange nse`/`bse` picks which exchange's full 2026 holiday
calendar applies (`NSE_HOLIDAYS` / `BSE_HOLIDAYS` in `exit.py`, sourced
directly from each exchange's own official circular -- see
`/trader-scanner-india`'s SKILL.md for the exact references). The two differ
by one date, BSE's MCGM Election Day.

A stop is a plan, not a guarantee: a gap or a fast market can fill past it.

## Steps

1. After `/trader-entry-india` triggers, run `exit.py plan --write`.
2. Read the plan back to the user in plain words: entry, stop (and why),
   target (and why), risk per share, reward:risk, flat-by time.
3. Say clearly that nothing was placed and the stop is a plan, not a
   guarantee.
4. The next step in the pipeline (sizing to a budget, checking against
   limits, sending to a broker) is not built yet for India -- say so if the
   user asks to go further than the plan.

## Rules

- Long side only. If the user wants a short, say that is not supported here.
- Never move a stop further away once it is set; only ever tighten it.
- Prices are in ₹ (INR), rounded to the 5-paise tick, grouped lakh/crore
  style (₹12,34,567.89).
- Exit codes: `plan` 0 = a plan, 1 = refused or an error. `show` 0 = a plan
  exists.

## What it never does

It never places an order, never sizes a position to an account or a budget,
never checks the plan against daily-loss or position limits, and never
reads live quotes except to compute an ATR stop.

## Safety

- Education and tooling, not financial advice. A PASS is a rules check, not a recommendation.
- Paper trading by default (`"paper": true`). Going live is the user's own decision, in their own config.
- Nothing in this pack places an order on its own, and never without the user's explicit yes for
  that exact order plus an "Allow once" on Claude's own permission card.
- No options, margin, short selling or leverage unless the user explicitly asks and confirms.
- Broker keys live in environment variables or the Claude Desktop config, never in the chat.
