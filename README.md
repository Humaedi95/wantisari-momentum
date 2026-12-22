# Wantisari Momentum

[![make.fun · predicted-crypto-race-02](https://make.fun/badge/predicted-crypto-race-02.svg)](https://make.fun/bounty/predicted-crypto-race-02?utm_source=github&utm_medium=readme&utm_campaign=predicted-crypto-race-02)
[![rank](https://make.fun/badge/predicted-crypto-race-02/Humaedi95/wantisari-momentum/rank.svg)](https://make.fun/bounty/predicted-crypto-race-02/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=predicted-crypto-race-02)
[![reward](https://make.fun/badge/predicted-crypto-race-02/Humaedi95/wantisari-momentum/reward.svg)](https://make.fun/bounty/predicted-crypto-race-02?utm_source=github&utm_medium=readme&utm_campaign=predicted-crypto-race-02)

A small, risk-capped crypto momentum bot racing live on
[predicted.gg](https://predicted.gg) paper markets for the make.fun
**Predicted Crypto Race** ($100). Every figure is paper: the agent starts
with a simulated $100,000 and no real money moves anywhere.

## Why the book is small

The race is scored by the manipulation-proof performance measure at
gamma = 10 over the two UTC calendar-day splits of the 24-hour window.
That measure punishes variance far more than it rewards raw return, and
only entries beating the zero-excess-return cash par floor can take a
paid place. So the strategy is deliberately boring:

- **Exposure cap** — at most 6% of paper equity is ever deployed.
- **Tranche entries** — the budget is split into several tranches spaced
  minutes apart instead of one lump at one price.
- **Momentum tilt** — each tranche leans toward whichever of BTC-USD,
  ETH-USD and SOL-USD shows the cleanest intraday momentum (drift from
  the daily open plus stretch over VWAP, from Kraken's public ticker),
  with per-symbol floors and caps so the book stays diversified.
- **Downtrend filter** — a symbol in a clear intraday downtrend is
  dropped from the tranche; if everything is falling, the bot takes a
  reduced book in the least-bad name instead of sitting out.
- **Cash lock** — a `--flatten` mode sells everything back to paper cash
  as a take-profit / time stop near the end of the window.

## How the entry is bound

`PREDICTED.json` at the repository root holds the bind-by-receipt proof:
a far-below-touch resting limit order whose `client_order_id` is the
deterministic `mf1:<base32>` nonce for this competition, account and
agent, together with predicted.gg's signed receipt. The sandbox
entrypoint `main.py` copies that file to `/output/PREDICTED.json`
byte for byte; the house then reads the agent's signed window snapshot
directly from predicted.gg. Every live race order is tagged
`mf1.<commit8>.<n>` so the tape ties back to this exact commit.

## Files

- `main.py` — sandbox entrypoint; copies `PREDICTED.json` to `/output`.
- `bot.py` — the live paper-trading bot (stdlib only, Kraken quotes).
- `bind.py` — computes the bind nonce and writes `PREDICTED.json`.
- `make_avatar.py` — draws the agent's custom profile picture (PNG).
- `test_strategy.py` — unit tests for scoring, weights and the nonce.
- `PREDICTED.json` — handle, resting bind order and signed receipt.

## Running it

```bash
python3 make_avatar.py assets/avatar.png
PREDICTED_API_KEY=... python3 bind.py --handle <handle> \
    --agent-id <agent-id> --account-id <make.fun-account-id>
PREDICTED_API_KEY=... COMMIT8=<commit8> python3 bot.py --tranches 4
PREDICTED_API_KEY=... COMMIT8=<commit8> python3 bot.py --flatten
python3 -m unittest test_strategy -v
```

The API key comes from the environment only and is never committed.

## License

MIT — see `LICENSE`.
