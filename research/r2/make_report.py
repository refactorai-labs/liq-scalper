"""A 2. kör HTML riportja a data/r2/report_data.json-ból -> reports/20_r2_riport.html (önálló fájl)."""
import json
from lib import OUT, ROOT
D = json.loads((OUT / "report_data.json").read_text())
T = D["tab"]; cur = D["cur"]

def pct(x, d=1, sign=True):
    if x is None: return "–"
    return f"{x*100:{'+' if sign else ''}.{d}f}%".replace(".", ",")
def num(x, d=2): return "–" if x is None else f"{x:.{d}f}".replace(".", ",")
def cls(x): return "" if x is None else ("pos" if x > 0 else "neg")
def cell(x, d=1): return f'<td class="n {cls(x)}">{pct(x, d)}</td>'
def badge(kind, txt): return f'<span class="b b-{kind}">{txt}</span>'

def strat_row(key, label, verdict, note=""):
    t = T[key]; i, o, r = t["IS"], t["OOS"], t["REC"]
    return (f'<tr><td><b>{label}</b><div class="d">{note or t.get("desc","")}</div></td>'
            f'{cell(i["cagr"])}<td class="n">{pct(i["mdd"],0,False)}</td><td class="n">{num(i["sharpe"])}</td>'
            f'{cell(o["cagr"])}<td class="n">{pct(o["mdd"],0,False)}</td><td class="n">{num(o["sharpe"])}</td>'
            f'<td class="n d">{pct(o["ci_lo"],0)} … {pct(o["ci_hi"],0)}</td>{cell(r["cagr"])}<td>{verdict}</td></tr>')
HEAD = ('<thead><tr><th rowspan="2">Stratégia</th><th colspan="3" class="g">Tervezés 2021–2024</th>'
        '<th colspan="4" class="g">Forward 2025-01 – 2026-12-07</th><th rowspan="2" class="n">2026 H2<br>évesítve</th><th rowspan="2">Döntés</th></tr>'
        '<tr><th class="n">Hozam/év</th><th class="n">Max. visszaesés</th><th class="n">Sharpe</th>'
        '<th class="n">Hozam/év</th><th class="n">Max. visszaesés</th><th class="n">Sharpe</th><th class="n">90% CI (átlaghozam/év)</th></tr></thead>')
OK, WATCH, STOP, ISONLY = badge("ok", "Papírtesztre"), badge("warn", "Megfigyelésre"), badge("stop", "Megáll"), badge("stop", "Csak 2021–24-ben működött")

nongrid = "".join([
 strat_row("C_btc_carry_proxy", "BTC carry (spot long + perp short)", OK, "A korábbi körök egyetlen átment stratégiája; itt csak a perp funding alapján közelítve (90% lekötés, évi 1% költség)."),
 strat_row("T1_tsmom_ls_20_60_120", "Trendkövetés long+short, top-30 (20/60/120 nap)", OK),
 strat_row("T1_tsmom_ls_10_30_60", "Trendkövetés long+short, top-30 (10/30/60 nap)", WATCH),
 strat_row("T1_tsmom_long_10_30_60", "Trendkövetés, csak long láb (10/30/60)", ISONLY),
 strat_row("T1_tsmom_short_20_60_120", "Trendkövetés, csak short láb (20/60/120)", STOP, "2021–24-ben veszteséges; a forward nyereség a medvepiac bétája."),
 strat_row("T3_bullrot_top3_14d", "Bika-rotáció top-3 (14 napos hozam)", STOP, "Ha BTC > SMA200: a 3 legerősebb coin, heti csere. 75–88% visszaesés."),
 strat_row("T4_bearshort_0.5x", "Medve-short kosár 0,5x", STOP),
 strat_row("N1_btc_vs_alts_h0.7", "BTC long / alt kosár short", STOP),
 strat_row("N2_reversal_3d", "Rövid távú visszafordulás (3 nap)", STOP, "A költség megeszi: évi 330x forgalom."),
 strat_row("N3_funding_30d", "Funding long-short (30 nap)", ISONLY),
 strat_row("N4_lowvol_betaneutral", "Alacsony volatilitás long / magas short", ISONLY),
 strat_row("N6_newlist_short_7_30", "Új listázások shortja (7–30. nap), BTC-vel fedezve", WATCH, "Gyenge, de mindkét időszakban pozitív pontbecslés; 59% visszaesés a forwardban."),
])
def g(gate, ps): return f"G_{gate}_{ps}"
grid = "".join([
 strat_row(g("TREND_LS","wide"), "Trendirányú grid (long ha emelkedő, short ha eső trend)", OK, "Coin a 100 napos átlag felett és 30 napos hozam > 0: long grid; alatta és < 0: short grid; különben nincs grid. ±35% sáv, 2% rácsköz."),
 strat_row(g("TREND_LS","xwide"), "Ugyanaz, ±60% sáv, 4% rácsköz", WATCH),
 strat_row(g("TREND_LS","tight"), "Ugyanaz, ±20% sáv, 1% rácsköz", STOP),
 strat_row(g("ALWAYS_LONG","wide"), "Mindig long grid", ISONLY),
 strat_row(g("ALWAYS_SHORT","wide"), "Mindig short grid", STOP, "2021–24-ben −37%/év, 87% visszaesés."),
 strat_row(g("ALWAYS_NEUT","wide"), "Mindig semleges grid", STOP),
 strat_row(g("RANGE_NEUT","wide"), "Semleges grid csak oldalazásban (hatékonysági arány < 0,15)", STOP),
 strat_row(g("BULL_LONG","wide"), "Long grid, ha a coin a 200 napos átlag felett", ISONLY),
 strat_row(g("BEAR_SHORT","xwide"), "Short grid, ha a coin a 200 napos átlag alatt", STOP),
 strat_row(g("DIP_LONG","wide"), "„Lent van, vegyünk” long grid (90 napos csúcstól −30%)", ISONLY),
 strat_row(g("DIP_LONG_BASE","xwide"), "Ugyanaz, de csak ha már nem zuhan (30 nap > −5%)", ISONLY),
 strat_row(g("RALLY_SHORT","tight"), "Short grid nagy emelkedés után (90 napos mélyponttól +60%)", STOP, "A forwardban a legjobb, de 2021–24-ben veszteséges: nem választható ki előre."),
 strat_row("G_RATIO_NEUT_xwide", "Semleges grid coin-arányon (ETH/BTC, SOL/BTC, … 10 pár)", STOP),
 strat_row("X_trend_ls_plain", "Kontroll: ugyanaz a trendirány grid nélkül (sima ±0,45x pozíció)", badge("mut", "Kontroll")),
])
ports = "".join(strat_row(k, k.split(" (")[0], badge("stop","Figyelmeztető példa") if k.startswith("P5") else badge("warn","Jelölt"), "(" + k.split(" (",1)[1]) for k in D["ports"])
bench = strat_row("X_btc_hold", "BTC tartás (perp, fundinggal)", badge("mut","Viszonyítás")) + strat_row("X_top30_hold", "Top-30 egyenlő súlyú tartás", badge("mut","Viszonyítás"))

