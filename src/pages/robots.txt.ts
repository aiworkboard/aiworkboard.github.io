import type { APIRoute } from 'astro';

export const GET: APIRoute = ({ site }) => {
  const origin = (site ?? new URL('https://example.github.io')).origin;
  const base = (import.meta.env.BASE_URL || '/').replace(/\/+$/, '');
  const sitemap = `${origin}${base}/sitemap.xml`;
  const body = `User-agent: *
Allow: /
Disallow: /j/

Sitemap: ${sitemap}
`;
  return new Response(body, {
    headers: { 'Content-Type': 'text/plain; charset=utf-8' },
  });
};
