"""Open-Meteo weather client + VPD & Canadian FWI."""
from __future__ import annotations

import json
import math
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import httpx

from backend.app.core.config import ROOT_DIR, get_configs, get_settings
from backend.pipelines.health import call_with_fallback
from backend.pipelines.runner import JobContext
from backend.pipelines.watermarks import set_watermark


def compute_vpd_kpa(temp_c: float, rh_pct: float) -> float:
    """Vapour Pressure Deficit (kPa): es = 0.6108 * exp(17.27*T/(T+237.3))."""
    rh = max(1.0, min(100.0, rh_pct))
    es = 0.6108 * math.exp((17.27 * temp_c) / (temp_c + 237.3))
    return round(max(0.0, es * (1.0 - rh / 100.0)), 4)


def compute_canadian_fwi(
    temp_c: float,
    rh_pct: float,
    wind_kmh: float,
    rain_24h_mm: float,
    prev_ffmc: float = 85.0,
    prev_dmc: float = 6.0,
    prev_dc: float = 15.0,
    month: int = 5,
) -> dict[str, float]:
    """Van Wagner (1987) Canadian Forest Fire Weather Index (FFMC, DMC, DC, ISI, BUI, FWI)."""
    rh = max(1.0, min(100.0, rh_pct))
    w = max(0.0, wind_kmh)

    # 1. FFMC
    mo = 147.2 * (101.0 - prev_ffmc) / (59.5 + prev_ffmc)
    if rain_24h_mm > 0.5:
        rf = rain_24h_mm - 0.5
        if mo <= 150.0:
            mr = mo + 42.5 * rf * math.exp(-100.0 / (251.0 - mo)) * (1.0 - math.exp(-6.93 / rf))
        else:
            mr = mo + 42.5 * rf * math.exp(-100.0 / (251.0 - mo)) * (1.0 - math.exp(-6.93 / rf)) + 0.0015 * ((mo - 150.0) ** 2) * math.sqrt(rf)
        mo = min(250.0, mr)

    ed = 0.942 * (rh ** 0.679) + 11.0 * math.exp((rh - 100.0) / 10.0) + 0.18 * (21.1 - temp_c) * (1.0 - math.exp(-0.115 * rh))
    if mo > ed:
        ko = 0.424 * (1.0 - (rh / 100.0) ** 1.7) + 0.0694 * math.sqrt(w) * (1.0 - (rh / 100.0) ** 8)
        kd = ko * 0.581 * math.exp(0.0365 * temp_c)
        m = ed + (mo - ed) * (10.0 ** (-kd))
    else:
        ew = 0.618 * (rh ** 0.753) + 10.0 * math.exp((rh - 100.0) / 10.0) + 0.18 * (21.1 - temp_c) * (1.0 - math.exp(-0.115 * rh))
        if mo < ew:
            k1 = 0.424 * (1.0 - ((100.0 - rh) / 100.0) ** 1.7) + 0.0694 * math.sqrt(w) * (1.0 - ((100.0 - rh) / 100.0) ** 8)
            kw = k1 * 0.581 * math.exp(0.0365 * temp_c)
            m = ew - (ew - mo) * (10.0 ** (-kw))
        else:
            m = mo
    ffmc = max(0.0, min(101.0, 59.5 * (250.0 - m) / (147.2 + m)))

    # 2. DMC
    le = [6.5, 7.5, 9.0, 12.8, 13.9, 13.9, 12.4, 10.9, 9.4, 8.0, 7.0, 6.0][max(0, min(11, month - 1))]
    t_dmc = max(-1.1, temp_c)
    k = 1.894 * (t_dmc + 1.1) * (100.0 - rh) * le * 1e-6
    pr = prev_dmc
    if rain_24h_mm > 1.5:
        re = 0.92 * rain_24h_mm - 1.27
        mo_d = 20.0 + math.exp(5.6348 - prev_dmc / 43.43)
        b = 100.0 / (0.5 + 0.3 * prev_dmc) if prev_dmc <= 33.0 else (14.0 - 1.3 * math.log(prev_dmc) if prev_dmc <= 65.0 else 6.2 * math.log(prev_dmc) - 17.2)
        mr_d = mo_d + 1000.0 * re / (48.77 + b * re)
        pr = max(0.0, 244.72 - 43.43 * math.log(mr_d - 20.0)) if mr_d > 20.0 else 0.0
    dmc = max(0.0, pr + 100.0 * k)

    # 3. DC
    lf = [-1.6, -1.6, -1.6, 0.9, 3.8, 5.8, 6.4, 5.0, 2.4, 0.4, -1.6, -1.6][max(0, min(11, month - 1))]
    t_dc = max(-2.8, temp_c)
    v = max(0.0, 0.36 * (t_dc + 2.8) + lf)
    dr = prev_dc
    if rain_24h_mm > 2.8:
        rd = 0.83 * rain_24h_mm - 1.27
        qo = 800.0 * math.exp(-prev_dc / 400.0)
        qr = qo + 3.937 * rd
        dr = max(0.0, 400.0 * math.log(800.0 / qr))
    dc = max(0.0, dr + 0.5 * v)

    # 4. ISI, BUI, FWI
    f_wind = math.exp(0.05039 * w)
    fm = 147.2 * (101.0 - ffmc) / (59.5 + ffmc)
    f_ff = 91.9 * math.exp(-0.1386 * fm) * (1.0 + (fm ** 5.31) / 4.93e7)
    isi = 0.208 * f_wind * f_ff

    if dmc <= 0.4 * dc:
        bui = (0.8 * dmc * dc) / (dmc + 0.4 * dc) if (dmc + 0.4 * dc) > 0 else 0.0
    else:
        bui = dmc - (1.0 - 0.8 * dc / (dmc + 0.4 * dc)) * (0.92 + (0.0114 * dmc) ** 1.7)
    bui = max(0.0, bui)

    fd = 0.626 * (bui ** 0.809) + 2.0 if bui <= 80.0 else 1000.0 / (25.0 + 108.64 * math.exp(-0.023 * bui))
    b_fwi = 0.1 * isi * fd
    fwi = math.exp(2.72 * ((0.434 * math.log(b_fwi)) ** 0.647)) if b_fwi > 1.0 else b_fwi

    return {
        "ffmc": round(ffmc, 2),
        "dmc": round(dmc, 2),
        "dc": round(dc, 2),
        "isi": round(isi, 2),
        "bui": round(bui, 2),
        "fwi": round(fwi, 2),
    }


