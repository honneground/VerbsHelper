/** The three sectors on a swatch are its primary, accent and pale container tones. */
export const palettes = {
  bamboo: ['#0b6756', '#91ddc8', '#cceee3'],
  ocean: ['#2b59a2', '#a3c7fa', '#dbe8ff'],
  wisteria: ['#714a99', '#c6a2ed', '#edddff'],
  sakura: ['#a44365', '#f6a2bb', '#ffdee8'],
  amber: ['#90550e', '#ffbf62', '#ffebbd'],
  ink: ['#4a556a', '#a3aec4', '#dfe4ef']
} as const;

export type Palette = keyof typeof palettes;
export const paletteNames = Object.keys(palettes) as Palette[];
export const defaultPalette: Palette = 'bamboo';

function rgb(hex: string) {
  return [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16));
}

function mix(a: string, b: string, weight: number) {
  const other = rgb(b);
  return (
    '#' +
    rgb(a)
      .map((value, i) =>
        Math.round(value + (other[i] - value) * weight)
          .toString(16)
          .padStart(2, '0')
      )
      .join('')
  );
}

/** Keep the surfaces near neutral while shifting their hue with the selected palette. */
export function colorRoles(name: Palette, dark: boolean) {
  const [primary, accent, pale] = palettes[name];
  const neutral = (base: string, weight: number) => mix(base, primary, weight);
  const ink = neutral('#17191a', 0.25);
  return {
    primary: dark ? accent : primary,
    'on-primary': dark ? mix('#000000', primary, 0.46) : '#ffffff',
    'primary-container': dark ? mix('#090d11', primary, 0.66) : pale,
    'on-primary-container': dark ? pale : mix('#000000', primary, 0.6),
    secondary: dark ? mix('#c9cace', accent, 0.38) : neutral('#454747', 0.32),
    'on-secondary': dark ? ink : '#ffffff',
    'secondary-container': dark ? neutral('#393b40', 0.29) : neutral('#edeff2', 0.2),
    'on-secondary-container': dark ? pale : ink,
    tertiary: dark ? mix('#e4c5b8', accent, 0.18) : neutral('#80493c', 0.2),
    'on-tertiary': dark ? '#40251b' : '#ffffff',
    'tertiary-container': dark ? '#593931' : '#ffdfce',
    'on-tertiary-container': dark ? '#ffebe2' : '#48291d',
    surface: dark ? neutral('#0a0c10', 0.06) : neutral('#f3f4f6', 0.09),
    card: dark ? neutral('#2a2d32', 0.12) : '#ffffff',
    'on-surface': dark ? mix('#e6e6e6', pale, 0.28) : ink,
    'surface-variant': dark ? neutral('#303035', 0.16) : neutral('#f7f7f7', 0.12),
    'on-surface-variant': dark ? mix('#c9c9cc', pale, 0.22) : neutral('#494b4c', 0.24),
    'surface-container-lowest': dark ? neutral('#0a0b0d', 0.05) : '#ffffff',
    'surface-container-low': dark ? neutral('#17181a', 0.09) : neutral('#fcfcfb', 0.045),
    'surface-container': dark ? neutral('#1d1e21', 0.11) : neutral('#fafafa', 0.065),
    'surface-container-high': dark ? neutral('#26272b', 0.14) : neutral('#f9f9f9', 0.085),
    'surface-container-highest': dark ? neutral('#333438', 0.18) : neutral('#f6f6f6', 0.115),
    outline: dark ? neutral('#adadb2', 0.1) : neutral('#717376', 0.12),
    'outline-variant': dark ? neutral('#505155', 0.16) : neutral('#dadadc', 0.1)
  };
}

export function applyColors(name: Palette, dark: boolean) {
  const root = document.documentElement;
  const roles = colorRoles(name, dark);
  root.classList.toggle('dark', dark);
  for (const [role, hex] of Object.entries(roles)) {
    root.style.setProperty('--m3-' + role, rgb(hex).join(' '));
  }
  document.querySelector('meta[name="theme-color"]')?.setAttribute('content', roles.surface);
}
