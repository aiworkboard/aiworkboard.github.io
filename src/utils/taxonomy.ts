export interface Job {
  id: string;
  title: string;
  platform: string;
  platform_slug: string;
  category: string;
  category_slug: string;
  region: string;
  region_slug: string;
  pay: string;
  description?: string;
  description_full?: string;
  apply_url: string;
  source_url?: string;
  posted_at?: string;
  updated_at: string;
}

export interface PlatformMeta {
  slug: string;
  name: string;
  monogram: string;
  tagline: string;
  payRange: string;
  website: string;
  description: string;
  longDescription: string;
  badgeClass: string;
  monogramClass: string;
  softClass: string;
}

export interface CategoryMeta {
  slug: string;
  name: string;
  description: string;
  longDescription: string;
  metaTitle: string;
  metaDescription: string;
  pillClass: string;
  softClass: string;
  transversal?: boolean;
}

export const ONE_TIME_CATEGORY_SLUG = 'one-time';

export interface RegionMeta {
  slug: string;
  name: string;
  description: string;
  longDescription: string;
  metaTitle: string;
  metaDescription: string;
  pillClass: string;
  softClass: string;
}

export const PLATFORMS: PlatformMeta[] = [
  {
    slug: 'mercor',
    name: 'Mercor',
    monogram: 'M',
    tagline: 'AI talent marketplace',
    payRange: '$20–$100+/hr',
    website:
      'https://mercor.com/?referralCode=6c8d92ea-ea9e-c6d8-55e4-50b9d979aec4&utm_campaign=platform&utm_medium=info_modal&utm_source=referral',
    description:
      'Mercor connects domain experts with leading AI labs and enterprises for data annotation, model evaluation, and expert task work.',
    longDescription:
      'Mercor is a talent marketplace built for the AI era. Companies post short-term and ongoing projects for software engineers, lawyers, doctors, finance professionals, designers, and linguists who help train and evaluate frontier models. Work is typically remote, project-based, and paid hourly, with rates rising sharply for specialized expertise. Applications go through a profile review and, for many tracks, a short interview and work sample.',
    badgeClass: 'bg-indigo-50 text-indigo-700 ring-indigo-200',
    monogramClass: 'bg-indigo-600 text-white',
    softClass: 'bg-indigo-50/70 border-indigo-100',
  },
  {
    slug: 'micro1',
    name: 'Micro1',
    monogram: 'M',
    tagline: 'AI data & evaluation platform',
    payRange: '$15–$80/hr',
    website:
      'https://micro1.ai/?referralCode=a7d4d7e6-57c8-4769-a0f8-1355bb8e6984&utm_source=referral&utm_medium=share&utm_campaign=job_referral',
    description:
      'Micro1 sources and manages global subject-matter experts for AI training data, red-teaming, and model evaluation projects.',
    longDescription:
      'Micro1 matches vetted experts with AI labs that need high-quality human feedback, domain datasets, and model evaluations. Open roles span coding, medicine, law, finance, translation, and creative work. Most positions are remote and flexible, with hourly pay listed on each role and a screening process that emphasizes verifiable domain credentials and written communication skills.',
    badgeClass: 'bg-emerald-50 text-emerald-700 ring-emerald-200',
    monogramClass: 'bg-emerald-600 text-white',
    softClass: 'bg-emerald-50/70 border-emerald-100',
  },
  {
    slug: 'begun',
    name: 'Begun',
    monogram: 'B',
    tagline: 'Expert AI data work (formerly Ethos)',
    payRange: '$18–$75/hr',
    website: 'https://app.begun.com/refer/4pwfp1djufvv',
    description:
      'Begun, formerly Ethos, hires subject-matter experts for AI training, data labeling, and model evaluation tasks.',
    longDescription:
      'Begun (formerly Ethos) is a platform for expert-led AI data work. Projects range from generalist annotation and search evaluation to specialized tasks in healthcare, law, finance, engineering, and languages. Contributors typically work remotely on flexible schedules, and many projects are open to applicants worldwide. Applying takes a profile and often a short qualification task.',
    badgeClass: 'bg-amber-50 text-amber-800 ring-amber-200',
    monogramClass: 'bg-amber-500 text-white',
    softClass: 'bg-amber-50/70 border-amber-100',
  },
  {
    slug: 'terac',
    name: 'Terac',
    monogram: 'T',
    tagline: 'Expert marketplace for AI data & research',
    payRange: '$20–$200/hr',
    website: 'https://terac.com/refer/56cf2446',
    description:
      'Terac connects verified domain experts with AI labs and research teams for paid data annotation, evaluation, and expert interviews.',
    longDescription:
      'Terac is an expert marketplace that matches verified professionals with paid work from AI labs, human-data companies, and market research teams. Projects range from short expert calls and surveys to structured AI training tasks, evaluation, and domain-specific annotation. Contributors are identity-verified and matched by field, and most work is remote and asynchronous with clearly listed hourly or per-task rates.',
    badgeClass: 'bg-cyan-50 text-cyan-700 ring-cyan-200',
    monogramClass: 'bg-cyan-600 text-white',
    softClass: 'bg-cyan-50/70 border-cyan-100',
  },
];

