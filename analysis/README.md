# Analýza

Sem patří finální analytické notebooky, tedy ty, které jdou do textu práce.

- **`eda.ipynb`:** popisná explorační analýza (časový vývoj, hodinový a sezónní
  profil ceny, korelační matice, cross-korelace počasí vs. cena, záporné ceny,
  plyn jen za ČR, provázanost cen mezi zeměmi, autokorelace a PACF, testy
  stacionarity ADF/KPSS, STL rozklad ceny). Končí hypotézami H1 až H8, které
  tady netestuje. Žádné regresní modely. Čte
  `data/FINAL_DATASET_{CZ,AT,DE}.csv` a `data/gas_prices_CZ.csv`,
  obrázky ukládá do `figures/eda/`.

- **`modeling.ipynb`:** ověření osmi hypotéz (H1 až H8), které `eda.ipynb`
  formuluje a netestuje. Jedna sekce na hypotézu, každá končí jasným verdiktem
  (potvrzeno, částečně, nepotvrzeno). Metody: OLS s kvadratickými
  a interakčními členy, model s rozdělenými zpožděními, Grangerův test,
  logistická regrese pro pravděpodobnost záporné ceny, Engle-Grangerův test
  kointegrace a diagnostika reziduí (Durbin-Watson, Ljung-Box, ADF). Čte
  `data/FINAL_DATASET_{CZ,AT,DE}.csv`, obrázky ukládá do
  `figures/modeling/`.

- **Prediktivní modely (`models_*.ipynb`):** vnořené modely M0 až M4 jako
  nástroj vysvětlení, ne nasazení: kolik k pohybu ceny přidá počasí, aFRR,
  povolenka a u ČR plyn. Pět notebooků, spouštět v tomto pořadí (pozdější čtou
  výsledky dřívějších z `results/models/`):
  1. `models_data.ipynb`: rozlišení cílové řady (přechod na 15minutovou MTU),
     co bylo známé při uzávěrce aukce (12:00 D-1), příznaky, kontrola úniku
     informace, rozdělení dat.
  2. `models_nested.ipynb`: LEAR a LightGBM, vnořené modely a přínos bloků,
     Dieboldův-Marianův test, nuly v nabízeném výkonu aFRR, plyn, koeficienty
     a důležitost proměnných (asi 6 minut).
  3. `models_classical.ipynb`: DHR, Holt-Winters a TBATS proti LEAR a LightGBM.
  4. `models_errors.ipynb`: chyba podle hodiny, sezóny, záporných cen a polovin
     testu.
  5. `models_hourly.ipynb`: kontrola citlivosti na hodinovém rozlišení.

  Sdílený kód (příznaky, kontrola úniku, LEAR, LightGBM, metriky) je
  v `models_common.py`. Čtou `data/FINAL_DATASET_{CZ,AT,DE}.csv`
  a `data/gas_prices_CZ.csv`, obrázky ukládají do
  `figures/models/`.

