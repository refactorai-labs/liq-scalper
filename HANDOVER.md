# Átadó – liq-scalper (2026-12-06)

Ez a fájl a Claude Code munkamenet belépési pontja. Olvasd el ezt, a `README.md`-t
és a `DECISION_RULES.md`-t, utána az „Első feladat" résznél kezdj.

## Cél

Eldönteni, van-e a Bybit BTCUSDT / SOLUSDT perpeken olyan ismétlődő minta, amely
kis számlán (500–2000 USDT), limit belépővel, előre rögzített SL/TP szintekkel,
díjak és csúszás után is megfogható. Nem kell hozzá nagy kaszkád: a kisebb,
gyakori események is számítanak. Mintánként egy döntés születik:
**tovább / megáll / bizonytalan**. A „megáll" érvényes eredmény.

Ebben a körben nincs bot, recorder, éles vagy paper kereskedés. Azok csak
„tovább" döntés után jönnek.

## Két ág

**A – likvidációs flush.** Likvidációs hullám + ár a VWMA-sávon kívül. Kérdés:
fade vagy continuation, és ad-e többletet a likvidáció egy ugyanakkora,
likvidáció nélküli kilengéshez képest.

**B – order book, négy előre rögzített hipotézis** (újat csak Sandor jóváhagyásával):
1. Tartó fal: nagy, tartósan kint lévő megbízásnál megfordul-e az ár.
2. Visszavont fal (spoof): a fal eltűnik, amikor az ár közelít; merre megy utána.
3. Könyv-egyensúlytalanság: a legjobb szintek aránya jelzi-e a következő perceket.
4. Felszívás: erős piaci forgalom üt egy szintet, de az ár nem mozdul.

## Rögzített döntések

- Coinok: BTCUSDT és SOLUSDT. ETH később.
- Nyelv: Python a kutatáshoz és a backtesthez. A későbbi recorder TypeScript.
- Számlák: 500 / 1000 / 2000 USDT ugyanazzal a szabállyal, a fő eredmény az 1000-es.
- Méretezés két változatban: (a) 0,5% kockázat kereskedésenként, a 10x csak margó;
  (b) teljes 10x kitettség, összehasonlításként. Sandor 10x-et szeretne használni;
  a riport mutassa meg a két változat visszaesését egymás mellett.
- Tanuló: 2025-06-28 – 2026-06-30. Teszt: 2026-07-01-től, egyszer fut.
- A `DECISION_RULES.md` nem módosul csendben. Ha változtatni kell, dátummal és
  indoklással kerül bele, és Sandor tud róla.

## Amit a próbaletöltés igazolt (`data/probe/`, ellenőrző: `research/00_probe_check.py`)

Forrás: CryptoHFTData (CHD), óránkénti fájlok, 2025-06-28-tól. Kontroll: Tardis
ingyenes minták (minden hónap első napja).

- **Formátum:** a `.parquet` kiterjesztés működik, sima Parquet (nincs külső zstd).
  Időbélyegek: `trade_time` és `event_time` ms, `received_time` ns. A Tardis µs.
- **A két forrás egyezik.** 2026-11-01 12:00–13:00 UTC: likvidációk BTC 32/32,
  SOL 70/70 sor azonos (idő, méret, ár, oldal); kötések darabszáma és forgalma azonos.
- **Oldaljelölés:** `SELL` = long pozíciót likvidáltak. A szalagon a párosított
  kötések taker eladások (BTC 26/26, SOL 44/45). A Tardis `sell` ugyanezt jelenti.
- **A likvidáció `price` mezője csődár, nem kötésár.** Long likvidációnál a tényleges
  kötés 27–55 bázisponttal fölötte volt (BTC medián 31, SOL 44). A csődár csak a
  méret (notional) becslésére jó, a hozam a kötésadatból számolandó.
- **Duplikátumok a korai időszakban.** SOL 2025-06-28: 30 sorból 10 egyedi
  (háromszorozva, csak a `received_time` tér el). 2025-10-10-én már csak 5 gyanús sor.
  Deduplikáló kulcs: `trade_time, side, quantity, price`. Meg kell nézni, mikor
  szűnik meg a többszörözés, és hogy a kulcs nem töröl-e valódi azonos kötéseket.
- **A kötések `trade_id` mezője a korai fájlokban használhatatlan** (2025-06-28 és
  2025-10-10: egyetlen érték az egész fájlban; 2026-11-01: egyedi). Korai
  időszakban id alapján nem lehet deduplikálni; a kötések duplikáltságát a Tardis
  hónapeleji mintáival kell ellenőrizni.
- **Hiányzó óra:** BTC likvidáció 2025-06-28 12h → 404, miközben SOL-ra van fájl.
  A Tardis szerint 2026-11-01-én BTC-n a 24 órából 20-ban volt likvidáció, tehát az
  üres óra normális. Ez még nincs igazolva: lásd az első feladatot.
- **Order book:** óránként egy snapshot (50 szint oldalanként), utána frissítések
  kb. 20 ms-onként, a mintában sorszámhézag nélkül. A lefedett mélység BTC-n a
  középártól kb. ±0,25%, SOL-on kb. ±0,8–1,2%. BTC-n tehát a távolabbi falak nem
  látszanak; a B1/B2 hipotézis ott csak a közeli falakra tesztelhető.
