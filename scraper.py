#!/usr/bin/env python3
"""Scraper de LiveSoccerTV (/es/) -> partidos.json para OwnTV.

Extrae los partidos de hoy y los próximos días junto con su tabla completa de
canales internacionales (ES, UK, US, DE, FR, IT, PT, LATAM, etc.) y genera un
JSON ligero listo para publicarse en GitHub Pages o servirse por FastAPI.

Usa `curl_cffi` (suplantación TLS de Chrome) cuando está instalado para evitar
bloqueos antibots, con fallback automático a `requests` y `urllib`.
"""

from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timedelta, timezone
import html as html_lib
import json
import logging
from pathlib import Path
import random
import re
import sys
import time
from typing import Any

try:
    from bs4 import BeautifulSoup  # type: ignore
except ImportError:
    BeautifulSoup = None  # type: ignore

try:
    from curl_cffi import requests as cffi_requests  # type: ignore
except ImportError:
    cffi_requests = None

try:
    import requests as std_requests  # type: ignore
except ImportError:
    std_requests = None

import urllib.error
import urllib.request

BASE_URL = "https://www.livesoccertv.com"
DEFAULT_UA = (
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)

# Mapa de la clase CSS de bandera en LiveSoccerTV (<span class="flag spain">) a código ISO-2.
# Nota: OwnTV usa "UK" para Reino Unido además de "GB", así que normalizamos a "UK" para encajar
# directamente con los prefijos IPTV ("UK| TNT Sports 1") y los filtros de país de OwnTV.
FLAG_TO_ISO: dict[str, str] = {
    "spain": "ES",
    "great-britain": "UK",
    "united-kingdom": "UK",
    "england": "UK",
    "scotland": "UK",
    "wales": "UK",
    "usa": "US",
    "united-states": "US",
    "germany": "DE",
    "france": "FR",
    "italy": "IT",
    "portugal": "PT",
    "argentina": "AR",
    "mexico": "MX",
    "colombia": "CO",
    "chile": "CL",
    "brazil": "BR",
    "netherlands": "NL",
    "belgium": "BE",
    "austria": "AT",
    "switzerland": "CH",
    "turkey": "TR",
    "poland": "PL",
    "sweden": "SE",
    "norway": "NO",
    "denmark": "DK",
    "finland": "FI",
    "ireland-republic": "IE",
    "ireland": "IE",
    "canada": "CA",
    "australia": "AU",
    "new-zealand": "NZ",
    "saudi-arabia": "SA",
    "qatar": "QA",
    "united-arab-emirates": "AE",
    "egypt": "EG",
    "morocco": "MA",
    "algeria": "DZ",
    "tunisia": "TN",
    "greece": "GR",
    "romania": "RO",
    "hungary": "HU",
    "czech-republic": "CZ",
    "slovakia": "SK",
    "croatia": "HR",
    "serbia": "RS",
    "slovenia": "SI",
    "bulgaria": "BG",
    "ukraine": "UA",
    "russia": "RU",
    "japan": "JP",
    "south-korea": "KR",
    "china": "CN",
    "india": "IN",
    "indonesia": "ID",
    "malaysia": "MY",
    "singapore": "SG",
    "thailand": "TH",
    "vietnam": "VN",
    "philippines": "PH",
    "hong-kong": "HK",
    "peru": "PE",
    "ecuador": "EC",
    "uruguay": "UY",
    "paraguay": "PY",
    "venezuela": "VE",
    "bolivia": "BO",
    "costa-rica": "CR",
    "guatemala": "GT",
    "honduras": "HN",
    "el-salvador": "SV",
    "nicaragua": "NI",
    "panama": "PA",
    "puerto-rico": "PR",
    "dominican-republic": "DO",
    "south-africa": "ZA",
    "nigeria": "NG",
    "israel": "IL",
    "iceland": "IS",
    "andorra": "AD",
    "luxembourg": "LU",
    "cyprus": "CY",
    "malta": "MT",
    "estonia": "EE",
    "latvia": "LV",
    "lithuania": "LT",
    "bosnia-and-herzegovina": "BA",
    "montenegro": "ME",
    "albania": "AL",
    "north-macedonia": "MK",
    "georgia": "GE",
    "armenia": "AM",
    "azerbaijan": "AZ",
    "kazakhstan": "KZ",
    "jordan": "JO",
    "kuwait": "KW",
    "bahrain": "BH",
    "oman": "OM",
    "lebanon": "LB",
    "iraq": "IQ",
    "iran": "IR",
    "syria": "SY",
    "yemen": "YE",
    "libya": "LY",
    "palestine": "PS",
    "sudan": "SD",
    "south-sudan": "SS",
    "somalia": "SO",
    "djibouti": "DJ",
    "mauritania": "MR",
    "chad": "TD",
    "liechtenstein": "LI",
    "belarus": "BY",
    "chinese-taipei": "TW",
    "taiwan": "TW",
    "cambodia": "KH",
    "brunei-darussalam": "BN",
    "laos": "LA",
    "myanmar": "MM",
    "macau": "MO",
    "bangladesh": "BD",
    "pakistan": "PK",
    "sri-lanka": "LK",
    "nepal": "NP",
    "kenya": "KE",
    "ghana": "GH",
    "cameroon": "CM",
    "senegal": "SN",
    "ivory-coast": "CI",
    "tanzania": "TZ",
    "uganda": "UG",
    "zambia": "ZM",
    "zimbabwe": "ZW",
    "angola": "AO",
    "mozambique": "MZ",
    "kosovo": "XK",
    "moldova": "MD",
    "faroe-islands": "FO",
    "san-marino": "SM",
    "gibraltar": "GI",
    "jamaica": "JM",
    "trinidad-and-tobago": "TT",
    "bahamas": "BS",
    "barbados": "BB",
    "seychelles": "SC",
    "suriname": "SR",
    "cuba": "CU",
    "haiti": "HT",
    "bermuda": "BM",
    "aruba": "AW",
    "curacao": "CW",
    "anguilla": "AI",
    "antigua-and-barbuda": "AG",
    "british-virgin-islands": "VG",
    "cayman-islands": "KY",
    "dominica": "DM",
    "grenada": "GD",
    "montserrat": "MS",
    "saint-kitts-and-nevis": "KN",
    "saint-lucia": "LC",
    "st-vincent-grenadines": "VC",
    "turks-and-caicos-islands": "TC",
    "international": "INT",
}

