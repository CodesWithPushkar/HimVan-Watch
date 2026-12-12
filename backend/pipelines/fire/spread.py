"""Module M2: Fire spread nowcast using Numba-accelerated Dijkstra over 30m fuel/slope/wind grid."""
from __future__ import annotations

import heapq
import math
from datetime import datetime, timezone
from typing import Any

import numpy as np
from numba import njit
from shapely.geometry import MultiPolygon, Point, Polygon, mapping
from sqlalchemy.orm import Session

from backend.app.core.config import get_configs
from backend.app.models.tables import FireEvent, FireSpreadForecast
from backend.pipelines.runner import JobContext


@njit(cache=True)
def _dijkstra_numba(
    ros_grid: np.ndarray,
    slope_deg: np.ndarray,
    aspect_rad: np.ndarray,
    wind_speed_kmh: float,
    wind_dir_rad: float,
    dry_mult: float,
    cell_size_m: float,
    start_r: int,
    start_c: int,
    slope_up_max: float,
    slope_down_min: float,
    slope_scale_deg: float,
    wind_k: float,
    wind_min_mult: float,
) -> np.ndarray:
    """Fast 8-neighbor Dijkstra arrival time (minutes) with directional slope + wind multipliers."""
    rows, cols = ros_grid.shape
    dist = np.full((rows, cols), np.inf, dtype=np.float64)
    dist[start_r, start_c] = 0.0

    # Min-heap stored as parallel typed lists for Numba compatibility
    heap_t = [0.0]
    heap_r = [start_r]
    heap_c = [start_c]

    dr = (-1, -1, -1, 0, 0, 1, 1, 1)
    dc = (-1, 0, 1, -1, 1, -1, 0, 1)
    step_len = (1.41421356, 1.0, 1.41421356, 1.0, 1.0, 1.41421356, 1.0, 1.41421356)

    while len(heap_t) > 0:
        # Pop min from binary heap
        cur_t = heap_t[0]
        r = heap_r[0]
        c = heap_c[0]
        last_idx = len(heap_t) - 1
        if last_idx > 0:
            heap_t[0] = heap_t[last_idx]
            heap_r[0] = heap_r[last_idx]
            heap_c[0] = heap_c[last_idx]
            heap_t.pop()
            heap_r.pop()
            heap_c.pop()
            idx = 0
            while True:
                left = 2 * idx + 1
                right = 2 * idx + 2
                smallest = idx
                if left < len(heap_t) and heap_t[left] < heap_t[smallest]:
                    smallest = left
                if right < len(heap_t) and heap_t[right] < heap_t[smallest]:
                    smallest = right
                if smallest == idx:
                    break
                heap_t[idx], heap_t[smallest] = heap_t[smallest], heap_t[idx]
                heap_r[idx], heap_r[smallest] = heap_r[smallest], heap_r[idx]
                heap_c[idx], heap_c[smallest] = heap_c[smallest], heap_c[idx]
                idx = smallest
        else:
            heap_t.pop()
            heap_r.pop()
            heap_c.pop()

        if cur_t > dist[r, c]:
            continue

        for k in range(8):
            nr = r + dr[k]
            nc = c + dc[k]
            if nr < 0 or nr >= rows or nc < 0 or nc >= cols:
                continue

            # Direction vector of spread (0 = North/+row up? grid row increases South -> dy = -dr)
            spread_angle = math.atan2(float(dc[k]), float(-dr[k]))

            # Uphill component: uphill direction is opposite downslope aspect
            uphill_angle = aspect_rad[nr, nc] + math.pi
            eff_slope = slope_deg[nr, nc] * math.cos(spread_angle - uphill_angle)
            if eff_slope >= 0.0:
                s_mult = min(slope_up_max, 2.0 ** (eff_slope / slope_scale_deg))
            else:
                s_mult = max(slope_down_min, 2.0 ** (eff_slope / slope_scale_deg))

            # Wind blows FROM wind_dir_rad -> TO (wind_dir_rad + pi)
            wind_to_rad = wind_dir_rad + math.pi
            cos_theta = math.cos(spread_angle - wind_to_rad)
            w_mult = max(wind_min_mult, math.exp(wind_k * wind_speed_kmh * cos_theta))

            ros = max(0.05, ros_grid[nr, nc] * s_mult * w_mult * dry_mult)
            dt_min = (step_len[k] * cell_size_m) / ros
            nt = cur_t + dt_min
            if nt < dist[nr, nc]:
                dist[nr, nc] = nt
                heap_t.append(nt)
                heap_r.append(nr)
                heap_c.append(nc)
                idx = len(heap_t) - 1
                while idx > 0:
                    parent = (idx - 1) // 2
                    if heap_t[idx] < heap_t[parent]:
                        heap_t[idx], heap_t[parent] = heap_t[parent], heap_t[idx]
                        heap_r[idx], heap_r[parent] = heap_r[parent], heap_r[idx]
                        heap_c[idx], heap_c[parent] = heap_c[parent], heap_c[idx]
                        idx = parent
                    else:
                        break
    return dist


