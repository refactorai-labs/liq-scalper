"""P1: minden jelölt napi sora egy helyen + rezsim szerinti bontás (BTC az előző napi záráskor SMA200 felett/alatt)."""
import numpy as np, pandas as pd, json
from lib import *
from grid import load5, feats
from gates import GATES

c = D("c"); btc = c["BTCUSDT"]
bull = (btc > btc.rolling(200).mean()).shift(1).fillna(False).astype(bool)      # előző napi zárásból ismert
S = {}
for p in sorted(OUT.glob("[TN]*.parquet")): S[p.stem] = pd.read_parquet(p).net
R = pd.read_parquet(OUT / "g2_ret.parquet")
for g in R.columns.get_level_values(1).unique():
    for ps in ("wide", "xwide", "tight"):
        S[f"G_{g}_{ps}"] = R.xs((g, ps), level=(1, 2), axis=1).mean(axis=1).fillna(0)
G3 = pd.read_parquet(OUT / "g3_ret.parquet")
S["G_RATIO_NEUT_xwide"] = G3.xs("xwide", level=1, axis=1).mean(axis=1).fillna(0)
# carry közelítés: BTC perp funding beszedése spot long + perp short mellett, 90% lekötve, évi 1% költség levonva
S["C_btc_carry_proxy"] = (D("fund")["BTCUSDT"] * 0.9 - 0.01 / 365)
# kontroll: a TREND_LS kapu iránya grid NÉLKÜL (sima +-0,45x pozíció ugyanazon a 18 coinon)
syms = R.columns.get_level_values(0).unique(); W = {}
for s in syms:
    f = feats(load5(s)[0]); sig = GATES["TREND_LS"](f).resample("1D").first()
    W[s] = sig.replace(2, 0).shift(-1) * 0.45 / len(syms)
S["X_trend_ls_plain"] = run(pd.DataFrame(W)).net
S["X_btc_hold"] = run(pd.DataFrame({"BTCUSDT": 1.0}, index=c.index)).net
alts = universe(30); S["X_top30_hold"] = run(alts.astype(float).div(alts.sum(axis=1).replace(0, np.nan), axis=0).fillna(0)).net
A = pd.DataFrame(S).loc["2021-01-01":OOS_END].fillna(0); A.to_parquet(OUT / "all_series.parquet")
rows = []
for k in A:
    row = dict(name=k)
    for nm, (a, b) in {"IS": (IS_START, IS_END), "OOS": (OOS_START, OOS_END)}.items():
        r = A[k].loc[a:b]; bl = bull.loc[a:b]; s = stats(A[k], a, b, boot=300)
        row |= {f"{nm}_cagr": s["cagr"], f"{nm}_mdd": s["mdd"], f"{nm}_sh": s["sharpe"],
                f"{nm}_bull": r[bl].mean() * 365, f"{nm}_bear": r[~bl].mean() * 365,
                f"{nm}_bull_sh": r[bl].mean() / r[bl].std() * np.sqrt(365), f"{nm}_bear_sh": r[~bl].mean() / r[~bl].std() * np.sqrt(365)}
    rows.append(row)
T = pd.DataFrame(rows).set_index("name"); T.to_parquet(OUT / "regime_table.parquet")
print("bear napok aránya IS/OOS:", round(1 - bull.loc[IS_START:IS_END].mean(), 2), round(1 - bull.loc[OOS_START:OOS_END].mean(), 2))
pd.set_option("display.width", 250); pd.set_option("display.max_rows", 200)
print(T[["IS_sh", "OOS_sh", "IS_bull", "IS_bear", "OOS_bull", "OOS_bear", "IS_bear_sh", "OOS_bear_sh", "IS_bull_sh", "OOS_bull_sh"]].round(2).to_string())
