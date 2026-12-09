"""Futures grid bot szimulátor (long / short / semleges) 5 perces gyertyákon, gördülő újranyitással.

Mechanika (egy grid): N rács, N+1 szint [lower..upper], geometriai. Szintenként azonos darabszám q.
- Minden ár alatti szinten vételi limit, minden ár feletti szinten eladási limit áll; az utoljára
  teljesült szinten nincs megbízás (a szomszédos szintre kerül az ellenoldali).
- LONG grid: induláskor piaci áron megveszi az ár feletti eladási szintek fedezetét.
  SHORT grid: induláskor shortolja az ár alatti vételi szintek fedezetét. SEMLEGES: nincs induló pozíció.
  A három mód CSAK az induló pozícióban tér el, a megbízások azonosak.
- Gyertyán belüli út: emelkedő gyertya O->L->H->C, eső gyertya O->H->L->C. A limit a szint árán teljesül.
- Díj: limit = maker, indulás/zárás/stop = taker + csúszás. Funding a pozíció névértékére.
- Eredmény: teljes mark-to-market tőke (rácsprofit + lebegő eredmény - díjak - funding).
  A "rácsprofit" külön is gyűlik, hogy látszódjon a különbség a platformok által mutatott számhoz képest.
- Likvidáció: ha tőke <= fenntartó margó (mmr * pozíció névérték), a grid tőkéje elvész.
"""
import numpy as np, pandas as pd
from numba import njit
from lib import BN, MAKER, TAKER

@njit(cache=True)
def sim(o, h, l, c, fund, sig, atrp, wdn, wup, step, lev, stop_pct, max_bars, cool_bars, use_atr,
        exit_on_flip, alloc, maker, taker, slip, mmr):
    """sig[i]: 1 long grid, -1 short grid, 0 semleges, 2 = nincs grid. A jel az i. gyertya zárásakor ismert,
    a grid az i+1. nyitón indul. wdn/wup: sávszélesség lefelé/felfelé (arány, vagy ATR-szorzó ha use_atr).
    step: rácsköz (arány). alloc: a tőke mekkora része megy a gridbe. Visszaad: tőke gyertyánként + számlálók."""
    n = len(c)
    eq = np.empty(n); eq[:] = 1.0
    expo = np.zeros(n)
    equity = 1.0
    active = False
    cool = 0
    ngrids = 0; nstop = 0; nliq = 0; nfill = 0
    gp_tot = 0.0; fee_tot = 0.0; fund_tot = 0.0
    lv = np.empty(2000)
    gres = np.zeros((20000, 4)); e0 = 1.0   # gridenként: indulás indexe, zárás indexe, mód, eredmény (a grid tőkéjére)
    N = 0; b = 0; s = 0; q = 0.0; pos = 0.0; cash = 0.0; inv = 0.0; start = 0; mode = 2
    slo = 0.0; shi = 1e18; rest = 0.0; px = 0.0
    for i in range(1, n):
        if not active:
            if cool > 0: cool -= 1
            m = sig[i - 1]
            if cool == 0 and m != 2 and equity > 0.01 and not np.isnan(o[i]) and not np.isnan(atrp[i - 1]):
                p0 = o[i]
                d = wdn * atrp[i - 1] if use_atr else wdn
                u = wup * atrp[i - 1] if use_atr else wup
                d = min(d, 0.9)
                lower = p0 * (1 - d); upper = p0 * (1 + u)
                N = int(np.log(upper / lower) / np.log(1 + step))
                if N < 2: N = 2
                if N > 1999: N = 1999
                g = (upper / lower) ** (1.0 / N)
                ssum = 0.0
                for k in range(N + 1):
                    lv[k] = lower * g ** k
                    ssum += lv[k]
                inv = equity * alloc; rest = equity - inv
                q = inv * lev / (ssum - lv[N] if m != -1 else ssum - lv[0])
                b = -1
                for k in range(N + 1):
                    if lv[k] < p0: b = k
                s = b + 1
                cash = 0.0; pos = 0.0
                if m == 1:
                    pos = q * (N - s + 1)
                    cash = -pos * p0 * (1 + slip) - pos * p0 * taker
                    fee_tot += pos * p0 * (taker + slip)
                elif m == -1:
                    pos = -q * (b + 1)
                    cash = -pos * p0 * (1 - slip) + pos * p0 * taker
                    fee_tot += -pos * p0 * (taker + slip)
                slo = lower * (1 - stop_pct) if stop_pct >= 0 else 0.0
                shi = upper * (1 + stop_pct) if stop_pct >= 0 else 1e18
                active = True; start = i; mode = m; ngrids += 1; e0 = inv
        if active:
            # gyertyán belüli út
            if c[i] >= o[i]:
                p1 = l[i]; p2 = h[i]
            else:
                p1 = h[i]; p2 = l[i]
            closed = False
            if i == start: px = o[i]
            for leg in range(4):
                tgt = o[i] if leg == 0 else (p1 if leg == 1 else (p2 if leg == 2 else c[i]))
                if tgt < px:
                    hit = tgt <= slo
                    t2 = slo if hit else tgt
                    while b >= 0 and lv[b] > t2:
                        was = pos
                        cash -= q * lv[b] * (1 + maker); pos += q; nfill += 1; fee_tot += q * lv[b] * maker
                        if was < -1e-12: gp_tot += q * (lv[b + 1] - lv[b])
                        s = b + 1; b -= 1
                    px = t2
                else:
                    hit = tgt >= shi
                    t2 = shi if hit else tgt
                    while s <= N and lv[s] < t2:
                        was = pos
                        cash += q * lv[s] * (1 - maker); pos -= q; nfill += 1; fee_tot += q * lv[s] * maker
                        if was > 1e-12: gp_tot += q * (lv[s] - lv[s - 1])
                        b = s - 1; s += 1
                    px = t2
                e = inv + cash + pos * px
                if e <= mmr * abs(pos) * px:              # likvidáció
                    equity = rest; nliq += 1; closed = True
                    break
                if hit:                                    # stop a sávon kívül
                    sp = px * (1 - slip) if pos > 0 else px * (1 + slip)
                    e = inv + cash + pos * sp - abs(pos) * sp * taker
                    fee_tot += abs(pos) * px * (taker + slip)
                    equity = rest + max(e, 0.0); nstop += 1; closed = True
                    break
            if closed:
                active = False; cool = cool_bars; pos = 0.0
                gres[ngrids - 1, 0] = start; gres[ngrids - 1, 1] = i; gres[ngrids - 1, 2] = mode; gres[ngrids - 1, 3] = (equity - rest) / e0 - 1
            else:
                if fund[i] != 0.0:
                    cash -= pos * c[i] * fund[i]; fund_tot += pos * c[i] * fund[i]
                e = inv + cash + pos * c[i]
                equity = rest + e
                flip = exit_on_flip and sig[i] != mode
                if (i - start + 1 >= max_bars) or flip or i == n - 1:
                    sp = c[i] * (1 - slip) if pos > 0 else c[i] * (1 + slip)
                    e = inv + cash + pos * sp - abs(pos) * sp * taker
                    fee_tot += abs(pos) * c[i] * (taker + slip)
                    equity = rest + max(e, 0.0); active = False; pos = 0.0
                    gres[ngrids - 1, 0] = start; gres[ngrids - 1, 1] = i; gres[ngrids - 1, 2] = mode; gres[ngrids - 1, 3] = (equity - rest) / e0 - 1
                    cool = 0 if flip else 0
                expo[i] = pos * c[i] / max(equity, 1e-9)
        eq[i] = equity
    return eq, expo, np.array([ngrids, nstop, nliq, nfill, gp_tot, fee_tot, fund_tot]), gres[:ngrids]

