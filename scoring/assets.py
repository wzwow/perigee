"""Asset universe, component weights, and price/COT mappings (see docs/SCORING.md section 6)."""
CCY = ["USD", "EUR", "GBP", "JPY", "CHF", "CAD", "AUD", "NZD"]
COT_KEY = {"EUR": "EUR", "GBP": "GBP", "JPY": "JPY", "CHF": "CHF", "CAD": "CAD", "AUD": "AUD", "NZD": "NZD"}  # USD := 0 (see doc)
# USD value of one unit of currency, from the USD pairs we fetch: (price file, inverted?)
USD_LEG = {"EUR": ("EURUSD", False), "GBP": ("GBPUSD", False), "AUD": ("AUDUSD", False), "NZD": ("NZDUSD", False),
           "JPY": ("USDJPY", True), "CHF": ("USDCHF", True), "CAD": ("USDCAD", True)}
MAJORS = ["EURUSD", "GBPUSD", "USDJPY", "USDCHF", "USDCAD", "AUDUSD", "NZDUSD"]
MINORS = ["EURGBP", "EURJPY", "GBPJPY", "AUDJPY", "CADJPY", "NZDJPY", "CHFJPY", "EURCHF", "EURAUD", "EURCAD",
          "GBPAUD", "GBPCHF", "AUDNZD", "AUDCAD"]
FX = MAJORS + MINORS

W_FX = {"cot": 0.25, "trend": 0.30, "rates": 0.20, "macro": 0.15, "retail": 0.10}
W_METAL = {"cot": 0.25, "trend": 0.25, "real_yield": 0.20, "usd": 0.12, "sentiment": 0.08, "retail": 0.10}
# --- v1.0 hand-set weights (kept for reference and as the baseline of research/tune_weights.py)
W_OIL_V1 = {"cot": 0.25, "trend": 0.30, "macro": 0.15, "usd": 0.15, "sentiment": 0.15}
W_INDEX_V1 = {"cot": 0.25, "trend": 0.30, "macro": 0.20, "sentiment": 0.25}
# --- v1.1: energy and indices re-weighted by the pre-registered walk-forward rule in docs/SCORING.md section 9 (research/tuning_results.json).
# FX, gold/silver and the US 10Y keep their v1.0 weights because tuning did not beat them out of sample. A weight of 0 keeps the
# component computed and shown ("reference only") but it no longer moves the total.
W_OIL = {"cot": 0.0, "trend": 0.0, "macro": 0.80, "usd": 0.20, "sentiment": 0.0}
W_INDEX = {"cot": 0.0, "trend": 0.0, "macro": 0.0, "sentiment": 1.0}
W_YIELD = {"cot": 0.35, "trend": 0.40, "macro": 0.25}

# non-FX assets: name -> (class, label, price file, cot key, invert cot, weights, macro country)
OTHER = {
    "XAUUSD": ("metal", "Gold (COMEX futures GC=F as spot proxy)", "price_GOLD_FUT", "GOLD", False, W_METAL, None),
    "XAGUSD": ("metal", "Silver (COMEX futures SI=F as spot proxy)", "price_SILVER_FUT", "SILVER", False, W_METAL, None),
    "WTI": ("oil", "WTI crude (NYMEX CL=F)", "price_WTI_FUT", "WTI", False, W_OIL, "USD"),
    "SPX": ("index", "S&P 500", "price_SPX", "SP500", False, W_INDEX, "USD"),
    "NDX": ("index", "Nasdaq-100", "price_NDX", "NASDAQ100", False, W_INDEX, "USD"),
    "DJI": ("index", "Dow Jones Industrial Average", "price_DJI", "DOW", False, W_INDEX, "USD"),
    "US10Y": ("yield", "US 10Y Treasury YIELD (higher yield = bullish score)", "price_US10Y_YLD", "UST10Y", True, W_YIELD, "USD"),
}
