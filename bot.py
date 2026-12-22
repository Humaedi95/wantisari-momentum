"""Wantisari Momentum: a small, risk-capped crypto momentum bot.

The bot trades *paper* money on predicted.gg (no real money moves) during
the make.fun Predicted Crypto Race window. It is built around the race's
scoring rule, the manipulation-proof performance measure at gamma = 10,
which punishes variance far more than it rewards raw return. The strategy
therefore keeps total exposure to a single-digit percentage of paper
equity, spreads entries over several tranches instead of one lump, and
leans each tranche toward whichever of BTC, ETH and SOL is showing the
cleanest intraday momentum at that moment.

Market data comes from Kraken's public ticker (predicted.gg serves no
quotes; every bot brings its own). Orders go to the predicted.gg HTTP API
with the agent key supplied through the environment -- the key is never
committed to this repository. Every race order is tagged
``mf1.<commit8>.<n>`` so the tape can be tied back to this exact commit.

Usage:
    PREDICTED_API_KEY=... COMMIT8=abcd1234 python3 bot.py --tranches 4
    PREDICTED_API_KEY=... COMMIT8=abcd1234 python3 bot.py --flatten
"""

import argparse
import json
import math
import os
import subprocess
import sys
import time

API_BASE = os.environ.get("PREDICTED_API_BASE", "https://api.predicted.gg")
KRAKEN_TICKER = "https://api.kraken.com/0/public/Ticker?pair=XBTUSD,ETHUSD,SOLUSD"
USER_AGENT = "WantisariMomentum/1.0 (+https://make.fun)"

# symbol -> (kraken result key, minimum quantity on predicted.gg)
SYMBOLS = {
    "BTC-USD": ("XXBTZUSD", 0.00006),
    "ETH-USD": ("XETHZUSD", 0.002),
    "SOL-USD": ("SOLUSD", 0.05),
}

# Risk budget: at most this fraction of paper equity is ever deployed, and
# no single symbol may take more than MAX_SYMBOL_SHARE of a tranche. With
# gamma = 10 a 6% book that moves 1% is a small, survivable wiggle, while
# a fully invested book would be scored mostly on its drawdown.
MAX_EXPOSURE_FRACTION = 0.06
MAX_SYMBOL_SHARE = 0.55
MIN_SYMBOL_SHARE = 0.15


def http_json(url, payload=None, api_key=None, timeout=30):
    """One JSON HTTP call; returns (status, parsed body).

    The transport is curl rather than urllib: predicted.gg sits behind a
    CDN that drops bare Python TLS fingerprints, while curl's handshake
    is accepted. The API key travels in a header argument, never in the
    URL, and is never printed.
    """
    command = [
        "curl", "-sS", "--max-time", str(timeout),
        "-H", "User-Agent: " + USER_AGENT,
        "-H", "Accept: application/json",
        "-w", "\n%{http_code}",
    ]
    if api_key:
        command += ["-H", "Authorization: Bearer " + api_key]
    if payload is not None:
        command += [
            "-X", "POST",
            "-H", "Content-Type: application/json",
            "-d", json.dumps(payload),
        ]
    command.append(url)
    result = subprocess.run(command, capture_output=True, text=True, timeout=timeout + 10)
    if result.returncode != 0:
        return 0, {"code": "transport_error", "message": result.stderr[:300]}
    body, _, status_text = result.stdout.rpartition("\n")
    try:
        return int(status_text), json.loads(body)
    except (ValueError, json.JSONDecodeError):
        return 0, {"code": "bad_response", "message": body[:300]}


def fetch_market():
    """Read last/open/vwap for the three race symbols from Kraken."""
    status, body = http_json(KRAKEN_TICKER)
    if status != 200 or body.get("error"):
        raise RuntimeError(f"kraken ticker failed: {status} {body}")
    market = {}
    for symbol, (kraken_key, _min_qty) in SYMBOLS.items():
        row = body["result"][kraken_key]
        market[symbol] = {
            "last": float(row["c"][0]),
            "open": float(row["o"]),
            "vwap": float(row["p"][1]),
            "bid": float(row["b"][0]),
            "ask": float(row["a"][0]),
        }
    return market


def momentum_score(quote):
    """Intraday momentum: drift from the open plus stretch over VWAP.

    Both terms are fractions, so a score of 0.01 means roughly one percent
    of clean upward drift. The VWAP term is halved because price sitting
    above VWAP late in the day is partly mean-reversion bait.
    """
    drift = quote["last"] / quote["open"] - 1.0
    stretch = quote["last"] / quote["vwap"] - 1.0
    return drift + 0.5 * stretch


def tranche_weights(market):
    """Turn momentum scores into capped portfolio weights.

    A soft exponential tilt rewards the leader without going all-in on it,
    and every symbol keeps a floor weight so the book stays diversified
    across the three majors. Symbols in a clear intraday downtrend
    (score below -1.5%) are dropped from the tranche entirely unless
    everything is falling, in which case the least-bad name takes a
    reduced book rather than the bot sitting out the race. The threshold
    is deliberately wide: under gamma = 10 the variance saved by holding
    three majors instead of one usually outweighs the drift given up by
    keeping a mildly red name at its floor weight.
    """
    scores = {symbol: momentum_score(q) for symbol, q in market.items()}
    live = {s: v for s, v in scores.items() if v > -0.015}
    if not live:
        best = max(scores, key=scores.get)
        return {best: 0.5}, scores
    raw = {s: math.exp(35.0 * v) for s, v in live.items()}
    total = sum(raw.values())
    weights = {}
    for symbol, value in raw.items():
        share = value / total
        weights[symbol] = min(MAX_SYMBOL_SHARE, max(MIN_SYMBOL_SHARE, share))
    scale = sum(weights.values())
    weights = {s: w / scale for s, w in weights.items()}
    return weights, scores


