# liq-scalper

Kutatási repó: megfogható-e kis számlán, limit megbízásokkal a likvidációs
flush utáni mozgás és néhány order book minta a Bybit BTCUSDT / SOLUSDT perpeken.

A végeredmény mintánként egy döntés: **tovább / megáll / bizonytalan**
(szabályok: `DECISION_RULES.md`, az adatok megnézése előtt rögzítve).

## Felépítés

- `scripts/fetch.py` – adatletöltő (csak stdlib, a saját gépen fut)
- `research/` – eseményvizsgálat és backtest kód
- `reports/` – eredmények
- `data/` – letöltött nyers adat (nincs verziókezelve)

## Adatletöltés

```bash
python3 scripts/fetch.py probe        # mintafájlok, pár másodperc
python3 scripts/fetch.py download --types liquidations,trades --start 2025-06-28 --end 2026-12-05
```

API kulcs nélkül 60 fájl/perc a korlát. Ingyenes CryptoHFTData fiókkal
(`export CHD_API_KEY=...`) a letöltés 8 szálon fut.

## Két ág

- **A – likvidációs flush:** fade vagy continuation a likvidációs hullám után.
- **B – order book:** tartó fal, visszavont fal, könyv-egyensúlytalanság, felszívás.
