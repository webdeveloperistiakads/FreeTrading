export function getSiteUrl(): string {
  const explicitUrl = process.env.NEXT_PUBLIC_SITE_URL?.trim();
  const vercelUrl = process.env.VERCEL_URL?.trim();
  return (explicitUrl || (vercelUrl ? `https://${vercelUrl}` : 'http://localhost:3000')).replace(/\/$/, '');
}

export function isNoindex(): boolean {
  return process.env.VERCEL_ENV === 'preview' || process.env.NEXT_PUBLIC_NOINDEX === 'true';
}
