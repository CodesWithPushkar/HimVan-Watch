import { expect, test } from '@playwright/test';

test.describe('HimVan Watch E2E Command Center', () => {
  test('3D Uttarakhand map, shortcuts, search, alert dispatch, and spectral swipe', async ({ page }) => {
    const pageErrors: string[] = [];
    page.on('pageerror', (err) => pageErrors.push(err.message));

    await page.goto('/', { waitUntil: 'domcontentloaded' });

    // 1. Minimal HUD & full-screen WebGL Map canvas
    const canvas = page.locator('canvas.maplibregl-canvas');
    await expect(canvas).toBeVisible();
    const box = await canvas.boundingBox();
    expect(box).not.toBeNull();
    expect((box?.width ?? 0) > 1000 && (box?.height ?? 0) > 600).toBeTruthy();

    const searchInput = page.getByLabel('Global search');
    await expect(searchInput).toBeVisible();
    await expect(page.getByTitle('Click to inspect active alerts (A)')).toBeVisible();

    // 2. Single-flyout rule & keyboard shortcuts (L, A, /, Esc)
    await page.keyboard.press('l');
    await expect(page.getByText('3D Terrain Relief')).toBeVisible();

    await page.keyboard.press('a');
    await expect(page.getByText(/Priority Alerts/i)).toBeVisible();
    await expect(page.getByText('3D Terrain Relief')).toBeHidden();

    // Global search shortcut `/`
    await page.keyboard.press('Escape');
    await page.keyboard.press('/');
    await searchInput.fill('Pauri');
    const pauriHit = page.locator('button', { hasText: 'Pauri' }).first();
    await expect(pauriHit).toBeVisible();
    await pauriHit.click();
    await searchInput.blur();

    // 3. Alert selection -> Send Alert confirmation modal -> Spectral swipe
    await page.keyboard.press('a');
    const firstAlertCard = page.locator('main section.fixed button.w-full').first();
    await expect(firstAlertCard).toBeVisible();
    await firstAlertCard.click();

    await expect(page.getByRole('button', { name: 'Send Alert' })).toBeVisible();
    await expect(page.getByRole('button', { name: 'Call Officer' })).toBeVisible();
    await page.getByRole('button', { name: 'Send Alert' }).click();

    await expect(page.getByText('Select Uttarakhand Contact')).toBeVisible();
    await page.locator('button', { hasText: /Send Alert to / }).click();
    await expect(page.getByText(/SMS & App alert sent/i).first()).toBeVisible();
    await page.getByRole('button', { name: 'Done' }).click();

    // Expand full Before/After & NBR Spectral Inspector
    await page.getByRole('button', { name: /Open Before\/After Satellite/i }).click();
    await expect(page.getByRole('button', { name: 'NBR / VH Series', exact: true })).toBeVisible();
    await page.getByRole('button', { name: 'NBR / VH Series', exact: true }).click();
    await page.getByRole('button', { name: 'Before / After Swipe', exact: true }).click();
    await page.keyboard.press('Escape');
    await page.keyboard.press('Escape');

    expect(pageErrors).toEqual([]);
  });

  test('Officer sign-in, secondary routes (/field, /analytics, /admin, /credits), and mobile HUD geometry', async ({ page }) => {
    const pageErrors: string[] = [];
    page.on('pageerror', (err) => pageErrors.push(err.message));

    await page.goto('/', { waitUntil: 'domcontentloaded' });

    // Officer sign-in via Right Rail Profile
    await page.getByRole('button', { name: 'Sign In', exact: true }).click();
    await page.getByRole('button', { name: /Sign In \(Demo Officer\)/i }).click();
    await expect(page.getByTitle(/officer/i).first()).toBeVisible();

    // Secondary routes render cleanly
    for (const route of ['/field', '/analytics', '/admin', '/credits']) {
      const resp = await page.goto(route, { waitUntil: 'domcontentloaded' });
      expect(resp?.status()).toBeLessThan(400);
      await expect(page.locator('body')).toBeVisible();
    }

    // Responsive Mobile geometry check (390x844)
    await page.setViewportSize({ width: 390, height: 844 });
    await page.goto('/dashboard', { waitUntil: 'domcontentloaded' });
    await expect(page.getByLabel('Mobile quick controls')).toBeVisible();

    const mobileOverlaps = await page.evaluate(() => {
      const pairs = [
        ['SearchBar', document.querySelector('input[aria-label="Global search"]')?.closest('.fixed')],
        ['TopRightStatus', document.querySelector('button[title="Click to inspect active alerts (A)"]')?.closest('.fixed')],
        ['MobileDock', document.querySelector('nav[aria-label="Mobile quick controls"]')],
        ['TimeScrubber', document.querySelector('button[aria-label="Collapse timeline scrubber"]')?.closest('.fixed')],
        ['ZoomControls', document.querySelector('button[aria-label="Reset compass north"]')?.closest('.fixed')],
      ].filter((pair): pair is [string, Element] => Boolean(pair[1]));

      const hits: string[] = [];
      for (let i = 0; i < pairs.length; i++) {
        for (let j = i + 1; j < pairs.length; j++) {
          const a = pairs[i][1].getBoundingClientRect();
          const b = pairs[j][1].getBoundingClientRect();
          const ox = Math.min(a.right, b.right) - Math.max(a.left, b.left);
          const oy = Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top);
          if (ox > 2 && oy > 2) hits.push(`${pairs[i][0]}<->${pairs[j][0]} (${Math.round(ox)}x${Math.round(oy)})`);
        }
      }
      return hits;
    });
    expect(mobileOverlaps).toEqual([]);
    expect(pageErrors).toEqual([]);
  });
});
