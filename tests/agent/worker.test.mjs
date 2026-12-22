import assert from 'node:assert/strict';
import test from 'node:test';
import worker from '../../worker/src/index.js';

const ORIGIN = 'https://aiworkboard.github.io';

function env(overrides = {}) {
  return {
    NEBIUS_API_KEY: 'nebius-server-secret',
    NEBIUS_BASE_URL: 'https://nebius.test/v1',
    ALLOWED_MODELS: 'deepseek-ai/DeepSeek-V4.1-Flash-1017-fast',
    ALLOWED_ORIGINS: ORIGIN,
    MAX_BODY_BYTES: '2000',
    MAX_OUTPUT_TOKENS: '1200',
    RATE_LIMIT_PER_MINUTE: '20',
    ...overrides,
  };
}

function req(path, options = {}) {
  const headers = new Headers(options.headers || {});
  if (!headers.has('Origin')) headers.set('Origin', ORIGIN);
  if (!headers.has('CF-Connecting-IP')) headers.set('CF-Connecting-IP', '203.0.113.10');
  return new Request(`https://bob.workers.test${path}`, { ...options, headers });
}

async function withFetchMock(handler, run) {
  const original = globalThis.fetch;
  globalThis.fetch = handler;
  try {
    return await run();
  } finally {
    globalThis.fetch = original;
  }
}

test('CORS preflight allows only configured origins', async () => {
  const allowed = await worker.fetch(req('/v1/chat/completions', { method: 'OPTIONS' }), env());
  assert.equal(allowed.status, 204);
  assert.equal(allowed.headers.get('Access-Control-Allow-Origin'), ORIGIN);
  assert.match(allowed.headers.get('Access-Control-Allow-Methods'), /POST/);

  const denied = await worker.fetch(
    req('/v1/chat/completions', { method: 'OPTIONS', headers: { Origin: 'https://evil.example' } }),
    env(),
  );
  assert.equal(denied.status, 403);
  assert.equal(denied.headers.get('Access-Control-Allow-Origin'), null);
});

test('models and health endpoints are available', async () => {
  const health = await worker.fetch(req('/health'), env());
  assert.equal(health.status, 200);
  assert.equal((await health.json()).ok, true);

  const models = await worker.fetch(req('/v1/models'), env());
  assert.equal(models.status, 200);
  assert.equal(models.headers.get('Access-Control-Allow-Origin'), ORIGIN);
  const body = await models.json();
  assert.deepEqual(body.data.map((item) => item.id), ['deepseek-ai/DeepSeek-V4.1-Flash-1017-fast']);
});

test('chat uses the server key, keeps the visitor key out, and caps output', async () => {
  let captured = null;
  await withFetchMock(
    async (url, init) => {
      captured = { url: String(url), init };
      return new Response('data: {"choices":[{"delta":{"content":"Hello"}}]}\n\n', {
        status: 200,
        headers: { 'Content-Type': 'text/event-stream' },
      });
    },
    async () => {
      const response = await worker.fetch(
        req('/v1/chat/completions', {
          method: 'POST',
          headers: {
            'Content-Type': 'application/json',
            Authorization: 'Bearer visitor-key-never-forwarded',
          },
          body: JSON.stringify({
            model: 'deepseek-ai/DeepSeek-V4.1-Flash-1017-fast',
            messages: [{ role: 'user', content: 'Find Python jobs' }],
            stream: true,
            max_tokens: 99999,
            max_completion_tokens: 99999,
          }),
        }),
        env(),
      );
      assert.equal(response.status, 200);
      assert.equal(response.headers.get('Access-Control-Allow-Origin'), ORIGIN);
      assert.match(await response.text(), /Hello/);
    },
  );
  assert.equal(captured.url, 'https://nebius.test/v1/chat/completions');
  assert.equal(captured.init.headers.Authorization, 'Bearer nebius-server-secret');
  assert.ok(!JSON.stringify(captured.init.headers).includes('visitor-key'));
  const payload = JSON.parse(captured.init.body);
  assert.equal(payload.model, 'deepseek-ai/DeepSeek-V4.1-Flash-1017-fast');
  assert.equal(payload.stream, true);
  assert.equal(payload.max_tokens, 1200);
  assert.equal(payload.max_completion_tokens, undefined);
});

test('chat refuses unlisted models and malformed requests before upstream', async () => {
  let called = false;
  await withFetchMock(
    async () => {
      called = true;
      return new Response('unexpected');
    },
    async () => {
      const badModel = await worker.fetch(
        req('/v1/chat/completions', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            model: 'some/other-model',
            messages: [{ role: 'user', content: 'Hi' }],
          }),
        }),
        env(),
      );
      assert.equal(badModel.status, 400);
      assert.match(await badModel.text(), /not available/);

      const badJson = await worker.fetch(
        req('/v1/chat/completions', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: '{oops',
        }),
        env(),
      );
      assert.equal(badJson.status, 400);

      const missingMessages = await worker.fetch(
        req('/v1/chat/completions', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ model: 'deepseek-ai/DeepSeek-V4.1-Flash-1017-fast', messages: [] }),
        }),
        env(),
      );
      assert.equal(missingMessages.status, 400);
      const tooLarge = await worker.fetch(
        req('/v1/chat/completions', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: `{"model":"deepseek-ai/DeepSeek-V4.1-Flash-1017-fast","messages":[{"role":"user","content":"${'x'.repeat(3000)}"}]}`,
        }),
        env({ MAX_BODY_BYTES: '2000' }),
      );
      assert.equal(tooLarge.status, 413);
    },
  );
  assert.equal(called, false);
});

