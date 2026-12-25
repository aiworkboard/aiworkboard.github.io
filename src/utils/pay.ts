// Turn pay text like "$150–175/hr" into a schema.org MonetaryAmount for JobPosting JSON-LD.

const UNIT_MAP: Record<string, string> = {
  hr: 'HOUR',
  hour: 'HOUR',
  day: 'DAY',
  wk: 'WEEK',
  week: 'WEEK',
  mo: 'MONTH',
  month: 'MONTH',
  yr: 'YEAR',
  year: 'YEAR',
};

function toNumber(raw: string): number | undefined {
  const match = raw.replace(/,/g, '').match(/^(\d+(?:\.\d+)?)\s*([kKmM])?$/);
  if (!match) return undefined;
  const value = Number(match[1]);
  if (!Number.isFinite(value) || value <= 0) return undefined;
  const suffix = match[2]?.toLowerCase();
  return suffix === 'k' ? value * 1000 : suffix === 'm' ? value * 1000000 : value;
}

export function parseBaseSalary(pay: string): Record<string, unknown> | undefined {
  const text = String(pay || '').trim();
  if (!text) return undefined;

  const unitMatch = text.match(/\/(hr|hour|day|wk|week|mo|month|yr|year)\b/i);
  if (!unitMatch) return undefined;
  const unitText = UNIT_MAP[unitMatch[1].toLowerCase()];
  if (!unitText) return undefined;

  const currency = /€/.test(text) ? 'EUR' : /£/.test(text) ? 'GBP' : 'USD';
  const amounts = [...text.matchAll(/\d[\d,]*(?:\.\d+)?\s*[kKmM]?/g)]
    .map((match) => toNumber(match[0]))
    .filter((value): value is number => value !== undefined);
  if (amounts.length === 0) return undefined;

  const min = Math.min(...amounts);
  const max = Math.max(...amounts);
  const value =
    min === max
      ? { '@type': 'QuantitativeValue', value: min, unitText }
      : { '@type': 'QuantitativeValue', minValue: min, maxValue: max, unitText };

  return { '@type': 'MonetaryAmount', currency, value };
}
