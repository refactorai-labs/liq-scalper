"""P2: tőkeáttételes trend-grid, coinonkénti bontás, portfóliók, és a riport adatcsomagja (report_data.json)."""
import json, numpy as np, pandas as pd
from concurrent.futures import ProcessPoolExecutor
from lib import *
from grid import run_grid, load5, feats
from gates import GATES
from g2_gates import COINS, PSETS

def lev_job(a):
    s, lev = a; d, _ = load5(s)
    r, ex, c = run_grid(s, GATES["TREND_LS"](feats(d)), lev=lev, exit_on_flip=True, **PSETS["wide"])
    r[r.index < d.index[0] + pd.Timedelta(days=201)] = np.nan
    return (s, lev), r, c

def st(r, a, b):
    s = stats(r, a, b, boot=1000)
    return {k: (None if s.get(k) is None or not np.isfinite(s[k]) else round(float(s[k]), 4)) for k in ("cagr", "mdd", "sharpe", "vol", "ci_lo", "ci_hi", "worst_m", "pos_m")}

if __name__ == "__main__":
    A = pd.read_parquet(OUT / "all_series.parquet")
    with ProcessPoolExecutor(4) as ex: res = list(ex.map(lev_job, [(s, l) for s in COINS for l in (1.0, 2.0, 3.0, 5.0)]))
    L = pd.DataFrame({k: r for k, r, _ in res}); CN = {k: c for k, _, c in res}
    levrows = []
    for l in (1.0, 2.0, 3.0, 5.0):
        port = L.xs(l, level=1, axis=1).mean(axis=1).fillna(0).loc["2021-01-01":OOS_END]
        A[f"G_TREND_LS_wide_{int(l)}x"] = port
        levrows.append(dict(lev=l, liqs=int(sum(CN[(s, l)]["liqs"] for s in COINS)), stops=int(sum(CN[(s, l)]["stops"] for s in COINS)),
                            IS=st(port, IS_START, IS_END), OOS=st(port, OOS_START, OOS_END), REC=st(port, RECENT_START, OOS_END)))
    coinrows = []
    for s in COINS:
        r = L[(s, 1.0)]; c = CN[(s, 1.0)]
        coinrows.append(dict(sym=s[:-4], IS=st(r.dropna(), IS_START, IS_END) if r.loc[:IS_END].notna().sum() > 200 else None,
                             OOS=st(r.dropna(), OOS_START, OOS_END) if r.loc[OOS_START:].notna().sum() > 200 else None,
                             grids=int(c["grids"]), stops=int(c["stops"]), fills=int(c["fills"]),
                             grid_profit=round(c["grid_profit"], 3), fees=round(c["fees"], 3), funding=round(c["funding"], 3),
                             total=round(float((1 + r.fillna(0)).prod() - 1), 3)))
    # rögzített súlyú portfóliók (nem optimalizált), napi újrasúlyozás
    C, T, G = "C_btc_carry_proxy", "T1_tsmom_ls_20_60_120", "G_TREND_LS_wide"
    PORT = {"P1 Óvatos (80% carry, 10% trend, 10% trend-grid)": {C: .8, T: .1, G: .1},
            "P2 Kiegyensúlyozott (50% carry, 25% trend, 25% trend-grid)": {C: .5, T: .25, G: .25},
            "P3 Agresszív (50% trend, 50% trend-grid)": {T: .5, G: .5},
            "P4 Nagyon agresszív (trend 1x + trend-grid 2x, 50-50)": {T: .5, "G_TREND_LS_wide_2x": .5},
            "P5 IS-bajnokok (2021-24 legjobbjai családonként, egyenlő súly)": {k: 1 / 6 for k in
                ("T1_tsmom_long_10_30_60", "N3_funding_30d", "N4_lowvol_betaneutral", "G_DIP_LONG_BASE_xwide", "G_ALWAYS_LONG_xwide", "T3_bullrot_top3_14d")}}
    for nm, w in PORT.items(): A[nm] = sum(A[k] * v for k, v in w.items())
    A.to_parquet(OUT / "all_series.parquet")
    meta = {p.stem: json.loads(p.read_text()) for p in OUT.glob("[TN]*.json")}
    tab = {k: dict(IS=st(A[k], IS_START, IS_END), OOS=st(A[k], OOS_START, OOS_END), REC=st(A[k], RECENT_START, OOS_END),
                   desc=meta.get(k, {}).get("desc", "")) for k in A}
    wk = (1 + A).resample("W").prod().cumprod()
    yr = ((1 + A).resample("YE").prod() - 1); yr.index = yr.index.year
    corr = A.loc[OOS_START:, [C, T, G, "G_ALWAYS_LONG_wide", "G_ALWAYS_SHORT_wide", "G_ALWAYS_NEUT_wide", "N3_funding_30d", "N6_newlist_short_7_30", "X_btc_hold"]].resample("W").sum().corr().round(2)
    c = D("c"); btc = c["BTCUSDT"].dropna()
    U = universe(30); last = U.index[-2]; mem = U.columns[U.loc[last]]
    cur = dict(date=str(btc.index[-1].date()), btc=float(btc.iloc[-1]), sma200=float(btc.rolling(200).mean().iloc[-1]),
               btc_from_ath=float(btc.iloc[-1] / btc.max() - 1), btc_r90=float(btc.iloc[-1] / btc.iloc[-91] - 1), btc_r30=float(btc.iloc[-1] / btc.iloc[-31] - 1),
               above50=float((c[mem].iloc[-1] > c[mem].rolling(50).mean().iloc[-1]).mean()),
               above200=float((c[mem].iloc[-1] > c[mem].rolling(200).mean().iloc[-1]).mean()),
               med_r90=float((c[mem].iloc[-1] / c[mem].iloc[-91] - 1).median()),
               btc_vol30=float(btc.pct_change().iloc[-30:].std() * np.sqrt(365)), fund30=float(D("fund")["BTCUSDT"].iloc[-30:].sum() * 365 / 30))
    sig = {s[:-4]: int(GATES["TREND_LS"](feats(load5(s)[0])).iloc[-1]) for s in COINS}
    g2 = pd.read_parquet(OUT / "g2_table.parquet").round(4).to_dict("records")
    g3 = pd.read_parquet(OUT / "g3_table.parquet").round(4).to_dict("records")
    reg = pd.read_parquet(OUT / "regime_table.parquet").round(3).reset_index().to_dict("records")
    rg = pd.read_parquet(OUT / "g2_regime.parquet")
    sw = pd.read_parquet(OUT / "g1_sweep.parquet")
    swm = {str(m): {k: sw[sw["mode"] == m].groupby(k).cagr.median().round(4).to_dict() for k in ("w", "step", "stop", "md")} for m in (1, -1, 0)}
    keep = [C, T, G, "G_TREND_LS_wide_2x", "X_btc_hold", "X_top30_hold", "G_ALWAYS_LONG_wide", "G_ALWAYS_SHORT_wide", "G_ALWAYS_NEUT_wide",
            "G_DIP_LONG_wide", "N3_funding_30d", "T1_tsmom_long_10_30_60", "X_trend_ls_plain"] + list(PORT)
    data = dict(cur=cur, sig=sig, tab=tab, lev=levrows, coins=coinrows, g2=g2, g3=g3, reg=reg, swm=swm,
                regime_grid={f"{a}|{b}": v for (a, b), v in rg.round(4).T.to_dict().items() if a != "n"},
                yr={k: {int(y): round(float(v), 4) for y, v in yr[k].items()} for k in keep},
                eq=dict(t=[str(x.date()) for x in wk.index], s={k: [round(float(v), 4) for v in wk[k]] for k in keep}),
                corr=dict(names=list(corr.columns), m=corr.values.tolist()), ports={k: v for k, v in PORT.items()},
                n_nc=len(non_crypto()), n_sym=int(c.shape[1]))
    (OUT / "report_data.json").write_text(json.dumps(data, ensure_ascii=False, default=str))
    print(json.dumps(cur, indent=1)); print(sig)
    for r in levrows: print(r["lev"], r["liqs"], r["stops"], r["IS"]["cagr"], r["IS"]["mdd"], r["OOS"]["cagr"], r["OOS"]["mdd"], r["REC"]["cagr"])
    for k in [C, T, G] + list(PORT): print(k[:40].ljust(42), {p: (tab[k][p]["cagr"], tab[k][p]["mdd"], tab[k][p]["sharpe"], tab[k][p]["ci_lo"], tab[k][p]["ci_hi"]) for p in ("IS", "OOS", "REC")})
    print(pd.DataFrame(coinrows).drop(columns=["IS", "OOS"]).to_string(index=False))
    print(pd.DataFrame({k: yr[k] for k in [C, T, G, "X_btc_hold"] + list(PORT)[:4]}).round(3).to_string())