def compute_arrival_times(
    ros0_grid: np.ndarray,
    slope_deg: np.ndarray,
    aspect_deg: np.ndarray,
    wind_speed_kmh: float,
    wind_from_deg: float,
    dry_mult: float = 1.0,
    cell_size_m: float = 30.0,
    ignition: tuple[int, int] | None = None,
    cfg: dict | None = None,
) -> np.ndarray:
    """Compute arrival time (minutes) grid via Numba Dijkstra."""
    m2 = (cfg or get_configs().get("fire", {})).get("spread_m2", {})
    rows, cols = ros0_grid.shape
    sr, sc = ignition if ignition is not None else (rows // 2, cols // 2)
    return _dijkstra_numba(
        ros_grid=ros0_grid.astype(np.float64),
        slope_deg=slope_deg.astype(np.float64),
        aspect_rad=np.radians(aspect_deg).astype(np.float64),
        wind_speed_kmh=float(wind_speed_kmh),
        wind_dir_rad=math.radians(wind_from_deg),
        dry_mult=float(dry_mult),
        cell_size_m=float(cell_size_m),
        start_r=int(sr),
        start_c=int(sc),
        slope_up_max=float(m2.get("slope_uphill_max_mult", 8.0)),
        slope_down_min=float(m2.get("slope_downhill_min_mult", 0.2)),
        slope_scale_deg=float(m2.get("slope_scale_deg", 10.0)),
        wind_k=float(m2.get("wind_k", 0.04)),
        wind_min_mult=float(m2.get("wind_min_mult", 0.3)),
    )


def _arrival_isochrone_polygon(
    arrival_min: np.ndarray,
    horizon_h: int,
    center_lon: float,
    center_lat: float,
    cell_size_m: float = 30.0,
) -> dict[str, Any]:
    mask = arrival_min <= (horizon_h * 60.0)
    rows, cols = arrival_min.shape
    cr, cc = rows // 2, cols // 2
    pts = np.argwhere(mask)
    if pts.size == 0:
        poly = Point(center_lon, center_lat).buffer(0.002)
        return mapping(MultiPolygon([poly]))

    # Subsample boundary points to build smooth convex hull in WGS84
    m_per_deg_lat = 111195.0
    m_per_deg_lon = 111195.0 * max(0.2, math.cos(math.radians(center_lat)))
    lonlat_pts = [
        (
            center_lon + ((c - cc) * cell_size_m) / m_per_deg_lon,
            center_lat + ((cr - r) * cell_size_m) / m_per_deg_lat,
        )
        for r, c in pts[::max(1, len(pts) // 200)]
    ]
    hull = Polygon(lonlat_pts).convex_hull if len(lonlat_pts) >= 3 else Point(center_lon, center_lat).buffer(0.004)
    if hull.geom_type != "Polygon":
        hull = hull.buffer(0.002)
    return mapping(MultiPolygon([hull]))


def generate_spread_for_event(
    db: Session,
    event: FireEvent,
    wind_speed_kmh: float = 18.0,
    wind_from_deg: float = 225.0,
    dry_mult: float = 1.25,
) -> list[FireSpreadForecast]:
    cfg = get_configs().get("fire", {}).get("spread_m2", {})
    horizons = [int(h) for h in cfg.get("horizons_h", [1, 3, 6])]
    cell_m = float(cfg.get("grid_resolution_m", 30))
    ros_pine = float(cfg.get("ros0_m_per_min", {}).get("pine", 3.0))

    # 121 x 121 local terrain grid (~3.6 km x 3.6 km around ignition for fast nowcast)
    n = 121
    ros0 = np.full((n, n), ros_pine, dtype=np.float64)
    slope = np.full((n, n), 18.0, dtype=np.float64)
    aspect = np.full((n, n), 180.0, dtype=np.float64)

    arrival = compute_arrival_times(
        ros0_grid=ros0,
        slope_deg=slope,
        aspect_deg=aspect,
        wind_speed_kmh=wind_speed_kmh,
        wind_from_deg=wind_from_deg,
        dry_mult=dry_mult,
        cell_size_m=cell_m,
    )

    c_lon, c_lat = (event.centroid or {}).get("coordinates", [78.75, 30.08])
    now = datetime.now(timezone.utc)
    # Remove previous forecasts for this event so latest scenario stays clean
    db.query(FireSpreadForecast).filter(FireSpreadForecast.event_id == event.id).delete()

    out: list[FireSpreadForecast] = []
    for h in horizons:
        geom = _arrival_isochrone_polygon(arrival, h, c_lon, c_lat, cell_size_m=cell_m)
        rec = FireSpreadForecast(
            event_id=event.id,
            issued_at=now,
            horizon_h=h,
            geom=geom,
            assumptions={
                "disclaimer": cfg.get("disclaimer", "Scenario estimate, not a certainty."),
                "fuel_proxy": "chir_pine_dominant",
                "ros0_m_per_min": ros_pine,
                "wind_speed_kmh": wind_speed_kmh,
                "wind_from_deg": wind_from_deg,
                "dry_mult": dry_mult,
            },
        )
        db.add(rec)
        out.append(rec)
    db.commit()
    return out


def run_spread_for_active_events(ctx: JobContext) -> dict[str, Any]:
    active = ctx.db.query(FireEvent).filter(FireEvent.status == "active").all()
    count = 0
    for ev in active:
        if ev.size_class == "large" or (ev.hotspot_count or 0) >= 2:
            generate_spread_for_event(ctx.db, ev)
            count += 1
    return {"events_forecasted": count}
