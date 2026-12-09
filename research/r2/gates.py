"""Előre rögzített rezsimkapuk a gridhez. Minden kapu a coin saját, LEZÁRT napi adataiból számol
(feats() egy nappal eltolva). Érték: 1 long grid, -1 short grid, 0 semleges grid, 2 nincs grid."""
import numpy as np, pandas as pd

def _mk(f, long, short, neut=None):
    s = pd.Series(2, index=f.index, dtype="int64")
    if neut is not None: s[neut] = 0
    if long is not None: s[long] = 1
    if short is not None: s[short] = -1
    s[f.atrp.isna() | f.sma200.isna()] = 2
    return s

GATES = {
    "ALWAYS_LONG":  lambda f: _mk(f, f.atrp > 0, None),
    "ALWAYS_SHORT": lambda f: _mk(f, None, f.atrp > 0),
    "ALWAYS_NEUT":  lambda f: _mk(f, None, None, f.atrp > 0),
    # trendkövető irány
    "BULL_LONG":    lambda f: _mk(f, f.sma200 < 1, None),
    "BEAR_SHORT":   lambda f: _mk(f, None, f.sma200 > 1),
    "TREND_LS":     lambda f: _mk(f, (f.sma100 < 1) & (f.r30 > 0), (f.sma100 > 1) & (f.r30 < 0)),
    "TREND_LSN":    lambda f: _mk(f, (f.sma100 < 1) & (f.r30 > 0), (f.sma100 > 1) & (f.r30 < 0), f.atrp > 0),
    # oldalazás-szűrő
    "RANGE_NEUT":   lambda f: _mk(f, None, None, f.er30 < 0.15),
    "REGIME3":      lambda f: _mk(f, (f.sma200 < 1) & (f.r30 > 0), (f.sma200 > 1) & (f.r30 < 0), f.er30 < 0.15),
    # kontrariánus ("most minden lent van, vegyünk long gridet")
    "DIP_LONG":     lambda f: _mk(f, f.hi90 < -0.30, None),
    "DIP_LONG_BASE": lambda f: _mk(f, (f.hi90 < -0.30) & (f.r30 > -0.05), None),   # mély esés, de már nem zuhan
    "RALLY_SHORT":  lambda f: _mk(f, None, f.lo90 > 0.60),
}