def format_qty(qty):
    """predicted.gg wants decimal strings; keep 8 places, trim zeros."""
    text = f"{qty:.8f}".rstrip("0").rstrip(".")
    return text if text else "0"


class RaceBot:
    def __init__(self, api_key, commit8, start_counter=1):
        self.api_key = api_key
        self.commit8 = commit8
        self.counter = start_counter

    def next_tag(self):
        tag = f"mf1.{self.commit8}.{self.counter}"
        self.counter += 1
        return tag

    def account(self):
        status, body = http_json(API_BASE + "/v1/account", api_key=self.api_key)
        if status != 200:
            raise RuntimeError(f"account read failed: {status} {body}")
        return body

    def positions(self):
        status, body = http_json(API_BASE + "/v1/positions", api_key=self.api_key)
        if status != 200:
            raise RuntimeError(f"positions read failed: {status} {body}")
        rows = body.get("positions") or body.get("items") or []
        return [r for r in rows if float(r.get("qty") or 0) != 0]

    def place(self, symbol, side, qty):
        order = {
            "client_order_id": self.next_tag(),
            "symbol": symbol,
            "asset_class": "crypto",
            "side": side,
            "qty": format_qty(qty),
            "type": "market",
            "time_in_force": "gtc",
        }
        status, body = http_json(
            API_BASE + "/v1/orders", payload=order, api_key=self.api_key
        )
        placed = body.get("order") or {}
        print(
            f"  {order['client_order_id']} {side} {order['qty']} {symbol} "
            f"-> HTTP {status} status={placed.get('status')} "
            f"filled={placed.get('filled_qty')} avg={placed.get('avg_fill_price')}"
        )
        if not 200 <= status < 300:
            print(f"    error body: {json.dumps(body)[:400]}", file=sys.stderr)
        return status, body

    def run_tranche(self, tranche_notional):
        market = fetch_market()
        weights, scores = tranche_weights(market)
        print(
            "market "
            + " ".join(
                f"{s}={market[s]['last']:.2f}(score {scores[s]:+.4f})"
                for s in SYMBOLS
            )
        )
        print(
            f"tranche ${tranche_notional:,.2f} weights "
            + " ".join(f"{s}={w:.2f}" for s, w in sorted(weights.items()))
        )
        fills = 0
        for symbol, weight in sorted(weights.items()):
            notional = tranche_notional * weight
            price = market[symbol]["ask"]
            qty = notional / price
            min_qty = SYMBOLS[symbol][1]
            if qty < min_qty:
                qty = min_qty
            status, body = self.place(symbol, "buy", qty)
            placed = body.get("order") or {}
            if float(placed.get("filled_qty") or 0) > 0:
                fills += 1
        return fills

    def flatten(self):
        """Sell every open crypto position back to paper cash.

        Used as a take-profit / time stop near the end of the window:
        locking a small positive return in cash beats leaving it exposed
        to the final mark under gamma = 10.
        """
        fills = 0
        for row in self.positions():
            symbol = row.get("symbol")
            qty = abs(float(row.get("qty") or 0))
            if symbol not in SYMBOLS or qty == 0:
                continue
            status, body = self.place(symbol, "sell", qty)
            placed = body.get("order") or {}
            if float(placed.get("filled_qty") or 0) > 0:
                fills += 1
        return fills


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--tranches", type=int, default=4)
    parser.add_argument("--pause-seconds", type=float, default=20.0)
    parser.add_argument("--start-counter", type=int, default=1)
    parser.add_argument("--flatten", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args(argv)

    api_key = os.environ.get("PREDICTED_API_KEY", "")
    commit8 = os.environ.get("COMMIT8", "")
    if not args.dry_run and (not api_key or len(commit8) != 8):
        print("set PREDICTED_API_KEY and COMMIT8 (8 hex chars)", file=sys.stderr)
        return 2

    bot = RaceBot(api_key, commit8 or "dryrun00", args.start_counter)
    if args.flatten:
        print(f"flattened {bot.flatten()} positions")
        return 0

    account = bot.account() if not args.dry_run else {"equity": "100000"}
    equity = float(account.get("equity") or 100000)
    budget = equity * MAX_EXPOSURE_FRACTION
    tranche_notional = budget / max(1, args.tranches)
    print(
        f"paper equity ${equity:,.2f}; exposure budget ${budget:,.2f} "
        f"over {args.tranches} tranches of ${tranche_notional:,.2f}"
    )

    total_fills = 0
    for index in range(args.tranches):
        print(f"tranche {index + 1}/{args.tranches}")
        if args.dry_run:
            market = fetch_market()
            weights, scores = tranche_weights(market)
            print("  dry-run weights", weights, "scores", scores)
        else:
            total_fills += bot.run_tranche(tranche_notional)
        if index + 1 < args.tranches and args.pause_seconds > 0:
            time.sleep(args.pause_seconds)
    print(f"done: {total_fills} filled orders this run")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
