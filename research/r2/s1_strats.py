"""S1: nem-grid stratégiacsaládok napi gyertyán, túlélési torzítás nélküli univerzumon.
Minden változat előre rögzített, durva rácson; választás csak az IS (2021-2024) alapján történik az összesítőben.
Végrehajtás: lib.run (jel a záráskor, kötés a következő nyitón, taker díj + forgalomfüggő csúszás + funding)."""
import numpy as np, pandas as pd
from lib import *

c, o, qv, fu = D("c"), D("o"), D("qv"), D("fund")
ret = c.pct_change().where(lambda x: x.abs() < 5)
U30, U50 = universe(30), universe(50)
vol30 = ret.rolling(30, min_periods=20).std() * np.sqrt(365)
btc = c["BTCUSDT"]; bull = (btc > btc.rolling(200).mean())
STABLE = [s for s in c.columns if s in ("USDCUSDT", "BUSDUSDT", "TUSDUSDT", "FDUSDUSDT")]
RES = {}

def weekly(W):   # csak hétfő 00:00-kor (vasárnapi zárás adatából) súlyoz újra
    m = pd.Series(W.index.dayofweek == 6, index=W.index)
    return W.where(m, axis=0).ffill()

def q_ls(score, U, q=0.2, long=True, short=True):
    """Keresztmetszeti kvintilis long-short, oldalanként 0,5 bruttó (dollársemleges)."""
    s = score.where(U); r = s.rank(axis=1, pct=True)
    L = (r >= 1 - q).astype(float); S = (r <= q).astype(float)
    L = L.div(L.sum(axis=1).replace(0, np.nan), axis=0).fillna(0) * 0.5
    S = S.div(S.sum(axis=1).replace(0, np.nan), axis=0).fillna(0) * 0.5
    return (L if long else 0) - (S if short else 0)

def add(name, W, fam, desc, freq="1D"):
    df = run(W, freq=freq, name=name); RES[name] = df
    save(name, df, dict(name=name, family=fam, desc=desc))

# ---- T: irányos, trendkövető (nagyobb kockázat) ---------------------------------------------------
for look in ((20, 60, 120), (10, 30, 60), (60, 120, 250)):
    sig = sum(np.sign(c / c.shift(n) - 1) for n in look) / 3
    w = (sig * (0.40 / vol30).clip(upper=2)).where(U30)          # pozíciónként 40% cél-vol
    n = U30.sum(axis=1).replace(0, np.nan)
    W = w.div(n, axis=0).fillna(0) * 3                           # kb. 1x körüli bruttó
    tag = "_".join(map(str, look))
    add(f"T1_tsmom_ls_{tag}", W, "trend", f"Idősoros momentum top-30, long+short, visszatekintés {look} nap, vol-skálázott")
    add(f"T1_tsmom_long_{tag}", W.clip(lower=0), "trend", f"Ugyanaz, csak long láb, {look}")
    add(f"T1_tsmom_short_{tag}", W.clip(upper=0), "trend", f"Ugyanaz, csak short láb, {look}")

for k, look in ((5, 30), (5, 60), (10, 30), (3, 14)):
    mom = (c / c.shift(look) - 1).where(U30)
    top = (mom.rank(axis=1, ascending=False) <= k) & (mom > 0)
    W = weekly(top.astype(float).div(k).where(bull, 0.0, axis=0))
    add(f"T3_bullrot_top{k}_{look}d", W, "trend", f"Bika-rotáció: ha BTC > SMA200, a top-30 legerősebb {k} coinja ({look} napos hozam), heti csere; különben készpénz")

for g in (0.5, 1.0):
    alts = U30.copy(); alts[["BTCUSDT", "ETHUSDT"]] = False
    W = -alts.astype(float).div(alts.sum(axis=1).replace(0, np.nan), axis=0).fillna(0) * g
    add(f"T4_bearshort_{g}x", weekly(W.where(~bull, 0.0, axis=0)), "trend", f"Medve-short kosár: ha BTC < SMA200, top-30 alt egyenlő súlyú short {g}x; különben készpénz")

