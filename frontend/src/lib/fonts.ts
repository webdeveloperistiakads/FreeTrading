import localFont from 'next/font/local';

export const inter = localFont({
  src: '../../public/fonts/inter-latin-wght-normal.woff2',
  variable: '--font-inter',
  weight: '100 900',
  display: 'swap',
  fallback: ['system-ui', 'sans-serif'],
});

// English pages never render Bangla in this face, so preloading it would cost them 100 KB for nothing.
export const notoBengali = localFont({
  src: '../../public/fonts/noto-sans-bengali-bengali-wght-normal.woff2',
  variable: '--font-bengali',
  weight: '100 900',
  display: 'swap',
  preload: false,
  adjustFontFallback: false,
});


// ৳ sits in the Bengali Unicode block and Inter has no glyph for it. Without this 1 KB subset, every price
// on an English page would pull in the full 100 KB Bengali font.
export const taka = localFont({
  src: '../../public/fonts/taka-wght-normal.woff2',
  variable: '--font-taka',
  weight: '100 900',
  display: 'swap',
  adjustFontFallback: false,
});
