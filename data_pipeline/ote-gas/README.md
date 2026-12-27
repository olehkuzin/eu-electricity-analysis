# OTE — plyn (vnitrodenní trh)

- `gas_prices.ipynb` — stahuje denní ceny plynu pro ČR z veřejné webové
  služby OTE (`PublicDataService`) a převádí je na 15minutovou mřížku.

## Spuštění

Ke spuštění je potřeba:

- aktivované virtuální prostředí (`.venv`) s potřebnými Python balíčky,
- Jupyter kernel odpovídající tomuto prostředí.

Služba je veřejná SOAP/XML rozhraní, žádný API klíč ani registrace není
potřeba, takže `.env` zde nehraje roli.

## Na co si dát pozor

- **Denní (day-ahead) trh s plynem u OTE neexistuje.** Operace
  `GetDamPriceG` vrací pro každé zkoušené období prázdno; ověřeno
  kontrolním voláním `GetDamPriceE` (elektřina) ve stejném běhu, které
  data vrátilo normálně. Notebook proto stahuje z **vnitrodenního trhu
  (VDT)** přes `GetImPriceG` — to je vědomá substituce, ne provizorní
  řešení.
- **Zdroj pokrývá jen ČR.** Rakousko a Německo mají ceny plynu u jiných
  burz, takže tento zdroj sám o sobě neumožňuje srovnání zemí (bod 4
  zadání).
- **Výstup není sloučený do finálního datasetu.** `gas_prices.ipynb`
  produkuje samostatný soubor `data/gas_prices_CZ.csv` se stejným indexem
  jako `FINAL_DATASET_CZ.csv`.

Výstup je uložený přímo v `.ipynb` (výpisy buněk), takže spuštění není
nutné pro čtení výsledků.

## Ukázka dat

Ukázka pro tři vybrané okamžiky z `gas_prices_CZ.csv`. Hodnoty
platí pro celý plynárenský den (06:00–06:00 místního času), proto se liší
jen mezi dny, ne uvnitř dne — na rozdíl od ostatních zdrojů v tabulce
nejde o tři různé denní doby jednoho dne, ale o tři různé dny.

| time (UTC)       | Gas_Price_EUR [EUR/MWh] | Gas_Volume_MWh | Gas_Price_Min_EUR [EUR/MWh] | Gas_Price_Max_EUR [EUR/MWh] | Gas_Index_OTE_EUR [EUR/MWh] |
|-------------------|----------------------------|--------------------|--------------------------------|--------------------------------|---------------------------------|
| 2024-01-15 08:00 | 33,15                       | 30 682,4            | 31,80                            | 34,95                            | 33,15                             |
| 2024-07-15 13:00 | 34,03                       | 6 700,0             | 33,75                            | 34,38                            | 34,03                             |
| 2025-11-20 18:00 | 33,36                       | 11 817,3            | 32,80                            | 34,25                            | 33,36                             |

Žádný z těchto tří dní netrefil výkyv na `Gas_Price_Max_EUR` zmíněný
v `INVENTORY.md` (2024-02-01, cca 1500 EUR) — ten je vidět jen na tom
konkrétním dni.