# Países priorizados en el orden del JSON para facilitar inspección y depuración.
PREFERRED_COUNTRY_ORDER = ["ES", "UK", "US", "DE", "FR", "IT", "PT", "AR", "MX", "CO", "CL", "BR"]

# Competiciones prioritarias cuando se limita --max-matches.
PRIORITY_LEAGUE_KEYWORDS = (
    "laliga",
    "la liga",
    "segunda división",
    "copa del rey",
    "supercopa",
    "champions league",
    "liga de campeones",
    "europa league",
    "liga europa",
    "conference league",
    "liga de la conferencia",
    "premier league",
    "fa cup",
    "efl cup",
    "serie a",
    "bundesliga",
    "ligue 1",
    "primeira liga",
    "eredivisie",
    "libertadores",
    "sudamericana",
    "liga mx",
    "major league soccer",
    "mls",
    "copa mundial",
    "world cup",
    "eurocopa",
    "nations league",
    "copa américa",
    "liga profesional",
    "brasileirão",
)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%H:%M:%S",
)
log = logging.getLogger("livesoccertv-scraper")


class HttpFetcher:
    """Cliente HTTP con reintentos, suplantación TLS vía curl_cffi y fallbacks."""

    def __init__(self, timeout: int = 25, retries: int = 3) -> None:
        self.timeout = timeout
        self.retries = retries
        self.headers = {
            "User-Agent": DEFAULT_UA,
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "es-ES,es;q=0.9,en;q=0.8",
            "Cache-Control": "no-cache",
        }
        if cffi_requests is not None:
            self.backend = "curl_cffi"
        elif std_requests is not None:
            self.backend = "requests"
        else:
            self.backend = "urllib"
        log.info("HTTP backend: %s (bs4=%s)", self.backend, BeautifulSoup is not None)

    def get(self, url: str) -> str | None:
        for attempt in range(1, self.retries + 1):
            try:
                if self.backend == "curl_cffi":
                    resp = cffi_requests.get(
                        url,
                        headers=self.headers,
                        impersonate="chrome",
                        timeout=self.timeout,
                    )
                    status = resp.status_code
                    body = resp.text
                elif self.backend == "requests":
                    resp = std_requests.get(url, headers=self.headers, timeout=self.timeout)
                    status = resp.status_code
                    body = resp.text
                else:
                    req = urllib.request.Request(url, headers=self.headers)
                    with urllib.request.urlopen(req, timeout=self.timeout) as r:
                        status = r.status
                        body = r.read().decode("utf-8", errors="replace")

                if status == 200 and body:
                    return body
                if status in (429, 500, 502, 503, 504):
                    wait = (1.5 ** attempt) + random.uniform(0.2, 0.8)
                    log.warning("HTTP %s en %s (intento %d/%d), esperando %.1fs", status, url, attempt, self.retries, wait)
                    time.sleep(wait)
                    continue
                log.warning("HTTP %s en %s", status, url)
                return None
            except Exception as exc:
                wait = (1.5 ** attempt) + random.uniform(0.2, 0.8)
                log.warning("Error descargando %s (intento %d/%d): %s", url, attempt, self.retries, exc)
                if attempt < self.retries:
                    time.sleep(wait)
        return None