test('missing server secret and upstream failures return safe messages with CORS', async () => {
  const unconfigured = await worker.fetch(
    req('/v1/chat/completions', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ model: 'deepseek-ai/DeepSeek-V4.1-Flash-1017-fast', messages: [{ role: 'user', content: 'Hi' }] }),
    }),
    env({ NEBIUS_API_KEY: '' }),
  );
  assert.equal(unconfigured.status, 503);
  assert.equal(unconfigured.headers.get('Access-Control-Allow-Origin'), ORIGIN);
  assert.match(await unconfigured.text(), /not configured/);

  await withFetchMock(
    async () => new Response('provider leaked-detail server-secret', { status: 401 }),
    async () => {
      const response = await worker.fetch(
        req('/v1/chat/completions', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ model: 'deepseek-ai/DeepSeek-V4.1-Flash-1017-fast', messages: [{ role: 'user', content: 'Hi' }] }),
        }),
        env(),
      );
      assert.equal(response.status, 502);
      assert.equal(response.headers.get('Access-Control-Allow-Origin'), ORIGIN);
      const text = await response.text();
      assert.match(text, /not configured correctly/);
      assert.ok(!text.includes('leaked-detail'));
      assert.ok(!text.includes('server-secret'));
    },
  );
});

test('per-IP rate limit returns a friendly 429', async () => {
  await withFetchMock(
    async () => new Response('data: {}\n\n', { status: 200, headers: { 'Content-Type': 'text/event-stream' } }),
    async () => {
      const options = {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', 'CF-Connecting-IP': '198.51.100.77' },
        body: JSON.stringify({ model: 'deepseek-ai/DeepSeek-V4.1-Flash-1017-fast', messages: [{ role: 'user', content: 'Hi' }] }),
      };
      const limitedEnv = env({ RATE_LIMIT_PER_MINUTE: '1' });
      const first = await worker.fetch(req('/v1/chat/completions', options), limitedEnv);
      assert.equal(first.status, 200);
      const second = await worker.fetch(req('/v1/chat/completions', options), limitedEnv);
      assert.equal(second.status, 429);
      assert.match(await second.text(), /too many requests/);
      assert.equal(second.headers.get('Access-Control-Allow-Origin'), ORIGIN);
    },
  );
});

test('unknown endpoints are not forwarded', async () => {
  const response = await worker.fetch(req('/v1/embeddings', { method: 'POST', body: '{}' }), env());
  assert.equal(response.status, 404);
});

test('scheduled handler dispatches the sync workflow with the server token', async () => {
  const calls = [];
  await withFetchMock(
    async (url, init) => {
      calls.push({ url: String(url), init });
      if (String(url).includes('/runs?per_page=1')) {
        return new Response(JSON.stringify({ workflow_runs: [] }), {
          status: 200,
          headers: { 'Content-Type': 'application/json' },
        });
      }
      return new Response(null, { status: 204 });
    },
    async () => {
      await worker.scheduled(
        {},
        env({
          GITHUB_DISPATCH_TOKEN: 'github-test-token',
          GITHUB_REPO: 'aiworkboard/aiworkboard.github.io',
          GITHUB_WORKFLOW: 'sync-and-deploy.yml',
        }),
      );
    },
  );
  assert.equal(calls.length, 2);
  assert.equal(
    calls[0].url,
    'https://api.github.com/repos/aiworkboard/aiworkboard.github.io/actions/workflows/sync-and-deploy.yml/runs?per_page=1',
  );
  assert.equal(calls[0].init.method, undefined);
  assert.equal(calls[1].url, 'https://api.github.com/repos/aiworkboard/aiworkboard.github.io/actions/workflows/sync-and-deploy.yml/dispatches');
  assert.equal(calls[1].init.method, 'POST');
  assert.equal(calls[1].init.headers.Authorization, 'Bearer github-test-token');
  assert.equal(calls[1].init.headers['X-GitHub-Api-Version'], '2022-11-28');
  assert.deepEqual(JSON.parse(calls[1].init.body), {
    ref: 'main',
    inputs: { bsky_follow_dry_run: 'false' },
  });
});

test('scheduled handler skips dispatch when a recent workflow run exists', async () => {
  const calls = [];
  await withFetchMock(
    async (url, init) => {
      calls.push({ url: String(url), init });
      return new Response(JSON.stringify({ workflow_runs: [{ created_at: new Date().toISOString() }] }), {
        status: 200,
        headers: { 'Content-Type': 'application/json' },
      });
    },
    async () => {
      await worker.scheduled(
        {},
        env({
          GITHUB_DISPATCH_TOKEN: 'github-test-token',
          GITHUB_REPO: 'aiworkboard/aiworkboard.github.io',
          GITHUB_WORKFLOW: 'sync-and-deploy.yml',
        }),
      );
    },
  );
  assert.equal(calls.length, 1);
  assert.match(calls[0].url, /\/runs\?per_page=1$/);
});

test('scheduled handler does nothing without a dispatch token', async () => {
  let called = false;
  await withFetchMock(
    async () => {
      called = true;
      return new Response(null, { status: 204 });
    },
    async () => {
      await worker.scheduled({}, env({ GITHUB_DISPATCH_TOKEN: '' }));
    },
  );
  assert.equal(called, false);
});
