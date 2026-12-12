import { NextRequest, NextResponse } from 'next/server';
import { nominatim } from '@/lib/nominatim';
import { normalizeNominatim, type GeoResult, type NominatimRow } from '@/lib/geosearch';

const UTTARAKHAND_LOCAL_PLACES: GeoResult[] = [
  { name: 'Dehradun (Rajaji Fringe)', context: 'Uttarakhand, India', lat: 30.3165, lng: 78.0322, kind: 'city', source: 'nominatim' },
  { name: 'Pauri Garhwal', context: 'Chir-Pine Fire Belt, Uttarakhand', lat: 30.1499, lng: 78.7745, kind: 'region', source: 'nominatim' },
  { name: 'Almora', context: 'Kumaon Pine Belt, Uttarakhand', lat: 29.5892, lng: 79.6467, kind: 'city', source: 'nominatim' },
  { name: 'Nainital', context: 'Kumaon Foothills, Uttarakhand', lat: 29.3919, lng: 79.4542, kind: 'city', source: 'nominatim' },
  { name: 'Corbett Tiger Reserve', context: 'Ramnagar, Uttarakhand', lat: 29.53, lng: 78.7747, kind: 'poi', source: 'nominatim' },
  { name: 'Rajaji National Park', context: 'Dehradun / Haridwar, Uttarakhand', lat: 30.041, lng: 78.182, kind: 'poi', source: 'nominatim' },
  { name: 'Haridwar', context: 'Terai / Bhabar, Uttarakhand', lat: 29.9457, lng: 78.1642, kind: 'city', source: 'nominatim' },
  { name: 'Tehri Garhwal', context: 'Garhwal, Uttarakhand', lat: 30.3782, lng: 78.4326, kind: 'region', source: 'nominatim' },
  { name: 'Lansdowne Forest Range', context: 'Pauri Garhwal, Uttarakhand', lat: 29.837, lng: 78.681, kind: 'poi', source: 'nominatim' },
  { name: 'Binsar Wildlife Sanctuary', context: 'Almora, Uttarakhand', lat: 29.705, lng: 79.754, kind: 'poi', source: 'nominatim' },
];

export async function GET(req: NextRequest) {
  const q = (req.nextUrl.searchParams.get('q') || '').trim();
  if (!q) return NextResponse.json({ results: [] });

  const ql = q.toLowerCase();
  const localHits = UTTARAKHAND_LOCAL_PLACES.filter(
    (p) => p.name.toLowerCase().includes(ql) || p.context.toLowerCase().includes(ql),
  );

  try {
    const rows = await nominatim<NominatimRow[]>('search', { q: `${q}, Uttarakhand, India`, limit: '6' });
    const remote = (rows || []).map(normalizeNominatim).filter((r): r is GeoResult => r !== null);
    return NextResponse.json({ results: [...localHits, ...remote].slice(0, 8) });
  } catch {
    return NextResponse.json({ results: localHits });
  }
}
