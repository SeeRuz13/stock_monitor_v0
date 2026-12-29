"""
Dati per il report del mattino (indici, settori, titoli, termometro, sistema).

Gira su GitHub Actions (workflow "Report mercati") perche' Yahoo Finance e'
raggiungibile solo da li'. Scrive in docs/report/ un file JSON per sezione,
nel formato {"rows": [...], "meta": [...]}, che poi viene caricato nella
pagina del report. Nessun importo personale: solo prezzi e variazioni.
"""

import json
import math
import os
from datetime import datetime, timezone

import pandas as pd

from common import BASE_DIR as ROOT, download_history, last_date, load_config, load_json, refresh_stale
from indicators import sma
from pac import market_state

OUT_DIR = os.path.join(ROOT, "docs", "report")

# (ticker Yahoo, nome, gruppo)
TILES = [
    ("FTSEMIB.MI", "FTSE MIB", "Europa"),
    ("^STOXX50E", "Euro Stoxx 50", "Europa"),
    ("^GDAXI", "DAX", "Europa"),
    ("^GSPC", "S&P 500", "USA"),
    ("^IXIC", "Nasdaq", "USA"),
    ("^N225", "Nikkei 225", "Asia"),
    ("^VIX", "VIX (paura)", "Rischio"),
    ("EURUSD=X", "EUR/USD", "Valute e materie prime"),
    ("GC=F", "Oro", "Valute e materie prime"),
    ("BZ=F", "Petrolio Brent", "Valute e materie prime"),
    ("^TNX", "Rendimento USA 10 anni", "Tassi"),
    ("BTC-USD", "Bitcoin", "Cripto"),
]

SECTORS = [
    ("XLK", "Tecnologia"), ("XLC", "Comunicazione"), ("XLY", "Consumi discrezionali"),
    ("XLF", "Finanza"), ("XLV", "Salute"), ("XLI", "Industria"), ("XLE", "Energia"),
    ("XLB", "Materiali"), ("XLP", "Beni di prima necessità"), ("XLU", "Utility"),
    ("XLRE", "Immobiliare"),
]

# indice di riferimento per capire qual e' l'ultima seduta di ogni mercato
MARKET_INDEX = {"IT": "FTSEMIB.MI", "EU": "^STOXX50E", "US": "^GSPC"}

HISTORY_SESSIONS = 66  # circa 3 mesi per i mini grafici


def pct(a, b):
    if a is None or b is None or not b or any(math.isnan(x) for x in (a, b)):
        return None
    return round((a / b - 1) * 100, 2)


def changes(close: pd.Series) -> dict:
    close = close.dropna()
    last = float(close.iloc[-1])
    prev = float(close.iloc[-2]) if len(close) > 1 else None
    m1 = float(close.iloc[-22]) if len(close) > 22 else None
    year_start = close[close.index.year < close.index[-1].year]
    ytd_base = float(year_start.iloc[-1]) if len(year_start) else None
    return {
        "date": close.index[-1].date().isoformat(),
        "last": round(last, 4),
        "chg_pct": pct(last, prev),
        "chg_1m_pct": pct(last, m1),
        "ytd_pct": pct(last, ytd_base),
    }


def meta(source: str, generated: str) -> list:
    with open(os.path.abspath(__file__), encoding="utf-8") as f:
        code = f.read()
    return [
        {"label": "Fonte", "value": source},
        {"label": "Generato", "value": generated},
        {"label": "market_report.py", "value": code, "type": "code", "lang": "python"},
    ]