export const CATEGORIES: CategoryMeta[] = [
  {
    slug: 'engineering-coding',
    name: 'Engineering & Coding',
    description: 'Software engineers, developers, and technical experts training and evaluating code-focused AI models.',
    longDescription:
      'Engineering and coding roles on AI training platforms ask you to write or review code, debug model outputs, design technical prompts, and grade solutions in languages like Python, JavaScript, Java, SQL, and C++. Strong candidates can demonstrate real projects or a portfolio, and many platforms include a short coding assessment. These projects usually pay among the highest hourly rates because labs need verified technical expertise.',
    metaTitle: 'Remote Engineering & Coding AI Training Jobs',
    metaDescription:
      'Find remote AI training jobs for software engineers, developers, Python coders, and LLM evaluators. Hourly pay, flexible schedules, worldwide and regional roles.',
    pillClass: 'bg-indigo-50 text-indigo-700 ring-indigo-200',
    softClass: 'bg-indigo-50/70 border-indigo-100',
  },
  {
    slug: 'language-translation',
    name: 'Language & Translation',
    description: 'Translators, linguists, interpreters, and bilingual reviewers for multilingual AI training.',
    longDescription:
      'Language and translation projects need translators, bilingual reviewers, localization specialists, and linguists to evaluate translations, write prompts in their native language, and judge model fluency and accuracy across languages. Native or near-native fluency is usually required, and many platforms test both translation quality and written reasoning. Spanish, French, German, Portuguese, Japanese, Korean, Arabic, Hindi, and other language pairs are in constant demand.',
    metaTitle: 'Remote Language & Translation AI Training Jobs',
    metaDescription:
      'Browse remote AI translation, localization, and linguistic jobs for bilingual and multilingual speakers. Train and evaluate AI models in your language.',
    pillClass: 'bg-teal-50 text-teal-700 ring-teal-200',
    softClass: 'bg-teal-50/70 border-teal-100',
  },
  {
    slug: 'healthcare-medical',
    name: 'Healthcare & Medical',
    description: 'Physicians, nurses, therapists, and biomedical experts evaluating clinical AI outputs.',
    longDescription:
      'Healthcare and medical AI training roles rely on clinicians and life-science experts to review medical reasoning, validate clinical summaries, create subject-matter questions, and flag unsafe model responses. Common qualifications include an active license or degree in medicine, nursing, pharmacy, biology, psychology, or a related field. Projects are fully remote and flexible, and platforms typically verify credentials before onboarding.',
    metaTitle: 'Remote Healthcare & Medical AI Training Jobs',
    metaDescription:
      'Find remote AI training jobs for physicians, nurses, pharmacists, biologists, and medical experts. Evaluate clinical AI and earn hourly pay from home.',
    pillClass: 'bg-emerald-50 text-emerald-700 ring-emerald-200',
    softClass: 'bg-emerald-50/70 border-emerald-100',
  },
  {
    slug: 'finance-accounting',
    name: 'Finance & Accounting',
    description: 'Finance professionals, accountants, auditors, and economists training domain AI models.',
    longDescription:
      'Finance and accounting roles ask experts to review financial analysis, create accounting and audit scenarios, validate tax and investment reasoning, and grade model outputs for numerical accuracy. CPAs, CFAs, economists, analysts, and bookkeepers are regularly recruited. Projects are remote and project-based, with pay generally increasing for licensed professionals and candidates with several years of experience.',
    metaTitle: 'Remote Finance & Accounting AI Training Jobs',
    metaDescription:
      'Discover remote AI training jobs for accountants, financial analysts, auditors, tax experts, and economists. Flexible hourly roles on top AI platforms.',
    pillClass: 'bg-amber-50 text-amber-800 ring-amber-200',
    softClass: 'bg-amber-50/70 border-amber-100',
  },
  {
    slug: 'legal',
    name: 'Legal',
    description: 'Lawyers, attorneys, paralegals, and compliance specialists evaluating legal AI.',
    longDescription:
      'Legal AI training work is performed by licensed attorneys, paralegals, law graduates, and compliance professionals. Typical tasks include reviewing model answers for legal accuracy, drafting hypotheticals, comparing contract clauses, and evaluating citations and jurisdiction-specific rules. Platforms usually verify legal credentials and may require a writing sample or bar status. Work is remote and often available across multiple jurisdictions.',
    metaTitle: 'Remote Legal AI Training Jobs for Lawyers & Paralegals',
    metaDescription:
      'Find remote legal AI training jobs for attorneys, lawyers, paralegals, and compliance experts. Review and train legal AI models on your own schedule.',
    pillClass: 'bg-slate-100 text-slate-700 ring-slate-200',
    softClass: 'bg-slate-100/70 border-slate-200',
  },
  {
    slug: 'design-creative-media',
    name: 'Design, Creative & Media',
    description: 'Designers, photographers, video editors, audio specialists, and voice artists for creative AI.',
    longDescription:
      'Creative and media projects need photographers, designers, video editors, voice actors, musicians, and writers to generate examples, critique images and audio, and grade model outputs for aesthetics, composition, and clarity. A strong portfolio matters more than formal credentials. These roles are usually remote and flexible and can involve image annotation, prompt writing, audio evaluation, or recording voice samples.',
    metaTitle: 'Remote Design, Creative & Media AI Training Jobs',
    metaDescription:
      'Browse remote AI training jobs for designers, photographers, video editors, voice artists, and creatives. Help train generative AI on flexible schedules.',
    pillClass: 'bg-fuchsia-50 text-fuchsia-700 ring-fuchsia-200',
    softClass: 'bg-fuchsia-50/70 border-fuchsia-100',
  },
  {
    slug: 'general-annotation',
    name: 'General Annotation',
    description: 'Generalist data annotation, search evaluation, and AI response rating roles open to many backgrounds.',
    longDescription:
      'General annotation roles are the most accessible entry point into AI training work. Tasks include rating model responses, labeling data, fact-checking, writing prompts, comparing search results, and completing short evaluation rubrics. Most platforms only require strong written communication, attention to detail, and a reliable internet connection. They are a good fit for students, career switchers, and anyone who wants flexible remote work.',
    metaTitle: 'Remote General Data Annotation & AI Training Jobs',
    metaDescription:
      'Find entry-level remote AI annotation jobs: rate AI responses, label data, write prompts, and evaluate search results. Flexible hourly work, no experience needed.',
    pillClass: 'bg-blue-50 text-blue-700 ring-blue-200',
    softClass: 'bg-blue-50/70 border-blue-100',
  },
  {
    slug: 'one-time',
    name: 'One-Time',
    description:
      'Fixed-fee AI training, expert interview, survey, and annotation projects paid one time across every role category.',
    longDescription:
      'One-time roles pay a single fixed fee per interview, survey, micro-project, or annotation task instead of an hourly or per-task rate. These opportunities are cross-cutting: you will find them in engineering, healthcare, finance, legal, language, design, and general annotation. They suit experts who want short commitments with quick payouts. Before applying, confirm the deliverables, estimated time, and payout terms listed in the offer.',
    metaTitle: 'One-Time AI Training Jobs – Fixed-Fee Remote Projects',
    metaDescription:
      'Find remote one-time AI training, expert interview, survey, and annotation jobs with fixed-fee pay across engineering, medical, finance, legal, language, and design.',
    pillClass: 'bg-orange-50 text-orange-700 ring-orange-200',
    softClass: 'bg-orange-50/70 border-orange-100',
    transversal: true,
  },
];

