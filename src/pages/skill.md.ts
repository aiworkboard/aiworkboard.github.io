import type { APIRoute } from 'astro';
import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';

const skillPath = fileURLToPath(
  new URL('../../.agents/skills/aiworkboard-job-finder/SKILL.md', import.meta.url),
);

export const GET: APIRoute = () => {
  const body = readFileSync(skillPath, 'utf-8');

  return new Response(body, {
    headers: { 'Content-Type': 'text/markdown; charset=utf-8' },
  });
};