def _clean_text(text: str) -> str:
    return re.sub(r"\s+", " ", html_lib.unescape(text or "")).strip()


def _split_teams(title: str) -> tuple[str, str] | None:
    clean = _clean_text(title)
    for sep in (" vs ", " vs. ", " - "):
        if sep in clean:
            parts = clean.split(sep, 1)
            home, away = parts[0].strip(), parts[1].strip()
            if home and away:
                return home, away
    return None


def _dv_to_iso_utc(dv_ms: str | None) -> str | None:
    if not dv_ms or not dv_ms.isdigit():
        return None
    try:
        dt = datetime.fromtimestamp(int(dv_ms) / 1000.0, tz=timezone.utc)
        return dt.strftime("%Y-%m-%dT%H:%M:%SZ")
    except (ValueError, OSError):
        return None


def _normalize_country_code(flag_classes: list[str], country_label: str) -> str | None:
    for cls in flag_classes:
        key = cls.strip().lower()
        if key == "flag":
            continue
        if key in FLAG_TO_ISO:
            return FLAG_TO_ISO[key]
    label = _clean_text(country_label).lower()
    fallback = {
        "españa": "ES",
        "spain": "ES",
        "gran bretaña": "UK",
        "reino unido": "UK",
        "ee. uu.": "US",
        "estados unidos": "US",
        "alemania": "DE",
        "francia": "FR",
        "italia": "IT",
        "portugal": "PT",
        "países bajos": "NL",
        "bélgica": "BE",
        "suiza": "CH",
        "austria": "AT",
        "turquía": "TR",
        "méxico": "MX",
        "argentina": "AR",
        "brasil": "BR",
        "colombia": "CO",
        "chile": "CL",
        "perú": "PE",
        "ecuador": "EC",
        "uruguay": "UY",
        "canadá": "CA",
    }
    return fallback.get(label)


def _sort_channels_by_country(channels: dict[str, list[str]]) -> dict[str, list[str]]:
    order_index = {code: idx for idx, code in enumerate(PREFERRED_COUNTRY_ORDER)}

    def sort_key(code: str) -> tuple[int, str]:
        return (order_index.get(code, 999), code)

    out: dict[str, list[str]] = {}
    for code in sorted(channels.keys(), key=sort_key):
        deduped: list[str] = []
        seen: set[str] = set()
        for ch in channels[code]:
            name = _clean_text(ch)
            low = name.lower()
            if name and low not in seen:
                seen.add(low)
                deduped.append(name)
        if deduped:
            out[code] = deduped
    return out