export const REGIONS: RegionMeta[] = [
  {
    slug: 'open-worldwide',
    name: 'Open Worldwide',
    description: 'Remote AI training jobs open to applicants in any country, with no location restriction.',
    longDescription:
      'Worldwide roles are open to candidates regardless of country. These listings either state that they are global, remote anywhere, or list no country restriction. Payment methods and onboarding requirements can still vary by platform and country, so confirm eligibility during the application process. They are the safest starting point for international applicants.',
    metaTitle: 'Worldwide Remote AI Training Jobs — Open Anywhere',
    metaDescription:
      'Find remote AI training and data annotation jobs open worldwide. Work from any country on flexible schedules with hourly pay.',
    pillClass: 'bg-violet-50 text-violet-700 ring-violet-200',
    softClass: 'bg-violet-50/70 border-violet-100',
  },
  {
    slug: 'north-america',
    name: 'North America',
    description: 'AI training and annotation jobs open to applicants in the United States and Canada.',
    longDescription:
      'North America roles are open to candidates located in the United States, Canada, or sometimes a specific subset such as US-only applicants. These listings often mention work authorization, time zones, or local tax and payment requirements. Rates for North America-based contributors can be higher, especially for licensed professionals and experienced engineers.',
    metaTitle: 'North America Remote AI Training Jobs (US & Canada)',
    metaDescription:
      'Browse remote AI training, annotation, and evaluation jobs for applicants in the United States and Canada. Updated twice daily.',
    pillClass: 'bg-rose-50 text-rose-700 ring-rose-200',
    softClass: 'bg-rose-50/70 border-rose-100',
  },
  {
    slug: 'europe',
    name: 'Europe',
    description: 'Remote AI training jobs for applicants in the EU, UK, and across Europe.',
    longDescription:
      'Europe roles are open to candidates in the European Union, the United Kingdom, and neighboring countries. Listings may specify a single country, a language requirement, or EU-wide eligibility. Platforms hiring across Europe usually support bank payouts and local tax reporting, and multilingual candidates often find additional translation and localization projects.',
    metaTitle: 'Europe Remote AI Training & Data Annotation Jobs',
    metaDescription:
      'Find remote AI training jobs for applicants in Europe, including the UK, Germany, France, Spain, and Italy. Flexible hourly roles, updated daily.',
    pillClass: 'bg-sky-50 text-sky-700 ring-sky-200',
    softClass: 'bg-sky-50/70 border-sky-100',
  },
  {
    slug: 'asia',
    name: 'Asia',
    description: 'AI training and annotation jobs for applicants in India, the Philippines, Japan, Singapore, and across Asia.',
    longDescription:
      'Asia roles are open to candidates in India, the Philippines, Japan, Singapore, Indonesia, and other Asian countries. These projects range from coding and data annotation to translation and subject-matter evaluation. Platforms hiring across Asia often run high-volume onboarding and may have region-specific pay rates, so compare listings and check payment options before applying.',
    metaTitle: 'Asia Remote AI Training & Data Annotation Jobs',
    metaDescription:
      'Browse remote AI training jobs for applicants in India, the Philippines, Japan, Singapore, and across Asia. Flexible work with hourly pay.',
    pillClass: 'bg-emerald-50 text-emerald-700 ring-emerald-200',
    softClass: 'bg-emerald-50/70 border-emerald-100',
  },
  {
    slug: 'latin-america',
    name: 'Latin America',
    description: 'Remote AI training jobs for applicants in Brazil, Mexico, Argentina, and across LATAM.',
    longDescription:
      'Latin America roles are open to candidates in Brazil, Mexico, Argentina, Colombia, Chile, and other LATAM countries. Many platforms actively recruit bilingual contributors for Portuguese and Spanish AI training, translation, and evaluation projects in addition to general annotation work. Time zones overlap conveniently with North American teams, and hourly rates vary by project and language pair.',
    metaTitle: 'Latin America Remote AI Training & Data Annotation Jobs',
    metaDescription:
      'Find remote AI training jobs for applicants in Brazil, Mexico, Argentina, and across Latin America. Bilingual and generalist roles, updated twice daily.',
    pillClass: 'bg-amber-50 text-amber-800 ring-amber-200',
    softClass: 'bg-amber-50/70 border-amber-100',
  },
];

