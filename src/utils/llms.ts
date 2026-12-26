import {
  CATEGORIES,
  PLATFORMS,
  REGIONS,
  getActiveSearchKeywords,
  type Job,
} from './taxonomy';

const REFRESH_NOTE =
  'Listings refresh about every hour. Roles are removed after 72 hours without re-verification. Apply buttons use referral links.';

function jobListLine(job: Job, detailUrl: string): string {
  const parts = [job.platform, job.pay, job.region, job.category].filter(Boolean).join(' · ');
  return `- [${job.title}](${detailUrl}) — ${parts}`;
}

function headerLines(jobs: Job[], full: (path: string) => string, lastUpdated: string): string[] {
  return [
    '# AIworkboard',
    '',
    '> Free, automated job board for remote AI training, data annotation, and model evaluation roles from Mercor, Micro1, Begun and Terac.',
    '',
    REFRESH_NOTE,
    '',
    `Last updated: ${lastUpdated || 'unknown'}`,
    `Active jobs: ${jobs.length}`,
    '',
    '## Main pages',
    '',
    `- [Home](${full('')}): browse and filter all active roles.`,
    `- [Jobs JSON feed](${full('jobs.json')}): structured feed with titles, pay, platforms, regions, and descriptions.`,
    `- [RSS feed](${full('feed.xml')}): latest 100 roles.`,
    `- [Sitemap](${full('sitemap.xml')}): all pages, including every job detail page.`,
    `- [Hiring guides](${full('guides/')}): platform guides and pay information.`,
    `- [llms-full.txt](${full('llms-full.txt')}): this file plus full job descriptions.`,
    `- [Job finder skill](${full('skill.md')}): CLI steps and commands to match the jobs feed to a project stack.`,
    '',
    '## Categories',
    '',
    ...CATEGORIES.map(
      (category) =>
        `- [${category.name}](${full(`roles/${category.slug}/`)}) — ${category.description}`,
    ),
    '',
    '## Platforms',
    '',
    ...PLATFORMS.map(
      (platform) => `- [${platform.name}](${full(`company/${platform.slug}/`)}) — ${platform.tagline}`,
    ),
    '',
    '## Locations',
    '',
    ...REGIONS.map((region) => `- [${region.name}](${full(`location/${region.slug}/`)})`),
    '',
  ];
}

export function buildLlmsText(jobs: Job[], full: (path: string) => string, lastUpdated: string): string {
  const keywords = getActiveSearchKeywords(jobs);
  const lines = [
    ...headerLines(jobs, full, lastUpdated),
    ...(keywords.length > 0
      ? [
          '## Search pages',
          '',
          ...keywords.map((keyword) => `- [${keyword.label}](${full(`search/${keyword.slug}/`)}) — ${keyword.count} jobs`),
          '',
        ]
      : []),
    '## Active jobs',
    '',
    ...jobs.map((job) => jobListLine(job, full(`jobs/${job.id}/`))),
    '',
  ];
  return lines.join('\n');
}

export function buildLlmsFullText(jobs: Job[], full: (path: string) => string, lastUpdated: string): string {
  const lines = [
    ...headerLines(jobs, full, lastUpdated),
    '## Full job listings',
    '',
  ];
  for (const job of jobs) {
    lines.push(`## ${job.title} — ${job.platform}`);
    lines.push('');
    lines.push(`- Link: ${full(`jobs/${job.id}/`)}`);
    lines.push(`- Pay: ${job.pay}`);
    lines.push(`- Platform: ${job.platform}`);
    lines.push(`- Category: ${job.category}`);
    lines.push(`- Region: ${job.region}`);
    lines.push(`- Posted: ${job.posted_at || job.updated_at}`);
    lines.push(`- Last verified: ${job.updated_at}`);
    lines.push('');
    lines.push(job.description || job.title);
    lines.push('');
  }
  return lines.join('\n');
}
