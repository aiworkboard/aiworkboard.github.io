// Country lists for JobPosting applicantLocationRequirements.
// Google needs at least one real country on a fully remote job.
// "Worldwide" is not a country, so a worldwide region lists many real countries.

const NORTH_AMERICA = ['United States', 'Canada', 'Mexico'];

const EUROPE = [
  'United Kingdom',
  'Ireland',
  'Germany',
  'France',
  'Spain',
  'Portugal',
  'Italy',
  'Netherlands',
  'Belgium',
  'Luxembourg',
  'Switzerland',
  'Austria',
  'Poland',
  'Czechia',
  'Slovakia',
  'Hungary',
  'Romania',
  'Bulgaria',
  'Greece',
  'Croatia',
  'Serbia',
  'Slovenia',
  'Sweden',
  'Norway',
  'Denmark',
  'Finland',
  'Iceland',
  'Estonia',
  'Latvia',
  'Lithuania',
  'Ukraine',
];

const ASIA = [
  'India',
  'Pakistan',
  'Bangladesh',
  'Sri Lanka',
  'Nepal',
  'Philippines',
  'Indonesia',
  'Malaysia',
  'Singapore',
  'Vietnam',
  'Thailand',
  'Japan',
  'South Korea',
  'Taiwan',
  'Hong Kong',
];

const LATIN_AMERICA = [
  'Brazil',
  'Argentina',
  'Mexico',
  'Colombia',
  'Chile',
  'Peru',
  'Ecuador',
  'Bolivia',
  'Paraguay',
  'Uruguay',
  'Guatemala',
  'Costa Rica',
  'Panama',
  'Dominican Republic',
];

const REST_OF_WORLD = [
  'Australia',
  'New Zealand',
  'South Africa',
  'Nigeria',
  'Kenya',
  'Ghana',
  'Egypt',
  'Morocco',
  'Tunisia',
  'Turkey',
  'Israel',
  'United Arab Emirates',
  'Saudi Arabia',
  'Jordan',
];

const WORLDWIDE = [
  ...NORTH_AMERICA,
  ...EUROPE,
  ...ASIA,
  ...LATIN_AMERICA,
  ...REST_OF_WORLD,
];

const BY_REGION: Record<string, string[]> = {
  'north-america': NORTH_AMERICA,
  europe: EUROPE,
  asia: ASIA,
  'latin-america': LATIN_AMERICA,
  'open-worldwide': WORLDWIDE,
};

/** Country objects for the applicantLocationRequirements field, in schema.org shape. */
export function applicantCountries(regionSlug: string): { '@type': 'Country'; name: string }[] {
  const names = BY_REGION[regionSlug] || WORLDWIDE;
  return names.map((name) => ({ '@type': 'Country' as const, name }));
}