export interface SearchKeyword {
  slug: string;
  label: string;
  query: string;
  aliases?: string[];
}

export interface ActiveSearchKeyword extends SearchKeyword {
  jobs: Job[];
  count: number;
}

export const SEARCH_KEYWORDS: SearchKeyword[] = [
  { slug: 'python', label: 'Python', query: 'python' },
  { slug: 'javascript', label: 'JavaScript', query: 'javascript', aliases: ['js'] },
  { slug: 'typescript', label: 'TypeScript', query: 'typescript' },
  { slug: 'rust', label: 'Rust', query: 'rust' },
  { slug: 'java', label: 'Java', query: 'java' },
  { slug: 'sql', label: 'SQL', query: 'sql' },
  { slug: 'react', label: 'React', query: 'react', aliases: ['reactjs', 'react js'] },
  {
    slug: 'software-engineer',
    label: 'Software Engineer',
    query: 'software engineer',
    aliases: ['software developer', 'software engineering'],
  },
  { slug: 'data-scientist', label: 'Data Scientist', query: 'data scientist', aliases: ['data science'] },
  {
    slug: 'machine-learning',
    label: 'Machine Learning',
    query: 'machine learning',
    aliases: ['ml engineer', 'ai engineer'],
  },
  { slug: 'llm', label: 'LLM', query: 'llm', aliases: ['llms', 'large language model'] },
  {
    slug: 'prompt-engineer',
    label: 'Prompt Engineer',
    query: 'prompt engineer',
    aliases: ['prompt engineering'],
  },
  { slug: 'coding', label: 'Coding', query: 'coding', aliases: ['code', 'coder', 'programming', 'programmer'] },
  {
    slug: 'translator',
    label: 'Translator',
    query: 'translator',
    aliases: ['translation', 'translate', 'linguist'],
  },
  { slug: 'japanese', label: 'Japanese', query: 'japanese', aliases: ['japan'] },
  { slug: 'spanish', label: 'Spanish', query: 'spanish' },
  { slug: 'french', label: 'French', query: 'french' },
  { slug: 'german', label: 'German', query: 'german' },
  { slug: 'korean', label: 'Korean', query: 'korean', aliases: ['korea'] },
  {
    slug: 'medical',
    label: 'Medical',
    query: 'medical',
    aliases: ['medicine', 'clinical', 'physician', 'doctor'],
  },
  { slug: 'healthcare', label: 'Healthcare', query: 'healthcare', aliases: ['health care', 'health'] },
  { slug: 'nurse', label: 'Nurse', query: 'nurse', aliases: ['nurses', 'nursing'] },
  { slug: 'legal', label: 'Legal', query: 'legal', aliases: ['lawyer', 'attorney', 'paralegal', 'law'] },
  {
    slug: 'finance',
    label: 'Finance',
    query: 'finance',
    aliases: ['financial', 'fintech', 'investment', 'banking'],
  },
  {
    slug: 'accounting',
    label: 'Accounting',
    query: 'accounting',
    aliases: ['accountant', 'bookkeeping', 'audit', 'tax'],
  },
  { slug: 'tax', label: 'Tax', query: 'tax', aliases: ['taxes', 'taxation'] },
  { slug: 'audio', label: 'Audio', query: 'audio', aliases: ['voice', 'music', 'sound'] },
  { slug: 'video', label: 'Video', query: 'video', aliases: ['film', 'editing'] },
  { slug: 'design', label: 'Design', query: 'design', aliases: ['designer', 'graphic', 'ux', 'ui'] },
  { slug: 'photography', label: 'Photography', query: 'photography', aliases: ['photographer', 'photo'] },
  {
    slug: 'data-annotation',
    label: 'Data Annotation',
    query: 'data annotation',
    aliases: ['annotation', 'annotator', 'data labeling', 'labeling'],
  },
  {
    slug: 'ai-trainer',
    label: 'AI Trainer',
    query: 'ai trainer',
    aliases: ['ai training', 'trainer'],
  },
  {
    slug: 'model-evaluation',
    label: 'Model Evaluation',
    query: 'model evaluation',
    aliases: ['model evaluator', 'evaluation', 'red teaming', 'red-teaming'],
  },
  { slug: 'freelance', label: 'Freelance', query: 'freelance', aliases: ['freelancer', 'contractor', 'contract'] },
  { slug: 'part-time', label: 'Part-Time', query: 'part time', aliases: ['part-time', 'flexible'] },
  { slug: 'one-time', label: 'One-Time Projects', query: 'one time', aliases: ['one-time', 'one off'] },
  { slug: 'arabic', label: 'Arabic', query: 'arabic' },
  { slug: 'hindi', label: 'Hindi', query: 'hindi' },
  { slug: 'chinese', label: 'Chinese', query: 'chinese', aliases: ['mandarin', 'cantonese'] },
  { slug: 'portuguese', label: 'Portuguese', query: 'portuguese' },
  { slug: 'italian', label: 'Italian', query: 'italian' },
  { slug: 'russian', label: 'Russian', query: 'russian' },
  { slug: 'chemistry', label: 'Chemistry', query: 'chemistry', aliases: ['chemist', 'chemical'] },
  { slug: 'biology', label: 'Biology', query: 'biology', aliases: ['biologist', 'biomedical'] },
  { slug: 'physics', label: 'Physics', query: 'physics', aliases: ['physicist'] },
  { slug: 'mathematics', label: 'Mathematics', query: 'mathematics', aliases: ['math', 'mathematician', 'mathematical'] },
  { slug: 'statistics', label: 'Statistics', query: 'statistics', aliases: ['statistician', 'statistical'] },
  { slug: 'economics', label: 'Economics', query: 'economics', aliases: ['economist', 'economic'] },
  { slug: 'marketing', label: 'Marketing', query: 'marketing', aliases: ['marketer', 'seo'] },
  { slug: 'education', label: 'Education', query: 'education', aliases: ['teacher', 'teaching', 'tutor'] },
  { slug: 'writing', label: 'Writing', query: 'writing', aliases: ['writer', 'copywriter', 'copywriting', 'editor', 'editing'] },
  { slug: 'data-entry', label: 'Data Entry', query: 'data entry', aliases: ['transcription', 'transcriber', 'transcribe'] },
  { slug: 'devops', label: 'DevOps', query: 'devops', aliases: ['cloud', 'aws', 'azure', 'kubernetes', 'docker'] },
  { slug: 'cybersecurity', label: 'Cybersecurity', query: 'cybersecurity', aliases: ['security', 'cyber', 'penetration'] },
  { slug: 'customer-support', label: 'Customer Support', query: 'customer support', aliases: ['customer service'] },
  { slug: 'sales', label: 'Sales', query: 'sales' },
  { slug: 'research', label: 'Research', query: 'research', aliases: ['researcher'] },
  { slug: 'hardware', label: 'Hardware', query: 'hardware', aliases: ['electronics', 'electrical'] },
];

