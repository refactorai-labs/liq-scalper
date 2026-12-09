"""A két új papírteszt-modul (G: trendirányú grid, TS: trendkövetés long+short) adatforrás-független
referencia-megvalósítása. A rögzített szabály: paper_p1/r2_modulok.json. A rögzítő (p1_recorder.py)
óránként újraszámolhatja az egészet az indulástól: a függvények állapot nélküliek, determinisztikusak.

G:  grid_replay(df5, fund5, start)      df5: 5 perces o,h,l,c DatetimeIndex-szel, legalább 201 nappal az indulás előtt
TS: ts_weights(close, qv, exclude=())   close/qv: napi panelek (idő x szimbólum); a t. sor a t. nap zárásáig ismert,
                                        a súlyt a t+1. nap nyitóján kell felvenni
"""
import numpy as np, pandas as pd
from grid import sim, feats
from gates import GATES

G = dict(wdn=0.35, wup=0.35, step=0.02, lev=1.0, stop_pct=0.10, max_days=30, cool_days=1)
MAKER, TAKER, SLIP, MMR = 0.0002, 0.00055, 0.0003, 0.01

def grid_replay(df5, fund5, start):
    """Visszaad: (napi tőkesor az indulástól, 1-ről indítva; utolsó kitettség; számlálók)."""
    f = feats(df5); sig = GATES["TREND_LS"](f)
    d = df5.loc[start:]; fr = fund5.reindex(d.index).fillna(0.0)
    eq, expo, cnt, gres = sim(d.o.values, d.h.values, d.l.values, d.c.values, fr.values,
                        np.asarray(sig.reindex(d.index).fillna(2).values, dtype=np.int64), f.atrp.reindex(d.index).values,
                        G["wdn"], G["wup"], G["step"], G["lev"], G["stop_pct"], G["max_days"] * 288, G["cool_days"] * 288,
                        False, True, 1.0, MAKER, TAKER, SLIP, MMR)
    e = pd.Series(eq, index=d.index)
    return e.resample("1D").last(), float(expo[-1]), dict(zip(["grids", "stops", "liqs", "fills", "grid_profit", "fees", "funding"], cnt)), int(sig.iloc[-1])

def ts_weights(close, qv, exclude=(), top=30, min_days=60, half=0.5):
    ok = (close.notna().cumsum() >= min_days) & close.notna()
    ok.loc[:, [s for s in exclude if s in ok]] = False
    U = qv.rolling(30, min_periods=20).median().where(ok).rank(axis=1, ascending=False) <= top
    ret = close.pct_change().where(lambda x: x.abs() < 5)
    vol30 = ret.rolling(30, min_periods=20).std() * np.sqrt(365)
    s = sum(np.sign(close / close.shift(n) - 1) for n in (20, 60, 120)) / 3
    w = (s * (0.40 / vol30).clip(upper=2)).where(U)
    return (w.div(U.sum(axis=1).replace(0, np.nan), axis=0).fillna(0) * 3 * half)

if __name__ == "__main__":      # önellenőrzés a backtest számai ellen (Binance adat)
    from lib import *
    from grid import load5
    W = ts_weights(D("c"), D("qv"), exclude=("USDCUSDT", "BUSDUSDT", "TUSDUSDT", "FDUSDUSDT", "USTUSDT") + tuple(non_crypto()))
    ref = pd.read_parquet(OUT / "T1_tsmom_ls_20_60_120.parquet").net
    mine = run(W / 0.5).net
    print("TS egyezés a backtesttel:", bool(np.allclose(mine.loc["2021":], ref.loc["2021":], atol=1e-9)))
    print("TS mai súlyok (fél méret):", W.iloc[-1][W.iloc[-1] != 0].round(3).sort_values().to_dict())
    d, fr = load5("BTCUSDT"); e, ex, c, sg = grid_replay(d, fr, "2026-07-01")
    print("G BTC 2026-07-01 óta:", round(e.iloc[-1] - 1, 4), "kitettség", round(ex, 2), "jel", sg, {k: round(v, 3) for k, v in c.items()})
