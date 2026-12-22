const DEFAULT_BASE_URL = 'https://api.tokenfactory.eu-south1.nebius.com/v1';
const DEFAULT_MODEL = 'deepseek-ai/DeepSeek-V4.1-Flash-1017-fast';
const DEFAULT_MAX_BODY = 200000;
const DEFAULT_MAX_OUTPUT_TOKENS = 1400;
const DEFAULT_RATE_LIMIT = 20;

const rateBuckets = new Map();

function csv(value) {
  return String(value || '')
    .split(',')
    .map((item) => item.trim())
    .filter(Boolean);
}

function allowedModels(env) {
  const models = csv(env.ALLOWED_MODELS);
  return models.length ? models : [DEFAULT_MODEL];
}

function allowedOrigins(env) {
  return csv(env.ALLOWED_ORIGINS);
}

function corsHeaders(origin) {
  if (!origin) return {};
  return {
    'Access-Control-Allow-Origin': origin,
    'Access-Control-Allow-Methods': 'GET, POST, OPTIONS',
    'Access-Control-Allow-Headers': 'content-type',
    'Access-Control-Max-Age': '600',
    Vary: 'Origin',
  };
}

function textResponse(message, status, origin, extra = {}) {
  return new Response(message, {
    status,
    headers: {
      'Content-Type': 'text/plain; charset=utf-8',
      'Cache-Control': 'no-store',
      'X-Content-Type-Options': 'nosniff',
      ...corsHeaders(origin),
      ...extra,
    },
  });
}

function jsonResponse(value, status, origin) {
  return new Response(JSON.stringify(value), {
    status,
    headers: {
      'Content-Type': 'application/json; charset=utf-8',
      'Cache-Control': 'no-store',
      'X-Content-Type-Options': 'nosniff',
      ...corsHeaders(origin),
    },
  });
}

function checkRateLimit(request, env) {
  const limit = Number(env.RATE_LIMIT_PER_MINUTE) || DEFAULT_RATE_LIMIT;
  const ip = request.headers.get('CF-Connecting-IP') || 'local';
  const now = Date.now();
  const windowStart = Math.floor(now / 60000) * 60000;
  const key = `${ip}:${windowStart}`;
  const count = (rateBuckets.get(key) || 0) + 1;
  rateBuckets.set(key, count);
  if (rateBuckets.size > 5000) {
    for (const existing of rateBuckets.keys()) {
      const existingWindow = Number(existing.split(':').pop());
      if (!existingWindow || now - existingWindow > 120000) rateBuckets.delete(existing);
    }
  }
  return count <= limit;
}

function nextAllowedOrigin(request, env) {
  const origin = request.headers.get('Origin');
  if (!origin) return '';
  return allowedOrigins(env).includes(origin) ? origin : null;
}

function preparePayload(body, env) {
  const models = allowedModels(env);
  if (!body || typeof body !== 'object' || Array.isArray(body)) {
    return { error: 'Request body must be a JSON object.' };
  }
  if (typeof body.model !== 'string' || !models.includes(body.model)) {
    return { error: `Model is not available through this site. Allowed models: ${models.join(', ')}.` };
  }
  if (!Array.isArray(body.messages) || body.messages.length === 0) {
    return { error: 'messages must be a non-empty array.' };
  }
  const maxTokens = Number(env.MAX_OUTPUT_TOKENS) || DEFAULT_MAX_OUTPUT_TOKENS;
  const payload = {
    model: body.model,
    messages: body.messages,
    stream: true,
    max_tokens: maxTokens,
  };
  if (Array.isArray(body.tools) && body.tools.length) {
    payload.tools = body.tools;
    if (body.tool_choice !== undefined) payload.tool_choice = body.tool_choice;
  } else if (body.tool_choice !== undefined) {
    payload.tool_choice = body.tool_choice;
  }
  if (typeof body.temperature === 'number' && body.temperature >= 0 && body.temperature <= 2) {
    payload.temperature = body.temperature;
  }
  if (typeof body.top_p === 'number' && body.top_p > 0 && body.top_p <= 1) {
    payload.top_p = body.top_p;
  }
  return { payload };
}