export function slugify(value: string): string {
  const slug = String(value || '')
    .toLowerCase()
    .trim()
    .replace(/&/g, ' and ')
    .replace(/[^a-z0-9]+/g, '-')
    .replace(/^-+|-+$/g, '');
  return slug || 'general-annotation';
}

export function withBase(path = '/'): string {
  const base = (import.meta.env.BASE_URL || '/').replace(/\/+$/, '');
  const cleaned = `/${String(path || '/').replace(/^\/+/, '')}`;
  return `${base}${cleaned}`;
}

export function getPlatform(slug: string): PlatformMeta {
  return (
    PLATFORMS.find((platform) => platform.slug === slug) ?? {
      slug: slug || 'unknown',
      name: 'AI Platform',
      monogram: 'AI',
      tagline: 'AI training platform',
      payRange: 'Varies by role',
      website: 'https://example.com',
      description: 'A platform hiring remote AI training and data annotation contributors.',
      longDescription: 'This platform hires remote contributors for AI training and data annotation projects.',
      badgeClass: 'bg-slate-100 text-slate-700 ring-slate-200',
      monogramClass: 'bg-slate-700 text-white',
      softClass: 'bg-slate-100/70 border-slate-200',
    }
  );
}

export function getCategory(slug: string): CategoryMeta {
  return (
    CATEGORIES.find((category) => category.slug === slug) ?? {
      slug: slug || 'general-annotation',
      name: 'General Annotation',
      description: 'Remote AI training and data annotation roles.',
      longDescription: 'Remote AI training and data annotation roles across platforms.',
      metaTitle: 'Remote AI Training Jobs',
      metaDescription: 'Find remote AI training and data annotation jobs.',
      pillClass: 'bg-blue-50 text-blue-700 ring-blue-200',
      softClass: 'bg-blue-50/70 border-blue-100',
    }
  );
}