def write(name: str, rows: list, source: str, generated: str):
    os.makedirs(OUT_DIR, exist_ok=True)
    path = os.path.join(OUT_DIR, f"{name}.json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump({"rows": rows, "meta": meta(source, generated)}, f, ensure_ascii=False, indent=1, allow_nan=False)
    print("Scritto", path, len(rows), "righe")


def main():
    generated = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%MZ")
    config = load_config()
    universe = load_json(os.path.join(ROOT, "universe.json"), {"stocks": []})["stocks"]
    pac_cfg = config.get("pac", {})
    ref = pac_cfg.get("reference_ticker", "CW8.PA")

    tickers = sorted({t for t, _, _ in TILES} | {t for t, _ in SECTORS} | {s["ticker"] for s in universe} | {ref})
    data = download_history(tickers, "2y")

    # il download multiplo a volte non ha le ultime sedute di alcuni titoli
    # (visto con molti .MI fermi a giorni prima): riprova uno per uno rispetto
    # alla seduta piu' recente del loro mercato; quelli ancora indietro non
    # mostrano la variazione del giorno, per non spacciarla per quella di ieri
    stale = set()
    by_market = {}
    for s in universe:
        by_market.setdefault(s.get("market", ""), []).append(s["ticker"])
    for market, group in by_market.items():
        dates = [last_date(data[t]) for t in group if t in data]
        index = MARKET_INDEX.get(market)
        if index in data:
            dates.append(last_date(data[index]))
        if not dates:
            continue
        target = max(dates)
        stale |= set(refresh_stale(data, [t for t in group if t in data and last_date(data[t]) < target], target, "2y"))
    if stale:
        print("Titoli ancora non aggiornati:", ", ".join(sorted(stale)))
    yahoo = "Yahoo Finance (yfinance), prezzi di chiusura rettificati"

    # --- indici e mercati
    tiles, history = [], []
    for order, (t, name, group) in enumerate(TILES):
        if t not in data:
            continue
        close = data[t]["Close"].dropna()
        tiles.append({"order": order, "ticker": t, "name": name, "group": group, **changes(close)})
        for d, v in close.iloc[-HISTORY_SESSIONS:].items():
            history.append({"ticker": t, "date": d.date().isoformat(), "close": round(float(v), 4)})
    write("mercati", tiles, yahoo, generated)
    write("storico", history, yahoo, generated)

    # --- settori USA (ETF Select Sector SPDR)
    sectors = []
    for t, name in SECTORS:
        if t in data:
            c = changes(data[t]["Close"])
            sectors.append({"ticker": t, "sector": name, "chg_pct": c["chg_pct"], "chg_1m_pct": c["chg_1m_pct"], "date": c["date"]})
    write("settori", sectors, yahoo + "; settori USA tramite gli ETF Select Sector SPDR", generated)

    # --- titoli dell'universo
    stocks, above = [], []
    for s in universe:
        t = s["ticker"]
        if t not in data:
            continue
        close = data[t]["Close"].dropna()
        trend = sma(close, 200)
        is_above = bool(close.iloc[-1] > trend.iloc[-1]) if pd.notna(trend.iloc[-1]) else None
        if is_above is not None:
            above.append(is_above)
        c = changes(close)
        stocks.append({"ticker": t, "name": s["name"], "market": s.get("market", ""), "last": c["last"],
                       "chg_pct": None if t in stale else c["chg_pct"], "chg_1m_pct": c["chg_1m_pct"], "above_sma200": is_above, "date": c["date"]})
    write("titoli", stocks, yahoo + "; universo di universe.json", generated)

    # --- termometro
    thermo = {"date": None}
    if "^VIX" in data:
        v = changes(data["^VIX"]["Close"])
        thermo.update({"vix": round(v["last"], 2), "vix_chg_pct": v["chg_pct"], "date": v["date"]})
    thermo["breadth_pct"] = round(sum(above) / len(above) * 100, 1) if above else None
    thermo["breadth_count"] = f"{sum(above)} su {len(above)}"
    if ref in data:
        st = market_state(data[ref]["Close"].dropna(), pac_cfg)
        thermo.update({"world_drawdown_pct": st["drawdown_pct"], "world_above_sma_pct": st["above_sma_pct"],
                       "pac_multiplier": st["multiplier"]})
    write("termometro", [thermo], yahoo + f"; VIX, quota dei titoli dell'universo sopra la media a 200 giorni, {ref} per il PAC", generated)

    # --- il nostro sistema (operazioni simulate e segnali)
    state = load_json(os.path.join(ROOT, "docs", "state.json"), {})
    log = load_json(os.path.join(ROOT, "docs", "swing_log.json"), {"trades": []})
    system = []
    for sct in state.get("setups_today", []) or []:
        if sct.get("eligible"):
            system.append({"kind": "Nuovo segnale", "name": sct.get("name"), "ticker": sct.get("ticker"),
                           "setup": sct.get("setup"), "status": "segnale", "return_pct": None, "days": None,
                           "entry": sct.get("entry"), "stop": sct.get("stop"), "target": sct.get("target")})
    trades = sorted(log.get("trades", []), key=lambda x: x.get("signal_date", ""), reverse=True)
    for tr in trades[:8]:
        if tr.get("status") not in ("open", "pending", "closed"):
            continue
        system.append({"kind": "Operazione simulata", "name": tr.get("name"), "ticker": tr.get("ticker"),
                       "setup": tr.get("setup"), "status": {"open": "aperta", "pending": "in attesa", "closed": "chiusa"}[tr["status"]],
                       "return_pct": tr.get("return_pct"), "days": tr.get("days"), "entry": tr.get("entry"),
                       "stop": tr.get("stop"), "target": tr.get("target"), "exit_reason": tr.get("exit_reason"),
                       "exit_date": tr.get("exit_date")})
    write("sistema", system, "Stato del sistema (docs/state.json, docs/swing_log.json): operazioni simulate, nessun importo", generated)


if __name__ == "__main__":
    main()
