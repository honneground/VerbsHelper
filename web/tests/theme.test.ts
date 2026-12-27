import { describe, expect, it } from 'vitest';
import { colorRoles, defaultPalette, paletteNames } from '../src/theme';
import { decodeProgressBackup, encodeProgressBackup, DEFAULT_PROGRESS } from '../src/storage';

function luminance(hex: string) {
  const linear = [1, 3, 5].map((i) => {
    const value = parseInt(hex.slice(i, i + 2), 16) / 255;
    return value <= 0.04045 ? value / 12.92 : ((value + 0.055) / 1.055) ** 2.4;
  });
  return linear[0] * 0.2126 + linear[1] * 0.7152 + linear[2] * 0.0722;
}

function contrast(first: string, second: string) {
  const a = luminance(first);
  const b = luminance(second);
  return (Math.max(a, b) + 0.05) / (Math.min(a, b) + 0.05);
}

describe('appearance', () => {
  it.each(paletteNames)('keeps %s for all display modes in progress backups', (palette) => {
    for (const theme of ['light', 'dark', 'system'] as const) {
      const settings = { ...DEFAULT_PROGRESS.settings, theme, palette };
      const json = encodeProgressBackup({ ...DEFAULT_PROGRESS, settings });
      expect(decodeProgressBackup(json).settings).toEqual(settings);
    }
  });

  it('uses safe defaults for unknown colors and display modes', () => {
    const backup = JSON.parse(encodeProgressBackup(DEFAULT_PROGRESS));
    backup.progress.settings.palette = 'unknown';
    backup.progress.settings.theme = false;
    expect(decodeProgressBackup(JSON.stringify(backup)).settings).toMatchObject({
      palette: defaultPalette,
      theme: 'system'
    });
  });

  it.each(paletteNames)('separates %s cards from the page in both schemes', (name) => {
    for (const dark of [false, true]) {
      const { card, surface } = colorRoles(name, dark);
      expect(contrast(card, surface)).toBeGreaterThanOrEqual(dark ? 1.35 : 1.2);
    }
  });

  it.each(paletteNames)('keeps %s text legible in both schemes', (name) => {
    for (const dark of [false, true]) {
      const roles = colorRoles(name, dark);
      for (const [text, background] of [
        ['on-primary', 'primary'],
        ['on-primary-container', 'primary-container'],
        ['on-secondary-container', 'secondary-container'],
        ['on-tertiary-container', 'tertiary-container'],
        ['on-surface', 'surface'],
        ['on-surface', 'card'],
        ['on-surface-variant', 'card'],
        ['on-surface-variant', 'surface'],
        ['on-surface-variant', 'surface-container-highest'],
        ['primary', 'surface']
      ] as const) {
        const ratio = contrast(roles[text], roles[background]);
        expect(ratio, name + ' ' + text + '/' + background).toBeGreaterThanOrEqual(4.5);
      }
    }
  });
});
