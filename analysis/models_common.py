"""Shared code for the predictive-model notebooks (models_*.ipynb).

Configuration, feature construction with source metadata, the leakage check
against the day-ahead auction cutoff (12:00 local on D-1), LEAR and LightGBM,
metrics and the Diebold-Mariano test. The notebooks import from here so that
every notebook builds the same features and evaluates them the same way.
"""
import re
import warnings
from pathlib import Path

import holidays
import lightgbm as lgb
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns
from scipy import stats
from sklearn.exceptions import ConvergenceWarning
from sklearn.linear_model import Lasso, lasso_path
from sklearn.preprocessing import StandardScaler

# Lasso na malých alfách občas hlásí nedokonvergování, na výběr alfy to vliv nemá.
warnings.filterwarnings("ignore", category=ConvergenceWarning)

RANDOM_STATE = 42

ANALYSIS_DIR = Path(__file__).resolve().parent
DATA_DIR = ANALYSIS_DIR.parent / "data"
FIG_DIR = ANALYSIS_DIR.parent / "figures" / "models"
RESULTS_DIR = ANALYSIS_DIR.parent / "results" / "models"

COUNTRIES = ("CZ", "AT", "DE")
COUNTRY_NAMES = {"CZ": "ČR", "AT": "Rakousko", "DE": "Německo"}
PALETTE = "colorblind"
# Stejná barva na zemi jako v eda.ipynb a modeling.ipynb.
COUNTRY_COLORS = dict(zip(COUNTRIES, sns.color_palette(PALETTE, len(COUNTRIES))))
# Barvy rodin modelů jsou pevné napříč obrázky a nekolidují s barvami zemí.
EXTRA_COLORS = sns.color_palette(PALETTE, 8)
MODEL_COLORS = {"naivní": (0.55, 0.55, 0.55), "LEAR": EXTRA_COLORS[3], "LGBM": EXTRA_COLORS[4],
                "DHR": EXTRA_COLORS[5]}

LOCAL_TZ = "Europe/Prague"

# Rozdělení podle dne dodávky v místním čase, krajní dny včetně.
SPLITS = {
    "train": ("2024-01-01", "2024-12-31"),
    "valid": ("2025-01-01", "2025-06-30"),
    "test": ("2025-07-01", "2025-12-31"),
}
# První den dodávky s 15minutovou MTU na denním trhu.
MTU_SWITCH = pd.Timestamp("2025-10-01")
# Test se vykazuje i po polovinách, před a po přechodu MTU (jen vykazování, ne druhý fit).
TEST_HALVES = {
    "H1 (60min MTU)": ("2025-07-01", "2025-09-30"),
    "H2 (15min MTU)": ("2025-10-01", "2025-12-31"),
}

# Časy dostupnosti informace v místním čase. Referenční okamžik je uzávěrka
# denní aukce ve 12:00 dne D-1.
AUCTION_CLOSE = pd.Timedelta(hours=12)
# Výsledky aukce vycházejí kolem 12:45, bráno s rezervou.
PRICE_PUBLICATION = pd.Timedelta(hours=13)
# Kapacitní aukce aFRR: výsledky do 09:30 D-1, ENTSO-E do 1 h po oznámení (EB GL čl. 12(3)).
AFRR_CAP_PUBLICATION = pd.Timedelta(hours=10, minutes=30)
# Závěr londýnské burzy 16:30 UK, tedy 17:30 SEČ, s rezervou.
EUA_CLOSE = pd.Timedelta(hours=18)
# Plynárenský den běží 06:00 až 06:00, vážený průměr je známý až po jeho konci.
GAS_DAY_START = pd.Timedelta(hours=6)
GAS_PUBLICATION_DELAY = pd.Timedelta(hours=1)
# Nabídky regulační energie: zveřejnění do 30 min po konci MTU (EB GL čl. 12(3)).
OFFERED_PUBLICATION_DELAY = pd.Timedelta(minutes=30)

PRICE_LAG_DAYS = (1, 2, 3, 7)
EUA_LAG_DAYS = 2
GAS_LAG_DAYS = 2
WEATHER_COLS = ["temperature_2m", "cloud_cover", "wind_speed_10m", "total_radiation"]
AFRR_CAP_COLS = ["aFRR_Cap_Up", "aFRR_Cap_Down", "aFRR_Vol_Cap_Up", "aFRR_Vol_Cap_Down"]
AFRR_OFFERED_COLS = ["aFRR_Offered_Up_MW", "aFRR_Offered_Down_MW"]
# Veličiny, které vznikají až během dne D. Do modelu nesmí za žádných okolností.
FORBIDDEN_PATTERNS = ("aFRR_Activated", "aFRR_Energy")
# Bloky, které jsou vědomě ex post (models_data.ipynb, sekce 2).
EX_POST_SOURCES = {"weather", "afrr_offered"}

# Hladina významnosti pro Dieboldův-Marianův test.
ALPHA = 0.05


