import createMiddleware from 'next-intl/middleware';
import { NextResponse, type NextRequest } from 'next/server';
import { routing } from '@/i18n/config';
import { LOCALE_COOKIE } from '@/lib/constants';

const intlMiddleware = createMiddleware(routing);

/**
 * lang.md §2 detection order is URL prefix, then NEXT_LOCALE cookie, then English. next-intl's own detection
 * would add Accept-Language, which the doc rules out, so it is off and the cookie step is handled here.
 */
export default function middleware(request: NextRequest) {
  const { pathname, search } = request.nextUrl;
  const hasBnPrefix = pathname === '/bn' || pathname.startsWith('/bn/');

  if (!hasBnPrefix && request.cookies.get(LOCALE_COOKIE)?.value === 'bn') {
    const target = pathname === '/' ? '/bn' : `/bn${pathname}`;
    return NextResponse.redirect(new URL(`${target}${search}`, request.url));
  }

  return intlMiddleware(request);
}

export const config = {
  matcher: ['/((?!api|_next|_vercel|.*[.].*).*)'],
};