def parse_schedule_html(page_html: str) -> list[dict[str, Any]]:
    """Extrae la lista de partidos de una página de programación (/es/ o /es/schedules/YYYY-MM-DD/)."""
    matches: list[dict[str, Any]] = []
    seen_ids: set[str] = set()

    if BeautifulSoup is not None:
        soup = BeautifulSoup(page_html, "html.parser")
        current_league = ""
        for tr in soup.find_all("tr"):
            classes = tr.get("class") or []
            if "sortable_comp" in classes:
                span = tr.find("span", class_="flag")
                if span:
                    current_league = _clean_text(span.get_text())
                continue

            match_id = tr.get("id")
            if not match_id or not str(match_id).isdigit() or match_id in seen_ids:
                continue

            link = tr.find("a", href=re.compile(r"^/es/match/"))
            if not link:
                continue

            teams = _split_teams(link.get("title") or link.get_text())
            if not teams:
                continue

            ts_span = tr.find("span", class_="ts")
            kickoff_utc = _dv_to_iso_utc(ts_span.get("dv") if ts_span else None)
            if not kickoff_utc:
                continue

            href = str(link.get("href", "")).split("#", 1)[0]
            fallback_channels: list[str] = []
            ch_div = tr.find("div", class_="mchannels")
            if ch_div:
                for a in ch_div.find_all("a"):
                    name = _clean_text(a.get_text())
                    if name:
                        fallback_channels.append(name)

            seen_ids.add(str(match_id))
            matches.append(
                {
                    "id": str(match_id),
                    "league": current_league,
                    "home": teams[0],
                    "away": teams[1],
                    "kickoff_utc": kickoff_utc,
                    "url": f"{BASE_URL}{href}",
                    "has_tv": tr.get("data-has-tv") == "1" or bool(fallback_channels),
                    "fallback_channels": fallback_channels,
                }
            )
        return matches

    # Fallback sin BeautifulSoup (stdlib regex sobre el HTML estructurado de LiveSoccerTV).
    row_pattern = re.compile(r"<tr\b([^>]*)>(.*?)</tr>", re.S | re.I)
    current_league = ""
    for attrs, body in row_pattern.findall(page_html):
        if "sortable_comp" in attrs:
            comp_m = re.search(r'<span[^>]*class=["\'][^"\']*flag[^"\']*["\'][^>]*>(.*?)</span>', body, re.S | re.I)
            if comp_m:
                current_league = _clean_text(re.sub(r"<[^>]+>", "", comp_m.group(1)))
            continue

        id_m = re.search(r'\bid=["\'](\d+)["\']', attrs)
        if not id_m:
            continue
        match_id = id_m.group(1)
        if match_id in seen_ids:
            continue

        link_m = re.search(
            r'<a\s+href=["\'](/es/match/[^"\'#]+)(?:#[^"\']*)?["\'][^>]*title=["\']([^"\']+)["\']',
            body,
            re.S | re.I,
        )
        if not link_m:
            continue
        href, title = link_m.group(1), link_m.group(2)
        teams = _split_teams(title)
        if not teams:
            continue

        dv_m = re.search(r'\bdv=["\'](\d{12,14})["\']', body)
        kickoff_utc = _dv_to_iso_utc(dv_m.group(1) if dv_m else None)
        if not kickoff_utc:
            continue

        fallback_channels: list[str] = []
        ch_block = re.search(r'<div[^>]*class=["\'][^"\']*mchannels[^"\']*["\'][^>]*>(.*?)</div>', body, re.S | re.I)
        if ch_block:
            for ch_text in re.findall(r"<a\b[^>]*>(.*?)</a>", ch_block.group(1), re.S | re.I):
                cleaned = _clean_text(re.sub(r"<[^>]+>", "", ch_text))
                if cleaned:
                    fallback_channels.append(cleaned)

        has_tv = 'data-has-tv="1"' in attrs or "data-has-tv='1'" in attrs or bool(fallback_channels)
        seen_ids.add(match_id)
        matches.append(
            {
                "id": match_id,
                "league": current_league,
                "home": teams[0],
                "away": teams[1],
                "kickoff_utc": kickoff_utc,
                "url": f"{BASE_URL}{href}",
                "has_tv": has_tv,
                "fallback_channels": fallback_channels,
            }
        )
    return matches