- **2025-10-10 21h:** BTC 3,79 M kötés, ár 101 046 – 115 073; likvidáció BTC 20 770
  sor (~785 M USD csődáron), SOL 18 143 sor (~285 M USD). Az adat megvan a kaszkádra.
- **Tőzsdei minimumok** (instruments-info, 2026-12-06): BTC tick 0,1, min. méret
  0,001, min. notional 5 USDT; SOL tick 0,01, min. méret 0,1, min. notional 5 USDT.
  BTC-n a legkisebb megbízás kb. 78 USDT, így az 500 USDT-s számlán is elhelyezhető.
- **Díjak** (Bybit súgó, VIP 0): maker 0,02%, taker 0,055%. Sandor ellenőrizze a
  saját „My Fee Rate" oldalán.

## Méretek

- Likvidáció + kötések, 2 coin, ~526 nap: kb. 50 000 fájl, becsülten 10–20 GB.
  API kulcs nélkül 60 fájl/perc (kb. 14 óra); ingyenes fiókkal 8 szálon megy.
- Order book: csendes órában BTC 6,2 MB, SOL 4,5 MB. 8 hét a két coinra kb.
  15 GB, mozgalmas időszakban több.

## Első feladat

1. **Letöltés:** `python3 scripts/fetch.py download --types liquidations,trades --start 2025-06-28 --end 2026-12-05`.
   Hosszú futás, háttérben indítsd. A hiányzó órák a `data/_meta/missing.csv`-be kerülnek.
2. **Hiányzó órák igazolása.** Töltsd le a Tardis hónapeleji likvidációs mintáit
   (`https://datasets.tardis.dev/v1/bybit/liquidations/YYYY/MM/01/{BTCUSDT|SOLUSDT}.csv.gz`),
   és vesd össze: ahol a CHD 404-et ad, ott a Tardisban is üres-e az óra. Nézd meg a
   CHD ismert hézagok oldalát is (`https://www.cryptohftdata.com/docs/data-gaps-and-corrections`).
   Fontos: a Tardis 2025-11-21-ig a régi, mintavételezett csatornát is rögzítette,
   ellenőrizd, melyik csatornából jön a CSV az adott hónapban.
3. **Tisztított réteg:** deduplikálás, típusok, egy Parquet-készlet naponként
   (`data/clean/`). Javaslat: DuckDB vagy Polars az óránkénti fájlok fölött.
4. **Adatminőségi riport** (`reports/01_data_quality.md`): lefedettség havonta,
   duplikátumarány időben, hiányzó órák besorolása (igazoltan üres / hézag / ismeretlen).
   **Kapu:** ha a hézagok aránya vagy a duplikáció bizonytalan, állj meg és szólj Sandornak.

## Utána, sorrendben

5. **A ág eseményvizsgálat.** 60 mp-es likvidációs notional a coin saját
   95–99. percentilise fölött (a percentilis csak a tanulóidőszakból), plusz
   abszolút USD-küszöb, plusz VWMA-sáv (5 perces, 5-ös periódus, 14 napos visszatekintés).
   Egy kaszkád egy esemény. Árpálya 1 / 5 / 15 / 30 percre, MAE/MFE. A hozammérés ott
   indul, ahol a jel ismert. Párosított kontroll és dózis–hatás. Alacsonyabb küszöbök
   is, mert a kis események is érdekesek. **Kapu:** ha a kontrollhoz mért többlet ≤ 0,
   a fade ág „megáll", és csak a continuation megy tovább.
6. **B ág** 6–8 hét order book adaton a tanulóidőszakból, a négy hipotézisre.
   Ami ígéretes, azt kiterjeszteni.
7. **Tick-backtest:** egy belépő limit, majd a 2–3 lépcsős létra azonos teljes
   stopkockázattal. Alap és pesszimista teljesülés. A nem teljesült jelzés 0-val számít.
8. **Érintetlen teszt** egyszer, majd `reports/` alá egyoldalas riport, a döntéssel az elején.

## Munkaszabályok

- A tesztidőszak (2026-07-01-től) kimeneteit a végső futásig ne nézd meg, se
  ábrán, se összesítésben. Küszöb, percentilis, sáv csak tanulóadatból.
- Kevés paraméter, durva rács. A szomszédos rácspontoknak is működniük kell.
- Minden riportban szerepeljen az eseményszám és a konfidenciaintervallum.
- A kapuknál állj meg és jelents, mielőtt továbbmész.
- Ha egy eredmény túl szép, először hibát keress (előretekintés, duplikált
  kötések, csődár használata hozamhoz).

## Állapotnapló

Minden kapunál és minden munkamenet végén írd ide dátummal: mi készült el, mi az
eredmény, mi a következő lépés. Új munkamenet innen folytatja.

- 2026-12-06: repó, letöltő, döntési szabályok és próbaadat-ellenőrzés kész.
  A CHD API kulcs a `.env`-ben van. Következik: az „Első feladat" 1. lépése.
- Nyitott: Sandor ellenőrzi a tényleges Bybit díjszintjét (a backtest előtt kell).

## Források

- CHD likvidációk: https://www.cryptohftdata.com/datasets/crypto-liquidation-data
- CHD order book: https://www.cryptohftdata.com/datasets/crypto-orderbook-data
- Tardis Bybit: https://docs.tardis.dev/historical-data-details/bybit
- Bybit díjak: https://www.bybit.com/en/help-center/article/Trading-Fee-Structure
- A kiinduló kutatási összefoglaló és a v0 spec Sandornál van (2026-12-06-i jegyzet).
