'use client';

import TopNav from '@/components/TopNav';

const CREDITS = [
  { name: 'Copernicus Sentinel-2 L2A & Sentinel-1 RTC', licence: 'Copernicus Open Access', detail: 'Optical change detection (NBR/NDVI/NDMI/BSI) and C-band SAR backscatter via Element84 Earth Search & Microsoft Planetary Computer.' },
  { name: 'NASA FIRMS (VIIRS & MODIS)', licence: 'NASA EOSDIS LANCE Open Data', detail: 'Active thermal anomaly hotspots for fire detection, clustering, and historical replay.' },
  { name: 'ESA WorldCover 2021 v200', licence: 'CC BY 4.0', detail: '10 m baseline land-cover classification for forest masking and fuel proxies.' },
  { name: 'Copernicus DEM GLO-30 & Tilezen Terrarium', licence: 'Copernicus / Open Data', detail: '30 m elevation, slope, aspect, topographic illumination correction, and 3D terrain mesh.' },
  { name: 'Hansen Global Forest Change', licence: 'CC BY 4.0', detail: 'Annual tree-cover loss pseudo-labels (noted as year-level and noisy).' },
  { name: 'OpenStreetMap, Photon & Nominatim', licence: 'ODbL (© OpenStreetMap contributors)', detail: 'Road/settlement proximity features, protected areas, and Uttarakhand place search.' },
  { name: 'Open-Meteo & NOAA NCEP GFS', licence: 'CC BY 4.0 / Public Domain', detail: 'Hourly weather, FWI dryness inputs, and animated 10 m wind streamlines.' },
  { name: 'VARUNETRA & MapLibre GL JS (v6.7.0)', licence: 'MIT / BSD-3-Clause', detail: 'Globe, lazy 3D terrain loader, wind streamline WebGL shaders, and glassmorphism dashboard patterns.' },
];

export default function CreditsPage() {
  return (
    <main className="min-h-screen bg-[#04060c] px-6 pb-16 pt-24 text-slate-200">
      <TopNav />
      <div className="mx-auto max-w-4xl space-y-6">
        <div className="glass-panel p-6">
          <h1 className="text-2xl font-bold text-white">Data Sources, Attributions & Limitations</h1>
          <p className="mt-2 text-sm text-slate-300">
            HimVan Watch relies on open Earth-observation datasets and open-source software. Automated alerts, causes, spread polygons, and regeneration classifications are decision-support estimates requiring human ranger verification.
          </p>
        </div>
        <div className="grid gap-4 sm:grid-cols-2">
          {CREDITS.map((c) => (
            <div key={c.name} className="glass-panel p-4">
              <h2 className="text-sm font-semibold text-emerald-300">{c.name}</h2>
              <p className="mt-0.5 font-mono text-[10px] text-amber-300">{c.licence}</p>
              <p className="mt-2 text-xs text-slate-300">{c.detail}</p>
            </div>
          ))}
        </div>
      </div>
    </main>
  );
}