def parse_match_channels_html(match_html: str) -> dict[str, list[str]]:
    """Extrae la tabla completa de cobertura internacional (`ichannels`) de una página de partido."""
    channels_by_country: dict[str, list[str]] = {}

    if BeautifulSoup is not None:
        soup = BeautifulSoup(match_html, "html.parser")
        table = soup.find("table", class_=re.compile(r"\bichannels\b"))
        if not table:
            return {}
        for tr in table.find_all("tr"):
            tds = tr.find_all("td")
            if len(tds) < 2:
                continue
            flag_span = tds[0].find("span", class_="flag")
            flag_classes = (flag_span.get("class") or []) if flag_span else []
            country_label = flag_span.get_text() if flag_span else tds[0].get_text()
            iso = _normalize_country_code(list(flag_classes), country_label)
            if not iso:
                continue
            ch_names = [_clean_text(a.get_text()) for a in tds[1].find_all("a")]
            ch_names = [c for c in ch_names if c]
            if ch_names:
                channels_by_country.setdefault(iso, []).extend(ch_names)
        return _sort_channels_by_country(channels_by_country)

    # Fallback sin BeautifulSoup
    tbl_m = re.search(r"<table[^>]*class=['\"][^'\"]*ichannels[^'\"]*['\"][^>]*>(.*?)</table>", match_html, re.S | re.I)
    if not tbl_m:
        return {}
    for tr_body in re.findall(r"<tr\b[^>]*>(.*?)</tr>", tbl_m.group(1), re.S | re.I):
        tds = re.findall(r"<td\b[^>]*>(.*?)</td>", tr_body, re.S | re.I)
        if len(tds) < 2:
            continue
        flag_m = re.search(r"<span[^>]*class=['\"]([^'\"]*)['\"][^>]*>(.*?)</span>", tds[0], re.S | re.I)
        flag_classes = flag_m.group(1).split() if flag_m else []
        country_label = re.sub(r"<[^>]+>", "", flag_m.group(2)) if flag_m else re.sub(r"<[^>]+>", "", tds[0])
        iso = _normalize_country_code(flag_classes, country_label)
        if not iso:
            continue
        ch_names = [
            _clean_text(re.sub(r"<[^>]+>", "", raw))
            for raw in re.findall(r"<a\b[^>]*>(.*?)</a>", tds[1], re.S | re.I)
        ]
        ch_names = [c for c in ch_names if c]
        if ch_names:
            channels_by_country.setdefault(iso, []).extend(ch_names)
    return _sort_channels_by_country(channels_by_country)


def _league_priority(league_name: str) -> int:
    low = league_name.lower()
    for idx, kw in enumerate(PRIORITY_LEAGUE_KEYWORDS):
        if kw in low:
            return idx
    return 999


