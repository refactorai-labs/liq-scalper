"""Binance USDT-M futures bulk letöltő (data.binance.vision): 1h minden USDT perp (delistáltak is),
5m a grid-coinokra, funding mindenre. Kimenet: data/bn/{1h,5m,funding}/SYMBOL.parquet"""
import io, re, sys, zipfile, urllib.request, datetime as dt
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import pandas as pd

BASE = "https://data.binance.vision/"
S3 = "https://s3-ap-northeast-1.amazonaws.com/data.binance.vision"
OUT = Path(__file__).resolve().parents[2] / "data" / "bn"
END = dt.date(2026, 12, 8)
GRID = ["BTCUSDT","ETHUSDT","SOLUSDT","BNBUSDT","XRPUSDT","DOGEUSDT","ADAUSDT","AVAXUSDT","LINKUSDT",
        "LTCUSDT","SUIUSDT","1000PEPEUSDT","TRXUSDT","DOTUSDT","NEARUSDT","AAVEUSDT","UNIUSDT","HYPEUSDT"]

def get(url, tries=4):
    for i in range(tries):
        try:
            with urllib.request.urlopen(url, timeout=60) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            if e.code == 404: return None
        except Exception:
            pass
    return None

def ls(prefix):
    out, marker = [], ""
    while True:
        x = get(f"{S3}?delimiter=/&prefix={prefix}&marker={marker}").decode()
        out += re.findall(r"<Prefix>([^<]+)</Prefix>", x)[1:] + re.findall(r"<Key>([^<]+)</Key>", x)
        m = re.search(r"<NextMarker>([^<]+)</NextMarker>", x)
        if "<IsTruncated>true" not in x or not m: return out
        marker = m.group(1)

def read_zip(b, cols):
    z = zipfile.ZipFile(io.BytesIO(b))
    df = pd.read_csv(z.open(z.namelist()[0]), header=None, low_memory=False)
    if not str(df.iloc[0, 0]).replace(".", "").isdigit(): df = df.iloc[1:]
    df = df.iloc[:, :len(cols)]; df.columns = cols
    return df.astype(float)

KC = ["t","o","h","l","c","v","ct","qv","n","tbv","tbqv"]
def klines(sym, itv, start):
    dst = OUT / itv / f"{sym}.parquet"
    if dst.exists(): return
    keys = [k for k in ls(f"data/futures/um/monthly/klines/{sym}/{itv}/") if k.endswith(".zip")]
    keys = [k for k in keys if k[-11:-4] >= start]
    last = dt.date(END.year, END.month, 1)
    dkeys = [f"data/futures/um/daily/klines/{sym}/{itv}/{sym}-{itv}-{last + dt.timedelta(d):%Y-%m-%d}.zip"
             for d in range((END - last).days + 1)] if keys and keys[-1][-11:-4] >= "2026-10" else []
    parts = []
    for k in keys + dkeys:
        b = get(BASE + k)
        if b: parts.append(read_zip(b, KC))
    if not parts: return
    df = pd.concat(parts).drop_duplicates("t").sort_values("t")
    df["t"] = pd.to_datetime(df["t"].astype("int64"), unit="ms")
    df[["t","o","h","l","c","v","qv","tbqv"]].to_parquet(dst, index=False)

def funding(sym):
    dst = OUT / "funding" / f"{sym}.parquet"
    if dst.exists(): return
    keys = [k for k in ls(f"data/futures/um/monthly/fundingRate/{sym}/") if k.endswith(".zip")]
    parts = [read_zip(b, ["t","itv","rate"]) for b in map(lambda k: get(BASE + k), keys) if b]
    if not parts: return
    df = pd.concat(parts).drop_duplicates("t").sort_values("t")
    df["t"] = pd.to_datetime(df["t"].astype("int64"), unit="ms")
    df.to_parquet(dst, index=False)

if __name__ == "__main__":
    for d in ("1h","5m","funding"): (OUT / d).mkdir(parents=True, exist_ok=True)
    syms = [p.split("/")[-2] for p in ls("data/futures/um/monthly/klines/")]
    syms = [s for s in syms if s.endswith("USDT") and "_" not in s]
    print(len(syms), "USDT perp", flush=True)
    def safe(f, *a):
        try: f(*a)
        except Exception as e: print("ERR", a, repr(e)[:120], flush=True)
    with ThreadPoolExecutor(24) as ex:
        list(ex.map(lambda s: safe(klines, s, "5m", "2021-01"), GRID))
        print("5m kész", flush=True)
        list(ex.map(lambda s: safe(klines, s, "1h", "2020-01"), syms))
        print("1h kész", flush=True)
        list(ex.map(lambda s: safe(funding, s), syms))
        print("funding kész", flush=True)