# ---- N: piacsemleges -----------------------------------------------------------------------------
alts = U30.copy(); alts[["BTCUSDT"]] = False
WA = -alts.astype(float).div(alts.sum(axis=1).replace(0, np.nan), axis=0).fillna(0)
for h in (1.0, 0.7):   # h: az alt-short mérete a BTC longhoz képest (béta-kiegyenlítés)
    W = WA * h * 0.5; W["BTCUSDT"] = 0.5
    add(f"N1_btc_vs_alts_h{h}", weekly(W), "neutral", f"BTC long 0,5x / top-30 alt kosár short {h*0.5:.2f}x, heti súlyozás")
    add(f"N1_btc_vs_alts_bear_h{h}", weekly(W.where(~bull, 0.0, axis=0)), "neutral", "Ugyanaz, csak ha BTC < SMA200")

for look in (1, 3, 7):
    sc = -(c / c.shift(look) - 1)
    add(f"N2_reversal_{look}d", q_ls(sc, U30) if look < 7 else weekly(q_ls(sc, U30)), "neutral",
        f"Rövid távú visszafordulás: {look} napos vesztes kvintilis long, nyertes short (top-30)")

for look in (7, 30):
    f7 = fu.rolling(look).mean()
    add(f"N3_funding_{look}d", weekly(q_ls(-f7, U50)), "neutral", f"Funding long-short: legalacsonyabb {look} napos funding kvintilis long, legmagasabb short (top-50), heti")

add("N4_lowvol", weekly(q_ls(-vol30, U30)), "neutral", "Alacsony volatilitás: legkisebb 30 napos vol kvintilis long, legnagyobb short")
iv = (1 / vol30)
Wl = q_ls(-vol30, U30); Wl = Wl.where(Wl <= 0, Wl * 1.0)
add("N4_lowvol_betaneutral", weekly((q_ls(-vol30, U30, short=False) * 1.5 + q_ls(-vol30, U30, long=False) * 0.75)), "neutral",
    "Alacsony vol long 0,75x / magas vol short 0,375x (durva béta-kiegyenlítés)")

# új listázások shortja: a perp listázás utáni 7-60. napon, ha a forgalom > 10M USD; BTC longgal fedezve
age = c.notna().cumsum()
for a0, a1 in ((7, 60), (7, 30), (14, 90)):
    new = (age >= a0) & (age <= a1) & (qv.rolling(7, min_periods=3).median() > 1e7) & c.notna()
    new[STABLE + [s for s in non_crypto() if s in new]] = False
    n = new.sum(axis=1)
    W = -new.astype(float).div(n.clip(lower=5), axis=0) * 0.5        # legfeljebb 10%/coin
    W["BTCUSDT"] = W["BTCUSDT"] + (-W.sum(axis=1))
    add(f"N6_newlist_short_{a0}_{a1}", W, "neutral", f"Új perp-listázások shortja a {a0}-{a1}. napon (max 10%/coin, össz. 0,5x), BTC longgal fedezve")

# ---- összesítő tábla ------------------------------------------------------------------------------
rows = []
for k, df in RES.items():
    row = dict(name=k, turn=df.turn.loc[IS_START:].mean() * 365, lev=df.lev.loc[IS_START:].mean())
    for nm, (a, b) in {"IS": (IS_START, IS_END), "OOS": (OOS_START, OOS_END), "REC": (RECENT_START, OOS_END)}.items():
        s = stats(df.net, a, b, boot=1000)
        row |= {f"{nm}_cagr": s["cagr"], f"{nm}_mdd": s["mdd"], f"{nm}_sh": s["sharpe"], f"{nm}_lo": s["ci_lo"], f"{nm}_hi": s["ci_hi"]}
    rows.append(row)
T = pd.DataFrame(rows); T.to_parquet(OUT / "s1_table.parquet")
pd.set_option("display.width", 260); print(T.round(3).to_string(index=False))
