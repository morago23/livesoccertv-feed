#!/usr/bin/env python3
"""Servidor FastAPI opcional por si prefieres alojar partidos.json en tu propio servidor/VPS/NAS.

Uso:
    pip install fastapi uvicorn
    uvicorn server:app --host 0.0.0.0 --port 8080
"""

from __future__ import annotations

import json
from pathlib import Path
import threading
import time

from fastapi import FastAPI, HTTPException
from fastapi.responses import JSONResponse

from scraper import scrape

DATA_FILE = Path("docs/partidos.json")
REFRESH_INTERVAL_SECONDS = 3 * 60 * 60  # 3 horas

app = FastAPI(title="LiveSoccerTV Feed para OwnTV")


def _refresh_loop() -> None:
    while True:
        try:
            data = scrape(days=2, max_matches=160, workers=4)
            if data["matches_count"] > 0:
                DATA_FILE.parent.mkdir(parents=True, exist_ok=True)
                tmp = DATA_FILE.with_suffix(".json.tmp")
                tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
                tmp.replace(DATA_FILE)
        except Exception:
            pass
        time.sleep(REFRESH_INTERVAL_SECONDS)


@app.on_event("startup")
def start_background_scraper() -> None:
    threading.Thread(target=_refresh_loop, daemon=True).start()


@app.get("/partidos.json")
def get_partidos() -> JSONResponse:
    if not DATA_FILE.exists():
        raise HTTPException(status_code=503, detail="partidos.json aún generándose")
    return JSONResponse(content=json.loads(DATA_FILE.read_text(encoding="utf-8")))