levrows = "".join(f'<tr><td>{int(r["lev"])}x</td>{cell(r["IS"]["cagr"])}<td class="n">{pct(r["IS"]["mdd"],0,False)}</td>{cell(r["OOS"]["cagr"])}<td class="n">{pct(r["OOS"]["mdd"],0,False)}</td><td class="n">{r["liqs"]}</td></tr>' for r in D["lev"])
coinrows = "".join(f'<tr><td>{r["sym"]}</td><td class="n">{r["grids"]}</td><td class="n">{r["stops"]}</td><td class="n">{r["fills"]:,}</td><td class="n pos">{pct(r["grid_profit"],0)}</td><td class="n">{pct(-r["fees"]-r["funding"],0)}</td><td class="n {cls(r["total"])}"><b>{pct(r["total"],0)}</b></td>{cell(r["OOS"]["cagr"] if r["OOS"] else None)}</tr>'.replace(",", " ", 0) for r in D["coins"])
yrs = [2021, 2022, 2023, 2024, 2025, 2026]
def yrow(k, lab): return f'<tr><td>{lab}</td>' + "".join(cell(D["yr"][k].get(str(y), D["yr"][k].get(y))) for y in yrs) + "</tr>"
yrtab = "".join(yrow(k, l) for k, l in [("C_btc_carry_proxy","BTC carry"),("T1_tsmom_ls_20_60_120","Trendkövetés long+short"),("G_TREND_LS_wide","Trendirányú grid 1x")] + [(k, k.split(" (")[0]) for k in list(D["ports"])[:4]] + [("X_btc_hold","BTC tartás")])
sig = D["sig"]; nshort = sum(v == -1 for v in sig.values()); nlong = sum(v == 1 for v in sig.values())


import pandas as pd
TR = pd.read_parquet(OUT / "g4_trades.parquet")
def trow(lab, y):
    w = y.ret > 0
    return (f'<tr><td>{lab}</td><td class="n">{len(y)}</td><td class="n">{pct(w.mean(),0,False)}</td>{cell(y.ret.mean(),2)}{cell(y.ret.median(),2)}'
            f'{cell(y.ret[w].mean())}{cell(y.ret[~w].mean())}{cell(y.ret.max(),0)}{cell(y.ret.min(),0)}<td class="n">{num(y.days.mean(),1)}</td></tr>')
trtab = "".join(trow(f"{nm}, {md} grid", TR[(TR.start >= a) & (TR.start < b) & (TR["mode"] == md)])
                for nm, a, b in (("Tervezés 2021–24", "2021", "2025"), ("Forward 2025–26", "2025", "2027"), ("Ebből 2026 H2", "2026-07", "2027")) for md in ("long", "short"))
def lrow(r): return (f'<tr><td>{r.sym}</td><td>{r["mode"]}</td><td class="n">{r.start:%Y-%m-%d}</td><td class="n">{num(r.days,1)}</td>'
                     f'<td class="n">{r.p0:.4g}</td><td class="n">{r.p1:.4g}</td>{cell(r.ret)}</tr>')
