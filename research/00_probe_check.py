import sys, os, io, zstandard, numpy as np, pandas as pd
pd.set_option("display.width", 250); pd.set_option("display.max_columns", 30)
P = sys.argv[1]
def rp(f):
    b=open(os.path.join(P,f),'rb').read()
    if b[:4]==b'\x28\xb5\x2f\xfd': b=zstandard.ZstdDecompressor().stream_reader(io.BytesIO(b)).read()
    return pd.read_parquet(io.BytesIO(b))
print("zstd-wrapped?", open(os.path.join(P,"chd_trades_BTCUSDT_2026-11-01_12.parquet"),'rb').read(4))
H0 = pd.Timestamp("2026-11-01 12:00", tz="UTC"); H1 = H0 + pd.Timedelta(hours=1)
for sym in ["BTCUSDT","SOLUSDT"]:
    print("\n########", sym)
    L = rp(f"chd_liquidations_{sym}_2026-11-01_12.parquet")
    for c in ["quantity","price","average_price"]: L[c]=L[c].astype(float)
    L["t"]=pd.to_datetime(L.trade_time, unit="ms", utc=True)
    key=["trade_time","side","quantity","price"]
    print("chd liq rows", len(L), "dedup", len(L.drop_duplicates(key)), "range", L.t.min(), L.t.max())
    T = pd.read_csv(os.path.join(P,f"tardis_liquidations_{sym}_2026-11-01.csv.gz"))
    T["t"]=pd.to_datetime(T.timestamp, unit="us", utc=True)
    print("tardis liq whole day rows", len(T), "sides", T.side.value_counts().to_dict(), "hours with liq", T.t.dt.hour.nunique())
    Th = T[(T.t>=H0)&(T.t<H1)]
    print("tardis liq in hour12:", len(Th), "sides", Th.side.value_counts().to_dict(), "notional", round((Th.price*Th.amount).sum()), "| chd notional", round((L.price*L.quantity).sum()))
    m = L.merge(Th.assign(trade_time=(Th.timestamp//1000)), on="trade_time", how="outer", indicator=True, suffixes=("","_td"))
    print("match by ms timestamp:", m._merge.value_counts().to_dict())
    both = m[m._merge=="both"]
    print("side map chd->tardis:", both.groupby(["side","side_td"]).size().to_dict(), "| qty equal:", np.isclose(both.quantity, both.amount).mean(), "| price equal:", np.isclose(both.price, both.price_td).mean())
    # trades
    C = rp(f"chd_trades_{sym}_2026-11-01_12.parquet")
    C["price"]=C.price.astype(float); C["quantity"]=C.quantity.astype(float)
    C["t"]=pd.to_datetime(C.trade_time, unit="ms", utc=True)
    TT = pd.read_csv(os.path.join(P,f"tardis_trades_{sym}_2026-11-01.csv.gz"))
    TT["t"]=pd.to_datetime(TT.timestamp, unit="us", utc=True)
    TTh = TT[(TT.t>=H0)&(TT.t<H1)]
    print("trades hour12: chd rows", len(C), "dedup id", C.trade_id.nunique(), "vol", round(C.quantity.sum(),3), "| tardis rows", len(TTh), "vol", round(TTh.amount.sum(),3))
    print("chd taker-sell share (is_buyer_maker=True):", round(C.is_buyer_maker.mean(),3), "| tardis sell share:", round((TTh.side=="sell").mean(),3))
    print("price open/close/low/high:", C.price.iloc[0], C.price.iloc[-1], C.price.min(), C.price.max())
    print("latency received-trade ms: median", np.median(C.received_time/1e6 - C.trade_time), "p99", np.percentile(C.received_time/1e6 - C.trade_time, 99))
    # liquidation price vs tape: find trade at same ms & qty
    Ld = L.drop_duplicates(key)
    hit=0; side_ok=0; pxdiff=[]
    for r in Ld.itertuples():
        w = C[(C.trade_time>=r.trade_time-50)&(C.trade_time<=r.trade_time+50)&np.isclose(C.quantity,r.quantity)]
        if len(w):
            hit+=1; j=w.iloc[0]; pxdiff.append((j.price-r.price)/r.price*1e4)
            side_ok += int(j.is_buyer_maker == (r.side=="SELL"))
    print(f"liq matched to a tape print (±50ms, same qty): {hit}/{len(Ld)}; taker side consistent with long-liq=SELL: {side_ok}/{hit}; tape-liqprice bps median {np.median(pxdiff) if pxdiff else None} min {min(pxdiff) if pxdiff else None} max {max(pxdiff) if pxdiff else None}")
    # orderbook
    O = rp(f"chd_orderbook_{sym}_2026-11-01_12.parquet")
    print("orderbook rows", len(O), "event types", O.event_type.value_counts().to_dict())
    snap = O[O.event_type=="snapshot"]; print("snapshots:", snap.event_time.nunique(), "levels per snapshot side:", snap.groupby(["event_time","side"]).size().describe()[["min","max"]].to_dict())
    upd = O[O.event_type=="update"]; ev = upd.event_time.drop_duplicates().sort_values()
    print("update messages:", len(ev), "median gap ms:", ev.diff().median(), "p99:", ev.diff().quantile(.99), "| seq gaps:", (upd.drop_duplicates('final_update_id').final_update_id.diff().dropna()!=1).sum())
    px = upd.price.astype(float); mid=C.price.median()
    print("update price distance from mid, pct quantiles:", ((px-mid).abs()/mid*100).quantile([.5,.9,.99,1]).round(3).to_dict())
# duplicates early
L0 = rp("chd_liquidations_SOLUSDT_2025-06-28_12.parquet"); key=["trade_time","side","quantity","price"]
print("\nSOL 2025-06-28 liq rows", len(L0), "dedup", len(L0.drop_duplicates(key)))
for f in ["chd_liquidations_BTCUSDT_2025-10-10_21.parquet","chd_liquidations_SOLUSDT_2025-10-10_21.parquet"]:
    L1=rp(f); print(f, len(L1), "dedup", len(L1.drop_duplicates(key)), "max dup group", L1.groupby(key).size().max())
C0 = rp("chd_trades_SOLUSDT_2025-06-28_12.parquet"); print("SOL 2025-06-28 trades rows", len(C0), "unique ids", C0.trade_id.nunique())
C1 = rp("chd_trades_BTCUSDT_2025-10-10_21.parquet"); print("BTC 2025-10-10 21h trades rows", len(C1), "unique ids", C1.trade_id.nunique(), "price range", C1.price.astype(float).min(), C1.price.astype(float).max())
