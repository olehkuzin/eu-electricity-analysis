# Inventura zdrojů dat

Tento dokument je inventura stažených a zpracovaných dat: ENTSO-E
Transparency Platform, Open-Meteo, OTE (plyn) a Yahoo Finance (emisní
povolenka). U každého zdroje je popsané, co obsahuje, jak podrobná data
jsou, jak daleko do historie sahají, v jakém formátu jsou a jak se k nim
dostat. Všechny čtyři zdroje jsou zdarma, takže je u každého přiložený
i konkrétní skript, který data za dané období stáhne a uloží — je to přímo
notebook uvedený u zdroje.

## ENTSO-E Transparency Platform

**Obsah:** denní (day-ahead) ceny elektřiny, aFRR ceny (aktivační i
kapacitní), kontrahovaný objem kapacity a nabízený/aktivovaný výkon.

**Granularita:** ceny den dopředu jsou do dne dodávky 30. 9. 2025 hodinové
(v mřížce rozkopírované do čtyř čtvrthodin), od 1. 10. 2025, kdy evropský
denní trh přešel na 15minutovou MTU, jsou čtvrthodinové; `entsoe-py` vrací
obojí v nativním rozlišení. Ověřeno v `analysis/models_data.ipynb`:
do 30. 9. má každá hodina jednu hodnotu, od 1. 10. má 96 až 99 % hodin čtyři
různé hodnoty. aFRR veličiny jsou 15minutové po celé období. Vše je
v datasetu sjednocené na společnou 15minutovou mřížku.

**Historie:** k dispozici od vstupu jednotlivých zemí do PICASSO (ČR/AT/DE
22. 6. 2022), práce používá okno 2024–2025 (celé dva kalendářní roky).

**Formát a přístup:** REST API, vyžaduje registraci a API klíč zdarma.
Data se stahují přes knihovnu `entsoe-py`.

**Stahovací skript:** [`entsoe/spot_prices.ipynb`](entsoe/spot_prices.ipynb)
(day-ahead ceny) a [`entsoe/energy_balancing.ipynb`](entsoe/energy_balancing.ipynb)
(aFRR). Rozsah období se mění nastavením konstant na začátku notebooku.

**Pokrytí zemí:** ČR a Rakousko mají po jedné balancing zóně. Německé aFRR
se nakupuje samostatně za každý ze 4 TSO (50Hertz, Amprion, TenneT,
TransnetBW), takže zdroj dodává 6 oblastí místo 3 zemí; sloučení na úroveň
zemí dělá `merge_dataset.ipynb`.

## Open-Meteo (Historical Weather API)

**Obsah:** teplota (2 m), oblačnost, rychlost větru (10 m), difuzní a přímé
sluneční záření.

**Granularita:** hodinová data, převedená na stejnou 15minutovou mřížku
jako ENTSO-E.

**Historie:** archiv sahá zpět o desítky let, práce používá stejné okno
2024–2025.

**Formát a přístup:** REST API zdarma, bez API klíče ani registrace.

**Stahovací skript:** [`open-meteo/weather.ipynb`](open-meteo/weather.ipynb).
Rozsah období a měřicí body se mění nastavením konstant na začátku notebooku.

**Pokrytí zemí:** každá země je zastoupená průměrem z několika měřicích
bodů místo jednoho města (ČR 3 body, Rakousko 3, Německo 4 — zhruba podle
území čtyř přenosových soustav).

## OTE — plyn (vnitrodenní trh)

**Obsah:** denní cena plynu, objem, minimální a maximální cena obchodu
daného dne a index OTE.

**Granularita:** zdroj publikuje jednu hodnotu na plynárenský den (viz
níže), rozkopírovanou na 15minutovou mřížku stejně jako ostatní zdroje —
v rámci jednoho dne jsou tedy hodnoty konstantní.

**Historie:** archiv sahá do dubna 2010, sloupec indexu OTE ale chybí
od začátku archivu do začátku roku 2016; pro okno 2024–2025 to není
relevantní.

**Formát a přístup:** SOAP/XML (`PublicDataService`), veřejné, bez
registrace a bez API klíče.

**Stahovací skript:** [`ote-gas/gas_prices.ipynb`](ote-gas/gas_prices.ipynb).
Rozsah období se mění nastavením konstant na začátku notebooku.

**Pokrytí zemí:** jen ČR. Rakousko a Německo mají ceny plynu u jiných
burz, takže tento zdroj sám o sobě neumožňuje srovnání zemí (bod 4
zadání).

**Poznámka k day-ahead trhu:** OTE neprovozuje denní (day-ahead) trh
s plynem — operace `GetDamPriceG` vrací pro každé zkoušené období prázdno,
zatímco kontrolní dotaz na denní trh s elektřinou (`GetDamPriceE`) ve
stejném volání data vrátil normálně. Použitý je proto vnitrodenní trh
(`GetImPriceG`); jde o vědomou substituci, ne o chybu ve sběru.

**Poznámka k mergi:** výstup (`data/gas_prices_CZ.csv`) nevstupuje
do `merge_dataset.ipynb` ani do `FINAL_DATASET_CZ.csv`; zůstává jako
samostatný soubor se shodným indexem.

**Poznámka k odlehlé hodnotě:** `Gas_Price_Max_EUR` má jeden výrazný výkyv
(2024-02-01, cca 1500 EUR proti běžnému rozsahu 25–60). Jde o nahlášené
maximum obchodu daného dne, ne o chybu — vážená cena (`Gas_Price_EUR`) tím
není ovlivněná. Při případném použití sloupce Max je nutné s tímto výkyvem počítat.