export function getRegion(slug: string): RegionMeta {
  return (
    REGIONS.find((region) => region.slug === slug) ?? {
      slug: slug || 'open-worldwide',
      name: 'Open Worldwide',
      description: 'Remote AI training jobs open worldwide.',
      longDescription: 'Remote AI training jobs open to applicants worldwide.',
      metaTitle: 'Worldwide Remote AI Training Jobs',
      metaDescription: 'Find remote AI training and data annotation jobs open worldwide.',
      pillClass: 'bg-violet-50 text-violet-700 ring-violet-200',
      softClass: 'bg-violet-50/70 border-violet-100',
    }
  );
}

export function jobsByPlatform(jobs: Job[], slug: string): Job[] {
  return jobs.filter((job) => job.platform_slug === slug);
}

export function isOneTimeJob(job: Job): boolean {
  return /\bone[-\s]?time\b/i.test(String(job.pay || ''));
}

export function jobsForCategory(jobs: Job[], slug: string): Job[] {
  if (slug === ONE_TIME_CATEGORY_SLUG) {
    return jobs.filter((job) => isOneTimeJob(job));
  }
  return jobs.filter((job) => job.category_slug === slug);
}

export function countJobsByCategory(jobs: Job[]): Record<string, number> {
  const counts = countBySlug(jobs, 'category_slug');
  counts[ONE_TIME_CATEGORY_SLUG] = jobs.filter((job) => isOneTimeJob(job)).length;
  return counts;
}

