# Döntési szabályok (rögzítve 2026-12-06, az adatok megnézése előtt)

Minden mintára külön döntés születik. A szabályok utólag nem módosulnak;
ha mégis kell, a változás és az oka ide kerül dátummal.

## Időszakok

- Tanuló: 2025-06-28 – 2026-06-30. Paraméterválasztás csak itt.
- Teszt: 2026-07-01 – az adat vége. Egyszer fut, a végleges paraméterekkel.
- A paraméterválasztás megismétlődik 2025-10-10 és 10-11 nélkül is.

## Mérés

- Egység: független esemény (egy kaszkád = egy esemény).
- Hozam a tényleges kötésárakból, a jel ismertté válásának pillanatától.
- Kontroll: azonos irányú és méretű kilengés hasonló volatilitás mellett,
  a jel nélkül; mellette dózis–hatás a likvidáció nagysága szerint.
- Díjak: maker 0,02%, taker 0,055%. Stop taker díjjal, a stopszint utáni
  első kötésáron plusz 0,01% csúszással. Funding beszámítva.
- Teljesülés: alap = az ár áthalad a limiten; pesszimista = az áron túl a
  megbízásnál nagyobb forgalom kötődött.
- A nem teljesült jelzés 0 eredménnyel beleszámít a jelzésenkénti átlagba.
- Bizonytalanság: napok szerint csoportosított bootstrap, 10 000 minta, 90% CI.
- Számlák: 500 / 1000 / 2000 USDT, a fő eredmény az 1000-es.
  Méretezés: (a) 0,5% kockázat kereskedésenként, 10x csak margóként;
  (b) teljes 10x kitettség, összehasonlításként.

## Döntés

**TOVÁBB** – mind teljesül a tesztidőszakban, pesszimista teljesüléssel:
1. jelzésenkénti nettó várható érték > 0, a 90% CI alsó határa is > 0 (BTC+SOL együtt);
2. BTC-n és SOL-on külön is pozitív a pontbecslés;
3. legalább 60 jelzés összesen, coinonként legalább 20;
4. egyetlen nap sem adja a teljes nettó eredmény több mint 25%-át;
5. az eseményvizsgálatban a kontrollhoz mért többlet CI-je nem tartalmazza a nullát;
6. az október 10–11. nélküli paraméterválasztás ugyanarra a változatra vezet,
   vagy az ott nyerő változat is teljesíti az 1–4. pontot.

**MEGÁLL** – bármelyik:
- a tanulóidőszakban a legjobb durva rácspont nettó várható értéke ≤ 0 alap teljesülésnél;
- a kontrollhoz mért többlet pontbecslése ≤ 0;
- a tesztidőszak nettó pontbecslése ≤ 0.

**BIZONYTALAN** – minden más eset. Nincs kereskedés, további élő adatgyűjtés.
