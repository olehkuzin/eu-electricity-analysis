# Data pipeline

Přehled notebooků použitých k přípravě datasetu, seskupených podle zdroje
dat. Podrobná inventura zdrojů je v [`INVENTORY.md`](INVENTORY.md).

- [`entsoe/`](entsoe/) — notebooky stahující data z ENTSO-E Transparency
  Platform (ceny elektřiny, aFRR).
- [`open-meteo/`](open-meteo/) — notebook stahující meteorologická data
  z Open-Meteo.
- [`ote-gas/`](ote-gas/) — notebook stahující ceny plynu z OTE (pouze ČR,
  samostatný výstup nevstupující do mergu níže).
- [`yahoo-eua/`](yahoo-eua/) — notebook stahující cenu emisní povolenky
  (EUA) z Yahoo Finance.
- [`merge_dataset.ipynb`](merge_dataset.ipynb) — spojuje výstupy ENTSO-E,
  Open-Meteo a Yahoo Finance do tří finálních datasetů, jednoho za zemi.

## Návaznost a spuštění mergu

`merge_dataset.ipynb` čte výstupy notebooků z `entsoe/`, `open-meteo/`
a `yahoo-eua/` (`ote-gas/` zůstává samostatný, viz výše), takže je potřeba nejdřív
spustit notebooky ve všech třech podsložkách (nebo mít jejich výstupní CSV soubory v `data/`
z dřívějška) a až pak `merge_dataset.ipynb`. Ke spuštění stačí aktivované
virtuální prostředí (`.venv`) s potřebnými Python balíčky a odpovídající
Jupyter kernel, žádný API klíč navíc nepotřebuje.

Výstupy všech notebooků jsou uložené přímo v `.ipynb` souborech (výpisy
buněk), takže spuštění není nutné pro čtení výsledků.

Surová a mezivýstupní data z API nejsou součástí repozitáře; ve složce `data/`
jsou uloženy finální datasety (`FINAL_DATASET_{CZ,AT,DE}.csv` a `gas_prices_CZ.csv`)
potřebné pro spuštění analytických notebooků.
