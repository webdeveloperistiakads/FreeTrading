import { describe, expect, it } from 'vitest';
import { clockDigits, money, number, percent, rating, toAsciiDigits } from './format';

describe('money', () => {
  it('converts poisha to whole taka', () => {
    expect(money(119000, 'en')).toBe('৳1,190');
    expect(money(119000, 'bn')).toBe('৳১,১৯০');
  });

  it('uses South Asian grouping', () => {
    expect(money(12500000, 'en')).toBe('৳1,25,000');
    expect(money(12500000, 'bn')).toBe('৳১,২৫,০০০');
  });

  it('shows zero', () => {
    expect(money(0, 'en')).toBe('৳0');
    expect(money(0, 'bn')).toBe('৳০');
  });
});

describe('other formatters', () => {
  it('formats counts, percents and ratings in the locale digits', () => {
    expect(number(1234, 'bn')).toBe('১,২৩৪');
    expect(percent(76, 'en')).toBe('-76%');
    expect(percent(76, 'bn')).toBe('-৭৬%');
    expect(rating(4.8, 'bn')).toBe('৪.৮');
  });

  it('pads clock segments to two digits', () => {
    expect(clockDigits(7, 'en')).toBe('07');
    expect(clockDigits(7, 'bn')).toBe('০৭');
  });

  it('normalises Bengali digits to ASCII', () => {
    expect(toAsciiDigits('০১৭১২')).toBe('01712');
  });
});

