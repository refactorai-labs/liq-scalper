"""G4: trendirányú grid, grid-szintű (egy indítás = egy trade) eredmények. Kimenet: data/r2/g4_trades.parquet"""
import numpy as np, pandas as pd
from grid import sim, load5, feats
from gates import GATES
from g2_gates import COINS, PSETS
from lib import OUT, MAKER, TAKER
rows = []
for s in COINS:
    d, fr = load5(s); f = feats(d); sig = GATES["TREND_LS"](f); p = PSETS["wide"]
    _, _, _, g = sim(d.o.values, d.h.values, d.l.values, d.c.values, fr.values, np.asarray(sig.values, dtype=np.int64), f.atrp.values,
                     p["wdn"], p["wup"], p["step"], 1.0, p["stop_pct"], p["max_days"] * 288, 288, False, True, 1.0, MAKER, TAKER, 0.0003, 0.01)
    for a, b, m, r in g:
        a, b = int(a), int(b)
        rows.append(dict(sym=s[:-4], start=d.index[a], end=d.index[b], mode="long" if m == 1 else "short", days=(b - a) / 288,
                         ret=r, p0=d.o.values[a], p1=d.c.values[b]))
T = pd.DataFrame(rows); T.to_parquet(OUT / "g4_trades.parquet")
for nm, x in (("IS 2021-24", T[T.start < "2025"]), ("forward 2025-26", T[T.start >= "2025"]), ("2026 H2", T[T.start >= "2026-07"])):
    for md in ("long", "short"):
        y = x[x["mode"] == md]
        print(nm, md, "n", len(y), "nyerő", round((y.ret > 0).mean(), 3), "átlag", round(y.ret.mean(), 4), "medián", round(y.ret.median(), 4),
              "átl.nyerő", round(y.ret[y.ret > 0].mean(), 4), "átl.vesztő", round(y.ret[y.ret <= 0].mean(), 4), "átl.nap", round(y.days.mean(), 1))
print(T.sort_values("ret").tail(5).round(3).to_string(index=False)); print(T.sort_values("ret").head(5).round(3).to_string(index=False))
print(T[T.start >= "2026-09"].sort_values("start").tail(12).round(3).to_string(index=False))