def setup_plotting() -> None:
    """Apply the project plotting style (seaborn whitegrid, colorblind palette, 150 dpi)."""
    sns.set_theme(style="whitegrid", context="paper")
    sns.set_palette(PALETTE)
    plt.rcParams["figure.dpi"] = 150
    plt.rcParams["savefig.bbox"] = "tight"
    np.random.seed(RANDOM_STATE)
    FIG_DIR.mkdir(parents=True, exist_ok=True)
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)


def save_fig(fig: plt.Figure, name: str) -> None:
    """Save a figure as vector PDF into the shared model figure directory."""
    fig.savefig(FIG_DIR / f"{name}.pdf")


# --- Čas -------------------------------------------------------------------

def to_local_naive(index: pd.DatetimeIndex) -> pd.DatetimeIndex:
    """Convert a naive UTC index to naive local wall-clock time."""
    return index.tz_localize("UTC").tz_convert(LOCAL_TZ).tz_localize(None)


def delivery_day(index: pd.DatetimeIndex) -> pd.DatetimeIndex:
    """Local delivery day (midnight, naive) of each naive UTC timestamp."""
    return to_local_naive(index).normalize()


def local_to_utc(local: pd.DatetimeIndex) -> pd.DatetimeIndex:
    """Convert naive local wall-clock times (outside DST gaps) to naive UTC."""
    aware = local.tz_localize(LOCAL_TZ, ambiguous="raise", nonexistent="raise")
    return aware.tz_convert("UTC").tz_localize(None)


def auction_cutoff(index: pd.DatetimeIndex) -> pd.DatetimeIndex:
    """UTC time of the day-ahead auction close (12:00 local on D-1) for each target."""
    return local_to_utc(delivery_day(index) - pd.Timedelta(days=1) + AUCTION_CLOSE)


# --- Data a příznaky ---------------------------------------------------------

def load_data() -> tuple[dict[str, pd.DataFrame], pd.Series]:
    """Read the three final datasets and the Czech gas price (15-min grid, naive UTC index)."""
    raw = {c: pd.read_csv(DATA_DIR / f"FINAL_DATASET_{c}.csv", index_col=0, parse_dates=True)
           for c in COUNTRIES}
    gas_price = pd.read_csv(DATA_DIR / "gas_prices_CZ.csv", index_col=0,
                            parse_dates=True)["Gas_Price_EUR"]
    return raw, gas_price


def same_slot_source(index: pd.DatetimeIndex, days: int) -> pd.DatetimeIndex:
    """UTC timestamps of the same local wall-clock slot `days` delivery days earlier."""
    local = to_local_naive(index) - pd.Timedelta(days=days)
    # Opakovaná hodina při přechodu na zimní čas se bere jako první výskyt,
    # neexistující hodina při přechodu na letní čas se posune na 03:00.
    aware = local.tz_localize(LOCAL_TZ, ambiguous=np.ones(len(local), dtype=bool),
                              nonexistent="shift_forward")
    return aware.tz_convert("UTC").tz_localize(None)


def daily_hour_profile(price: pd.Series) -> pd.DataFrame:
    """Matrix of mean prices, delivery day x local hour (0-23)."""
    local = to_local_naive(price.index)
    profile = price.groupby([local.normalize(), local.hour]).mean().unstack()
    # Den s 23 hodinami nemá hodinu 2, doplní se lineárně ze sousedních hodin.
    return profile.reindex(columns=range(24)).interpolate(axis=1, limit_direction="both")