class OpenMeteoWeatherClient:
    """Batched, disk-cached Open-Meteo client with exponential backoff on 429/5xx."""

    def __init__(self, cache_path: Path | None = None, max_retries: int = 4) -> None:
        self.cache_path = cache_path or (ROOT_DIR / "data" / "store" / "weather_cache.json")
        self.max_retries = max_retries
        self.cache: dict[str, Any] = {}
        if self.cache_path.is_file():
            try:
                self.cache = json.loads(self.cache_path.read_text(encoding="utf-8"))
            except Exception:
                self.cache = {}

    def _save_cache(self) -> None:
        self.cache_path.parent.mkdir(parents=True, exist_ok=True)
        self.cache_path.write_text(json.dumps(self.cache), encoding="utf-8")

    def fetch_points(self, pts: list[tuple[float, float]], url: str) -> list[dict[str, Any]]:
        params = {
            "latitude": ",".join(f"{la:.3f}" for la, _ in pts),
            "longitude": ",".join(f"{lo:.3f}" for _, lo in pts),
            "hourly": "temperature_2m,relative_humidity_2m,wind_speed_10m,wind_direction_10m,wind_gusts_10m,precipitation,soil_moisture_0_to_7cm",
            "wind_speed_unit": "kmh",
            "timezone": "UTC",
            "forecast_days": 3,
        }
        for attempt in range(1, self.max_retries + 1):
            r = httpx.get(url, params=params, timeout=25.0)
            if r.status_code == 200:
                payload = r.json()
                items = payload if isinstance(payload, list) else [payload]
                self.cache["latest"] = {"fetched_at": datetime.now(timezone.utc).isoformat(), "items": items}
                self._save_cache()
                return items
            if r.status_code in (429, 500, 502, 503, 504) and attempt < self.max_retries:
                time.sleep(min(2 ** attempt, 16))
                continue
            r.raise_for_status()
        return []


