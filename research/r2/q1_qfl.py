"""Q1: QFL belépő + DCA bot (3Commas-stílus), csak long, 5 perces gyertyán.
Bázis: 1 órás gyertyán olyan mélypont, amely a megelőző és követő K órában a legalacsonyabb, és amelyről az ár K órán
belül legalább R%-ot pattant. A bázis K órával a mélypont után válik ismertté. Belépés: az ár X%-kal a legutóbbi
bázis alá esik. DCA: alapmegbízás + 5 ráveszés (eltérés 2,5%, lépésszorzó 1,5; méret 2x alap, méretszorzó 1,5),
TP az átlagár felett. Stop: nincs, vagy a belépőtől számított S%. Díj: taker 0,055% + 0,03% csúszás, funding nélkül (spot jelleg).
Coinonként külön könyv; egy deal teljes kerete = a könyv aktuális tőkéje."""
import itertools, numpy as np, pandas as pd
from numba import njit
from concurrent.futures import ProcessPoolExecutor
from grid import load5
from g2_gates import COINS
from lib import stats, OUT, IS_START, IS_END, OOS_START, OOS_END, RECENT_START

DEV = np.array([0.025, 0.0625, 0.11875, 0.203125, 0.3296875]); VOL = np.array([2.0, 3.0, 4.5, 6.75, 10.125]); TOT = 1.0 + VOL.sum()

@njit(cache=True)
def sim(o, h, l, c, base, crack, tp, stop, cost, m):
    n = len(c); eq = np.ones(n); equity = 1.0
    deals = np.zeros((50000, 5)); nd = 0
    active = False; qty = 0.0; spent = 0.0; p0 = 0.0; unit = 0.0; k = 0; start = 0; e0 = 1.0; last_base = -1.0
    for i in range(1, n):
        if not active:
            b = base[i - 1]
            if b == b and b != last_base and l[i] <= b * (1 - crack) and equity > 0.01:
                p0 = min(o[i], b * (1 - crack)); unit = equity * m / 27.375; e0 = equity
                qty = unit / p0 * (1 - cost); spent = unit; k = 0; active = True; start = i; last_base = b
        if active:
            k0 = k
            while k < 5 and l[i] <= p0 * (1 - DEV[k]):            # ráveszések
                px = min(o[i], p0 * (1 - DEV[k])) if i > start else p0 * (1 - DEV[k])
                qty += unit * VOL[k] / px * (1 - cost); spent += unit * VOL[k]; k += 1
            avg = spent / qty; done = 0.0
            if stop > 0 and l[i] <= p0 * (1 - stop): done = p0 * (1 - stop)
            elif h[i] >= avg * (1 + tp) and i > start and k == k0: done = avg * (1 + tp)   # ráveszés gyertyájában nincs TP
            if done == 0.0 and e0 - spent + qty * l[i] <= 0.005 * qty * l[i]:        # likvidáció (m > 1: tőkeáttétel)
                equity = 0.0; deals[nd, 0] = start; deals[nd, 1] = i; deals[nd, 2] = -1.0; deals[nd, 3] = k; deals[nd, 4] = spent / e0; nd += 1
                active = False; eq[i] = 0.0
                continue
            if done > 0:
                equity = e0 - spent + qty * done * (1 - cost)
                deals[nd, 0] = start; deals[nd, 1] = i; deals[nd, 2] = equity / e0 - 1; deals[nd, 3] = k; deals[nd, 4] = spent / e0; nd += 1
                active = False
                eq[i] = equity
            else:
                eq[i] = e0 - spent + qty * c[i]
        else:
            eq[i] = equity
    return eq, deals[:nd], (1.0 if active else 0.0)

def bases(d, K=12, R=0.05):
    hh = d.resample("1h").agg({"h": "max", "l": "min"})
    lo = hh.l; piv = (lo == lo.rolling(2 * K + 1, center=True).min())
    bounce = hh.h.rolling(K).max().shift(-K) / lo - 1 >= R          # a mélypont utáni K óra csúcsa
    b = lo.where(piv & bounce).shift(K + 1)                          # K órával később (lezárt óra) ismert
    return b.ffill(limit=24 * 30).reindex(d.index, method="ffill").values

VARS = [(0.02, tp, -1.0, m) for tp in (0.01, 0.02) for m in (1.0, 3.0, 5.0, 10.0)] + [(0.04, 0.02, -1.0, 5.0), (0.02, 0.01, 0.36, 5.0), (0.02, 0.01, 0.15, 5.0)]
def job(s):
    d, _ = load5(s); b = bases(d); out = {}
    for cr, tp, st, m in VARS:
        eq, deals, act = sim(d.o.values, d.h.values, d.l.values, d.c.values, b, cr, tp, st, 0.00085, m)
        dd = pd.DataFrame(deals, columns=["a", "b", "ret", "so", "used"]); dd["start"] = d.index[dd.a.astype(int)]; dd["days"] = (dd.b - dd.a) / 288; dd["sym"] = s[:-4]
        out[(cr, tp, st, m)] = (pd.Series(eq, index=d.index).resample("1D").last().pct_change(), dd, pd.Series(eq, index=d.index).resample("1D").last())
    return s, out

if __name__ == "__main__":
    with ProcessPoolExecutor(4) as ex: res = dict(ex.map(job, COINS))
    rows = []; keep = {}
    for v in VARS:
        R = pd.DataFrame({s: res[s][v][0] for s in COINS}); Dl = pd.concat([res[s][v][1] for s in COINS])
        port = R.mean(axis=1).fillna(0).loc["2021-01-01":OOS_END]; keep[v] = port
        row = dict(crack=v[0], tp=v[1], stop=v[2], m=v[3], deals=len(Dl), liq=int((Dl.ret <= -0.999).sum()), win=(Dl.ret > 0).mean(), avg_win=Dl.ret[Dl.ret > 0].mean(), avg_loss=Dl.ret[Dl.ret <= 0].mean(),
                   worst=Dl.ret.min(), maxdays=Dl.days.max(), all5=(Dl.so == 5).mean())
        for nm, (a, b) in {"IS": (IS_START, IS_END), "OOS": (OOS_START, OOS_END), "B24": ("2024-02-01", "2024-06-30"), "REC": (RECENT_START, OOS_END)}.items():
            s = stats(port, a, b, boot=300); row |= {f"{nm}_cagr": s["cagr"], f"{nm}_mdd": s["mdd"]}
            row[f"{nm}_tot"] = (1 + port.loc[a:b]).prod() - 1
        rows.append(row)
        if v == (0.02, 0.01, -1.0, 5.0): Dl.to_parquet(OUT / "q1_deals.parquet"); pd.DataFrame({s: res[s][v][2] for s in COINS}).to_parquet(OUT / "q1_eq.parquet")
    T = pd.DataFrame(rows); T.to_parquet(OUT / "q1_table.parquet"); pd.DataFrame({str(k): v for k, v in keep.items()}).to_parquet(OUT / "q1_ret.parquet")
    pd.set_option("display.width", 250); print(T.round(3).to_string(index=False))
    Dl = pd.read_parquet(OUT / "q1_deals.parquet"); E = pd.read_parquet(OUT / "q1_eq.parquet")
    print("nyitott (be nem zárt) dealben ragadt coinok a végén:", {s[:-4]: round(float(E[s].iloc[-1]), 2) for s in COINS})
    print(Dl.groupby(Dl.start.dt.year).agg(n=("ret", "size"), win=("ret", lambda x: (x > 0).mean()), avg=("ret", "mean"), maxdays=("days", "max")).round(3))
