"""Local backtest of main.Strategy on the kit's dev (practice) window.

Mimics the harness: orders decided on bar k fill at bar k+1's open with
5 bps slippage, 10 bps fee, and constant-product impact against pool depth;
positions flatten at the final close. Buy-and-hold is equal-weight across all
seven symbols bought on the first bar and flattened at the end, same costs.

Usage: python3 backtest.py <kit-dataset-bars-dir>
"""

import gzip
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from main import Strategy  # noqa: E402

CAPITAL = 10_000_000_000  # micro-USDC ($10,000)
FEE = 0.0010
SLIP = 0.0005


class Holding:
    def __init__(self, qty):
        self.qty = qty


class FakeState:
    """The subset of makefun_bars.BarsState that the strategy reads."""

    def __init__(self, symbols):
        self.cash = CAPITAL
        self.equity = CAPITAL
        self.positions = {}
        self.warming_up = False
        self._symbols = symbols
        self._closes = {}

    def weight_room(self, symbol):
        held = self.positions.get(symbol)
        value = held.qty * self._closes.get(symbol, 0.0) if held else 0.0
        return max(0, int(0.25 * self.equity - value))


def load(bars_dir):
    data = {}
    for name in sorted(os.listdir(bars_dir)):
        if not name.endswith(".ndjson.gz"):
            continue
        symbol = name[:-len(".ndjson.gz")]
        with gzip.open(os.path.join(bars_dir, name), "rt") as fh:
            data[symbol] = [json.loads(line) for line in fh]
    return data


def impact(amount_micro, depths):
    return 1.0 + sum(amount_micro / float(d) for d in depths)


def run(data, decide):
    """decide(state, batch) -> orders. Returns (pnl_usd, trades, max_dd)."""
    symbols = sorted(data)
    n = min(len(data[s]) for s in symbols)
    state = FakeState(symbols)
    pending = []
    trades = 0
    curve = [CAPITAL / 1e6]
    for i in range(n):
        # Fills at this bar's open.
        for order in pending:
            bar = data[order["symbol"]][i]
            open_px = float(bar["o"])
            if order["side"] == "buy":
                amount = order["notional_quote_units"]
                if amount > state.cash or order["symbol"] in state.positions:
                    continue
                px = open_px * (1 + SLIP) * impact(amount, bar["o_depth"])
                qty = amount * (1 - FEE) / px  # qty in raw-price units
                state.cash -= amount
                state.positions[order["symbol"]] = Holding(qty)
                trades += 1
            else:
                held = state.positions.pop(order["symbol"], None)
                if held is None:
                    continue
                gross = held.qty * open_px
                px_factor = (1 - SLIP) / impact(gross, bar["o_depth"])
                state.cash += int(gross * px_factor * (1 - FEE))
                trades += 1
        pending = []
        for s in symbols:
            state._closes[s] = float(data[s][i]["c"])
        state.equity = state.cash + sum(
            h.qty * state._closes[s] for s, h in state.positions.items())
        curve.append(state.equity / 1e6)
        if i == n - 1:
            break
        batch = {"seq": i, "t": data[symbols[0]][i]["t"],
                 "bars": [dict(data[s][i], symbol=s) for s in symbols]}
        pending = decide(state, batch) or []
    # Flatten at final close, same costs.
    cash = state.cash
    for s, h in state.positions.items():
        bar = data[s][n - 1]
        gross = h.qty * float(bar["c"])
        cash += int(gross * (1 - SLIP) / impact(gross, bar["c_depth"]) * (1 - FEE))
    pnl = cash / 1e6 - CAPITAL / 1e6
    peak, max_dd = curve[0], 0.0
    for v in curve:
        peak = max(peak, v)
        max_dd = max(max_dd, 1 - v / peak)
    return pnl, trades, max_dd


def main():
    bars_dir = sys.argv[1]
    data = load(bars_dir)
    symbols = sorted(data)
    strategy = Strategy()
    pnl, trades, dd = run(data, strategy.on_batch)

    def buy_and_hold(state, batch):
        if batch["seq"] == 0:
            each = CAPITAL // len(symbols)
            return [{"side": "buy", "symbol": s, "notional_quote_units": each,
                     "max_slippage_bps": 300} for s in symbols]
        return []

    bh_pnl, bh_trades, bh_dd = run(data, buy_and_hold)
    print(f"strategy : pnl=${pnl:,.2f} trades={trades} max_dd={dd * 100:.2f}%")
    print(f"buy&hold : pnl=${bh_pnl:,.2f} trades={bh_trades} max_dd={bh_dd * 100:.2f}%")
    print(f"margin   : ${pnl - bh_pnl:,.2f} over buy-and-hold")
    assert pnl > bh_pnl, "must beat buy-and-hold on the practice window"
    assert trades >= 8, "guardrail: at least 8 trades"
    assert dd <= 0.25, "guardrail: max drawdown <= 25%"
    print("ALL GATES PASS")


if __name__ == "__main__":
    main()