def demo_uttarakhand_weather() -> list[dict[str, Any]]:
    """Deterministic dry pre-monsoon fire-season weather summary for pilot zones."""
    points = [
        ("Pauri Garhwal", 30.08, 78.75, 31.5, 26.0, 18.0, 225.0, 0.0, 18),
        ("Almora", 29.62, 79.64, 29.8, 29.0, 16.0, 240.0, 0.0, 14),
        ("Nainital", 29.38, 79.45, 28.4, 34.0, 14.5, 210.0, 0.2, 11),
        ("Dehradun/Rajaji", 30.12, 78.18, 34.2, 24.0, 15.0, 250.0, 0.0, 21),
    ]
    out = []
    for name, lat, lon, temp, rh, wind, wdir, rain, dry_days in points:
        vpd = compute_vpd_kpa(temp, rh)
        fwi = compute_canadian_fwi(temp, rh, wind, rain, prev_ffmc=89.0, prev_dmc=48.0, prev_dc=240.0, month=5)
        out.append(
            {
                "zone": name,
                "lat": lat,
                "lon": lon,
                "temp_c": temp,
                "rh_pct": rh,
                "wind_kmh": wind,
                "wind_dir_deg": wdir,
                "rain_24h_mm": rain,
                "days_since_rain": dry_days,
                "vpd_kpa": vpd,
                **fwi,
            }
        )
    return out


def run_weather_ingest(ctx: JobContext) -> dict[str, Any]:
    settings = get_settings()
    configs = get_configs()
    wcfg = configs.get("sources", {}).get("weather", {})

    if settings.demo_mode:
        summary = demo_uttarakhand_weather()
        cache_file = ROOT_DIR / "data" / "store" / "weather_summary.json"
        cache_file.parent.mkdir(parents=True, exist_ok=True)
        cache_file.write_text(json.dumps(summary, indent=2), encoding="utf-8")
        set_watermark(ctx.db, "ingest_weather", "last_run", datetime.now(timezone.utc).isoformat())
        return {"mode": "demo", "zones": len(summary)}

    client = OpenMeteoWeatherClient()
    zone_pts = [
        ("Pauri Garhwal", 30.08, 78.75),
        ("Almora", 29.62, 79.64),
        ("Nainital", 29.38, 79.45),
        ("Dehradun/Rajaji", 30.12, 78.18),
    ]
    pts = [(lat, lon) for _, lat, lon in zone_pts]
    forecast_url = wcfg.get("forecast_url", "https://api.open-meteo.com/v1/forecast")

    items, used_src, stale = call_with_fallback(
        ctx.db,
        ["open-meteo"],
        lambda _src: client.fetch_points(pts, forecast_url),
        cached_fallback=lambda: client.cache.get("latest", {}).get("items", []),
    )
    summary: list[dict[str, Any]] = []
    for (zone_name, lat, lon), item in zip(zone_pts, items):
        hourly = item.get("hourly") or {}
        temps = hourly.get("temperature_2m") or [28.0]
        rhs = hourly.get("relative_humidity_2m") or [35.0]
        winds = hourly.get("wind_speed_10m") or [14.0]
        wdirs = hourly.get("wind_direction_10m") or [225.0]
        rains = hourly.get("precipitation") or [0.0]
        temp = float(temps[0] if temps else 28.0)
        rh = float(rhs[0] if rhs else 35.0)
        wind = float(winds[0] if winds else 14.0)
        wdir = float(wdirs[0] if wdirs else 225.0)
        rain24 = float(sum(float(x or 0.0) for x in rains[:24]))
        vpd = compute_vpd_kpa(temp, rh)
        fwi = compute_canadian_fwi(temp, rh, wind, rain24, month=datetime.now(timezone.utc).month)
        summary.append(
            {
                "zone": zone_name,
                "lat": lat,
                "lon": lon,
                "temp_c": round(temp, 2),
                "rh_pct": round(rh, 1),
                "wind_kmh": round(wind, 1),
                "wind_dir_deg": round(wdir, 1),
                "rain_24h_mm": round(rain24, 2),
                "days_since_rain": 0 if rain24 > 1.0 else 5,
                "vpd_kpa": vpd,
                **fwi,
            }
        )
    if summary:
        cache_file = ROOT_DIR / "data" / "store" / "weather_summary.json"
        cache_file.parent.mkdir(parents=True, exist_ok=True)
        cache_file.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    set_watermark(ctx.db, "ingest_weather", "last_run", datetime.now(timezone.utc).isoformat())
    return {"mode": "live", "source": used_src, "stale": stale, "points": len(items), "zones": len(summary)}