best = "".join(lrow(r) for _, r in TR.sort_values("ret", ascending=False).head(6).iterrows())
worst = "".join(lrow(r) for _, r in TR.sort_values("ret").head(6).iterrows())
LH = '<thead><tr><th>Coin</th><th>Irány</th><th class="n">Indulás</th><th class="n">Nap</th><th class="n">Induló ár</th><th class="n">Záró ár</th><th class="n">Eredmény</th></tr></thead>'
TRADES = f"""<h3>Vannak-e nyerő trade-ek? Egy indított grid = egy trade</h3>
<p>Igen, de kisebbségben. A trendirányú grid {len(TR)} indításából {pct((TR.ret>0).mean(),0,False)} zárt nyereséggel. A stratégia nem a találati arányból él: az átlagos nyerő grid nagyjából kétszer akkora, mint az átlagos vesztő. Az eredmény a grid saját tőkéjére vetítve, díjakkal és fundinggal.</p>
<div class="tw"><table><thead><tr><th>Időszak, irány</th><th class="n">Grid</th><th class="n">Nyerő arány</th><th class="n">Átlag</th><th class="n">Medián</th><th class="n">Átlagos nyerő</th><th class="n">Átlagos vesztő</th><th class="n">Legjobb</th><th class="n">Legrosszabb</th><th class="n">Átl. nap</th></tr></thead><tbody>{trtab}</tbody></table></div>
<p>A legrosszabb esetek short gridek, amelyeket egy hirtelen emelkedés a sáv tetején túl stopolt ki: ilyenkor a grid tőkéjének 40–47%-a vész el egyetlen trade-en. Ez a short grid alapkockázata, és egy medvepiaci visszapattanásnál most is fennáll.</p>
<div class="tw"><table>{LH}<tbody><tr><th colspan="7">A hat legjobb</th></tr>{best}<tr><th colspan="7">A hat legrosszabb</th></tr>{worst}</tbody></table></div>
"""

