import type { APIRoute } from 'astro';
import jobsData from '../data/jobs.json';
import {
  CATEGORIES,
  PLATFORMS,
  REGIONS,
  countBySlug,
  countJobsByCategory,
  formatDateTime,
  isOneTimeJob,
  latestUpdatedAt,
  sortJobs,
  withBase,
  type Job,
} from '../utils/taxonomy';

const REFRESH_POLICY =
  'Listings are refreshed automatically about every hour. Roles are removed after 72 hours without re-verification.';
const LIMITS = [
  'Cannot submit applications, create platform profiles, or contact employers on a visitor\'s behalf.',
  'Cannot verify an employer\'s identity, pay accuracy, visa requirements, or hiring eligibility.',
  'Cannot guarantee that a listing is still open; visitors must confirm details on the platform before applying.',
  'Cannot access private account, application, or payment information.',
];

export const GET: APIRoute = ({ site }) => {
  const jobs = sortJobs(jobsData as Job[]);
  const origin = (site ?? new URL('https://aiworkboard.github.io')).origin;
  const base = (import.meta.env.BASE_URL || '/').replace(/\/+$/, '');
  const full = (path: string): string => `${origin}${base}/${path.replace(/^\/+/, '')}`;
  const lastUpdated = latestUpdatedAt(jobs);
  const platformCounts = countBySlug(jobs, 'platform_slug');
  const categoryCounts = countJobsByCategory(jobs);
  const regionCounts = countBySlug(jobs, 'region_slug');

  const body = {
    source: 'AIworkboard',
    site_url: full(''),
    generated_at: new Date().toISOString(),
    last_updated: lastUpdated,
    last_updated_display: lastUpdated ? formatDateTime(lastUpdated) : '',
    total_jobs: jobs.length,
    refresh_policy: REFRESH_POLICY,
    limits: LIMITS,
    links: {
      board: full(''),
      rss: full('feed.xml'),
      sitemap: full('sitemap.xml'),
      github: 'https://github.com/aiworkboard/aiworkboard.github.io',
      jobs_json: full('jobs.json'),
    },
    platforms: PLATFORMS.map((platform) => ({
      slug: platform.slug,
      name: platform.name,
      count: platformCounts[platform.slug] ?? 0,
    })),
    categories: CATEGORIES.map((category) => ({
      slug: category.slug,
      name: category.name,
      count: categoryCounts[category.slug] ?? 0,
      one_time: Boolean(category.transversal),
    })),
    regions: REGIONS.map((region) => ({
      slug: region.slug,
      name: region.name,
      count: regionCounts[region.slug] ?? 0,
    })),
    jobs: jobs.map((job) => ({
      id: job.id,
      title: job.title,
      platform: job.platform,
      platform_slug: job.platform_slug,
      category: job.category,
      category_slug: job.category_slug,
      region: job.region,
      region_slug: job.region_slug,
      pay: job.pay,
      description: job.description || '',
      description_full: job.description_full || job.description || '',
      apply_url: job.apply_url,
      source_url: job.source_url || job.apply_url,
      posted_at: job.posted_at || '',
      updated_at: job.updated_at,
      one_time: isOneTimeJob(job),
      detail_url: full(`jobs/${job.id}/`),
      board_url: withBase('/'),
    })),
  };

  return new Response(JSON.stringify(body), {
    headers: {
      'Content-Type': 'application/json; charset=utf-8',
      'Access-Control-Allow-Origin': '*',
      'Cache-Control': 'public, max-age=300',
    },
  });
};