def build_features(df: pd.DataFrame, country: str, freq: str,
                   gas_price: pd.Series) -> tuple[pd.DataFrame, dict]:
    """Return target, delivery day and candidate features at `freq`, with per-feature source metadata.

    The metadata records for every feature its block, its data source and the UTC
    timestamp of the latest underlying observation, so that availability at the
    auction cutoff can be checked independently of how the feature was built.
    """
    cols = ["OTE_Price_EUR", "EUA_Price_EUR"] + WEATHER_COLS + AFRR_CAP_COLS + AFRR_OFFERED_COLS
    base = df[cols] if freq == "15min" else df[cols].resample(freq).mean()
    idx = base.index
    price = base["OTE_Price_EUR"]
    day = delivery_day(idx)
    local = to_local_naive(idx)
    step = pd.Timedelta(freq)
    feats, meta = {}, {}

    def add(name: str, values, block: str, source: str, src_time=None) -> None:
        feats[name] = np.asarray(values, dtype=float)
        meta[name] = {"block": block, "source": source, "src_time": src_time}

    # Kalendář: celočíselně pro LightGBM, jako indikátory pro LEAR.
    country_holidays = holidays.country_holidays(country, years=range(2023, 2027))
    add("hour", local.hour, "calendar", "calendar")
    add("dow", local.dayofweek, "calendar", "calendar")
    add("month", local.month, "calendar", "calendar")
    add("holiday", day.isin(pd.DatetimeIndex(list(country_holidays.keys()))), "calendar", "calendar")
    for d in range(1, 7):
        add(f"dow_{d}", local.dayofweek == d, "calendar", "calendar")
    for m in range(2, 13):
        add(f"month_{m}", local.month == m, "calendar", "calendar")
    if freq == "15min":
        add("quarter", local.minute // 15, "calendar", "calendar")
        for q in range(1, 4):
            add(f"quarter_{q}", local.minute // 15 == q, "calendar", "calendar")

    # Zpožděné ceny: tentýž slot dne D-k.
    for k in PRICE_LAG_DAYS:
        src = same_slot_source(idx, k)
        add(f"price_slot_d{k}", price.reindex(src).to_numpy(), "price", "da_price", src)
    # Hodinový profil dne D-k (24 hodnot) a jeho průměr. Zdrojem je celý den D-k,
    # jako časové razítko se ukládá jeho poslední interval.
    profile = daily_hour_profile(price)
    for k in PRICE_LAG_DAYS:
        src_day = day - pd.Timedelta(days=k)
        vec = profile.reindex(src_day)
        last_slot = local_to_utc(src_day + pd.Timedelta(days=1) - step)
        for h in range(24):
            add(f"price_d{k}_h{h:02d}", vec[h].to_numpy(), "price", "da_price", last_slot)
        add(f"price_d{k}_mean", vec.mean(axis=1).to_numpy(), "price", "da_price", last_slot)

    for col in WEATHER_COLS:
        add(col, base[col], "weather", "weather", idx)
    for col in AFRR_CAP_COLS:
        add(col, base[col], "afrr", "afrr_capacity", idx)
    for col in AFRR_OFFERED_COLS:
        add(col, base[col], "afrr", "afrr_offered", idx)

    # Povolenka: v mřížce je od 00:00 UTC dne X závěr dne X. Bere se den D-2.
    eua_close = base["EUA_Price_EUR"].groupby(idx.normalize()).last()
    eua_day = day - pd.Timedelta(days=EUA_LAG_DAYS)
    add(f"eua_d{EUA_LAG_DAYS}", eua_close.reindex(eua_day).to_numpy(), "eua", "eua",
        eua_day + pd.Timedelta(hours=12))

    # Plyn (jen ČR): cena plynárenského dne G je v mřížce od G 06:00 místního času.
    if country == "CZ":
        gas_days = profile.index
        gas_by_day = pd.Series(gas_price.reindex(local_to_utc(gas_days + pd.Timedelta(hours=12))).to_numpy(),
                               index=gas_days)
        gas_day = day - pd.Timedelta(days=GAS_LAG_DAYS)
        add(f"gas_d{GAS_LAG_DAYS}", gas_by_day.reindex(gas_day).to_numpy(), "gas", "gas",
            local_to_utc(gas_day + pd.Timedelta(hours=12)))

    frame = pd.DataFrame(feats, index=idx)
    frame.insert(0, "y", price.to_numpy())
    frame.insert(1, "day", day)
    # Jen dny dodávky uvnitř období práce (poslední UTC čtvrthodiny spadají místně do 1. 1. 2026).
    keep = np.asarray((day >= pd.Timestamp(SPLITS["train"][0])) & (day <= pd.Timestamp(SPLITS["test"][1])))
    for info in meta.values():
        if info["src_time"] is not None:
            info["src_time"] = pd.DatetimeIndex(info["src_time"])[keep]
    return frame[keep], meta


# --- Kontrola úniku informace -------------------------------------------------

class LeakageError(AssertionError):
    """Raised when a feature would not have been public at the auction cutoff of its target."""


def availability_time(source: str, src_time: pd.DatetimeIndex, step: pd.Timedelta) -> pd.DatetimeIndex:
    """Earliest UTC time at which an observation from `source` stamped `src_time` is public."""
    src = pd.DatetimeIndex(src_time)
    if source == "da_price":
        return local_to_utc(delivery_day(src) - pd.Timedelta(days=1) + PRICE_PUBLICATION)
    if source == "afrr_capacity":
        return local_to_utc(delivery_day(src) - pd.Timedelta(days=1) + AFRR_CAP_PUBLICATION)
    if source == "eua":
        return local_to_utc(src.normalize() + EUA_CLOSE)
    if source == "gas":
        gas_day = (to_local_naive(src) - GAS_DAY_START).normalize()
        return local_to_utc(gas_day + pd.Timedelta(days=1) + GAS_DAY_START + GAS_PUBLICATION_DELAY)
    if source == "afrr_offered":
        return src + step + OFFERED_PUBLICATION_DELAY
    if source == "weather":
        return src + step
    raise LeakageError(f"Neznámý zdroj {source!r}, dostupnost nejde určit.")


# Každý zdroj smí krmit jen tyto příznaky. Ex post výjimka tak nejde získat
# přejmenováním zdroje u jiného sloupce.
SOURCE_COLUMNS = {
    "calendar": r"(hour|dow|month|quarter|holiday|(dow|month|quarter)_\d+)",
    "da_price": r"price_(slot_)?d\d+(_h\d\d|_mean)?",
    "weather": "|".join(WEATHER_COLS),
    "afrr_capacity": "|".join(AFRR_CAP_COLS),
    "afrr_offered": "|".join(AFRR_OFFERED_COLS),
    "eua": r"eua_d\d+",
    "gas": r"gas_d\d+",
}
# Zdrojový sloupec, proti kterému se ověřují hodnoty jednodenních veličin.
REFERENCE_COLUMN = {"eua": "EUA_Price_EUR", "gas": "Gas_Price_EUR"}


def source_reference(df: pd.DataFrame, freq: str, gas_price: pd.Series) -> pd.DataFrame:
    """Source columns at the model resolution, used to verify feature values in check_leakage."""
    cols = ["EUA_Price_EUR"] + WEATHER_COLS + AFRR_CAP_COLS + AFRR_OFFERED_COLS
    ref = df[cols].assign(Gas_Price_EUR=gas_price.reindex(df.index))
    return ref if freq == "15min" else ref.resample(freq).mean()


def _assert_values(name: str, values: np.ndarray, expected: np.ndarray, what: str) -> None:
    """Compare feature values with independently recomputed ones where both exist."""
    known = ~np.isnan(expected) & ~np.isnan(values)
    if not known.any() or not np.allclose(values[known], expected[known]):
        raise LeakageError(f"{name}: hodnoty neodpovídají {what}.")


def check_leakage(frame: pd.DataFrame, meta: dict, freq: str, reference: pd.DataFrame,
                  columns: list[str] | None = None) -> pd.DataFrame:
    """Check that every feature is public by the auction cutoff of its target; raise LeakageError otherwise.

    Besides the publication time derived from the declared source, the values of every
    feature are recomputed from the target series or the source columns in `reference`,
    so a feature whose metadata does not match its content fails as well.
    """
    columns = columns if columns is not None else [c for c in frame.columns if c not in ("y", "day")]
    cutoff = auction_cutoff(frame.index)
    step = pd.Timedelta(freq)
    y = frame["y"]
    day = frame["day"]
    local = to_local_naive(frame.index)
    # Průměr ceny za den dodávky a místní hodinu, spočtený nezávisle na build_features.
    hour_means = y.groupby([day.to_numpy(), local.hour]).mean()
    full_days = hour_means.groupby(level=0).size() == 24
    day_means = hour_means.groupby(level=0).mean().where(full_days)
    calendar_expected = {"hour": local.hour, "dow": local.dayofweek, "month": local.month,
                         "quarter": local.minute // 15}
    rows = []
    for name in columns:
        if any(pattern in name for pattern in FORBIDDEN_PATTERNS):
            raise LeakageError(f"{name}: veličina vzniká až během dne D, do modelu nepatří.")
        if name not in meta:
            raise LeakageError(f"{name}: chybí popis zdroje, dostupnost nejde ověřit.")
        info = meta[name]
        source = info["source"]
        if source not in SOURCE_COLUMNS or not re.fullmatch(SOURCE_COLUMNS[source], name):
            raise LeakageError(f"{name}: zdroj {source!r} tento příznak krmit nesmí.")
        values = frame[name].to_numpy(dtype=float)
        if source == "calendar":
            base_name, _, level = name.partition("_")
            if name == "holiday":
                if (frame.groupby("day")[name].nunique() > 1).any():
                    raise LeakageError(f"{name}: svátek se mění uvnitř dne.")
            elif level:
                _assert_values(name, values, np.asarray(calendar_expected[base_name] == int(level), float),
                               "kalendáři")
            else:
                _assert_values(name, values, np.asarray(calendar_expected[name], float), "kalendáři")
            rows.append((info["block"], source, name, 0, "ex ante"))
            continue
        src = pd.DatetimeIndex(info["src_time"])
        if len(src) != len(frame):
            raise LeakageError(f"{name}: časová razítka zdroje nesedí na řádky.")
        available = availability_time(source, src, step)
        late = int(((available > cutoff) & ~np.isnan(values)).sum())
        if source in EX_POST_SOURCES:
            status = "ex post (deklarováno)"
        elif late > 0:
            raise LeakageError(f"{name}: {late} řádků je známých až po uzávěrce aukce.")
        else:
            status = "ex ante"
        # Hodnoty se přepočítají ze zdroje, aby kontrola neprověřovala jen deklarovaný popis.
        if source == "da_price":
            match = re.fullmatch(r"price_(?:slot_)?d(\d+)(?:_h(\d\d)|_mean)?", name)
            k = int(match.group(1))
            src_day = (day - pd.Timedelta(days=k)).to_numpy()
            if not (delivery_day(src).to_numpy() == src_day).all():
                raise LeakageError(f"{name}: zdroj nespadá do dne D-{k}.")
            if name.startswith("price_slot_"):
                expected = y.reindex(src).to_numpy()
            elif match.group(2) is not None:
                key = pd.MultiIndex.from_arrays([src_day, np.full(len(frame), int(match.group(2)))])
                expected = hour_means.reindex(key).to_numpy()
            else:
                # Dny se 23 hodinami mají jednu hodinu doplněnou interpolací, neověřují se.
                expected = day_means.reindex(src_day).to_numpy()
            _assert_values(name, values, expected, f"ceně dne D-{k}")
        else:
            column = REFERENCE_COLUMN.get(source, name)
            _assert_values(name, values, reference[column].reindex(src).to_numpy(dtype=float),
                           f"zdrojovému sloupci {column} v deklarovaném čase")
        rows.append((info["block"], source, name, late, status))
    report = pd.DataFrame(rows, columns=["blok", "zdroj", "příznak", "řádků po uzávěrce", "stav"])
    return (report.groupby(["blok", "zdroj", "stav"], sort=False)
            .agg(příznaků=("příznak", "size"), **{"řádků po uzávěrce": ("řádků po uzávěrce", "sum")}))


def split_masks(frame: pd.DataFrame, meta: dict) -> dict[str, np.ndarray]:
    """Boolean row masks for train/valid/test (rows with all candidate features present)."""
    candidates = [c for c in meta if c in frame.columns]
    usable = frame[candidates].notna().all(axis=1).to_numpy()
    day = frame["day"]
    masks = {name: ((day >= start) & (day <= end)).to_numpy() & usable
             for name, (start, end) in SPLITS.items()}
    in_test = ((day >= SPLITS["test"][0]) & (day <= SPLITS["test"][1])).to_numpy()
    # Testovací období se nesmí zkrátit kvůli chybějícím příznakům.
    assert (masks["test"] == in_test).all(), "Na testu chybí příznaky."
    days = frame["day"].to_numpy()
    assert days[masks["train"]].max() < days[masks["valid"]].min()
    assert days[masks["valid"]].max() < days[masks["test"]].min()
    return masks


def prepare(raw: dict, gas_price: pd.Series, freq: str = "15min", check: bool = True) -> tuple[dict, dict]:
    """Build features and split masks for all countries; by default also run the leakage check."""
    features, masks = {}, {}
    for c in COUNTRIES:
        frame, meta = build_features(raw[c], c, freq, gas_price)
        if check:
            check_leakage(frame, meta, freq, source_reference(raw[c], freq, gas_price))
        features[c] = (frame, meta)
        masks[c] = split_masks(frame, meta)
    return features, masks


# --- Metriky a Dieboldův-Marianův test ------------------------------------------

def mae(y: np.ndarray, pred: np.ndarray) -> float:
    """Mean absolute error."""
    return float(np.mean(np.abs(np.asarray(y) - np.asarray(pred))))


def rmse(y: np.ndarray, pred: np.ndarray) -> float:
    """Root mean squared error."""
    return float(np.sqrt(np.mean((np.asarray(y) - np.asarray(pred)) ** 2)))


def evaluation_periods(frame: pd.DataFrame, test_mask: np.ndarray) -> dict[str, np.ndarray]:
    """Whole test period and its two halves around the MTU switch."""
    day = frame["day"]
    periods = {"test": test_mask}
    for label, (start, end) in TEST_HALVES.items():
        periods[label] = test_mask & ((day >= start) & (day <= end)).to_numpy()
    return periods


def _dm_pvalue(d: np.ndarray) -> float:
    """One-sided Diebold-Mariano p-value for H1: mean loss differential > 0 (Newey-West variance)."""
    d = np.asarray(d, dtype=float)
    n = len(d)
    lag = int(np.floor(n ** (1 / 3)))
    centred = d - d.mean()
    gamma = [centred @ centred / n] + [centred[k:] @ centred[:-k] / n for k in range(1, lag + 1)]
    variance = gamma[0] + 2 * sum((1 - k / (lag + 1)) * gamma[k] for k in range(1, lag + 1))
    if variance <= 0:
        # Totožné předpovědi (Lasso proměnnou v dané hodině nevybralo): žádný rozdíl.
        return 0.5
    return float(1 - stats.norm.cdf(d.mean() / np.sqrt(variance / n)))


def dm_test(y: np.ndarray, pred_a: np.ndarray, pred_b: np.ndarray,
            day: np.ndarray, hour: np.ndarray) -> dict:
    """One-sided DM tests that model B beats model A: daily L1 variant and per-hour variant.

    Returns the p-value of the daily test and the number of hours (out of 24) in which
    B is significantly better than A, and A significantly better than B.
    """
    losses = pd.DataFrame({"day": day, "hour": hour,
                           "a": np.abs(y - pred_a), "b": np.abs(y - pred_b)})
    daily = losses.groupby("day")[["a", "b"]].mean()
    hourly = losses.groupby(["day", "hour"])[["a", "b"]].mean()
    diff_hour = (hourly["a"] - hourly["b"]).unstack("hour")
    p_hours = np.array([_dm_pvalue(diff_hour[h].dropna()) for h in diff_hour.columns])
    p_hours_rev = np.array([_dm_pvalue(-diff_hour[h].dropna()) for h in diff_hour.columns])
    return {
        "p (denní L1)": _dm_pvalue(daily["a"] - daily["b"]),
        "hodin B lepší": int((p_hours < ALPHA).sum()),
        "hodin A lepší": int((p_hours_rev < ALPHA).sum()),
    }


# --- Specifikace vnořených modelů --------------------------------------------------

BLOCKS_BY_SPEC = {
    "M1": ("calendar", "price"),
    "M2": ("calendar", "price", "weather"),
    "M3": ("calendar", "price", "weather", "afrr"),
    "M4": ("calendar", "price", "weather", "afrr", "eua"),
    "M1A": ("calendar", "price", "afrr"),
    "M1E": ("calendar", "price", "eua"),
    "M3nan": ("calendar", "price", "weather", "afrr"),
    "M4gas": ("calendar", "price", "weather", "afrr", "eua", "gas"),
}
SPEC_LABELS = {"M0w": "M0 (týden)", "M0d": "M0 (den)", "M1": "M1", "M2": "M2", "M3": "M3",
               "M4": "M4", "M1A": "M1 + aFRR", "M1E": "M1 + povolenka",
               "M3nan": "M3, nuly jako chybějící", "M4gas": "M4 + plyn"}
COMPARISONS = [("M0w", "M1"), ("M1", "M2"), ("M2", "M3"), ("M3", "M4"), ("M1", "M1A"), ("M1", "M1E")]


def block_columns(meta: dict, block: str, family: str) -> list[str]:
    """Columns of one feature block as used by the given model family."""
    if block == "calendar":
        if family == "LEAR":
            return [c for c in meta if re.fullmatch(r"(dow|month|quarter)_\d+", c)] + ["holiday"]
        return [c for c in ("hour", "quarter", "dow", "month", "holiday") if c in meta]
    if block == "price":
        slots = [f"price_slot_d{k}" for k in PRICE_LAG_DAYS]
        if family == "LEAR":
            profiles = [c for c in meta if re.fullmatch(r"price_d\d+_h\d\d", c)]
            # Na hodinové mřížce je slot totéž co hodnota profilu, nepřidává se dvakrát.
            return profiles + (slots if "quarter" in meta else [])
        return slots + [f"price_d1_h{h:02d}" for h in range(24)] + \
            [f"price_d{k}_mean" for k in PRICE_LAG_DAYS if k > 1]
    return [c for c, info in meta.items() if info["block"] == block]


def spec_columns(meta: dict, spec: str, family: str) -> list[str]:
    """All feature columns of a nested-model specification."""
    return [c for block in BLOCKS_BY_SPEC[spec] for c in block_columns(meta, block, family)]


class AsinhScaler:
    """Median/MAD normalisation followed by asinh; handles negative prices, inverts exactly."""

    def fit(self, y: np.ndarray) -> "AsinhScaler":
        self.median_ = float(np.median(y))
        self.mad_ = float(np.median(np.abs(y - self.median_))) or 1.0
        return self

    def transform(self, y: np.ndarray) -> np.ndarray:
        return np.arcsinh((np.asarray(y, dtype=float) - self.median_) / self.mad_)

    def inverse(self, z: np.ndarray) -> np.ndarray:
        return np.sinh(z) * self.mad_ + self.median_


def assert_before(day: np.ndarray, fit_rows: np.ndarray, eval_rows: np.ndarray) -> None:
    """Fail loudly if fitted rows are not strictly earlier than evaluated rows."""
    if day[fit_rows].max() >= day[eval_rows].min():
        raise LeakageError("Data pro fit nejsou celá před vyhodnocovaným obdobím.")


def offered_zero_as_missing(frame: pd.DataFrame, train_mask: np.ndarray) -> pd.DataFrame:
    """Copy of the frame with exact zeros in aFRR_Offered_* replaced by the training median of non-zeros."""
    out = frame.copy()
    for col in AFRR_OFFERED_COLS:
        values = out[col].mask(out[col] == 0)
        out[col] = values.fillna(values[train_mask].median())
    return out


# --- LEAR a LightGBM ------------------------------------------------------------

LEAR_N_ALPHAS = 40


def _lear_design(block: np.ndarray, price_idx: list[int], scaler: AsinhScaler) -> np.ndarray:
    """Apply the target transform to lagged-price columns (as in LEAR)."""
    out = block.copy()
    out[:, price_idx] = scaler.transform(out[:, price_idx])
    return out


def lear_forecast(frame: pd.DataFrame, cols: list[str], m: dict) -> tuple[pd.Series, pd.DataFrame, float]:
    """Per-hour LEAR: alpha chosen on validation, refit on train+valid, forecast test.

    Returns test predictions (NaN outside test), the final Lasso coefficients
    (standardised features x 24 hours) and the validation MAE of the train-only fit.
    """
    y = frame["y"].to_numpy()
    day = frame["day"].to_numpy()
    hour = frame["hour"].to_numpy()
    data = frame[cols].to_numpy(float)
    price_idx = [i for i, c in enumerate(cols) if c.startswith("price_")]
    assert_before(day, m["train"], m["valid"])
    assert_before(day, m["train"] | m["valid"], m["test"])
    pred = np.full(len(frame), np.nan)
    val_pred = np.full(len(frame), np.nan)
    coefs = {}
    for h in range(24):
        tr, va, te = (m[s] & (hour == h) for s in ("train", "valid", "test"))
        # 1) Výběr alfy: transformace, standardizace i Lasso jen na tréninku.
        tf = AsinhScaler().fit(y[tr])
        x_tr = _lear_design(data[tr], price_idx, tf)
        sc = StandardScaler().fit(x_tr)
        z_tr = tf.transform(y[tr])
        alphas, path, _ = lasso_path(sc.transform(x_tr), z_tr - z_tr.mean(),
                                     alphas=LEAR_N_ALPHAS, eps=1e-4, max_iter=5000)
        z_va = sc.transform(_lear_design(data[va], price_idx, tf)) @ path + z_tr.mean()
        val_mae = np.abs(tf.inverse(z_va) - y[va][:, None]).mean(axis=0)
        alpha = alphas[np.argmin(val_mae)]
        val_pred[va] = tf.inverse(z_va[:, np.argmin(val_mae)])
        # 2) Přefitování na trénink + validaci s vybranou alfou.
        fit = tr | va
        tf = AsinhScaler().fit(y[fit])
        x_fit = _lear_design(data[fit], price_idx, tf)
        sc = StandardScaler().fit(x_fit)
        model = Lasso(alpha=alpha, max_iter=20000).fit(sc.transform(x_fit), tf.transform(y[fit]))
        pred[te] = tf.inverse(model.predict(sc.transform(_lear_design(data[te], price_idx, tf))))
        coefs[h] = model.coef_
    return (pd.Series(pred, index=frame.index), pd.DataFrame(coefs, index=cols),
            mae(y[m["valid"]], val_pred[m["valid"]]))


LGBM_BASE = dict(objective="l2", learning_rate=0.05, n_estimators=3000, subsample=0.8,
                 subsample_freq=1, colsample_bytree=0.8, random_state=RANDOM_STATE,
                 n_jobs=4, force_col_wise=True, verbose=-1)
LGBM_GRID = [
    {"num_leaves": 15, "min_child_samples": 20},
    {"num_leaves": 31, "min_child_samples": 50},
    {"num_leaves": 63, "min_child_samples": 100},
]
EARLY_STOPPING_ROUNDS = 100


def lgbm_validate(frame: pd.DataFrame, cols: list[str], m: dict, params: dict) -> tuple[float, int]:
    """Fit on train with early stopping on validation; return validation MAE and best round."""
    y = frame["y"].to_numpy()
    data = frame[cols].to_numpy(float)
    assert_before(frame["day"].to_numpy(), m["train"], m["valid"])
    tf = AsinhScaler().fit(y[m["train"]])
    model = lgb.LGBMRegressor(**LGBM_BASE, **params)
    model.fit(data[m["train"]], tf.transform(y[m["train"]]),
              eval_X=data[m["valid"]], eval_y=tf.transform(y[m["valid"]]),
              callbacks=[lgb.early_stopping(EARLY_STOPPING_ROUNDS, verbose=False)])
    val_pred = tf.inverse(model.predict(data[m["valid"]], num_iteration=model.best_iteration_))
    return mae(y[m["valid"]], val_pred), int(model.best_iteration_)


def lgbm_forecast(frame: pd.DataFrame, cols: list[str], m: dict, params: dict,
                  n_rounds: int) -> tuple[pd.Series, lgb.LGBMRegressor]:
    """Refit on train+valid with a fixed number of rounds and forecast the test period."""
    y = frame["y"].to_numpy()
    data = frame[cols].to_numpy(float)
    fit = m["train"] | m["valid"]
    assert_before(frame["day"].to_numpy(), fit, m["test"])
    tf = AsinhScaler().fit(y[fit])
    model = lgb.LGBMRegressor(**{**LGBM_BASE, "n_estimators": n_rounds}, **params)
    model.fit(data[fit], tf.transform(y[fit]))
    pred = np.full(len(frame), np.nan)
    pred[m["test"]] = tf.inverse(model.predict(data[m["test"]]))
    return pd.Series(pred, index=frame.index), model


def tune_lgbm(features: dict, masks: dict) -> tuple[pd.DataFrame, dict]:
    """Grid search of LightGBM hyperparameters on validation (spec M4), per country."""
    rows = {}
    for c in COUNTRIES:
        frame, meta = features[c]
        cols = spec_columns(meta, "M4", "LGBM")
        for i, params in enumerate(LGBM_GRID):
            val_mae, rounds = lgbm_validate(frame, cols, masks[c], params)
            rows[(COUNTRY_NAMES[c], i)] = {**params, "MAE validace": val_mae, "stromů": rounds}
    table = pd.DataFrame(rows).T
    best = {c: {k: int(v) for k, v in table.loc[COUNTRY_NAMES[c]]
                .sort_values("MAE validace").iloc[0][["num_leaves", "min_child_samples"]].items()}
            for c in COUNTRIES}
    return table, best


def run_specs(frame: pd.DataFrame, meta: dict, m: dict, params: dict,
              specs: list[str]) -> tuple[dict, dict, dict, dict]:
    """Fit LEAR and LightGBM for each specification.

    Returns test predictions, LEAR coefficients, LightGBM models and validation MAE
    of the train-only fits. Naive benchmarks M0w (week) and M0d (day) are added.
    """
    preds, coefs, models, val_scores = {}, {}, {}, {}
    frame_nan = offered_zero_as_missing(frame, m["train"])
    for spec in specs:
        data = frame_nan if spec == "M3nan" else frame
        cols = spec_columns(meta, spec, "LEAR")
        preds[("LEAR", spec)], coefs[spec], val_scores[("LEAR", spec)] = lear_forecast(data, cols, m)
        cols = spec_columns(meta, spec, "LGBM")
        val_scores[("LGBM", spec)], rounds = lgbm_validate(data, cols, m, params)
        preds[("LGBM", spec)], models[spec] = lgbm_forecast(data, cols, m, params, rounds)
    preds[("naivní", "M0w")] = frame["price_slot_d7"].where(m["test"])
    preds[("naivní", "M0d")] = frame["price_slot_d1"].where(m["test"])
    return preds, coefs, models, val_scores


# --- Vyhodnocení a předávání výsledků mezi notebooky ------------------------------------

def metrics_table(frame: pd.DataFrame, preds: dict, test_mask: np.ndarray) -> pd.DataFrame:
    """MAE, rMAE (vs. weekly naive on the same period) and RMSE for every model and period."""
    y = frame["y"].to_numpy()
    rows = []
    for period, rows_mask in evaluation_periods(frame, test_mask).items():
        naive_mae = mae(y[rows_mask], preds[("naivní", "M0w")].to_numpy()[rows_mask])
        for (family, spec), pred in preds.items():
            p = pred.to_numpy()[rows_mask]
            rows.append({"rodina": family, "model": spec, "období": period,
                         "MAE": mae(y[rows_mask], p), "rMAE": mae(y[rows_mask], p) / naive_mae,
                         "RMSE": rmse(y[rows_mask], p)})
    return pd.DataFrame(rows)


def all_metrics(features: dict, preds: dict, masks: dict) -> pd.DataFrame:
    """metrics_table for all countries in one long table with a 'země' column."""
    return pd.concat({c: metrics_table(features[c][0], preds[c], masks[c]["test"]) for c in COUNTRIES},
                     names=["země", None]).reset_index(level=0)


def block_gains(metrics_df: pd.DataFrame, period: str = "test") -> pd.DataFrame:
    """Change of MAE (EUR/MWh) from adding each block, cumulatively and alone on top of M1."""
    sub = metrics_df[metrics_df["období"] == period].set_index(["země", "rodina", "model"])["MAE"].sort_index()
    rows = []
    for (country, family), _ in sub.groupby(level=[0, 1]):
        if family not in ("LEAR", "LGBM"):
            continue
        s = sub.loc[(country, family)]
        rows.append({"země": country, "rodina": family,
                     ("počasí", "kumulativně"): s["M2"] - s["M1"],
                     ("počasí", "samostatně"): s["M2"] - s["M1"],
                     ("aFRR", "kumulativně"): s["M3"] - s["M2"],
                     ("aFRR", "samostatně"): s["M1A"] - s["M1"],
                     ("povolenka", "kumulativně"): s["M4"] - s["M3"],
                     ("povolenka", "samostatně"): s["M1E"] - s["M1"]})
    out = pd.DataFrame(rows).set_index(["země", "rodina"])
    out.columns = pd.MultiIndex.from_tuples(out.columns)
    return out.reindex(COUNTRIES, level=0)


def dm_table(frame: pd.DataFrame, preds: dict, test_mask: np.ndarray,
             comparisons: list[tuple[str, str]], families=("LEAR", "LGBM")) -> pd.DataFrame:
    """DM tests (B better than A) on the test period for the listed spec pairs."""
    y = frame["y"].to_numpy()[test_mask]
    day = frame["day"].to_numpy()[test_mask]
    hour = frame["hour"].to_numpy()[test_mask]
    rows = []
    for family in families:
        for a, b in comparisons:
            fa = "naivní" if a.startswith("M0") else family
            pa = preds[(fa, a)].to_numpy()[test_mask]
            pb = preds[(family, b)].to_numpy()[test_mask]
            rows.append({"rodina": family, "A": SPEC_LABELS[a], "B": SPEC_LABELS[b],
                         "ΔMAE (B-A)": mae(y, pb) - mae(y, pa), **dm_test(y, pa, pb, day, hour)})
    return pd.DataFrame(rows)


def export_predictions(frame: pd.DataFrame, preds: dict, test_mask: np.ndarray, path: Path) -> None:
    """Save test-period actuals and model predictions (columns '<family>_<spec>') to CSV."""
    out = pd.DataFrame({"y": frame["y"], "day": frame["day"], "hour": frame["hour"]})[test_mask]
    for (family, spec), pred in preds.items():
        out[f"{family}_{spec}"] = pred[test_mask]
    out.to_csv(path)


def load_predictions(path: Path, index: pd.DatetimeIndex) -> dict:
    """Read predictions saved by export_predictions back into {(family, spec): Series on `index`}."""
    saved = pd.read_csv(path, index_col=0, parse_dates=True)
    model_cols = [c for c in saved.columns if c not in ("y", "day", "hour")]
    return {tuple(c.split("_", 1)): saved[c].reindex(index) for c in model_cols}
