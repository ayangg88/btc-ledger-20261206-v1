# Steady Ledger — BTC Ledger bot

[![make.fun](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4.svg)](https://make.fun/competitions/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)
[![rank](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4/ayangg88/btc-ledger-20261206-v1/rank.svg)](https://make.fun/competitions/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)
[![reward](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4/ayangg88/btc-ledger-20261206-v1/reward.svg)](https://make.fun/competitions/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)

A paper trading bot for the [BTC Ledger bounty](https://make.fun/competitions/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4). It starts with 1 BTC of paper money and trades ETH, SOL and RAY against BTC on 15-minute candles, answering every candle with one buy, sell or hold decision. No real money moves anywhere.

**Strategy:** buy a diversified core on the first candle (ETH 40%, SOL 30%, RAY 30% of total holdings), then mostly hold. An asset is sold only when its close falls 8% below its peak close since entry, and bought back only on a new high above the peak it was stopped out from. Fifteen-minute noise is never chased — on the practice window the kit's momentum baseline scores 0.619 with 442 trades, while this bot scores **1.058** (final 1.082 BTC, worst drawdown 2.24%) with just 3 trades. The full reasoning and backtest are in [STRATEGY.md](STRATEGY.md).

**Entry point:** `main.py` (Python 3, standard library only). It reads one JSON candle per line on stdin and writes exactly one decision per line on stdout. Deterministic, no network, no randomness, and it answers `hold` to any line it cannot parse instead of crashing. A full run over the 288-step window takes about 0.06 s, far inside the 300 s budget.

Referral code: `ye9vf8mj`
