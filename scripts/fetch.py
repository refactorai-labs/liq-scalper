#!/usr/bin/env python3
"""Bybit futures history downloader (CryptoHFTData hourly files). Stdlib only.

  python3 scripts/fetch.py probe
  python3 scripts/fetch.py download --types liquidations,trades --start 2025-06-28 --end 2026-12-05
  python3 scripts/fetch.py download --types orderbook --start 2026-10-01 --end 2026-11-30

Optional: put CHD_API_KEY=... into .env in the repo root (free account; removes the 60 files/min limit)
Files land in data/raw/bybit/<type>/<symbol>/<date>/<HH>.<ext>; re-running resumes.
Hours the server answers 404 for are logged to data/_meta/missing.csv (not assumed empty).
"""
import argparse, csv, datetime as dt, json, os, sys, threading, time, urllib.error, urllib.request
from concurrent.futures import ThreadPoolExecutor

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")
BASE = "https://api.cryptohftdata.com/download?file="


def _load_env():
    """Read KEY=value lines from .env in the repo root (real env vars win)."""
    p = os.path.join(ROOT, ".env")
    if os.path.exists(p):
        for line in open(p):
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


_load_env()
KEY = os.environ.get("CHD_API_KEY", "").strip()
EXTS = ["parquet", "parquet.zst"]
UA = {"User-Agent": "liq-scalper-research/0.1"}
_lock = threading.Lock()
_last = [0.0]


def _throttle():
    if KEY:
        return
    with _lock:  # 60 files/min/IP without a key -> stay just under
        wait = 1.05 - (time.time() - _last[0])
        if wait > 0:
            time.sleep(wait)
        _last[0] = time.time()


def http_get(url, dest, timeout=120):
    """Returns (status, bytes). Writes dest atomically on 200."""
    for attempt in range(6):
        _throttle()
        try:
            req = urllib.request.Request(url, headers=UA)
            with urllib.request.urlopen(req, timeout=timeout) as r:
                tmp = dest + ".part"
                n = 0
                with open(tmp, "wb") as f:
                    while True:
                        chunk = r.read(1 << 20)
                        if not chunk:
                            break
                        f.write(chunk)
                        n += len(chunk)
                os.replace(tmp, dest)
                return r.status, n
        except urllib.error.HTTPError as e:
            if e.code in (429, 500, 502, 503, 504):
                time.sleep(min(60, 2 ** attempt * 2))
                continue
            return e.code, 0
        except Exception as e:  # network hiccup
            last = repr(e)
            time.sleep(min(60, 2 ** attempt * 2))
    return -1, 0


def chd_url(typ, symbol, date, hour, ext):
    u = f"{BASE}bybit/{date}/{hour:02d}/{symbol}_{typ}.{ext}"
    return u + (f"&api_key={KEY}" if KEY else "")


def ext_cache():
    p = os.path.join(DATA, "_meta", "ext.json")
    return json.load(open(p)) if os.path.exists(p) else {}


def fetch_hour(typ, symbol, date, hour, exts):
    d = os.path.join(DATA, "raw", "bybit", typ, symbol, date)
    os.makedirs(d, exist_ok=True)
    for ext in EXTS:
        if os.path.exists(os.path.join(d, f"{hour:02d}.{ext}")):
            return "skip", 0, ""
    status = None
    for ext in exts:
        dest = os.path.join(d, f"{hour:02d}.{ext}")
        url = chd_url(typ, symbol, date, hour, ext)
        status, n = http_get(url, dest)
        if status == 200:
            return "ok", n, ext
    return f"http_{status}", 0, ""


