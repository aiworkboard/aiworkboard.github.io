const DATA_URL = new URL('./jobs.json', import.meta.url).href;
const SITE_ROOT = new URL('./', import.meta.url).href;

const KNOWLEDGE_URLS = {
  platforms: new URL('./platforms.json', import.meta.url).href,
  sector: new URL('./sector-overview.json', import.meta.url).href,
  caveats: new URL('./listing-caveats.json', import.meta.url).href,
};

export const PLATFORM_OPTIONS = ['mercor', 'micro1', 'begun', 'terac'];
export const CATEGORY_OPTIONS = [
  'engineering-coding',
  'language-translation',
  'healthcare-medical',
  'finance-accounting',
  'legal',
  'design-creative-media',
  'general-annotation',
];
export const REGION_OPTIONS = ['open-worldwide', 'north-america', 'europe', 'asia', 'latin-america'];

function normalize(value) {
  return String(value || '')
    .toLowerCase()
    .replace(/[-_]+/g, ' ')
    .replace(/\s+/g, ' ')
    .trim();
}

function haystack(job) {
  return normalize(
    [
      job.title,
      job.description || '',
      job.pay,
      job.platform,
      job.platform_slug,
      job.category,
      job.category_slug,
      job.region,
      job.region_slug,
      job.one_time ? 'one time one-time' : '',
    ].join(' '),
  );
}

function timestamp(value) {
  const parsed = Date.parse(value || '');
  return Number.isNaN(parsed) ? 0 : parsed;
}

function trimDescription(value) {
  const text = String(value || '').trim();
  if (text.length <= 6000) return { text, truncated: false };
  return { text: `${text.slice(0, 6000)}…`, truncated: true };
}

function includesAny(text, terms) {
  const lower = String(text || '').toLowerCase();
  return (terms || []).some((term) => term && lower.includes(String(term).toLowerCase()));
}

function matchedTerms(text, terms) {
  const lower = String(text || '').toLowerCase();
  return (terms || []).filter((term) => term && lower.includes(String(term).toLowerCase()));
}

function detectPayModel(text, terms) {
  if (!text) return null;
  for (const model of ['one_time_flat', 'per_accepted_task', 'hourly']) {
    const list = terms?.[model]?.value || [];
    if (includesAny(text, list)) return model;
  }
  return null;
}

function extractPaySnippets(title, description) {
  const text = `${title || ''}. ${description || ''}`.replace(/\s+/g, ' ').trim();
  if (!text) return [];
  const sentences = text.split(/(?<=[.!?])\s+/);
  const snippets = sentences.filter((sentence) =>
    /\$|usd|\b(?:pay|paid|compensation|rate|hourly|salary|stipend|bonus|referral|placement|commission|flat|fee|per\s+(?:hour|hr|task|set|interview|survey|session|referral|placement))\b|\/(?:hr|hour|task|set)\b/i.test(
      sentence,
    ),
  );
  return [...new Set(snippets)].slice(0, 3).map((snippet) => (snippet.length > 260 ? `${snippet.slice(0, 260)}…` : snippet));
}

function classifyRoleKind(title, description, rules) {
  const referralTerms = rules.referral_detection_terms?.value || [];
  const handsOnTerms = rules.hands_on_detection_terms?.value || [];
  const titleText = String(title || '');
  const descriptionText = String(description || '');
  const strongRecruiterTitle = /\b(recruiter|recruiting|referral|referrals|sourcer|headhunter|talent acquisition|placement|sales|business development|account executive)\b/i.test(
    titleText,
  );
  if (strongRecruiterTitle) return 'referral_recruiter';
  if (includesAny(titleText, handsOnTerms)) return 'hands_on_ai_work';
  const referralInBody = includesAny(descriptionText, referralTerms);
  const handsOnInBody = includesAny(descriptionText, handsOnTerms);
  if (referralInBody && !handsOnInBody) return 'referral_recruiter';
  if (handsOnInBody) return 'hands_on_ai_work';
  if (referralInBody) return 'referral_recruiter';
  return 'unclear';
}

