"""G1: grid paraméter-sweep CSAK a tervezési időszakon (2021-2024), mindig-bekapcsolt gridre, 3 módban.
Kimenet: data/r2/g1_sweep.parquet (coin x mód x paraméter -> mutatók)."""
import itertools, sys, numpy as np, pandas as pd
from concurrent.futures import ProcessPoolExecutor
from grid import run_grid, load5
from lib import stats, IS_START, IS_END, OUT

COINS = ["BTCUSDT","ETHUSDT","SOLUSDT","BNBUSDT","XRPUSDT","DOGEUSDT","ADAUSDT","AVAXUSDT","LINKUSDT","LTCUSDT",
         "TRXUSDT","DOTUSDT","NEARUSDT","AAVEUSDT","UNIUSDT"]
W = [0.10, 0.20, 0.35]; ST = [0.005, 0.01, 0.02]; SP = [0.03, 0.10, -1.0]; MD = [14, 30, 90]

def job(sym):
    d, _ = load5(sym); rows = []
    for m in (1, -1, 0):
        sig = pd.Series(m, index=d.index)
        for w, st, sp, md in itertools.product(W, ST, SP, MD):
            r, ex, c = run_grid(sym, sig, wdn=w, wup=w, step=st, lev=1.0, stop_pct=sp, max_days=md, end=IS_END)
            s = stats(r, IS_START, IS_END, boot=200)
            rows.append(dict(sym=sym, mode=m, w=w, step=st, stop=sp, md=md, expo=ex.mean(), **c,
                             **{k: s[k] for k in ("cagr", "mdd", "sharpe", "vol")}))
    return rows

if __name__ == "__main__":
    with ProcessPoolExecutor(4) as ex:
        res = [x for rows in ex.map(job, COINS) for x in rows]
    OUT.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(res).to_parquet(OUT / "g1_sweep.parquet"); print("kész", len(res))