## Yahoo Finance — emisní povolenka (EUA)

**Obsah:** denní cena emisní povolenky EU (závěrečná, otevírací, denní
maximum a minimum) a zobchodovaný objem.

**Granularita:** zdroj publikuje jednu hodnotu na obchodní den,
rozkopírovanou na 15minutovou mřížku stejně jako ostatní zdroje — v rámci
jednoho dne jsou tedy hodnoty konstantní. Víkendy a svátky nesou poslední
závěrečnou cenu z předchozího obchodního dne.

**Historie:** řada je dostupná řádově roky zpět, práce používá stejné okno
2024–2025. Stahuje se s předstihem od prosince 2023, aby první intervaly
mřížky měly z čeho převzít hodnotu, když 1. leden padne na svátek.

**Formát a přístup:** REST/JSON (`query1.finance.yahoo.com`), veřejné, bez
registrace a bez API klíče.

**Stahovací skript:** [`yahoo-eua/eua_prices.ipynb`](yahoo-eua/eua_prices.ipynb).
Rozsah období a použitý symbol se mění nastavením konstant na začátku
notebooku.

**Pokrytí zemí:** zdroj není vázaný na zemi. Cena povolenky je společná pro
celou EU, takže stejný sloupec platí pro ČR, Rakousko i Německo.

**Poznámka ke zdroji ceny:** použitý je produkt `CO2.L` (SparkChange
Physical Carbon EUA ETC, Londýn), tedy cenný papír krytý fyzicky drženými
povolenkami. **Nejde o oficiální zúčtovací cenu EUA**, ale o tržní cenu
podílu ve fondu, který povolenky drží. Pásmo i měna odpovídají, ale poměr
jedna ku jedné z dat prokázat nejde a produkt má vlastní poplatky. Pro
použití jako vysvětlující proměnná to stačí, pro citaci oficiální zúčtovací ceny
by bylo nutné použít primární zdroj (EEX nebo ICE, oba placené).

**Poznámka k rolování kontraktu:** EUA se běžně obchoduje jako futures
s prosincovou expirací, takže souvislá řada za víc let vzniká navazováním
kontraktů a v místě přepnutí se objevuje umělý skok. Použitý produkt drží
povolenky přímo, takže se nic nepřepíná. Notebook to ověřuje: z osmi
největších denních změn nepadá ani jedna do listopadu nebo prosince.
Křížová kontrola proti druhé kotaci téhož produktu (`CO2.MI`, Milán) dává
na 517 společných dnech korelaci 0,9927 a průměrný rozdíl 0,45 EUR.

**Poznámka k mergi:** sloupec `EUA_Price_EUR` (denní závěrečná cena) je
součástí všech tří finálních datasetů. Protože cena povolenky není vázaná
na zemi, je ve všech třech souborech totožná a schéma zůstává shodné.
Zbylé sloupce (otevírací cena, denní maximum, minimum, objem) zůstávají jen
v samostatném `data/eua_prices.csv`.

**Dostupnost v době aukce:** závěrečná cena obchodního dne D je v mřížce
přiřazená už od 00:00 dne D, ačkoliv je známá až na jeho konci. Aukce
denního trhu s elektřinou pro dodávku ve dni D přitom probíhá už ve dni
D-1. Kdo bude cenu povolenky používat jako prediktor, musí ji posunout,
jinak model pracuje s informací, která v době aukce nebyla známá. Kolik,
záleží na referenčním okamžiku: vůči uzávěrce aukce ve 12:00 dne D-1 je
známý nejvýš závěr dne D-2 (závěr dne D-1 vychází až kolem 17:30), takže
posun o dva dny; posun o jeden den stačí jen tehdy, když se ptáme na
informaci známou na konci dne D-1.

## Opravy a rozhodnutí nad surovými daty

Stručný přehled úprav provedených při sběru dat:

- **Kapacitní ceny aFRR: A01, ne A04.** Pro ČR se dřív používal typ smlouvy
  `A04` (roční kontrakt), zatímco AT a DE mají jen `A01` (denní aukce).
  Přechod na `A01` pro všechny země dělá kapacitní ceny mezi zeměmi
  srovnatelné jako stejný produkt.
- **Nabídky aFRR: jen centrální výběr (A67), bez A68.** ČR jako jediná
  publikuje navíc lokální výběr (`A68`). Dřívější součet obou řad vedl
  k dvojímu započtení; ponechává se jen `A67`, stejně jako u ostatních zemí.
- **Nabídky se stahují po měsících, ne po čtvrtletích.** Čtvrtletní dotaz
  na tento endpoint tiše vracel nuly pro konec okna místo chyby. Měsíční
  okna tento problém nemají.
- **Rychlost větru: km/h, ne m/s.** Open-Meteo vrací `wind_speed_10m`
  v km/h. Sloupec v datasetu je uložený tak, jak ho API vrací, tedy v km/h.
- **OTE plyn: dotaz nad 31 dní vrací HTTP 500.** Na rozdíl od aFRR
  endpointu (viz výše), který příliš dlouhé okno tiše ořízne na nuly, tady
  chyba přijde nahlas jako HTTP chyba. Stahuje se proto po měsících.
- **OTE plyn: probe dostupnosti musí jít přes GET, ne HEAD.** HEAD vrací
  404 i pro soubor, který na serveru existuje.
- **EUA: použitý je fyzicky krytý produkt, ne futures.** Odpadá tím
  rolování prosincových kontraktů a s ním i umělé skoky v řadě. Cenou za to
  je, že nejde o oficiální zúčtovací cenu povolenky (viz zdroj výše).
