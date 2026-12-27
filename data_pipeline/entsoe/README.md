# ENTSO-E notebooky

- `spot_prices.ipynb` — stahuje denní (day-ahead) ceny elektřiny pro ČR,
  Rakousko a Německo.
- `energy_balancing.ipynb` — stahuje aFRR data: aktivační a kapacitní
  ceny, kontrahovaný objem kapacity, nabízený a aktivovaný výkon.

## Spuštění

Ke spuštění je potřeba:

- soubor `.env` v kořeni projektu s platným `ENTSOE_API_KEY` (registrace na
  ENTSO-E Transparency Platform je zdarma),
- aktivované virtuální prostředí (`.venv`) s potřebnými Python balíčky,
- Jupyter kernel odpovídající tomuto prostředí.

`energy_balancing.ipynb` při `FORCE_REFRESH = True` stahuje všech 6
oblastí znovu a běží přes hodinu. Za normálních okolností (`FORCE_REFRESH
= False`) se čte z lokální cache na disku a proběhne za pár sekund.

Výstupy obou notebooků jsou uložené přímo v `.ipynb` (výpisy buněk), takže
spuštění není nutné pro čtení výsledků.

## Ukázka dat

Ukázka pro tři vybrané okamžiky (zimní ráno, letní poledne,
podzimní podvečer), oblast ČR. AT a německé oblasti mají stejné sloupce.

**`spot_prices.ipynb` → `spot_electricity_prices_CZ.csv`**

| time (UTC)       | OTE_Price_EUR [EUR/MWh] |
|-------------------|--------------------------|
| 2024-01-15 08:00 | 100,25                    |
| 2024-07-15 13:00 | 50,87                     |
| 2025-11-20 18:00 | 166,70                    |

**`energy_balancing.ipynb` → `afrr_master_final_CZ.csv`**

| time (UTC)       | aFRR_Energy_Down [EUR/MWh] | aFRR_Energy_Up [EUR/MWh] | aFRR_Cap_Down [EUR/MW] | aFRR_Cap_Up [EUR/MW] |
|-------------------|-----------------------------|---------------------------|--------------------------|------------------------|
| 2024-01-15 08:00 | 80,50                        | 240,06                    | 0,01                      | 25,86                   |
| 2024-07-15 13:00 | 108,23                       | 2989,89                   | 21,43                     | 31,41                   |
| 2025-11-20 18:00 | 92,25                        | 168,18                    | 0,07                      | 19,41                   |

**`energy_balancing.ipynb` → `afrr_volumes_final_CZ.csv`**

| time (UTC)       | aFRR_Vol_Cap_Down [MW] | aFRR_Vol_Cap_Up [MW] |
|-------------------|--------------------------|-------------------------|
| 2024-01-15 08:00 | 18,0                      | 134,0                    |
| 2024-07-15 13:00 | 47,0                      | 56,0                     |
| 2025-11-20 18:00 | 165,0                     | 106,0                    |

**`energy_balancing.ipynb` → `afrr_bids_final_CZ.csv`**

| time (UTC)       | aFRR_Offered_Down_MW | aFRR_Activated_Down_MW | aFRR_Offered_Up_MW | aFRR_Activated_Up_MW |
|-------------------|------------------------|---------------------------|-----------------------|--------------------------|
| 2024-01-15 08:00 | 184,0                   | 7,56                        | 255,0                  | 7,45                       |
| 2024-07-15 13:00 | 174,0                   | 12,95                       | 173,0                  | 13,78                      |
| 2025-11-20 18:00 | 0,0                     | 0,0                         | 210,0                  | 0,00                       |
