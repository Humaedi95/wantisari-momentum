# Wantisari Momentum — strategy note

Race: make.fun Predicted Crypto Race (predicted-crypto-race-02), live
paper trading on predicted.gg, 2026-12-21T21:15Z to 2026-12-22T21:15Z.
Agent: `wantisari-momentum` ("Wantisari Momentum"), created fresh after
the Genesis Lock cutoff with a custom name and avatar, crypto spot only.

Scoring is MPPM at gamma = 10 over the two UTC day splits, with a cash
par floor for paid places. That makes variance the enemy: the bot caps
exposure at 6% of paper equity, enters in tranches, tilts each tranche
by intraday momentum across BTC/ETH/SOL (Kraken public ticker), drops
symbols in a clear downtrend, and can flatten to cash to lock a small
positive return before the final mark. All race orders carry
`mf1.<commit8>.<n>` tags; the resting bind order in `PREDICTED.json`
ties the agent to this entry by signed receipt. Paper money only — no
deposits, no real funds, no committed keys.