function detectWarnings(title, description, rules) {
  const text = `${title || ''} ${description || ''}`;
  const warnings = [];
  for (const [type, fieldName] of [
    ['sensitive_artifact', 'sensitive_artifact_rule'],
    ['credential_hardware', 'credential_hardware_rule'],
  ]) {
    const rule = rules?.[fieldName]?.value;
    if (!rule) continue;
    const matched = matchedTerms(text, rule.terms);
    if (matched.length) {
      warnings.push({
        type,
        matched: [...new Set(matched)].slice(0, 6),
        warning: rule.warning,
      });
    }
  }
  return warnings;
}

function analyzeJob(job, caveatsData) {
  const rules = caveatsData?.fields || {};
  const payTerms = rules.pay_model_detection_terms || {};
  const title = String(job.title || '');
  const description = String(job.description || '');
  const headerPay = String(job.pay || '').trim();
  const bodyText = `${title} ${description}`;
  const headerModel = detectPayModel(headerPay, payTerms);
  const bodyModel = detectPayModel(bodyText, payTerms);
  const payModel = bodyModel || headerModel || 'unknown';
  const payModelConflict = Boolean(headerModel && bodyModel && headerModel !== bodyModel);
  const bodyPaySnippets = extractPaySnippets(title, description);
  const roleKind = classifyRoleKind(title, description, rules);
  const warnings = detectWarnings(title, description, rules);
  const flags = [];
  if (payModelConflict) flags.push('header_body_pay_conflict');
  if (!headerModel && bodyModel) flags.push('pay_model_from_body');
  if (!headerPay) flags.push('header_pay_missing');
  if (payModel === 'unknown') flags.push('pay_model_unknown');
  if (roleKind === 'referral_recruiter') flags.push('referral_or_recruiter_role');
  if (roleKind === 'unclear') flags.push('role_kind_unclear');
  for (const warning of warnings) flags.push(`${warning.type}_warning`);
  return {
    header_pay: headerPay || null,
    pay_model: payModel,
    header_pay_model: headerModel || 'unknown',
    body_pay_model: bodyModel,
    header_body_pay_conflict: payModelConflict,
    body_pay_snippets: bodyPaySnippets,
    role_kind: roleKind,
    warnings,
    flags,
  };
}

export function compactCaveats(caveatsData) {
  const fields = caveatsData?.fields || {};
  return [
    fields.title_body_priority?.value,
    fields.header_vs_body_pay?.value,
    fields.unlisted_header_pay?.value,
    fields.referral_recruiter_rule?.value,
    fields.sensitive_artifact_rule?.value?.warning,
    fields.credential_hardware_rule?.value?.warning,
  ].filter(Boolean);
}

export class WorkboardData {
  static snapshot = null;

  static dataCache = null;

  static knowledgeSnapshots = new Map();

  static knowledgeCache = new Map();

  static siteRoot = SITE_ROOT;

  static useSnapshot(data, { siteUrl } = {}) {
    WorkboardData.snapshot = data;
    if (siteUrl) {
      const normalized = siteUrl.endsWith('/') ? siteUrl : `${siteUrl}/`;
      WorkboardData.siteRoot = new URL(normalized).href;
    }
    return WorkboardData;
  }

  static useKnowledge(name, data) {
    WorkboardData.knowledgeSnapshots.set(name, data);
    return WorkboardData;
  }

  static resetSnapshot() {
    WorkboardData.snapshot = null;
    WorkboardData.dataCache = null;
    WorkboardData.knowledgeSnapshots.clear();
    WorkboardData.knowledgeCache.clear();
    WorkboardData.siteRoot = SITE_ROOT;
  }

  static async load() {
    if (WorkboardData.snapshot) return WorkboardData.snapshot;
    if (WorkboardData.dataCache) return WorkboardData.dataCache;
    const response = await fetch(DATA_URL, { cache: 'no-store', credentials: 'omit' });
    if (!response.ok) {
      throw new Error(`AIworkboard job data answered ${response.status}.`);
    }
    const data = await response.json();
    WorkboardData.dataCache = data;
    return data;
  }

  static async loadKnowledge(name) {
    if (WorkboardData.knowledgeSnapshots.has(name)) return WorkboardData.knowledgeSnapshots.get(name);
    if (WorkboardData.knowledgeCache.has(name)) return WorkboardData.knowledgeCache.get(name);
    const url = KNOWLEDGE_URLS[name];
    if (!url) throw new Error(`Unknown AIworkboard knowledge file: ${name}.`);
    const response = await fetch(url, { cache: 'no-store', credentials: 'omit' });
    if (!response.ok) {
      throw new Error(`AIworkboard ${name} knowledge answered ${response.status}.`);
    }
    const data = await response.json();
    WorkboardData.knowledgeCache.set(name, data);
    return data;
  }

