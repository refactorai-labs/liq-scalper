"""Közös keret a 2. kutatási körhöz: panelek, költségmodell, előretekintés-mentes végrehajtás, mutatók.

Szabály: a stratégia W[t] célsúlyt ad a t. gyertya ZÁRÁSÁIG ismert adatból. A keret a súlyt a
következő gyertya NYITÓJÁN veszi fel és a rákövetkező nyitóig tartja. Így előretekintés szerkezetileg nincs.
"""
from pathlib import Path
import numpy as np, pandas as pd

ROOT = Path(__file__).resolve().parents[2]
BN = ROOT / "data" / "bn"
PAN = ROOT / "data" / "panel"
OUT = ROOT / "data" / "r2"

IS_START, IS_END = "2021-01-01", "2024-12-31"      # tervezés / paraméterválasztás
OOS_START, OOS_END = "2025-01-01", "2026-12-07"    # forward (érintetlen a választásnál)
RECENT_START = "2026-07-01"                        # legutóbbi rezsim, külön is kimutatva
TAKER, MAKER = 0.00055, 0.0002

def build_panels():
    PAN.mkdir(parents=True, exist_ok=True)
    cols = {k: {} for k in "ohlc"} | {"qv": {}}
    for p in sorted((BN / "1h").glob("*.parquet")):
        d = pd.read_parquet(p).set_index("t")
        d = d[~d.index.duplicated()]
        for k in cols: cols[k][p.stem] = d[k].astype("float32")
    idx = pd.date_range("2020-01-01", OOS_END + " 23:00", freq="1h")
    for k, v in cols.items():
        pd.DataFrame(v).reindex(idx).to_parquet(PAN / f"h_{k}.parquet")
    f = {}
    for p in sorted((BN / "funding").glob("*.parquet")):
        d = pd.read_parquet(p)
        f[p.stem] = d.groupby(d["t"].dt.floor("1h"))["rate"].sum()
    pd.DataFrame(f).reindex(idx).fillna(0).astype("float32").to_parquet(PAN / "h_fund.parquet")

_cache = {}
def H(k):
    """Órás panel: o,h,l,c,qv,fund (idő x szimbólum)."""
    if k not in _cache: _cache[k] = pd.read_parquet(PAN / f"h_{k}.parquet")
    return _cache[k]

def D(k):
    """Napi panel (UTC nap), az órásból."""
    key = "d_" + k
    if key not in _cache:
        g = H(k).resample("1D")
        _cache[key] = {"o": g.first, "h": g.max, "l": g.min, "c": g.last,
                       "qv": lambda: g.sum(min_count=1), "fund": g.sum}[k]()
    return _cache[key]

def slippage(qv30):
    """Oldalankénti csúszás a 30 napos medián napi forgalom szerint (USD)."""
    s = np.select([qv30 > 1e9, qv30 > 2e8, qv30 > 5e7, qv30 > 1e7], [0.0001, 0.0003, 0.0007, 0.0012], 0.0025)
    return pd.DataFrame(s, index=qv30.index, columns=qv30.columns)

def non_crypto():
    """2025 közepétől a Binance tokenizált részvény/ETF/nyersanyag perpeket is listáz. Ezek hétvégén alig
    mozognak: ha a hétvégi napi ársáv mediánja a hétköznapinak < 60%-a, nem kriptónak számít (statikus tény
    az eszközről, nem hozam-előretekintés). Csak a 2025-06 után listázottakra alkalmazva."""
    if "nc" not in _cache:
        c = D("c"); rng = D("h") / D("l") - 1
        first = c.apply(lambda x: x.first_valid_index())
        new = first[first >= "2025-06-01"].index
        we = rng.index.dayofweek >= 5
        ratio = rng[new][we].median() / rng[new][~we].median()
        extra = ["OPENAIUSDT", "ANTHROPICUSDT", "JNJUSDT", "XLEUSDT", "ZCSHUSDT"]
        _cache["nc"] = sorted(set(ratio[ratio < 0.6].index) | {e for e in extra if e in c})
    return _cache["nc"]

def universe(top=50, min_days=60, exclude=("USDCUSDT", "BUSDUSDT", "TUSDUSDT", "FDUSDUSDT", "USTUSDT")):
    exclude = tuple(exclude) + tuple(non_crypto())
    """Napi jogosultsági maszk: legalább min_days napja listázott, és a 30 napos medián forgalom
    szerint a top N-ben van. Csak múltbeli adatból; a delistált coinok is benne vannak."""
    qv, c = D("qv"), D("c")
    med = qv.rolling(30, min_periods=20).median()
    age = c.notna().cumsum()
    ok = (age >= min_days) & c.notna()
    ok.loc[:, [s for s in exclude if s in ok]] = False
    rank = med.where(ok).rank(axis=1, ascending=False)
    return (rank <= top)

