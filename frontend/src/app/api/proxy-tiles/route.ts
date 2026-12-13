import { readFile } from 'node:fs/promises';
import { join } from 'node:path';
import { NextRequest, NextResponse } from 'next/server';

export async function GET(request: NextRequest) {
  const url = request.nextUrl.searchParams.get('url');

  if (!url) {
    return NextResponse.json({ error: 'Missing url parameter' }, { status: 400 });
  }

  try {
    /* Only CARTO's basemap hosts, over https on the default port. */
    const targetUrl = new URL(url);
    const host = targetUrl.hostname.toLowerCase();
    if (
      targetUrl.protocol !== 'https:' || targetUrl.port || targetUrl.username || targetUrl.password ||
      (host !== 'basemaps.cartocdn.com' && !host.endsWith('.basemaps.cartocdn.com'))
    ) {
      return NextResponse.json({ error: 'Forbidden domain' }, { status: 403 });
    }
    targetUrl.search = '';
    targetUrl.hash = '';

    const response = await fetch(targetUrl.toString(), {
      signal: AbortSignal.timeout(15000),
      headers: {
        Accept: '*/*',
      },
      next: {
        revalidate: 31536000,
      },
    });

    if (!response.ok) {
      if (targetUrl.pathname.endsWith('/style.json')) {
        const fallback = await readFile(join(process.cwd(), 'public', 'dark-matter-style.json'), 'utf8');
        return new NextResponse(fallback, {
          status: 200,
          headers: { 'Content-Type': 'application/json', 'Cache-Control': 'public, max-age=3600' },
        });
      }
      return NextResponse.json({ error: 'Failed to fetch tile' }, { status: response.status });
    }

    const data = await response.arrayBuffer();
    const contentType = response.headers.get('content-type') || 'application/octet-stream';

    return new NextResponse(data, {
      status: 200,
      headers: {
        'Content-Type': contentType,
        'Cache-Control': 'public, max-age=31536000, immutable',
        'Access-Control-Allow-Origin': '*',
      },
    });
  } catch (error) {
    try {
      const targetUrl = new URL(url);
      if (targetUrl.pathname.endsWith('/style.json')) {
        const fallback = await readFile(join(process.cwd(), 'public', 'dark-matter-style.json'), 'utf8');
        return new NextResponse(fallback, {
          status: 200,
          headers: { 'Content-Type': 'application/json', 'Cache-Control': 'public, max-age=3600' },
        });
      }
    } catch {
      // ignore
    }
    console.error('Tile proxy error:', error);
    return NextResponse.json({ error: 'Internal server error' }, { status: 500 });
  }
}
