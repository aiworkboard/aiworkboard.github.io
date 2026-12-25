import raw from '../../public/platforms.json';

export interface KnowledgeField {
  value: string | string[] | number | null;
  basis?: string | null;
  sources?: string[];
}

export interface PlatformGuide {
  slug: string;
  fields: Record<string, KnowledgeField>;
  sources: string[];
}

type RawPlatform = {
  slug: string;
  fields?: Record<string, KnowledgeField>;
};

const rawPlatforms = ((raw as { platforms?: RawPlatform[] }).platforms ?? []) as RawPlatform[];

export function loadGuide(slug: string): PlatformGuide | undefined {
  const found = rawPlatforms.find((platform) => platform.slug === slug);
  if (!found || !found.fields) return undefined;
  const sources = new Set<string>();
  for (const field of Object.values(found.fields)) {
    for (const source of field?.sources ?? []) {
      if (source) sources.add(source);
    }
  }
  return { slug: found.slug, fields: found.fields, sources: Array.from(sources) };
}

export function fieldText(guide: PlatformGuide, key: string): string {
  const value = guide.fields[key]?.value;
  if (value === null || value === undefined) return '';
  if (Array.isArray(value)) return value.join(' ');
  return String(value);
}

export function fieldList(guide: PlatformGuide, key: string): string[] {
  const value = guide.fields[key]?.value;
  if (value === null || value === undefined) return [];
  if (Array.isArray(value)) return value.map((item) => String(item)).filter(Boolean);
  return String(value) ? [String(value)] : [];
}

export function fieldValue(guide: PlatformGuide, key: string): string {
  const value = guide.fields[key]?.value;
  if (value === null || value === undefined) return '';
  return Array.isArray(value) ? value.join(', ') : String(value);
}
