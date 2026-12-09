"""G2: rezsimkapus gridek. Paraméterek a G1 (csak 2021-2024) alapján rögzítve; itt a teljes időszak fut,
IS és forward külön kimutatva. Coinonként egyenlő súlyú portfólió napi sora mentve."""
import itertools, numpy as np, pandas as pd
from concurrent.futures import ProcessPoolExecutor
from grid import run_grid, load5, feats
from gates import GATES
from lib import stats, report, save, IS_START, IS_END, OOS_START, OOS_END, RECENT_START, OUT

COINS = ["BTCUSDT","ETHUSDT","SOLUSDT","BNBUSDT","XRPUSDT","DOGEUSDT","ADAUSDT","AVAXUSDT","LINKUSDT","LTCUSDT",
         "TRXUSDT","DOTUSDT","NEARUSDT","AAVEUSDT","UNIUSDT","SUIUSDT","1000PEPEUSDT","HYPEUSDT"]
PSETS = {"wide":  dict(wdn=0.35, wup=0.35, step=0.02, stop_pct=0.10, max_days=30),
         "xwide": dict(wdn=0.60, wup=0.60, step=0.04, stop_pct=0.10, max_days=90),
         "tight": dict(wdn=0.20, wup=0.20, step=0.01, stop_pct=0.05, max_days=14)}

def job(a):
    sym, g, p, lev = a
    d, _ = load5(sym); f = feats(d)
    sig = GATES[g](f)
    r, ex, c = run_grid(sym, sig, lev=lev, exit_on_flip=True, **PSETS[p])
    first = d.index[0] + pd.Timedelta(days=201)
    r[r.index < first] = np.nan
    return (sym, g, p, lev), r, ex, c

if __name__ == "__main__":
    jobs = [(s, g, p, 1.0) for s in COINS for g in GATES for p in PSETS]
    with ProcessPoolExecutor(4) as ex: res = list(ex.map(job, jobs, chunksize=8))
    R = pd.DataFrame({k: r for k, r, _, _ in res}); E = pd.DataFrame({k: e for k, _, e, _ in res})
    C = pd.DataFrame({k: c for k, _, _, c in res}).T
    R.columns.names = E.columns.names = ["sym", "gate", "pset", "lev"]
    R.to_parquet(OUT / "g2_ret.parquet"); E.to_parquet(OUT / "g2_expo.parquet"); C.to_parquet(OUT / "g2_cnt.parquet")
    rows = []
    for g in GATES:
        for p in PSETS:
            x = R.xs((g, p), level=("gate", "pset"), axis=1)
            port = x.mean(axis=1, skipna=True).fillna(0)          # egyenlő súly az éppen élő coinokra
            row = dict(gate=g, pset=p, active=float((E.xs((g, p), level=("gate", "pset"), axis=1).abs() > 0).mean().mean()))
            for nm, (a, b) in {"IS": (IS_START, IS_END), "OOS": (OOS_START, OOS_END), "REC": (RECENT_START, OOS_END)}.items():
                s = stats(port, a, b, boot=500)
                row |= {f"{nm}_cagr": s["cagr"], f"{nm}_mdd": s["mdd"], f"{nm}_sh": s["sharpe"]}
                row[f"{nm}_pos"] = float(np.mean([stats(x[c].dropna(), a, b, boot=50).get("cagr", np.nan) > 0
                                                   for c in x if x[c].loc[a:b].notna().sum() > 200]))
            rows.append(row)
    T = pd.DataFrame(rows); T.to_parquet(OUT / "g2_table.parquet")
    pd.set_option("display.width", 250); print(T.round(3).to_string(index=False))
