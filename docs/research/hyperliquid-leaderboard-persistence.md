# Hyperliquid leaderboard: do last month's winners keep winning? (2026-11-30)

Question (Joris, after the Autopilot / Aschenbrenner story): does copying Hyperliquid's top
traders make sense? On Hyperliquid every fill is public in real time, so a copier has no
13F-style 45-day lag. The question is only whether skill persists.

## Method
- Leaderboard JSON (public): `https://stats-data.hyperliquid.xyz/Mainnet/leaderboard`
  (47,173 accounts). Sample: the 1,500 accounts with the highest all-time volume.
- Per account `portfolio` → allTime `pnlHistory` + `accountValueHistory` (~8-day points,
  linearly interpolated). Funded accounts only (≥ $1k at the start of both windows).
- 12 rolling tests, Dec 2025 - Nov 2026: rank on PnL in a 30-day formation window, skip
  7 days (avoids interpolation leakage), measure the next 30 days. ~730-770 accounts each.
- Scripts: scratchpad `hl_persist_fetch.py`, `hl_persist.py`.

## Result
| pooled, 12 months | next-month PnL | % up |
|---|---|---|
| top 50 by last month's **$ PnL** | mean +$1.2M, median +$302k | 57% |
| all accounts | mean +$64k, median ≈ $0 | 44% |
| top 50 by last month's **ROI** (what a copier earns per $) | median **−9.8%** | 42% |
| all accounts (ROI) | median −0.9% | |

Month by month the rank correlation swings from +0.5 to −0.4: the dollar winners are mostly
large directional books (and market makers). When the market's direction carries on, they
win again; when it turns (Oct 2026: −0.40, top 50 lost a median $2.8M), they lose together.

## Verdict
- **Copying on ROI does not work**: last month's best performers per dollar did worse than
  the average account the next month (median −9.8% vs −0.9%).
- The $-PnL persistence is mostly size and regime (directional beta) plus market makers whose
  spread income cannot be copied.
- Bias: the sample survives to today's leaderboard (upward bias), so the real result for a
  copier is, if anything, worse.
- Same lesson as Aschenbrenner/Autopilot and the HL whale: a top performer is often someone
  who took a big directional bet that worked, until it did not.
