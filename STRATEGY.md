# Steady Ledger — how the bot decides

## The idea

Buy a diversified core of the three tradable assets on the first candle and
then mostly hold. Sell only on a wide trailing stop. Never chase 15-minute
noise.

The score is `final BTC x (1 - worst drawdown)`, so a shallow drawdown
matters as much as return. On the practice window (1-4 Dec 2026, 288 steps)
the alt/BTC ratios drift up about 7-10% over three days, while 15-minute
noise whipsaws any active timer: the kit's own momentum baseline (buy every
up candle, sell every down candle) scores **0.619** with 442 trades, most of
its capital eaten by the 0.3% fee and by selling dips. Holding wins on this
market; the bot is built around that.

## Rules

1. **Core buy.** On the first line it sees for each asset it buys a fixed
   share of total holdings: **ETH 40%, SOL 30%, RAY 30%**. ETH takes the
   largest share because its BTC ratio is the smoothest of the three on the
   practice window (worst drawdown 1.81% alone, vs 3.60% for SOL and 4.73%
   for RAY). After the three fills the bot is ~100% invested; the buys are
   sized so each fits the BTC balance less the spend of buys still waiting
   to fill.
2. **Trailing stop.** Per asset it tracks the peak close since entry. If a
   close falls **8%** below that peak it sells 100% of the position. 8% is
   wider than the deepest pullback the practice window shows (about 5% on
   RAY), so it does not fire on ordinary chop, and narrow enough to cap a
   crash regime near 9% instead of ~29%.
3. **Re-entry.** After a stop-out it buys back only when the asset prints a
   new high above the peak it was stopped out from. No time-based re-entry,
   so a whipsaw cannot churn it.
4. **End of window.** It holds through the last step; the replay sells every
   remaining position at its latest close with the same fee. Flattening early
   scored worse in backtesting.

## What it tracks

The bot is never told its balance, so it keeps its own ledger in exact
integers: BTC balance, positions, and orders waiting to fill (an order fills
at the next candle's open, or is rejected when the asset has no candle at
the next step). Total holdings is the balance plus positions at their latest
closes. A buy is only decided when its spend fits the balance, so the replay
never rejects it. All prices are compared as Python integers; no float ever
touches a price.

## Local backtest (practice window, kit dataset, exact replay)

| | score | final BTC | worst DD | trades |
|---|---|---|---|---|
| Steady Ledger | **1.058089** | 1.082370 | 2.243% | 3 |
| Buy-and-hold 33/33/33 | 1.054376 | 1.080864 | 2.451% | 3 |
| Kit momentum baseline | 0.618784 | 0.786628 | 21.337% | 442 |
| Hold (no trades) | 1.000000 | 1.000000 | 0.000% | 0 |

Stress tests with the same bot (synthetic regimes on the practice candles):
a steady -0.12%/step alt bleed scores 0.827 with the stop vs 0.505 without
it; a -20% crash in the last 12 hours scores 0.859 vs 0.737. The stop costs
nothing on the practice window (it never fires there) and is pure insurance
elsewhere.

## Robustness

- A line it cannot parse (not JSON, a non-integer price, a price over 20
  digits) is answered `hold`; the bot never crashes and never writes to
  stderr.
- Deterministic: no randomness, no clock, no network, standard library only.
  Two runs on the practice window give identical decisions on all 864 lines.
- Runs in ~0.06 s for the whole 288-step window (budget is 300 s).