  static url(path = '') {
    return new URL(String(path).replace(/^\/+/, ''), WorkboardData.siteRoot).href;
  }

  static detailUrl(job) {
    return WorkboardData.url(`jobs/${encodeURIComponent(job.id)}/`);
  }

  static boardUrl(filters = {}) {
    const url = new URL(WorkboardData.siteRoot);
    const query = String(filters.query || '').trim();
    if (query) url.searchParams.set('q', query);
    if (filters.platform) url.searchParams.set('platform', filters.platform);
    if (filters.one_time === true) url.searchParams.set('role', 'one-time');
    else if (filters.category) url.searchParams.set('role', filters.category);
    if (filters.region) url.searchParams.set('region', filters.region);
    return url.href;
  }

  static facts(data) {
    const categories = (data.categories || []).filter((category) => !category.one_time);
    const oneTime = (data.categories || []).find((category) => category.one_time);
    return {
      ok: true,
      site: 'AIworkboard',
      total_jobs: data.total_jobs,
      last_updated: data.last_updated || '',
      last_updated_display: data.last_updated_display || '',
      refresh_policy: data.refresh_policy || '',
      platforms: data.platforms || [],
      categories,
      one_time_jobs: oneTime?.count || 0,
      regions: data.regions || [],
      how_it_works:
        'AIworkboard aggregates public remote AI training, data annotation, and model evaluation listings. Use website_search_jobs to find roles and website_get_job for full details, pay analysis, warnings, and the platform apply link. Applications are completed on the platform, not on AIworkboard.',
      one_time_help:
        'One-Time is a cross-category filter for fixed-fee work. Pass one_time true to website_search_jobs to return only those roles.',
      limits: data.limits || [],
      links: {
        board: WorkboardData.url(''),
        rss: WorkboardData.url('feed.xml'),
        sitemap: WorkboardData.url('sitemap.xml'),
        jobs_json: WorkboardData.url('jobs.json'),
        platforms_json: WorkboardData.url('platforms.json'),
        sector_overview_json: WorkboardData.url('sector-overview.json'),
        listing_caveats_json: WorkboardData.url('listing-caveats.json'),
        github: 'https://github.com/aiworkboard/aiworkboard.github.io',
      },
      agent_page: WorkboardData.url('bob/'),
    };
  }

  static search(data, caveatsData, args = {}) {
    const query = String(args.query || '').trim();
    const terms = normalize(query).split(/\s+/).filter(Boolean);
    const limit = Math.min(Math.max(Number.isInteger(args.limit) ? args.limit : 6, 1), 12);
    const filters = {
      query,
      platform: args.platform || '',
      category: args.category || '',
      region: args.region || '',
      one_time: args.one_time === true,
    };

    const matches = (data.jobs || [])
      .filter((job) => {
        if (filters.platform && job.platform_slug !== filters.platform) return false;
        if (filters.category && job.category_slug !== filters.category) return false;
        if (filters.region && job.region_slug !== filters.region) return false;
        if (filters.one_time && !job.one_time) return false;
        if (terms.length) {
          const text = haystack(job);
          if (!terms.every((term) => text.includes(term))) return false;
        }
        return true;
      })
      .sort((left, right) => {
        const delta = timestamp(right.posted_at || right.updated_at) - timestamp(left.posted_at || left.updated_at);
        return delta || String(left.id).localeCompare(String(right.id));
      });

    const jobs = matches.slice(0, limit).map((job) => {
      const analysis = analyzeJob(job, caveatsData);
      const entry = {
        id: job.id,
        title: job.title,
        platform: job.platform,
        pay_header: analysis.header_pay,
        pay_model: analysis.pay_model,
        role_kind: analysis.role_kind,
        category_tag: job.category,
        region_tag: job.region,
        posted_at: job.posted_at || job.updated_at || '',
        one_time: Boolean(job.one_time),
        flags: analysis.flags,
        detail_url: WorkboardData.detailUrl(job),
      };
      if (
        analysis.flags.includes('header_body_pay_conflict') ||
        analysis.flags.includes('pay_model_from_body') ||
        analysis.flags.includes('pay_model_unknown')
      ) {
        entry.body_pay_snippets = analysis.body_pay_snippets.slice(0, 2);
      }
      return entry;
    });

    return {
      ok: true,
      total_matches: matches.length,
      returned: jobs.length,
      filters: {
        query: filters.query,
        platform: filters.platform || null,
        category: filters.category || null,
        region: filters.region || null,
        one_time: filters.one_time,
      },
      board_url: WorkboardData.boardUrl(filters),
      jobs,
      caveats_applied: compactCaveats(caveatsData),
      note:
        'Summaries apply listing caveats. Every job includes a detail_url on AIworkboard; link each job mentioned to its detail_url. Call website_get_job (through job_detail_agent) before quoting body pay, requirements, warnings, apply links, or comparing specific roles.',
    };
  }