def cmd_probe(args):
    out = os.path.join(DATA, "probe")
    os.makedirs(out, exist_ok=True)
    log = []
    hours = [("2026-11-01", 12), ("2025-10-10", 21), ("2025-06-28", 12)]
    for typ in ["liquidations", "trades", "orderbook"]:
        for sym in ["BTCUSDT", "SOLUSDT"]:
            for date, hour in hours:
                if typ == "orderbook" and date != "2026-11-01":
                    continue
                for ext in EXTS:
                    dest = os.path.join(out, f"chd_{typ}_{sym}_{date}_{hour:02d}.{ext}")
                    status, n = http_get(chd_url(typ, sym, date, hour, ext), dest)
                    log.append(dict(src="chd", type=typ, symbol=sym, date=date, hour=hour, ext=ext, status=status, bytes=n))
                    print(f"chd {typ:12s} {sym} {date} {hour:02d} .{ext:11s} -> {status} {n:,} B")
                    if status == 200:
                        break
    for typ in ["liquidations", "trades"]:
        for name in ["BTCUSDT", "SOLUSDT", "PERPETUALS"]:
            if typ == "trades" and name == "PERPETUALS":
                continue
            url = f"https://datasets.tardis.dev/v1/bybit/{typ}/2026/11/01/{name}.csv.gz"
            dest = os.path.join(out, f"tardis_{typ}_{name}_2026-11-01.csv.gz")
            status, n = http_get(url, dest, timeout=600)
            log.append(dict(src="tardis", type=typ, symbol=name, date="2026-11-01", status=status, bytes=n))
            print(f"tardis {typ:12s} {name} 2026-11-01 -> {status} {n:,} B")
    for sym in ["BTCUSDT", "SOLUSDT"]:
        url = f"https://api.bybit.com/v5/market/instruments-info?category=linear&symbol={sym}"
        dest = os.path.join(out, f"bybit_instrument_{sym}.json")
        status, n = http_get(url, dest)
        log.append(dict(src="bybit", type="instrument", symbol=sym, status=status, bytes=n))
        print(f"bybit instruments-info {sym} -> {status} {n:,} B")
    json.dump(log, open(os.path.join(out, "probe_log.json"), "w"), indent=1)
    print("\nKesz. Eredmeny: data/probe/ (probe_log.json)")


def cmd_download(args):
    types = args.types.split(",")
    symbols = args.symbols.split(",")
    start = dt.date.fromisoformat(args.start)
    end = dt.date.fromisoformat(args.end)
    cache = ext_cache()
    jobs = []
    d = start
    while d <= end:
        for typ in types:
            for sym in symbols:
                for h in range(24):
                    jobs.append((typ, sym, d.isoformat(), h))
        d += dt.timedelta(days=1)
    os.makedirs(os.path.join(DATA, "_meta"), exist_ok=True)
    miss_path = os.path.join(DATA, "_meta", "missing.csv")
    new_file = not os.path.exists(miss_path)
    miss = open(miss_path, "a", newline="")
    w = csv.writer(miss)
    if new_file:
        w.writerow(["type", "symbol", "date", "hour", "result", "checked_at"])
    counts = {"ok": 0, "skip": 0, "miss": 0, "bytes": 0}
    t0 = time.time()

    def run(job):
        typ, sym, date, h = job
        exts = [cache[typ]] + [e for e in EXTS if e != cache[typ]] if typ in cache else EXTS
        res, n, ext = fetch_hour(typ, sym, date, h, exts)
        with _lock:
            if res == "ok":
                counts["ok"] += 1
                counts["bytes"] += n
                cache.setdefault(typ, ext)
            elif res == "skip":
                counts["skip"] += 1
            else:
                counts["miss"] += 1
                w.writerow([typ, sym, date, h, res, dt.datetime.utcnow().isoformat()])
                miss.flush()
            done = counts["ok"] + counts["skip"] + counts["miss"]
            if done % 200 == 0 or done == len(jobs):
                el = time.time() - t0
                print(f"{done}/{len(jobs)}  ok={counts['ok']} skip={counts['skip']} hianyzik={counts['miss']}  "
                      f"{counts['bytes']/1e9:.2f} GB  {el/60:.1f} perc", flush=True)

    workers = args.workers if KEY else 1
    print(f"{len(jobs)} ora-fajl, {workers} szal, API kulcs: {'van' if KEY else 'nincs (60 fajl/perc)'}")
    with ThreadPoolExecutor(workers) as ex:
        list(ex.map(run, jobs))
    json.dump(cache, open(os.path.join(DATA, "_meta", "ext.json"), "w"))
    miss.close()
    print("Kesz.")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("probe")
    p = sub.add_parser("download")
    p.add_argument("--types", default="liquidations,trades")
    p.add_argument("--symbols", default="BTCUSDT,SOLUSDT")
    p.add_argument("--start", required=True)
    p.add_argument("--end", required=True)
    p.add_argument("--workers", type=int, default=8)
    a = ap.parse_args()
    {"probe": cmd_probe, "download": cmd_download}[a.cmd](a)
