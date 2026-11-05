import { cn } from '@/lib/utils';

type Variant = 'primary' | 'secondary' | 'outline' | 'ghost';
type Size = 'sm' | 'md' | 'lg';

const VARIANTS: Record<Variant, string> = {
  primary: 'bg-primary text-on-primary hover:bg-primary-hover',
  secondary: 'bg-surface-2 text-text hover:bg-surface-3',
  outline: 'border border-border-strong text-text hover:bg-surface-2',
  ghost: 'text-muted hover:bg-surface-2 hover:text-text',
};

const SIZES: Record<Size, string> = {
  sm: 'min-h-8 px-3 text-body-sm',
  md: 'min-h-10 px-4 text-body-sm',
  lg: 'min-h-12 px-5 text-body',
};

/** ui.md §5 button look, shared by <button> and link elements. */
export function buttonClass(variant: Variant, size: Size = 'md'): string {
  return cn(
    'inline-flex items-center justify-center gap-2 rounded text-center font-semibold transition-colors duration-fast',
    VARIANTS[variant],
    SIZES[size],
  );
}

