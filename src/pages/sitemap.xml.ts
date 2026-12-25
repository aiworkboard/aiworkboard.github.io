import type { APIRoute } from 'astro';
import jobsData from '../data/jobs.json';
import {
  CATEGORIES,
  PLATFORMS,
  REGIONS,
  getActiveSearchKeywords,
  sortJobs,
  type Job,
} from '../utils/taxonomy';
import { loadGuide } from '../utils/guides';

const escapeXml = (value: unknown): string =>
  String(value ?? '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&apos;');

export const GET: APIRoute = ({ site }) => {
  const jobs = sortJobs(jobsData as Job[]);
  const origin = (site ?? new URL('https://example.github.io')).origin;
  const base = (import.meta.env.BASE_URL || '/').replace(/\/+$/, '');
  const full = (path: string): string => `${origin}${base}/${path.replace(/^\/+/, '')}`;
  const latest = jobs[0]?.updated_at || new Date().toISOString();

  const entries: Array<{ loc: string; lastmod?: string; changefreq: string; priority: string }> = [
    { loc: full(''), lastmod: latest, changefreq: 'hourly', priority: '1.0' },
    { loc: full('bob/'), lastmod: latest, changefreq: 'weekly', priority: '0.5' },
  ];
  for (const category of CATEGORIES) {
    entries.push({ loc: full(`roles/${category.slug}/`), lastmod: latest, changefreq: 'daily', priority: '0.8' });
  }
  for (const region of REGIONS) {
    entries.push({ loc: full(`location/${region.slug}/`), lastmod: latest, changefreq: 'daily', priority: '0.7' });
  }
  for (const platform of PLATFORMS) {
    entries.push({ loc: full(`company/${platform.slug}/`), lastmod: latest, changefreq: 'daily', priority: '0.8' });
  }
  entries.push({ loc: full('guides/'), lastmod: latest, changefreq: 'weekly', priority: '0.7' });
  entries.push({ loc: full('guides/ai-training-jobs/'), lastmod: latest, changefreq: 'weekly', priority: '0.7' });
  entries.push({ loc: full('guides/pay-and-listing-caveats/'), lastmod: latest, changefreq: 'weekly', priority: '0.7' });
  for (const platform of PLATFORMS) {
    if (loadGuide(platform.slug)) {
      entries.push({ loc: full(`guides/${platform.slug}/`), lastmod: latest, changefreq: 'weekly', priority: '0.7' });
    }
  }
  for (const search of getActiveSearchKeywords(jobs)) {
    entries.push({ loc: full(`search/${search.slug}/`), lastmod: search.jobs[0]?.updated_at || latest, changefreq: 'daily', priority: '0.7' });
  }
  for (const job of jobs) {
    entries.push({
      loc: full(`jobs/${job.id}/`),
      lastmod: job.updated_at || job.posted_at || latest,
      changefreq: 'daily',
      priority: '0.6',
    });
  }

  const urls = entries
    .map(
      (entry) => `  <url>
    <loc>${escapeXml(entry.loc)}</loc>${entry.lastmod ? `
    <lastmod>${escapeXml(entry.lastmod)}</lastmod>` : ''}
    <changefreq>${entry.changefreq}</changefreq>
    <priority>${entry.priority}</priority>
  </url>`,
    )
    .join('\n');

  const xml = `<?xml version="1.0" encoding="UTF-8"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
${urls}
</urlset>
`;

  return new Response(xml, {
    headers: { 'Content-Type': 'application/xml; charset=utf-8' },
  });
};
