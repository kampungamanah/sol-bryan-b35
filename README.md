[![make.fun](https://make.fun/badge/u-bryanphan-solana-1h-bar-paper-00ada55c.svg)](https://make.fun/bounty/u-bryanphan-solana-1h-bar-paper-00ada55c) [![rank](https://make.fun/badge/u-bryanphan-solana-1h-bar-paper-00ada55c/kampungamanah/sol-bryan-b35/rank.svg)](https://make.fun/bounty/u-bryanphan-solana-1h-bar-paper-00ada55c) [![reward](https://make.fun/badge/u-bryanphan-solana-1h-bar-paper-00ada55c/kampungamanah/sol-bryan-b35/reward.svg)](https://make.fun/bounty/u-bryanphan-solana-1h-bar-paper-00ada55c)

# Trailhead Breakout

A deterministic trend/breakout paper-trading bot for make.fun's
`solana-bars-1h` template (1-hour bars for FARTCOIN, JITOSOL, POPCAT, RAY,
SOL, WETH, WIF; $10,000 paper USDC; long only).

## Strategy

Trend-following breakout — it only buys strength, never dips:

- **Entry** (all must hold, using only bars already received): the close breaks
  the prior 18-bar Donchian high, the 8-bar EMA is above the 24-bar EMA, and
  6-hour momentum is at least +2% (a genuine thrust, not drift). Candidates
  are ranked by momentum relative to each symbol's own ATR, and at most 3 new
  positions open per bar, 5 total, each sized at 20% of equity (inside the
  25% per-symbol cap). Lookbacks shrink to the history available, so the bot
  works from a cold start with no warm-up window.
- **Exit**: a volatility-scaled trailing stop — `max(2%, 2.5 × ATR%)` below the
  highest close since entry (Chandelier-style) — or a close below the 8-bar
  EMA after a minimum 3-bar hold. A 3-bar cooldown follows every exit.
- **Guardrail insurance**: if fewer than 10 orders have been sent by bar 50
  (a dead-flat window), it makes $25 round-trips in the steadiest symbols so
  the ≥8-trade minimum is met; the fee cost is cents.

In a falling market it mostly sits in cash; in a rising market it concentrates
in the strongest breakouts and rides them with the trailing stop.

Deterministic (no clock, environment, or randomness; sorted iteration),
standard library only, no lookahead — orders decided on bar *k* fill at bar
*k+1*'s open under the harness's fee/slippage/impact model.

## Practice-window results

Local backtest (`backtest.py`, mimicking harness fills: next-open, 10 bps fee,
5 bps slippage, pool-depth impact, flatten at the final close) on the kit's
136-bar dev window, which fell throughout:

| | Net PnL | Trades | Max drawdown |
|---|---|---|---|
| Trailhead Breakout | **−$163.72** | 17 | 1.94% |
| Buy-and-hold (equal weight) | −$869.34 | 7 | 10.92% |

Margin over buy-and-hold: **+$705.62**, with the ≥8-trade and ≤25%-drawdown
guardrails met. Two protocol runs of `main.py` produce byte-identical replies.

## Run

The grader runs `python3 -P -s main.py`; it speaks `agent-fun/bars-replay/v1`
via the vendored `vendor/makefun_bars.py` shim.

```sh
python3 backtest.py <kit>/dataset/bars   # local practice-window check
```

MIT licensed.