def run(W, freq="1D", fee=TAKER, slip_mult=1.0, name=None):
    """W: célsúlyok (idő x szimbólum), a gyertya zárásáig ismert adatból. Visszaad: napi nettó hozam,
    és bontás (bruttó, díj+csúszás, funding, forgalom). A súlyok összege = tőkeáttétel."""
    o = (D if freq == "1D" else H)("o"); fu = (D if freq == "1D" else H)("fund")
    W = W.reindex(o.index).fillna(0.0)
    W = W.where(o[W.columns].notna(), 0.0)
    cols = W.columns
    o = o[cols]
    fwd = (o.shift(-2) / o.shift(-1) - 1)                 # t+1 nyitótól t+2 nyitóig
    fwd = fwd.where(fwd.abs() < 5, 0).fillna(0.0)
    gross = (W * fwd).sum(axis=1).shift(1)                # a t+1. gyertyához könyvelve
    qv30 = D("qv")[cols].rolling(30, min_periods=5).median().shift(1)
    sl = slippage(qv30.fillna(0)).reindex(W.index, method="ffill") * slip_mult
    turn = (W - W.shift(1).fillna(0)).abs()
    cost = (turn * (fee + sl)).sum(axis=1).shift(1)
    fund = (W * fu[cols].shift(-1).fillna(0)).sum(axis=1).shift(1)   # long fizet pozitív fundingot
    net = (gross - cost - fund).fillna(0)
    df = pd.DataFrame({"net": net, "gross": gross.fillna(0), "cost": cost.fillna(0), "fund": fund.fillna(0),
                       "turn": turn.sum(axis=1).shift(1).fillna(0), "lev": W.abs().sum(axis=1).shift(1).fillna(0)})
    if freq != "1D":
        df = pd.DataFrame({"net": (1 + df.net).resample("1D").prod() - 1, "gross": df.gross.resample("1D").sum(),
                           "cost": df.cost.resample("1D").sum(), "fund": df.fund.resample("1D").sum(),
                           "turn": df.turn.resample("1D").sum(), "lev": df.lev.resample("1D").mean()})
    df.attrs["name"] = name
    return df

def stats(r, start=None, end=None, boot=2000, seed=7):
    """Mutatók napi nettó hozamsorból. CI: heti blokk-bootstrap az évesített átlaghozamra (90%)."""
    r = r.loc[start:end].fillna(0)
    if len(r) < 30: return {}
    eq = (1 + r).cumprod(); yrs = len(r) / 365.25
    dd = eq / eq.cummax() - 1
    m = (1 + r).resample("ME").prod() - 1
    w = r.groupby(np.arange(len(r)) // 7).sum().values
    rng = np.random.default_rng(seed)
    bs = rng.choice(w, (boot, len(w))).mean(axis=1) * 365.25 / 7
    sd = r.std() * np.sqrt(365.25)
    return {"cagr": eq.iloc[-1] ** (1 / yrs) - 1, "tot": eq.iloc[-1] - 1, "vol": sd,
            "sharpe": r.mean() * 365.25 / sd if sd > 0 else 0.0, "mdd": dd.min(),
            "calmar": (eq.iloc[-1] ** (1 / yrs) - 1) / abs(dd.min()) if dd.min() < 0 else np.nan,
            "worst_m": m.min(), "pos_m": (m > 0).mean(), "ci_lo": np.quantile(bs, .05), "ci_hi": np.quantile(bs, .95),
            "days": len(r)}

def report(r, label=""):
    rows = {}
    for nm, (a, b) in {"IS": (IS_START, IS_END), "OOS": (OOS_START, OOS_END), "RECENT": (RECENT_START, OOS_END)}.items():
        rows[nm] = stats(r, a, b)
    df = pd.DataFrame(rows).T[["cagr", "vol", "sharpe", "mdd", "calmar", "worst_m", "pos_m", "ci_lo", "ci_hi"]]
    if label: print(f"== {label}")
    print(df.round(3).to_string())
    return df

def save(name, df, meta):
    """Stratégia-eredmény mentése az összesítőhöz: napi sor + leírás (json)."""
    import json
    OUT.mkdir(parents=True, exist_ok=True)
    df.to_parquet(OUT / f"{name}.parquet")
    (OUT / f"{name}.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1, default=str))

if __name__ == "__main__":
    build_panels(); print("panelek kész", H("c").shape)
