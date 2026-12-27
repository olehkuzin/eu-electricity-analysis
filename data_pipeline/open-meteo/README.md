# Open-Meteo notebook

- `weather.ipynb` — stahuje hodinová meteorologická data (teplota,
  oblačnost, rychlost větru, sluneční záření) pro ČR, Rakousko a Německo
  a převádí je na 15minutovou mřížku.

## Spuštění

Ke spuštění je potřeba:

- aktivované virtuální prostředí (`.venv`) s potřebnými Python balíčky,
- Jupyter kernel odpovídající tomuto prostředí.

Open-Meteo archiv nevyžaduje API klíč ani registraci, takže `.env` zde
není potřeba. Notebook zabere jednotky minut (stahuje 10 měřicích bodů).

Výstup je uložený přímo v `.ipynb` (výpisy buněk), takže spuštění není
nutné pro čtení výsledků.

## Ukázka dat

Ukázka pro tři vybrané okamžiky (zimní ráno, letní poledne,
podzimní podvečer) z `weather_dataset_CZ.csv`. AT a DE mají stejné
sloupce, jen z jiných měřicích bodů.

| time (UTC)       | temperature_2m [°C] | cloud_cover [%] | wind_speed_10m [km/h] | diffuse_radiation [W/m²] | direct_radiation [W/m²] | total_radiation [W/m²] |
|-------------------|-----------------------|--------------------|---------------------------|-----------------------------|----------------------------|----------------------------|
| 2024-01-15 08:00 | -1,43                  | 49,33               | 25,13                      | 27,33                        | 26,00                       | 53,33                       |
| 2024-07-15 13:00 | 30,77                  | 80,67               | 5,33                       | 181,00                       | 515,67                      | 696,67                      |
| 2025-11-20 18:00 | 1,07                   | 83,33               | 7,87                       | 0,00                         | 0,00                        | 0,00                        |