export function jobsByCategory(jobs: Job[], slug: string): Job[] {
  return jobsForCategory(jobs, slug);
}

export function jobsByRegion(jobs: Job[], slug: string): Job[] {
  return jobs.filter((job) => job.region_slug === slug);
}

export function sortJobs(jobs: Job[]): Job[] {
  return [...jobs].sort((a, b) => {
    const postedDiff = String(b.posted_at || b.updated_at || '').localeCompare(
      String(a.posted_at || a.updated_at || ''),
    );
    if (postedDiff !== 0) return postedDiff;
    const updatedDiff = String(b.updated_at || '').localeCompare(String(a.updated_at || ''));
    if (updatedDiff !== 0) return updatedDiff;
    return String(a.title || '').localeCompare(String(b.title || ''));
  });
}

// Mix platforms so jobs with no real post date (like Begun) do not fill the top
// of the homepage. Each platform keeps its date order; platforms take turns.
export function sortJobsMixed(jobs: Job[]): Job[] {
  const sorted = sortJobs(jobs);
  const buckets = new Map<string, Job[]>();
  for (const job of sorted) {
    const key = job.platform_slug || 'other';
    const bucket = buckets.get(key);
    if (bucket) bucket.push(job);
    else buckets.set(key, [job]);
  }
  const queues = [...buckets.entries()]
    .sort((a, b) => {
      const aKey = String(a[1][0]?.posted_at || a[1][0]?.updated_at || '');
      const bKey = String(b[1][0]?.posted_at || b[1][0]?.updated_at || '');
      return bKey.localeCompare(aKey) || a[0].localeCompare(b[0]);
    })
    .map(([, queue]) => queue);
  const mixed: Job[] = [];
  for (let index = 0; mixed.length < sorted.length; index += 1) {
    for (const queue of queues) {
      if (index < queue.length) mixed.push(queue[index]);
    }
  }
  return mixed;
}

