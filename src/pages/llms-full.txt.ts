import type { APIRoute } from 'astro';
import jobsData from '../data/jobs.json';
import { latestUpdatedAt, sortJobs, type Job } from '../utils/taxonomy';
import { buildLlmsFullText } from '../utils/llms';

export const GET: APIRoute = ({ site }) => {
  const jobs = sortJobs(jobsData as Job[]);
  const origin = (site ?? new URL('https://example.github.io')).origin;
  const base = (import.meta.env.BASE_URL || '/').replace(/\/+$/, '');
  const full = (path: string): string => `${origin}${base}/${path.replace(/^\/+/, '')}`;
  const body = buildLlmsFullText(jobs, full, latestUpdatedAt(jobs));

  return new Response(body, {
    headers: { 'Content-Type': 'text/plain; charset=utf-8' },
  });
};
