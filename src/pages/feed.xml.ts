import type { APIRoute } from 'astro';
import jobsData from '../data/jobs.json';
import { sortJobs, type Job } from '../utils/taxonomy';

const escapeXml = (value: unknown): string =>
  String(value ?? '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&apos;');

export const GET: APIRoute = ({ site }) => {
  const jobs = sortJobs(jobsData as Job[]).slice(0, 100);
  const siteUrl = (site ?? new URL('https://example.github.io')).origin;
  const base = (import.meta.env.BASE_URL || '/').replace(/\/+$/, '');
  const boardUrl = `${siteUrl}${base}/`;
  const lastBuild = jobs[0]?.updated_at ? new Date(jobs[0].updated_at).toUTCString() : new Date().toUTCString();

  const items = jobs
    .map((job) => {
      const pubDate = new Date(job.updated_at);
      const date = Number.isNaN(pubDate.getTime()) ? new Date() : pubDate;
      const descriptionParts = [
        job.pay ? `Pay: ${job.pay}` : '',
        job.platform ? `Platform: ${job.platform}` : '',
        job.category ? `Category: ${job.category}` : '',
        job.region ? `Region: ${job.region}` : '',
        job.description || '',
      ].filter(Boolean);
      return `    <item>
      <title>${escapeXml(job.title)}</title>
      <link>${escapeXml(job.apply_url)}</link>
      <guid isPermaLink="false">${escapeXml(job.id)}</guid>
      <pubDate>${date.toUTCString()}</pubDate>
      <description>${escapeXml(descriptionParts.join(' · '))}</description>
      <category>${escapeXml(job.category)}</category>
    </item>`;
    })
    .join('\n');

  const xml = `<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom">
  <channel>
    <title>AIworkboard</title>
    <link>${escapeXml(boardUrl)}</link>
    <atom:link href="${escapeXml(`${boardUrl}feed.xml`)}" rel="self" type="application/rss+xml" />
    <description>Remote AI training, data annotation, and model evaluation jobs, refreshed every 60 minutes.</description>
    <language>en-us</language>
    <lastBuildDate>${lastBuild}</lastBuildDate>
${items}
  </channel>
</rss>
`;

  return new Response(xml, {
    headers: {
      'Content-Type': 'application/rss+xml; charset=utf-8',
    },
  });
};
