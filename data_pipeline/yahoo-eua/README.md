# Yahoo Finance — emisní povolenka (EUA)

- `eua_prices.ipynb` — stahuje denní ceny emisní povolenky EU z veřejného
  rozhraní Yahoo Finance a převádí je na 15minutovou mřížku.

## Spuštění

Ke spuštění je potřeba:

- aktivované virtuální prostředí (`.venv`) s potřebnými Python balíčky,
- Jupyter kernel odpovídající tomuto prostředí.

Rozhraní je veřejné, žádný API klíč ani registrace není potřeba, takže
`.env` zde nehraje roli.

## Na co si dát pozor

- **Není to oficiální zúčtovací cena EUA.** Zdrojem je `CO2.L`
  (SparkChange Physical Carbon EUA ETC, Londýn), tedy cenný papír krytý
  fyzicky drženými povolenkami. Cena se pohybuje ve stejném pásmu a měně
  jako oficiální cena povolenky, ale poměr jedna ku jedné z dat prokázat
  nejde a produkt má vlastní poplatky. Pro použití jako vysvětlující
  proměnná to stačí, pro citaci oficiální zúčtovací ceny ne — tam by
  bylo nutné použít primární zdroj (EEX nebo ICE, oba placené).
- **Řada se nemusí rolovat.** EUA se běžně obchoduje jako futures
  s prosincovou expirací, takže souvislá řada vzniká navazováním kontraktů
  a v místě přepnutí bývá umělý skok. Použitý produkt drží povolenky
  přímo, takže žádné přepínání nenastává. Notebook to ověřuje: z osmi
  největších denních změn nepadá ani jedna do listopadu nebo prosince.
- **Závěrečná cena je v mřížce přiřazená od začátku téhož dne.** Aukce
  denního trhu s elektřinou pro dodávku ve dni D ale probíhá už ve dni
  D-1. Při použití ceny povolenky jako prediktoru je proto nutné ji
  posunout o dva dny (závěr dne D-1 je známý až kolem 17:30, po uzávěrce
  aukce ve 12:00 D-1), jinak model pracuje s informací, která v době
  aukce nebyla známá.
- **Data jsou původně denní** a burzovní, tedy bez víkendů a svátků. Na
  mřížce jsou v rámci dne konstantní a víkendy nesou poslední závěrečnou
  cenu z předchozího obchodního dne. Cena povolenky proto může vysvětlovat
  rozdíly mezi dny, ne vnitrodenní pohyby ceny elektřiny.
- **Zdroj není vázaný na zemi.** Cena povolenky je společná pro celou EU,
  takže stejný sloupec platí pro ČR, Rakousko i Německo.
- **Ve finálním datasetu je jen závěrečná cena.** `merge_dataset.ipynb`
  přebírá sloupec `EUA_Price_EUR` do všech tří finálních datasetů; protože
  cena není vázaná na zemi, je ve všech totožná. Otevírací cena, denní
  maximum, minimum a objem zůstávají jen v `data/eua_prices.csv`.

Výstup je uložený přímo v `.ipynb` (výpisy buněk), takže spuštění není
nutné pro čtení výsledků.

## Ukázka dat

Ukázka pro tři vybrané okamžiky z `eua_prices.csv`. Hodnoty
platí pro celý obchodní den, proto se liší jen mezi dny, ne uvnitř dne.

| time (UTC)       | EUA_Price_EUR [EUR] | EUA_Price_Open_EUR [EUR] | EUA_Price_High_EUR [EUR] | EUA_Price_Low_EUR [EUR] | EUA_Volume |
|------------------|---------------------|--------------------------|--------------------------|-------------------------|------------|
| 2024-01-15 08:00 | 63,44               | 62,30                    | 63,50                    | 61,39                   | 2 377      |
| 2024-07-15 13:00 | 64,86               | 66,90                    | 66,90                    | 64,75                   | 100        |
| 2025-11-20 18:00 | 78,25               | 78,15                    | 78,89                    | 78,15                   | 40         |

Za celé okno 2024–2025 se cena pohybuje mezi 49,67 a 83,07 EUR, průměr je
67,69 EUR.

## Křížová kontrola

Notebook porovnává hlavní řadu (`CO2.L`, Londýn) s druhou kotací téhož
produktu na milánské burze (`CO2.MI`). Na 517 společných obchodních dnech
je korelace 0,9927 a průměrný absolutní rozdíl 0,45 EUR, takže hodnoty
nejsou artefaktem jedné burzy.
