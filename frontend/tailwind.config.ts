import type { Config } from 'tailwindcss';

const token = (name: string) => `var(--${name})`;

const config: Config = {
  content: ['./src/**/*.{ts,tsx}'],
  darkMode: 'class',
  future: { hoverOnlyWhenSupported: true },
  theme: {
    screens: { sm: '480px', md: '768px', lg: '1024px', xl: '1280px' },
    colors: {
      transparent: 'transparent',
      current: 'currentColor',
      bg: token('bg'),
      surface: token('surface'),
      'surface-2': token('surface-2'),
      'surface-3': token('surface-3'),
      border: token('border'),
      'border-strong': token('border-strong'),
      text: token('text'),
      muted: token('text-muted'),
      subtle: token('text-subtle'),
      overlay: token('overlay'),
      primary: token('primary'),
      'primary-hover': token('primary-hover'),
      'primary-soft': token('primary-soft'),
      'on-primary': token('on-primary'),
      secondary: token('secondary'),
      'on-secondary': token('on-secondary'),
      sale: token('sale'),
      'sale-soft': token('sale-soft'),
      success: token('success'),
      'success-soft': token('success-soft'),
      warning: token('warning'),
      'warning-soft': token('warning-soft'),
      danger: token('danger'),
      'danger-soft': token('danger-soft'),
      info: token('info'),
      rating: token('rating'),
      'tier-official': token('tier-official'),
      'tier-verified': token('tier-verified'),
    },
    fontFamily: { sans: ['var(--font-stack)'] },
    fontSize: {
      display: ['var(--fs-display)', { lineHeight: 'var(--lh-display)', fontWeight: '700' }],
      h1: ['var(--fs-h1)', { lineHeight: 'var(--lh-h1)', fontWeight: '700' }],
      h2: ['var(--fs-h2)', { lineHeight: 'var(--lh-h2)', fontWeight: '600' }],
      h3: ['var(--fs-h3)', { lineHeight: 'var(--lh-h3)', fontWeight: '600' }],
      body: ['var(--fs-body)', { lineHeight: 'var(--lh-body)' }],
      'body-sm': ['var(--fs-body-sm)', { lineHeight: 'var(--lh-body-sm)' }],
      caption: ['var(--fs-caption)', { lineHeight: 'var(--lh-caption)', fontWeight: '500' }],
      'price-lg': ['var(--fs-price-lg)', { lineHeight: 'var(--lh-price-lg)', fontWeight: '700' }],
      price: ['var(--fs-price)', { lineHeight: 'var(--lh-price)', fontWeight: '700' }],
    },
    borderRadius: {
      none: '0',
      sm: 'var(--radius-sm)',
      DEFAULT: 'var(--radius)',
      lg: 'var(--radius-lg)',
      full: 'var(--radius-full)',
    },
    boxShadow: {
      none: 'none',
      1: 'var(--shadow-1)',
      2: 'var(--shadow-2)',
    },
    extend: {
      maxWidth: { content: '1320px' },
      transitionDuration: { fast: '120ms', base: '200ms', slow: '320ms' },
      transitionTimingFunction: { base: 'cubic-bezier(0.2, 0, 0, 1)' },
    },
  },
  plugins: [],
};

export default config;