export function countBySlug(jobs: Job[], key: 'platform_slug' | 'category_slug' | 'region_slug'): Record<string, number> {
  return jobs.reduce<Record<string, number>>((counts, job) => {
    const slug = String(job[key] || '');
    if (slug) counts[slug] = (counts[slug] || 0) + 1;
    return counts;
  }, {});
}

export function latestUpdatedAt(jobs: Job[]): string {
  let latest = '';
  for (const job of jobs) {
    if (job.updated_at && job.updated_at > latest) latest = job.updated_at;
  }
  return latest;
}

export function formatDate(value: string): string {
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return 'Recently';
  return new Intl.DateTimeFormat('en-US', {
    month: 'short',
    day: 'numeric',
    year: 'numeric',
    timeZone: 'UTC',
  }).format(date);
}

export function formatDateTime(value: string): string {
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return 'Recently';
  return new Intl.DateTimeFormat('en-US', {
    month: 'short',
    day: 'numeric',
    year: 'numeric',
    hour: 'numeric',
    minute: '2-digit',
    timeZone: 'UTC',
    timeZoneName: 'short',
  }).format(date);
}

export function jobSearchText(job: Job): string {
  const platform = getPlatform(job.platform_slug);
  const category = getCategory(job.category_slug);
  const region = getRegion(job.region_slug);
  return [
    job.title,
    job.description || '',
    job.pay,
    platform.name,
    category.name,
    region.name,
    job.category,
    job.region,
    isOneTimeJob(job) ? 'one time one-time' : '',
  ]
    .join(' ')
    .toLowerCase();
}

export function normalizeSearchText(value: string): string {
  return String(value || '')
    .toLowerCase()
    .replace(/[-_]+/g, ' ')
    .replace(/\s+/g, ' ')
    .trim();
}

const keywordPatternCache = new Map<string, RegExp>();

function keywordTermPattern(term: string): RegExp | null {
  const normalized = normalizeSearchText(term);
  if (!normalized) return null;
  const cached = keywordPatternCache.get(normalized);
  if (cached) return cached;
  const escaped = normalized.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
  const pattern = new RegExp(`(^|[^a-z0-9])${escaped}(?:s|es|ing|ed)?([^a-z0-9]|$)`, 'i');
  keywordPatternCache.set(normalized, pattern);
  return pattern;
}

export function jobMatchesKeyword(job: Job, keyword: SearchKeyword): boolean {
  const haystack = normalizeSearchText(
    [
      job.title,
      job.description || '',
      job.category,
      job.category_slug,
      job.platform,
      job.region,
      isOneTimeJob(job) ? 'one time one-time' : '',
    ].join(' '),
  );
  const terms = [keyword.query, ...(keyword.aliases || [])];
  return terms.some((term) => {
    const pattern = keywordTermPattern(term);
    return pattern ? pattern.test(haystack) : false;
  });
}

export function getKeywordJobs(jobs: Job[], keyword: SearchKeyword): Job[] {
  return sortJobs(jobs.filter((job) => jobMatchesKeyword(job, keyword)));
}

export function getActiveSearchKeywords(jobs: Job[]): ActiveSearchKeyword[] {
  return SEARCH_KEYWORDS.map((keyword) => {
    const matched = getKeywordJobs(jobs, keyword);
    return { ...keyword, jobs: matched, count: matched.length };
  }).filter((entry) => entry.count >= 3);
}