CHART = {"eq": D["eq"], "regime": D["regime_grid"]}
html = f'''<!DOCTYPE html>
<html lang="hu"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Kripto stratégiák és grid botok – 2. kör riport</title>
<meta name="claude:search" content="Magyar nyelvű kutatási riport kripto kereskedési stratégiák és grid botok backtestjéről és forward tesztjéről. Táblázatok és vonaldiagramok mutatják a long, short és semleges grid botok, trendkövető és piacsemleges stratégiák, valamint portfóliók hozamát és visszaesését, ajánlással a következő időszakra.">
<style>
:root{{--bg:#f9f9f9;--s:#fff;--t:#191919;--t2:#666;--grid:#e7e7e7;--ax:#c2c2c2;--c1:#257de0;--c2:#f47230;--c3:#00b894;--c4:#f2a600;--c5:#ee7fac;--pos:#006c10;--neg:#c22f30;--bd:#e3e3e3}}
@media (prefers-color-scheme:dark){{:root{{--bg:#0b0b0b;--s:#191919;--t:#efefef;--t2:#9c9c9c;--grid:#303030;--ax:#474747;--c1:#338ced;--c2:#e76624;--c3:#00a888;--c4:#d28e05;--c5:#e24d8b;--pos:#53c556;--neg:#eb6263;--bd:#2c2c2c}}}}
*{{box-sizing:border-box}}body{{margin:0;background:var(--bg);color:var(--t);font:15px/1.55 system-ui,-apple-system,"Segoe UI",sans-serif}}
main{{max-width:1080px;margin:0 auto;padding:28px 18px 80px}}h1{{font-size:28px;line-height:1.2;margin:0 0 6px;text-wrap:balance}}
h2{{font-size:20px;margin:44px 0 10px;padding-top:14px;border-top:1px solid var(--bd)}}h3{{font-size:16px;margin:24px 0 6px}}
p,li{{max-width:76ch}}.sub{{color:var(--t2)}}.d{{color:var(--t2);font-size:12.5px;line-height:1.4;font-weight:400}}
.card{{background:var(--s);border:1px solid var(--bd);border-radius:10px;padding:16px 18px;margin:14px 0}}
.tiles{{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:10px;margin:14px 0}}
.tile{{background:var(--s);border:1px solid var(--bd);border-radius:10px;padding:12px 14px}}.tile b{{display:block;font-size:22px;font-variant-numeric:tabular-nums}}.tile span{{color:var(--t2);font-size:12.5px}}
.tw{{overflow-x:auto;background:var(--s);border:1px solid var(--bd);border-radius:10px;margin:12px 0}}
table{{border-collapse:collapse;width:100%;font-size:13.5px}}th,td{{padding:7px 10px;text-align:left;border-bottom:1px solid var(--bd);vertical-align:top}}
th{{font-weight:600;color:var(--t2);font-size:12px;white-space:nowrap}}th.g{{text-align:center;border-left:1px solid var(--bd)}}tr:last-child td{{border-bottom:0}}tbody td:first-child{{min-width:230px}}
.n{{text-align:right;font-variant-numeric:tabular-nums;white-space:nowrap}}.pos{{color:var(--pos)}}.neg{{color:var(--neg)}}
.b{{display:inline-block;padding:2px 8px;border-radius:99px;font-size:12px;font-weight:600;white-space:nowrap;border:1px solid}}
.b-ok{{color:var(--pos);border-color:var(--pos)}}.b-warn{{color:var(--t);border-color:var(--c4)}}.b-stop{{color:var(--neg);border-color:var(--neg)}}.b-mut{{color:var(--t2);border-color:var(--ax)}}
.b-ok::before{{content:"✓ "}}.b-stop::before{{content:"✕ "}}.b-warn::before{{content:"◔ "}}
.lg{{display:flex;flex-wrap:wrap;gap:6px 16px;font-size:13px;color:var(--t2);margin:6px 0}}.lg i{{display:inline-block;width:14px;height:3px;border-radius:2px;margin-right:6px;vertical-align:middle}}
.ch{{position:relative}}svg{{display:block;width:100%;height:auto;overflow:visible}}svg text{{fill:var(--t2);font-size:11px}}
.tip{{position:absolute;pointer-events:none;background:var(--s);border:1px solid var(--bd);border-radius:8px;padding:8px 10px;font-size:12.5px;box-shadow:0 4px 14px rgba(0,0,0,.15);display:none;white-space:nowrap;z-index:2}}
.tip i{{display:inline-block;width:8px;height:8px;border-radius:50%;margin-right:6px}}
.key{{border-left:3px solid var(--c1);padding-left:14px}}code{{font-size:13px}}
</style></head><body><main>
<h1>Kripto stratégiák és grid botok: 2. kutatási kör</h1>
<p class="sub">Adat: Binance USDT perpek, 2021-01-01 – {cur["date"]}. Készült: 2026-12-09. Ez kutatási riport, nem befektetési tanács.</p>

<div class="card key">
<h3 style="margin-top:0">A lényeg</h3>
<ul>
<li><b>Olyan stratégiát, amely egyedül megbízhatóan nyer, ez a kör sem talált.</b> A közel 70 változatból csak néhány lett pozitív a tervezési és a forward időszakban is; a két használható jelölt a top-30 coin long+short trendkövetése és a trendirányba állított grid. Egyiknél sem zárja ki a bizonytalansági sáv a nullát.</li>
<li><b>A grid bot önmagában nem ad előnyt.</b> Oldalazó hónapban havi +1–1,5%-ot hoz, a ±25%-nál nagyobb mozgású hónapokban ennek a többszörösét elveszíti. A long grid hígított vétel, a short grid hígított short; az eredményt az irány dönti el.</li>
<li><b>A „minden lent van, indítsunk long gridet” szabály a forward időszakban évi −13…−23%-ot hozott</b>, pedig 2021–24-ben nyerő volt. Most nem ajánlom.</li>
<li><b>Jelenleg mind a 18 vizsgált coin short-grid jelzésen áll.</b> A trendirányú grid tehát most short gridet futtatna; 1x-en 25–33%, 2x-en 45–56% visszaeséssel kell számolni, 3x-től likvidációk jönnek.</li>
<li><b>A diverzifikálás valóban segít, de szerényen.</b> A carry + trendkövetés + trend-grid keverék (P2) mindkét időszakban évi kb. +11%-ot adott 15–23% visszaeséssel. Ezek az elemek viszont utólag, mindkét időszak ismeretében kerültek egymás mellé, ezért papírteszt kell, mielőtt pénz megy rá.</li>
</ul></div>

<h2>1. Hol tart most a piac</h2>
<div class="tiles">
<div class="tile"><b>{cur["btc"]:,.0f}</b><span>BTC ár ({cur["date"]})</span></div>
<div class="tile"><b class="neg">{pct(cur["btc"]/cur["sma200"]-1,0)}</b><span>BTC a 200 napos átlaghoz ({cur["sma200"]:,.0f}) képest</span></div>
<div class="tile"><b class="neg">{pct(cur["btc_from_ath"],0)}</b><span>BTC a csúcstól</span></div>
<div class="tile"><b class="neg">{pct(cur["btc_r30"],0)}</b><span>BTC 30 nap alatt</span></div>
<div class="tile"><b>{pct(cur["above50"],0,False)}</b><span>a top-30 coinból az 50 napos átlag felett</span></div>
<div class="tile"><b class="neg">{pct(cur["med_r90"],0)}</b><span>top-30 medián hozam, 90 nap</span></div>
<div class="tile"><b>{pct(cur["btc_vol30"],0,False)}</b><span>BTC évesített volatilitás (30 nap)</span></div>
<div class="tile"><b>{pct(cur["fund30"],1,False)}</b><span>BTC funding évesítve (30 nap)</span></div>
</div>
<p>Mély, gyorsuló medvepiac: a BTC egy hónap alatt 37%-ot esett, a volatilitás magas, a funding alacsony. Ez három dolgot jelent a botokra nézve. A carry most keveset hoz (évi 2–4%). A semleges és a long grid számára ez a legrosszabb környezet, mert az ár kifut a sávból. A short irányú stratégiák az elmúlt fél évben jól teljesítettek, de egy medvepiaci visszapattanás (jellemzően +30–60% néhány hét alatt) pont őket üti meg a legjobban.</p>

<h2>2. Módszer röviden</h2>
<ul>
<li><b>Adat:</b> {D["n_sym"]} Binance USDT perp órás gyertyái és fundingja, a megszűnt coinokkal együtt, így nincs túlélési torzítás. A gridekhez 18 coin 5 perces gyertyái. A 2025 közepe óta listázott {D["n_nc"]} tokenizált részvény-, ETF- és nyersanyag-perpet kiszűrtem az univerzumból.</li>
<li><b>Két időszak:</b> a paramétereket csak a 2021–2024-es tervezési időszakon választottam; a 2025-01 – 2026-12-07 időszak a forward teszt.</li>
<li><b>Költségek:</b> taker 0,055%, maker 0,02%, forgalomfüggő csúszás (0,01–0,25% oldalanként), tényleges funding. A jel a gyertya zárásakor ismert, a kötés a következő nyitón történik.</li>
<li><b>Bizonytalanság:</b> heti blokkos bootstrap, 90%-os konfidenciaintervallum az évesített átlaghozamra.</li>
</ul>
<div class="card"><b>Korlátok, amiket tudni kell.</b> A forward időszak nem érintetlen: a korábbi körök a 2025-12 – 2026-11 holdoutot már felhasználták, és a piac alakulását ismerve terveztem. A Bybit API ebből a környezetből nem érhető el, ezért Binance adaton teszteltem; a díjszintek a Bybit VIP 0 szerintiek. A limit megbízás a szint érintésekor teljesen teljesül (nincs sorban állás, részteljesülés). A carry itt csak funding alapú közelítés; a pontos szám a korábbi C1 körből: forward 4,6%/év.</div>

<h2>3. Hogyan számoltak a korábbi grid repók</h2>
<p>A <code>gridbot-trader</code> és a <code>grid-signal-platform</code> repóban hat külön szimulátor van. A közös mechanika:</p>
<ul>
<li><b>Szintek:</b> számtani <code>L + i·(U−L)/n</code> vagy mértani <code>L·(U/L)^(i/n)</code>. Az i. rés az i. szinten vesz és az i+1. szinten ad el (shortnál fordítva).</li>
<li><b>Induló pozíció:</b> long gridnél az ár feletti összes szint fedezetét induláskor piaci áron megveszi, shortnál az ár alattiakat eladja. A „semleges” ott mindig egy long és egy független short létra együtt.</li>
<li><b>Méret:</b> a Pionex-motor rácsonként azonos dollárértéket használ (<code>tőke × áttét / n</code>), a papírmotor azonos darabszámot.</li>
<li><b>Sáv:</b> a papírmotor aszimmetrikus, ATR-alapú (long: 1,2 ATR lefelé, 0,2 ATR felfelé, stop további 0,8 ATR-rel lejjebb). Rezsimszűrő: Kaufman-féle hatékonysági arány 4 órás gyertyán; grid csak „CHOP” állapotban.</li>
<li><b>Díjak:</b> Pionex maker 0,02% / taker 0,05%; a papírmotor minden kötésre taker 0,05% + csúszás + spread. Funding 8 óránként.</li>
</ul>
<h3>Amit a repók saját eredményei mutatnak</h3>
<div class="tw"><table><thead><tr><th>Teszt</th><th>Eredmény</th></tr></thead><tbody>
<tr><td>Pionex ETH futures grid, 844 futás (2026-10)</td><td>A két fő 2026-os ablakban egyetlen változat sem volt nettó nyereséges. 2x: −5,1…+2,3%; 5x: −13,7…+7,4%.</td></tr>
<tr><td>Alap 15x-ös beállítás (60 rács, −6,7% / +4,0% sáv)</td><td>Kimutatott rácsprofit <b class="pos">+322 USD</b>, tényleges záró vagyon 1000-ből <b class="neg">547 USD (−45%)</b>; a bot likvidálódott.</td></tr>
<tr><td>„Strategy B” dupla grid ETH-n, walk-forward 2024-02 – 2026-02</td><td>Forward Sharpe −0,89 … +0,85 hat változatban; a díjak évi 8–16%-ot vittek el; a saját jegyzet szerint „ne élesítsd”.</td></tr>
<tr><td>Papírkereskedés 10 coinon 2026 júliusától, 10 000 USD</td><td>177 lezárt grid: bruttó +69 USD, díj és funding −402 USD, <b class="neg">nettó −333 USD</b>. Mind a 10 coin negatív. A ciklusok nyertek, a kényszerzárások (stop, struktúratörés) többet vittek el.</td></tr>
</tbody></table></div>
<p><b>A fő csapda: a rácsprofit nem az eredmény.</b> A platformok által mutatott rácsprofit csak a lezárt vétel–eladás párokat számolja; kimarad belőle a bent ragadt készlet vesztesége, a funding és a likvidáció. A saját szimulátorom ezért mindig a teljes, piaci áron értékelt tőkét méri, a rácsprofitot csak mellette mutatja. További optimista feltevések a repókban: a záró érték kilépési díj nélkül számol, a Pionex-motorban nincs csúszás, a fenntartó margó fix 0,5%.</p>

<h2>4. Grid botok: mit mutat a saját teszt</h2>
<h3>Mikor keres és mikor veszít egy grid</h3>
<p>Coin-hónapok a coin saját havi árváltozása szerint csoportosítva, a mindig-bekapcsolt grid átlagos havi eredményével (±35% sáv, 2% rácsköz, 1x, 2021–2026). Utólagos besorolás, csak leírásként.</p>
<div class="card"><div class="lg"><span><i style="background:var(--c1)"></i>Long grid</span><span><i style="background:var(--c2)"></i>Short grid</span><span><i style="background:var(--c3)"></i>Semleges grid</span></div><div class="ch" id="bar"></div></div>
<p>A semleges grid csak a ±10%-os hónapokban nyer, és ott is keveset. Hogy a következő hónap ilyen lesz-e, azt az oldalazás-szűrő (hatékonysági arány) nem jelezte előre: a szűrt semleges grid mindkét időszakban veszteséges maradt.</p>

<h3>Grid-szabályok eredménye</h3>
<p>18 coin egyenlő súlyú portfóliója, 1x. Sáv ±35%, 2% rácsköz, stop a sáv szélén túl 10%-kal, legfeljebb 30 nap, utána újranyitás; kapus változatnál a grid zár, ha a jel megfordul.</p>
<div class="tw"><table>{HEAD}<tbody>{grid}</tbody></table></div>
<p>A paraméter-sweepből (15 coin, 243 beállítás módonként, csak 2021–24): a szélesebb sáv és a nagyobb rácsköz minden módban jobb volt, mert kevesebb a díj és ritkább a kifutás; a szűk, sűrű grid (±10%, 0,5%) a legrosszabb. A mindig-short gridnek egyetlen nyereséges beállítása sem volt, a semlegesnek 1%-a.</p>
<p><b>A grid hozzáadott értéke kicsi.</b> A trendirányú grid Sharpe-mutatója {num(T["G_TREND_LS_wide"]["IS"]["sharpe"])} / {num(T["G_TREND_LS_wide"]["OOS"]["sharpe"])} (tervezés / forward), ugyanez az irány grid nélkül {num(T["X_trend_ls_plain"]["IS"]["sharpe"])} / {num(T["X_trend_ls_plain"]["OOS"]["sharpe"])}. A grid tehát nagyjából ugyanazt adja, mint a sima trendpozíció; az előnye legfeljebb annyi, hogy a platform automatikusan kezeli.</p>

<h3>Rácsprofit és valós eredmény coinonként (trendirányú grid, 1x, teljes időszak)</h3>
<div class="tw"><table><thead><tr><th>Coin</th><th class="n">Indított grid</th><th class="n">Stop</th><th class="n">Kötés</th><th class="n">Kimutatott rácsprofit</th><th class="n">Díj + funding</th><th class="n">Valós összeredmény</th><th class="n">Forward hozam/év</th></tr></thead><tbody>{coinrows}</tbody></table></div>
<p>A rácsprofit minden coinon nagy pozitív szám, a valós eredmény a coinok felén negatív. Az összeredményt néhány coin (AVAX, SUI, PEPE) húzza fel; ez gyenge szélesség.</p>

{TRADES}
<h3>Tőkeáttétel (trendirányú grid, 18 coin)</h3>
<div class="tw"><table><thead><tr><th>Áttét</th><th class="n">Hozam/év 2021–24</th><th class="n">Max. visszaesés</th><th class="n">Hozam/év forward</th><th class="n">Max. visszaesés</th><th class="n">Likvidált grid</th></tr></thead><tbody>{levrows}</tbody></table></div>
<p>Az áttét a visszaesést arányosan növeli, a hozamot nem. 3x-től megjelennek a likvidációk, 5x-nél mindkét időszak veszteséges. A korábban kért 10x ezen a stratégián nem életképes.</p>

<h2>5. Nem-grid stratégiák</h2>
<p>Napi gyertyán, a forgalom szerinti top-30 (funding-stratégiánál top-50) coinon, heti vagy napi újrasúlyozással.</p>
<div class="tw"><table>{HEAD}<tbody>{nongrid}{bench}</tbody></table></div>
<p>A legtanulságosabb sor a funding long-short: 2021–24-ben 1,32-es Sharpe, a forwardban negatív. Ugyanez történt az alacsony volatilitás faktorral és a long trendkövetéssel. Ezért nem elég a múltbeli jó szám.</p>

<h2>6. Portfóliók</h2>
<p>Rögzített súlyok, napi újrasúlyozás, optimalizálás nélkül. A P5 azt mutatja, mi lett volna, ha 2024 végén családonként a legjobb múltbeli stratégiát választjuk.</p>
<div class="tw"><table>{HEAD}<tbody>{ports}</tbody></table></div>
<div class="card"><div class="lg" id="lg1"></div><div class="ch" id="eq1"></div><p class="d">Tőkegörbe, 2021-01-01 = 1, heti adatok. A függőleges vonal a forward időszak kezdete (2025-01-01).</p></div>
<h3>Éves hozamok</h3>
<div class="tw"><table><thead><tr><th>Stratégia</th>{"".join(f'<th class="n">{y}</th>' for y in yrs)}</tr></thead><tbody>{yrtab}</tbody></table></div>
<p>2026 a december 7-ig tartó töredékév. A trendkövetés hozama egyenetlen: 2021 és 2026 adja a nagy részét, 2022 és 2024 veszteséges.</p>

<h2>7. Ajánlás a következő időszakra</h2>
<div class="tw"><table><thead><tr><th>Bot</th><th>Mit tegyél vele</th><th>Beállítás a teszthez</th></tr></thead><tbody>
<tr><td><b>BTC carry</b> {OK}</td><td>Marad a papírteszt alapja; medvepiacon évi 2–4%-ot várj tőle.</td><td>A meglévő PLAN_P1 „C” modul változatlanul.</td></tr>
<tr><td><b>Trendirányú grid</b> {OK}</td><td>Új árnyékmodul a papírtesztben. Jelenleg {nshort} coinon short, {nlong} coinon long jelzés.</td><td>Coinonként: sáv ±35% az indulóárhoz, 2% mértani rácsköz (kb. 30 rács), stop a sáv szélén túl 10%-kal, legfeljebb 30 nap, zárás ha a coin visszakerül a 100 napos átlag fölé vagy a 30 napos hozam pozitív. 1x; legfeljebb 2x.</td></tr>
<tr><td><b>Trendkövetés long+short</b> {OK}</td><td>Új árnyékmodul. Ez a „nagyobb visszaesés, nagyobb nyereség” jelölt: 37–61% visszaesés 1x-en, ezért fél mérettel induljon.</td><td>Top-30 coin, a 20/60/120 napos hozam előjelének átlaga, volatilitással skálázva, napi újrasúlyozás.</td></tr>
<tr><td><b>Új listázások shortja</b> {WATCH}</td><td>Csak megfigyelésre; a 2026 H2-es jó eredmény részben a gyenge piac.</td><td>A listázás utáni 7–30. nap, coinonként legfeljebb 10%, BTC longgal fedezve.</td></tr>
<tr><td><b>Semleges grid, arány-grid, szűk grid</b> {STOP}</td><td>Ne indítsd, se most, se oldalazásra várva.</td><td>–</td></tr>
<tr><td><b>Long grid „mélyponton”</b> {STOP}</td><td>Most ne. Long grid csak akkor, ha a coin a 100 napos átlag fölé kerül és a 30 napos hozam pozitív (ezt a trendirányú grid magától megteszi).</td><td>–</td></tr>
<tr><td><b>3x feletti áttét bármelyik griden</b> {STOP}</td><td>Likvidációs kockázat miatt ne.</td><td>–</td></tr>
</tbody></table></div>
<p><b>Rezsimváltás:</b> előre rögzített rezsimkapcsolót nem javaslok. A BTC 200 napos átlaga szerinti medve/bika bontásban egyik stratégia sem viselkedett következetesen a két időszakban, és a korábbi P1 backteszt is azt mutatta, hogy a kapcsolás nem ad hozzá. A trendirányú grid és a trendkövetés coinonként magától vált irányt.</p>

<h2>8. Következő lépések</h2>
<ol>
<li><b>A két új modul felvétele a 2026-12-14-én induló papírtesztbe</b> árnyékként (trendirányú grid, trendkövetés long+short), saját 1000 USDT-s könyvvel, a meglévő megállási szabályokkal. Ez a te döntésed, mert a jóváhagyott tervet módosítja.</li>
<li><b>A trendirányú grid ellenőrzése Bybit adaton</b> a Maceden (ott elérhető az API), perc- vagy tick-szintű teljesüléssel: a 5 perces gyertyán az érintés = teljesülés feltevés optimista.</li>
<li><b>Véletlen-belépős kontroll</b> a két jelöltre, ahogy a korábbi körökben: azonos irányú és tartási idejű véletlen pozíciókhoz képest ad-e többletet a jel.</li>
<li><b>A tényleges Bybit díjszint ellenőrzése</b>; ez a korábbi körök óta nyitott, és a grid eredményét közvetlenül érinti.</li>
<li><b>Kis élő carry-próba terve (PLAN_C2)</b>: kétszer felmerült, még nincs megírva.</li>
<li>Ha új ötlet kell, az ár-alapú jelek helyett más adatforrás (on-chain, tőzsdék közti eltérés, nyitott kötésállomány) ígéretesebb, mert az ár-alapú családok nagy részét már kimerítettük.</li>
</ol>
<p class="sub">Kód: <code>research/r2/</code> a <code>claude/stoic-archimedes-dvflgh</code> ágon. Újrafuttatás: <code>fetch_bn.py → lib.py → g1_sweep.py → g2_gates.py → g3_ratio.py → s1_strats.py → p1_regime.py → p2_final.py → make_report.py</code>.</p>
</main>
<script>
const DATA={json.dumps(CHART, ensure_ascii=False)};
const css=n=>getComputedStyle(document.documentElement).getPropertyValue(n).trim();
const hu=(v,d=1)=>(v>0?"+":"")+(v*100).toFixed(d).replace(".",",")+"%";
function line(el,lg,series){{
  const W=1000,H=420,m={{l:44,r:150,t:12,b:26}},t=DATA.eq.t,n=t.length;
  const ys=series.flatMap(s=>DATA.eq.s[s.k]);const lo=Math.log(Math.min(...ys)*0.95),hi=Math.log(Math.max(...ys)*1.05);
  const x=i=>m.l+(W-m.l-m.r)*i/(n-1),y=v=>m.t+(H-m.t-m.b)*(1-(Math.log(v)-lo)/(hi-lo));
  let s=`<svg viewBox="0 0 ${{W}} ${{H}}" role="img" aria-label="Tőkegörbék">`;
  for(const g of [0.5,1,1.5,2,3,4,6]) if(Math.log(g)>lo&&Math.log(g)<hi) s+=`<line x1="${{m.l}}" x2="${{W-m.r}}" y1="${{y(g)}}" y2="${{y(g)}}" stroke="var(--grid)"/><text x="${{m.l-6}}" y="${{y(g)+4}}" text-anchor="end">${{String(g).replace(".",",")}}</text>`;
  let last="";t.forEach((d,i)=>{{const yr=d.slice(0,4);if(yr!==last&&d.slice(5,7)==="01"){{last=yr;s+=`<text x="${{x(i)}}" y="${{H-6}}" text-anchor="middle">${{yr}}</text>`}}}});
  const oi=t.findIndex(d=>d>="2025-01-01");s+=`<line x1="${{x(oi)}}" x2="${{x(oi)}}" y1="${{m.t}}" y2="${{H-m.b}}" stroke="var(--ax)" stroke-dasharray="4 4"/><text x="${{x(oi)+6}}" y="${{m.t+10}}">forward →</text>`;
  const ends=series.map(se=>({{se,y:y(DATA.eq.s[se.k][n-1])}})).sort((a,b)=>a.y-b.y);for(let i=1;i<ends.length;i++) if(ends[i].y-ends[i-1].y<13) ends[i].y=ends[i-1].y+13;
  series.forEach(se=>{{s+=`<path d="${{DATA.eq.s[se.k].map((v,i)=>(i?"L":"M")+x(i).toFixed(1)+" "+y(v).toFixed(1)).join("")}}" fill="none" stroke="${{se.c}}" stroke-width="2" stroke-linejoin="round" ${{se.dash?'stroke-dasharray="5 4"':""}}/>`}});
  ends.forEach(e=>{{s+=`<text x="${{W-m.r+8}}" y="${{e.y+4}}" style="fill:var(--t)">${{e.se.n}}</text>`}});
  s+=`<line id="xh" y1="${{m.t}}" y2="${{H-m.b}}" stroke="var(--ax)" style="display:none"/><rect x="${{m.l}}" y="${{m.t}}" width="${{W-m.l-m.r}}" height="${{H-m.t-m.b}}" fill="transparent"/></svg><div class="tip"></div>`;
  el.innerHTML=s;lg.innerHTML=series.map(se=>`<span><i style="background:${{se.c}}"></i>${{se.n}}</span>`).join("");
  const svg=el.querySelector("svg"),tip=el.querySelector(".tip"),xh=el.querySelector("#xh");
  svg.addEventListener("pointermove",ev=>{{const r=svg.getBoundingClientRect(),px=(ev.clientX-r.left)/r.width*W;let i=Math.round((px-m.l)/(W-m.l-m.r)*(n-1));if(i<0||i>=n){{tip.style.display="none";xh.style.display="none";return}}
    xh.setAttribute("x1",x(i));xh.setAttribute("x2",x(i));xh.style.display="";
    tip.innerHTML=`<b>${{t[i]}}</b><br>`+series.map(se=>`<i style="background:${{se.c}}"></i>${{se.n}}: <b>${{DATA.eq.s[se.k][i].toFixed(2).replace(".",",")}}</b>`).join("<br>");
    tip.style.display="block";const left=(ev.clientX-r.left)+14;tip.style.left=Math.min(left,r.width-tip.offsetWidth-4)+"px";tip.style.top="8px"}});
  svg.addEventListener("pointerleave",()=>{{tip.style.display="none";xh.style.display="none"}});
}}
function bars(el){{
  const cats=["<-25%","-25..-10%","-10..+10%","+10..+25%",">+25%"],lab=["−25% alatt","−25 … −10%","−10 … +10%","+10 … +25%","+25% felett"];
  const ser=[["ALWAYS_LONG|wide","Long grid","var(--c1)"],["ALWAYS_SHORT|wide","Short grid","var(--c2)"],["ALWAYS_NEUT|wide","Semleges grid","var(--c3)"]];
  const W=1000,H=340,m={{l:48,r:10,t:18,b:44}},lo=-0.36,hi=0.22,y=v=>m.t+(H-m.t-m.b)*(1-(v-lo)/(hi-lo)),bw=(W-m.l-m.r)/cats.length;
  let s=`<svg viewBox="0 0 ${{W}} ${{H}}" role="img" aria-label="Grid havi eredmény a coin havi mozgása szerint">`;
  for(const g of [-0.3,-0.2,-0.1,0,0.1,0.2]) s+=`<line x1="${{m.l}}" x2="${{W-m.r}}" y1="${{y(g)}}" y2="${{y(g)}}" stroke="${{g===0?"var(--ax)":"var(--grid)"}}"/><text x="${{m.l-6}}" y="${{y(g)+4}}" text-anchor="end">${{hu(g,0)}}</text>`;
  cats.forEach((c,ci)=>{{s+=`<text x="${{m.l+bw*(ci+.5)}}" y="${{H-22}}" text-anchor="middle">${{lab[ci]}}</text>`;
    ser.forEach((se,si)=>{{const v=DATA.regime[se[0]][c],w=bw*0.22,x0=m.l+bw*ci+bw*0.14+si*(w+3),y0=Math.min(y(0),y(v)),h=Math.abs(y(v)-y(0));
      s+=`<rect class="bar" data-t="${{lab[ci]}} · ${{se[1]}}: ${{hu(v)}} / hó" x="${{x0}}" y="${{y0}}" width="${{w}}" height="${{h}}" rx="3" fill="${{se[2]}}"/><text x="${{x0+w/2}}" y="${{v>=0?y0-4:y0+h+12}}" text-anchor="middle" style="fill:var(--t)">${{hu(v)}}</text>`}})}});
  s+=`<text x="${{(W+m.l)/2}}" y="${{H-4}}" text-anchor="middle">a coin havi árváltozása</text></svg><div class="tip"></div>`;el.innerHTML=s;
  const tip=el.querySelector(".tip");el.querySelectorAll(".bar").forEach(b=>{{b.addEventListener("pointermove",ev=>{{const r=el.getBoundingClientRect();tip.textContent=b.dataset.t;tip.style.display="block";tip.style.left=Math.min(ev.clientX-r.left+12,r.width-tip.offsetWidth-4)+"px";tip.style.top=(ev.clientY-r.top-34)+"px"}});b.addEventListener("pointerleave",()=>tip.style.display="none")}});
}}
function draw(){{const P=Object.keys(DATA.eq.s).filter(k=>/^P[1-4] /.test(k));
  line(document.getElementById("eq1"),document.getElementById("lg1"),[...P.map((k,i)=>({{k,n:k.split(" (")[0],c:css("--c"+(i+1))}})),{{k:"X_btc_hold",n:"BTC tartás",c:css("--t2"),dash:1}}]);bars(document.getElementById("bar"))}}
draw();matchMedia("(prefers-color-scheme:dark)").addEventListener("change",draw);
</script></body></html>'''
out = ROOT / "reports" / "20_r2_riport.html"; out.write_text(html); print(out, len(html))
