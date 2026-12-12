import { describe, expect, it } from 'vitest';
import { STRINGS, t } from './i18n';

describe('HimVan Watch i18n', () => {
  it('provides matching English and Hindi keys for core UI labels', () => {
    for (const key of Object.keys(STRINGS.en)) {
      expect(STRINGS.hi[key]).toBeTruthy();
      expect(t('en', key)).toBe(STRINGS.en[key]);
      expect(t('hi', key)).toBe(STRINGS.hi[key]);
    }
  });
});