def scrape(
    days: int = 2,
    max_matches: int = 160,
    workers: int = 4,
    delay_ms: int = 150,
    skip_details: bool = False,
) -> dict[str, Any]:
    fetcher = HttpFetcher()
    now_utc = datetime.now(timezone.utc)

    raw_matches: list[dict[str, Any]] = []
    seen_ids: set[str] = set()

    # 1. Descargar la programación de hoy + próximos días.
    urls: list[str] = []
    for offset in range(days):
        day_str = (now_utc + timedelta(days=offset)).strftime("%Y-%m-%d")
        urls.append(f"{BASE_URL}/es/schedules/{day_str}/")

    for url in urls:
        log.info("Descargando programación: %s", url)
        html = fetcher.get(url)
        if not html:
            continue
        parsed = parse_schedule_html(html)
        log.info("  -> %d partidos encontrados en %s", len(parsed), url)
        for m in parsed:
            if m["id"] not in seen_ids:
                seen_ids.add(m["id"])
                raw_matches.append(m)

    # Si /es/schedules/ no devolvió nada, intentar la portada /es/.
    if not raw_matches:
        log.info("Sin partidos en /es/schedules/, intentando portada %s/es/", BASE_URL)
        home_html = fetcher.get(f"{BASE_URL}/es/")
        if home_html:
            raw_matches = parse_schedule_html(home_html)

    # Priorizar partidos con TV y de ligas principales primero.
    with_tv = [m for m in raw_matches if m.get("has_tv")]
    with_tv.sort(key=lambda m: (_league_priority(m["league"]), m["kickoff_utc"]))
    selected = with_tv[:max_matches] if max_matches > 0 else with_tv
    log.info("Seleccionados %d/%d partidos con TV para extraer cobertura internacional.", len(selected), len(raw_matches))

    # 2. Para cada partido, obtener la tabla internacional completa de canales.
    def enrich(item: dict[str, Any]) -> dict[str, Any]:
        channels: dict[str, list[str]] = {}
        if not skip_details:
            if delay_ms > 0:
                time.sleep(random.uniform(delay_ms * 0.5, delay_ms * 1.5) / 1000.0)
            detail_html = fetcher.get(item["url"])
            if detail_html:
                channels = parse_match_channels_html(detail_html)
        if not channels and item.get("fallback_channels"):
            channels = {"INT": item["fallback_channels"]}
        return {
            "id": item["id"],
            "league": item["league"],
            "home": item["home"],
            "away": item["away"],
            "kickoff_utc": item["kickoff_utc"],
            "url": item["url"],
            "channels": channels,
        }

    enriched: list[dict[str, Any]] = []
    if skip_details or workers <= 1:
        for idx, item in enumerate(selected, start=1):
            enriched.append(enrich(item))
            if idx % 25 == 0:
                log.info("Progreso: %d/%d partidos procesados", idx, len(selected))
    else:
        with ThreadPoolExecutor(max_workers=workers) as pool:
            futures = [pool.submit(enrich, item) for item in selected]
            for idx, fut in enumerate(as_completed(futures), start=1):
                try:
                    enriched.append(fut.result())
                except Exception as exc:
                    log.warning("Error enriqueciendo partido: %s", exc)
                if idx % 25 == 0 or idx == len(selected):
                    log.info("Progreso: %d/%d partidos procesados", idx, len(selected))

    # Mantener solo partidos que tengan al menos un canal listado, ordenados por hora de inicio.
    final_matches = [m for m in enriched if m["channels"]]
    final_matches.sort(key=lambda m: (m["kickoff_utc"], m["league"], m["home"]))

    return {
        "updated_at": now_utc.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "source": f"{BASE_URL}/es/",
        "matches_count": len(final_matches),
        "matches": final_matches,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Genera partidos.json desde LiveSoccerTV (/es/).")
    parser.add_argument("--days", type=int, default=2, help="Número de días a scrapear desde hoy (por defecto: 2).")
    parser.add_argument("--max-matches", type=int, default=160, help="Máximo de partidos a enriquecer con cobertura internacional (0 = todos).")
    parser.add_argument("--workers", type=int, default=2, help="Hilos concurrentes para páginas de partido (por defecto: 2).")
    parser.add_argument("--delay-ms", type=int, default=600, help="Pausa media entre peticiones por hilo en ms (por defecto: 600).")
    parser.add_argument("--skip-details", action="store_true", help="No entrar en cada página de partido (solo canales de portada).")
    parser.add_argument("--compact", action="store_true", help="Guardar JSON minificado para descarga más rápida en Android TV.")
    parser.add_argument("--output", type=Path, default=Path("docs/partidos.json"), help="Ruta de salida del JSON.")
    args = parser.parse_args(argv)

    data = scrape(
        days=args.days,
        max_matches=args.max_matches,
        workers=args.workers,
        delay_ms=args.delay_ms,
        skip_details=args.skip_details,
    )

    if data["matches_count"] == 0:
        log.error("No se extrajo ningún partido; no se sobrescribe %s.", args.output)
        return 1

    args.output.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = args.output.with_suffix(".json.tmp")
    if args.compact:
        serialized = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    else:
        serialized = json.dumps(data, ensure_ascii=False, indent=2) + "\n"
    tmp_path.write_text(serialized, encoding="utf-8")
    tmp_path.replace(args.output)
    log.info("Guardado %s con %d partidos.", args.output, data["matches_count"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
