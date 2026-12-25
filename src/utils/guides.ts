import raw from '../../public/platforms.json';
import sectorRaw from '../../public/sector-overview.json';
import caveatsRaw from '../../public/listing-caveats.json';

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

export type LooseField = { value?: unknown; basis?: string | null; sources?: string[] };
export type LooseFields = Record<string, LooseField>;

export interface SectorOverview {
  asOf: string;
  basisNote: string;
  fields: LooseFields;
}

export interface ListingCaveats {
  asOf: string;
  basisNote: string;
  fields: LooseFields;
}

export function loadSectorOverview(): SectorOverview {
  const data = sectorRaw as { as_of?: string; basis_note?: string; fields?: LooseFields };
  return {
    asOf: data.as_of || '',
    basisNote: data.basis_note || '',
    fields: data.fields || {},
  };
}

export function loadListingCaveats(): ListingCaveats {
  const data = caveatsRaw as { as_of?: string; basis_note?: string; fields?: LooseFields };
  return {
    asOf: data.as_of || '',
    basisNote: data.basis_note || '',
    fields: data.fields || {},
  };
}

export function valueText(value: unknown): string {
  if (value === null || value === undefined) return '';
  if (Array.isArray(value)) return value.map((item) => String(item)).join(' ');
  return String(value);
}

export function valueList(value: unknown): string[] {
  if (Array.isArray(value)) return value.map((item) => String(item)).filter(Boolean);
  return value ? [String(value)] : [];
}

export function fieldSources(field: LooseField | undefined): string[] {
  return (field?.sources ?? []).filter(Boolean);
}
