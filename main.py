#!/usr/bin/env python3
"""Steady Ledger -- paper BTC ledger bot.

Reads one JSON candle per line on stdin, answers exactly one decision per
line on stdout. Trades ETH, SOL and RAY against BTC on 15-minute candles.

Plan: buy a diversified core on the first candle of each asset (ETH 40%,
SOL 30%, RAY 30% of total holdings), then mostly hold. Sell an asset only
when its close drops 8% below its peak close since entry. After a stop-out,
buy back only when the asset prints a new high above the peak it was stopped
out from. Orders fill at the next candle's open with a 0.3% fee, so the bot
keeps its own exact-integer ledger (BTC balance, positions, orders waiting
to fill) -- it is never told its balance.

Robustness: a line that cannot be parsed is answered with a hold. The bot
never crashes, never writes to stderr, and is fully deterministic.
Standard library only.
"""

import json
import sys

SCALE = 10 ** 12                      # pBTC per BTC, and 1e-12 units per asset
START_BTC = 1_000_000_000_000         # 1 BTC in pBTC
ASSETS = ("ETH", "SOL", "RAY")
CORE_SHARE = {"ETH": 40, "SOL": 30, "RAY": 30}
STOP_KEEP = 92                        # sell when close <= 92% of the peak
STOP_DEN = 100
STEP_MS = 15 * 60 * 1000              # one candle step
FEE_KEEP = 9970                       # 0.3% fee: keep 9970 of every 10000
FEE_DEN = 10000
MAX_PRICE_DIGITS = 20


def value(qty, price):
    """BTC value (pBTC) of qty asset units at a pBTC price, floored."""
    return qty * price // SCALE


class AssetBook:
    """Everything the bot remembers about one asset."""

    __slots__ = ("position", "latest_close", "peak", "stopped_peak",
                 "core_bought", "pending")

    def __init__(self):
        self.position = 0             # units held, in 1e-12 units
        self.latest_close = 0         # pBTC, from the newest candle seen
        self.peak = 0                 # highest close since entry
        self.stopped_peak = 0         # peak we were stopped out from (0 = none)
        self.core_bought = False      # core buy for this asset already decided
        self.pending = None           # (kind, spend_or_qty, decided_t) or None


class Ledger:
    """The bot's own exact-integer books."""

    def __init__(self):
        self.balance = START_BTC      # pBTC of unspent BTC
        self.books = {name: AssetBook() for name in ASSETS}

    def pending_spend(self):
        """BTC committed to buys that have not filled yet."""
        total = 0
        for book in self.books.values():
            if book.pending is not None and book.pending[0] == "buy":
                total += book.pending[1]
        return total

    def holdings(self):
        """Total holdings E: balance plus positions at latest closes."""
        total = self.balance
        for book in self.books.values():
            if book.position:
                total += value(book.position, book.latest_close)
        return total

    def settle(self, name, candle):
        """Apply a pending order for this asset at this candle's open.

        A buy fills at the open with the fee taken off the spend; a sell
        fills at the open with the fee taken off the proceeds. An order
        whose asset had no candle at the next step never fills: if this
        candle is more than one step after the decision, drop it.
        """
        book = self.books[name]
        pending = book.pending
        if pending is None:
            return
        book.pending = None
        kind, amount, decided_t = pending
        if candle["t"] > decided_t + STEP_MS:
            return  # no candle at the next step: the order was rejected
        open_price = candle["open"]
        if open_price <= 0:
            return
        if kind == "buy":
            qty = (amount * FEE_KEEP // FEE_DEN) * SCALE // open_price
            if qty <= 0:
                return  # quantity floored to zero: rejected, no BTC taken
            book.position += qty
            self.balance -= amount
        else:
            proceeds = value(amount, open_price) * FEE_KEEP // FEE_DEN
            book.position = max(0, book.position - amount)
            self.balance += proceeds


def parse_candle(line):
    """Parse one input line; return a candle dict or None when unusable."""
    try:
        raw = json.loads(line)
    except (ValueError, TypeError):
        return None
    if not isinstance(raw, dict):
        return None
    asset = raw.get("asset")
    if asset not in ASSETS:
        return None
    stamp = raw.get("t")
    if (not isinstance(stamp, int) or isinstance(stamp, bool)
            or stamp < 0 or stamp > 9007199254740991):
        return None
    prices = {}
    for key in ("open", "high", "low", "close"):
        text = raw.get(key)
        if (not isinstance(text, str) or not text.isdigit()
                or len(text) > MAX_PRICE_DIGITS):
            return None
        prices[key] = int(text)
    if prices["open"] <= 0 or prices["close"] <= 0:
        return None
    return {"asset": asset, "t": stamp, **prices}


def decide(ledger, name, candle):
    """Return the decision dict for one candle of one asset."""
    book = ledger.books[name]
    close = candle["close"]

    if book.pending is not None:
        return {"action": "hold"}

    # First candle seen for this asset: buy the core share.
    if not book.core_bought:
        pct = CORE_SHARE[name]
        spend = ledger.holdings() * pct // 100
        if spend > 0 and spend <= ledger.balance - ledger.pending_spend():
            book.core_bought = True
            book.pending = ("buy", spend, candle["t"])
            return {"action": "buy", "pct": pct}
        return {"action": "hold"}

    # Trailing stop: 8% below the peak close since entry.
    if book.position > 0:
        if close > book.peak:
            book.peak = close
        if close * STOP_DEN <= book.peak * STOP_KEEP:
            qty = book.position
            book.stopped_peak = book.peak
            book.peak = 0
            book.pending = ("sell", qty, candle["t"])
            return {"action": "sell", "pct": 100}

    # Re-entry: only on a new high above the stop-out peak.
    if (book.position == 0 and book.stopped_peak > 0
            and close > book.stopped_peak):
        spend = ledger.holdings()
        if spend > 0 and spend <= ledger.balance - ledger.pending_spend():
            book.stopped_peak = 0
            book.pending = ("buy", spend, candle["t"])
            return {"action": "buy", "pct": 100}

    return {"action": "hold"}


def handle(ledger, line):
    """Answer one input line, never raising."""
    try:
        candle = parse_candle(line)
        if candle is None:
            return {"action": "hold"}
        name = candle["asset"]
        book = ledger.books[name]
        ledger.settle(name, candle)
        book.latest_close = candle["close"]
        if book.position > 0 and book.peak == 0:
            book.peak = candle["close"]
        return decide(ledger, name, candle)
    except Exception:
        return {"action": "hold"}


def main():
    ledger = Ledger()
    out = sys.stdout
    for line in sys.stdin:
        decision = handle(ledger, line)
        out.write(json.dumps(decision, separators=(",", ":")) + "\n")
        out.flush()


if __name__ == "__main__":
    main()