_d = {}
def load5(sym):
    if sym not in _d:
        d = pd.read_parquet(BN / "5m" / f"{sym}.parquet").set_index("t")
        d = d[~d.index.duplicated()]
        f = pd.read_parquet(BN / "funding" / f"{sym}.parquet")
        fr = f.groupby(f["t"].dt.floor("5min"))["rate"].sum().reindex(d.index).fillna(0.0)
        _d[sym] = (d, fr)
    return _d[sym]

def feats(d):
    """Napi jellemzők a jelhez és a sávmérethez, a 5 perces indexre vetítve úgy, hogy a t. gyertyánál
    csak az előző LEZÁRT nap adata látszik."""
    day = d.resample("1D").agg({"o": "first", "h": "max", "l": "min", "c": "last"})
    pc = day.c.shift(1)
    tr = pd.concat([day.h - day.l, (day.h - pc).abs(), (day.l - pc).abs()], axis=1).max(axis=1)
    f = pd.DataFrame(index=day.index)
    f["atrp"] = (tr.rolling(14).mean() / day.c)
    for n in (20, 50, 100, 200): f[f"sma{n}"] = day.c.rolling(n).mean() / day.c
    f["r30"] = day.c.pct_change(30); f["r7"] = day.c.pct_change(7); f["r90"] = day.c.pct_change(90)
    # Kaufman hatékonysági arány (30 nap): 1 = tiszta trend, 0 = oldalazás
    f["er30"] = (day.c - day.c.shift(30)).abs() / day.c.diff().abs().rolling(30).sum()
    f["hi90"] = day.c / day.h.rolling(90).max() - 1
    f["lo90"] = day.c / day.l.rolling(90).min() - 1
    f = f.shift(1)                       # csak lezárt nap
    return f.reindex(d.index, method="ffill")

def run_grid(sym, sig, wdn=0.2, wup=0.2, step=0.01, lev=1.0, stop_pct=0.05, max_days=30, cool_days=1,
             use_atr=False, exit_on_flip=False, alloc=1.0, slip=0.0003, mmr=0.01, start="2021-01-01", end=None):
    d, fr = load5(sym)
    d = d.loc[start:end]; fr = fr.loc[start:end]
    sg = np.asarray(sig.reindex(d.index).fillna(2).values, dtype=np.int64)
    at = feats(load5(sym)[0]).atrp.reindex(d.index).values
    eq, expo, cnt, _ = sim(d.o.values, d.h.values, d.l.values, d.c.values, fr.values, sg, at, wdn, wup, step, lev,
                        stop_pct, int(max_days * 288), int(cool_days * 288), use_atr, exit_on_flip, alloc,
                        MAKER, TAKER, slip, mmr)
    e = pd.Series(eq, index=d.index)
    daily = e.resample("1D").last().pct_change().fillna(0)
    return daily, pd.Series(expo, index=d.index).resample("1D").mean(), dict(zip(
        ["grids", "stops", "liqs", "fills", "grid_profit", "fees", "funding"], cnt))