  static job(data, id, caveatsData) {
    const wanted = String(id || '').trim();
    const job = (data.jobs || []).find((entry) => entry.id === wanted);
    if (!job) {
      return {
        ok: false,
        field: 'id',
        reason: 'No job found with that id. Call website_search_jobs first and use an id from its results.',
      };
    }
    const description = trimDescription(job.description);
    const analysis = analyzeJob(job, caveatsData);
    return {
      ok: true,
      id: job.id,
      title: job.title,
      platform: job.platform,
      platform_slug: job.platform_slug,
      category_tag: job.category,
      region_tag: job.region,
      pay_header: analysis.header_pay,
      pay_analysis: {
        pay_model: analysis.pay_model,
        header_pay_model: analysis.header_pay_model,
        body_pay_model: analysis.body_pay_model,
        header_body_pay_conflict: analysis.header_body_pay_conflict,
        body_pay_snippets: analysis.body_pay_snippets,
      },
      role_kind: analysis.role_kind,
      warnings: analysis.warnings,
      flags: analysis.flags,
      one_time: Boolean(job.one_time),
      posted_at: job.posted_at || '',
      updated_at: job.updated_at || '',
      description: description.text,
      description_truncated: description.truncated,
      detail_url: WorkboardData.detailUrl(job),
      apply_url: job.apply_url,
      source_url: job.source_url || job.apply_url,
      caveats_applied: compactCaveats(caveatsData),
      note:
        'Title and body text override scraped category/region tags. If header and body pay differ, state both figures and the exact pay_model. Link the job title to detail_url and include apply_url when mentioning this job. Applications open on the platform; AIworkboard cannot submit an application or verify changing role details.',
    };
  }

  static platformInfo(platformsData, slug) {
    const all = platformsData.platforms || [];
    const selected = slug ? all.filter((item) => item.slug === slug) : all;
    return {
      ok: true,
      as_of: platformsData.as_of,
      basis_note: platformsData.basis_note,
      platforms: selected,
    };
  }

  static sectorOverview(sectorData) {
    return {
      ok: true,
      as_of: sectorData.as_of,
      usage: sectorData.usage,
      basis_note: sectorData.basis_note,
      fields: sectorData.fields || {},
    };
  }

  static listingCaveats(caveatsData) {
    return {
      ok: true,
      as_of: caveatsData.as_of,
      usage: caveatsData.usage,
      basis_note: caveatsData.basis_note,
      fields: caveatsData.fields || {},
      compact_rules: compactCaveats(caveatsData),
    };
  }
}

