"""G3: semleges grid két coin ARÁNYÁN (A long / B short, azonos névérték). A kötések mindkét lábon piaci
megbízások (taker + csúszás, kétszer), funding = A funding - B funding. Árfolyam: 5 perces zárók aránya."""
import numpy as np, pandas as pd
from grid import sim, load5
from lib import stats, OUT, TAKER, IS_START, IS_END, OOS_START, OOS_END, RECENT_START

PAIRS = [("ETHUSDT","BTCUSDT"),("SOLUSDT","BTCUSDT"),("SOLUSDT","ETHUSDT"),("BNBUSDT","BTCUSDT"),("XRPUSDT","BTCUSDT"),
         ("LINKUSDT","ETHUSDT"),("DOGEUSDT","BTCUSDT"),("AVAXUSDT","SOLUSDT"),("ADAUSDT","XRPUSDT"),("LTCUSDT","BTCUSDT")]
PS = {"wide": (0.35, 0.02, 0.10, 30), "tight": (0.20, 0.01, 0.05, 14), "xwide": (0.60, 0.04, 0.10, 90)}
out = {}
for a, b in PAIRS:
    (da, fa), (db, fb) = load5(a), load5(b)
    c = (da.c / db.c).dropna(); o = c.shift(1).fillna(c.iloc[0])
    h = np.maximum(o, c); l = np.minimum(o, c)
    f = (fa - fb).reindex(c.index).fillna(0)
    day = c.resample("1D").last()
    atr = (day.pct_change().abs().rolling(14).mean()).shift(1).reindex(c.index, method="ffill").values
    for p, (w, st, sp, md) in PS.items():
        eq, ex, cnt, _ = sim(o.values, h.values, l.values, c.values, f.values, np.zeros(len(c), dtype=np.int64), atr,
                          w, w, st, 1.0, sp, md * 288, 288, False, False, 1.0, 2 * (TAKER + 0.0002), 2 * (TAKER + 0.0002), 0.0, 0.01)
        out[(f"{a[:-4]}/{b[:-4]}", p)] = pd.Series(eq, index=c.index).resample("1D").last().pct_change()
R = pd.DataFrame(out); R.to_parquet(OUT / "g3_ret.parquet")
rows = []
for k in list(R.columns) + [("PORT", p) for p in PS]:
    r = R.xs(k[1], level=1, axis=1).mean(axis=1) if k[0] == "PORT" else R[k]
    row = dict(pair=k[0], pset=k[1])
    for nm, (x, y) in {"IS": (IS_START, IS_END), "OOS": (OOS_START, OOS_END), "REC": (RECENT_START, OOS_END)}.items():
        s = stats(r.fillna(0), x, y, boot=300); row |= {f"{nm}_cagr": s["cagr"], f"{nm}_mdd": s["mdd"], f"{nm}_sh": s["sharpe"]}
    rows.append(row)
T = pd.DataFrame(rows); T.to_parquet(OUT / "g3_table.parquet"); print(T.round(3).to_string(index=False))