async function handleChat(request, env, origin) {
  if (!env.NEBIUS_API_KEY) {
    return textResponse(
      'Shared inference is not configured on this site. Add your own Nebius Token Factory key in AI model settings.',
      503,
      origin,
    );
  }
  if (!checkRateLimit(request, env)) {
    return textResponse(
      'Bob is receiving too many requests right now. Please wait a minute, or add your own Nebius Token Factory key in AI model settings.',
      429,
      origin,
    );
  }
  const maxBody = Number(env.MAX_BODY_BYTES) || DEFAULT_MAX_BODY;
  const raw = await request.text();
  if (raw.length > maxBody) {
    return textResponse('Request is too large.', 413, origin);
  }
  let body;
  try {
    body = JSON.parse(raw);
  } catch {
    return textResponse('Invalid JSON request body.', 400, origin);
  }
  const prepared = preparePayload(body, env);
  if (prepared.error) {
    return textResponse(prepared.error, 400, origin);
  }

  const baseUrl = String(env.NEBIUS_BASE_URL || DEFAULT_BASE_URL).replace(/\/+$/, '');
  let upstream;
  try {
    upstream = await fetch(`${baseUrl}/chat/completions`, {
      method: 'POST',
      headers: {
        Authorization: `Bearer ${env.NEBIUS_API_KEY}`,
        'Content-Type': 'application/json',
        Accept: 'text/event-stream',
      },
      body: JSON.stringify(prepared.payload),
    });
  } catch {
    return textResponse(
      'Bob could not reach the shared inference provider. Please try again, or add your own Nebius key in AI model settings.',
      502,
      origin,
    );
  }

  if (!upstream.ok) {
    if (upstream.status === 429) {
      return textResponse(
        'The shared inference allowance is busy right now. Please try again in a minute, or add your own Nebius Token Factory key in AI model settings.',
        429,
        origin,
      );
    }
    if (upstream.status === 401 || upstream.status === 403) {
      return textResponse(
        'Shared inference is not configured correctly. Add your own Nebius Token Factory key in AI model settings to keep chatting.',
        502,
        origin,
      );
    }
    return textResponse(
      `Shared inference returned HTTP ${upstream.status}. Please try again, or add your own Nebius Token Factory key in AI model settings.`,
      502,
      origin,
    );
  }

  return new Response(upstream.body, {
    status: 200,
    headers: {
      'Content-Type': upstream.headers.get('Content-Type') || 'text/event-stream; charset=utf-8',
      'Cache-Control': 'no-store',
      'X-Content-Type-Options': 'nosniff',
      ...corsHeaders(origin),
    },
  });
}

async function dispatchGitHubWorkflow(env) {
  if (!env.GITHUB_DISPATCH_TOKEN) return;
  const repo = String(env.GITHUB_REPO || 'aiworkboard/aiworkboard.github.io');
  const workflow = String(env.GITHUB_WORKFLOW || 'sync-and-deploy.yml');
  const headers = {
    Authorization: `Bearer ${env.GITHUB_DISPATCH_TOKEN}`,
    Accept: 'application/vnd.github+json',
    'Content-Type': 'application/json',
    'X-GitHub-Api-Version': '2022-11-28',
    'User-Agent': 'aiworkboard-bob-worker',
  };
  const recentResponse = await fetch(
    `https://api.github.com/repos/${repo}/actions/workflows/${workflow}/runs?per_page=1`,
    { headers },
  );
  if (recentResponse.ok) {
    const recent = await recentResponse.json();
    const latest = recent?.workflow_runs?.[0];
    const age = latest?.created_at ? Date.now() - Date.parse(latest.created_at) : Infinity;
    if (age < 45 * 60 * 1000) return;
  }
  const response = await fetch(
    `https://api.github.com/repos/${repo}/actions/workflows/${workflow}/dispatches`,
    {
      method: 'POST',
      headers,
      body: JSON.stringify({
        ref: 'main',
        inputs: { bsky_follow_dry_run: 'false' },
      }),
    },
  );
  if (!response.ok) {
    console.error(`GitHub workflow dispatch failed with HTTP ${response.status}.`);
  }
}

export default {
  async scheduled(controller, env = {}) {
    await dispatchGitHubWorkflow(env);
  },

  async fetch(request, env = {}) {
    const url = new URL(request.url);
    const origin = nextAllowedOrigin(request, env);
    if (origin === null) {
      return textResponse('Origin is not allowed to call this endpoint.', 403, '');
    }

    if (request.method === 'OPTIONS') {
      if (!origin) return textResponse('Missing Origin header.', 400, '');
      return new Response(null, { status: 204, headers: corsHeaders(origin) });
    }

    if (url.pathname === '/' || url.pathname === '/health') {
      return jsonResponse({ ok: true, service: 'aiworkboard-bob-inference' }, 200, origin);
    }

    if (url.pathname === '/v1/models' && request.method === 'GET') {
      return jsonResponse(
        {
          object: 'list',
          data: allowedModels(env).map((id) => ({ id, object: 'model', owned_by: 'nebius' })),
        },
        200,
        origin,
      );
    }

    if (url.pathname === '/v1/chat/completions' && request.method === 'POST') {
      return handleChat(request, env, origin);
    }

    return textResponse('Not found. Only POST /v1/chat/completions is supported.', 404, origin);
  },
};