export function actionDefinitions({ availability, callerOrigins } = {}) {
  const shared = {};
  if (availability) shared.availability = availability;
  if (callerOrigins) shared.callerOrigins = callerOrigins;

  return [
    {
      name: 'get_site_facts',
      description:
        'Read AIworkboard site facts: job counts, platforms, categories, regions, last update, limits, and public links. Call before answering site-wide questions. Use the dedicated knowledge tools for platform vetting or sector/pay-model definitions. Changes nothing.',
      effect: 'read',
      ...shared,
      inputSchema: {
        type: 'object',
        properties: {},
        additionalProperties: false,
      },
      execute: async () => WorkboardData.facts(await WorkboardData.load()),
    },
    {
      name: 'search_jobs',
      description:
        'Search current AIworkboard jobs. Call proactively when the visitor describes interests, skills, pay needs, location, or role constraints, inferring filters from the conversation, and call again on later turns that need current results. Returns newest summaries (default 6, max 12) with pay_header, pay_model, role_kind, flags, board_url, total_matches, and compact caveats. Body pay, warnings, and apply links require website_get_job.',
      effect: 'read',
      ...shared,
      inputSchema: {
        type: 'object',
        properties: {
          query: {
            type: 'string',
            maxLength: 200,
            description: 'Words matched across title, description, pay, platform, category, and region, such as "python" or "healthcare".',
          },
          platform: {
            type: 'string',
            enum: PLATFORM_OPTIONS,
            description: 'Optional platform slug filter.',
          },
          category: {
            type: 'string',
            enum: CATEGORY_OPTIONS,
            description: 'Optional role category slug filter. Use one_time true for fixed-fee one-time roles.',
          },
          region: {
            type: 'string',
            enum: REGION_OPTIONS,
            description: 'Optional region slug filter.',
          },
          one_time: {
            type: 'boolean',
            description: 'Set true to return only fixed-fee one-time roles. Omit for all pay types.',
          },
          limit: {
            type: 'integer',
            minimum: 1,
            maximum: 12,
            default: 6,
            description: 'Maximum number of matching jobs to return, 1 to 12.',
          },
        },
        additionalProperties: false,
      },
      execute: async (args) => {
        const [data, caveats] = await Promise.all([
          WorkboardData.load(),
          WorkboardData.loadKnowledge('caveats'),
        ]);
        return WorkboardData.search(data, caveats, args);
      },
    },
    {
      name: 'get_job',
      description:
        'Read one job: full title/body description, pay_header, pay_analysis with body pay snippets and exact pay model, role_kind, caveats, warning flags, and apply links. Use an id returned by the job search results. Unknown ids return ok false. Changes nothing and never applies for the visitor.',
      effect: 'read',
      ...shared,
      inputSchema: {
        type: 'object',
        properties: {
          id: {
            type: 'string',
            minLength: 1,
            maxLength: 120,
            description: 'Job id exactly as returned by website_search_jobs.',
          },
        },
        required: ['id'],
        additionalProperties: false,
      },
      execute: async (args) => {
        const [data, caveats] = await Promise.all([
          WorkboardData.load(),
          WorkboardData.loadKnowledge('caveats'),
        ]);
        return WorkboardData.job(data, args.id, caveats);
      },
    },
    {
      name: 'get_platform_info',
      description:
        'Load platforms.json only for platform-specific onboarding, assessment format, payout schedule and methods, identity checks, or editorial vetting difficulty. Pass platform for one platform; omit for all. Do not call for individual listings.',
      effect: 'read',
      ...shared,
      inputSchema: {
        type: 'object',
        properties: {
          platform: {
            type: 'string',
            enum: PLATFORM_OPTIONS,
            description: 'Optional platform slug. Omit to load all four platform records.',
          },
        },
        additionalProperties: false,
      },
      execute: async (args) => WorkboardData.platformInfo(await WorkboardData.loadKnowledge('platforms'), args.platform),
    },
    {
      name: 'get_sector_overview',
      description:
        'Load sector-overview.json only for general AI training and data-annotation sector basics, work types, exact pay-model definitions, typical hiring flow, red flags, and assumptions to avoid. Do not call for platform-specific facts or live jobs.',
      effect: 'read',
      ...shared,
      inputSchema: {
        type: 'object',
        properties: {},
        additionalProperties: false,
      },
      execute: async () => WorkboardData.sectorOverview(await WorkboardData.loadKnowledge('sector')),
    },
    {
      name: 'get_listing_caveats',
      description:
        'Load listing-caveats.json for full rules on interpreting job cards: title/body over tags, header vs body pay, unlisted pay, referral/recruiter roles, sensitive artifacts, and credential/hardware/software requirements. Listing tools attach compact caveats; call this for the full rules.',
      effect: 'read',
      ...shared,
      inputSchema: {
        type: 'object',
        properties: {},
        additionalProperties: false,
      },
      execute: async () => WorkboardData.listingCaveats(await WorkboardData.loadKnowledge('caveats')),
    },
  ];
}
