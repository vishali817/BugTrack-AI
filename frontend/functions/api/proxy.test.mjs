import assert from 'node:assert/strict';
import test from 'node:test';
import { onRequest, sanitizeForwardedSetCookie } from './[[path]].ts';

test('sanitizeForwardedSetCookie strips upstream Domain attribute while preserving flags', () => {
  const raw = 'refresh_token=abc123; Domain=api.onrender.com; HttpOnly; Path=/api/v1/auth/; SameSite=Strict; Secure';
  const cleaned = sanitizeForwardedSetCookie(raw);
  assert.equal(
    cleaned,
    'refresh_token=abc123; HttpOnly; Path=/api/v1/auth/; SameSite=Strict; Secure'
  );
});

test('proxy returns 502 JSON when BACKEND_ORIGIN is missing or invalid', async () => {
  const res = await onRequest({
    request: new Request('https://bugtrack.pages.dev/api/v1/auth/csrf/'),
    env: {},
  });
  assert.equal(res.status, 502);
  const body = await res.json();
  assert.equal(body.error.code, 'PROXY_MISCONFIGURED');
});

test('proxy forwards CSRF bootstrap, login multi-Set-Cookie, refresh, logout, and protected requests', async (t) => {
  const originalFetch = globalThis.fetch;
  t.after(() => {
    globalThis.fetch = originalFetch;
  });

  const capturedCalls = [];
  globalThis.fetch = async (url, init) => {
    capturedCalls.push({ url: String(url), init });

    if (String(url).endsWith('/api/v1/auth/csrf/')) {
      const headers = new Headers({ 'content-type': 'application/json' });
      headers.append('set-cookie', 'csrftoken=csrf-xyz; Path=/; SameSite=Lax; Secure');
      return new Response(JSON.stringify({ detail: 'CSRF cookie set successfully.' }), {
        status: 200,
        headers,
      });
    }

    if (String(url).endsWith('/api/v1/auth/login/')) {
      const headers = new Headers({ 'content-type': 'application/json' });
      headers.append('set-cookie', 'csrftoken=csrf-rotated; Path=/; SameSite=Lax; Secure');
      headers.append(
        'set-cookie',
        'refresh_token=jwt-refresh-1; Domain=bugtrack-api.onrender.com; HttpOnly; Path=/api/v1/auth/; SameSite=Strict; Secure'
      );
      return new Response(JSON.stringify({ access_token: 'jwt-access-1' }), {
        status: 200,
        headers,
      });
    }

    if (String(url).endsWith('/api/v1/auth/refresh/')) {
      const headers = new Headers({ 'content-type': 'application/json' });
      headers.append(
        'set-cookie',
        'refresh_token=jwt-refresh-2; HttpOnly; Path=/api/v1/auth/; SameSite=Strict; Secure'
      );
      return new Response(JSON.stringify({ access_token: 'jwt-access-2' }), {
        status: 200,
        headers,
      });
    }

    if (String(url).endsWith('/api/v1/auth/logout/')) {
      const headers = new Headers({ 'content-type': 'application/json' });
      headers.append(
        'set-cookie',
        'refresh_token=""; Path=/api/v1/auth/; SameSite=Strict; Max-Age=0'
      );
      return new Response(JSON.stringify({ detail: 'Logged out successfully.' }), {
        status: 200,
        headers,
      });
    }

    if (String(url).includes('/download/')) {
      return new Response(new Uint8Array([1, 2, 3, 4]), {
        status: 200,
        headers: {
          'content-type': 'application/octet-stream',
          'content-disposition': 'attachment; filename="log.txt"',
        },
      });
    }

    return new Response(JSON.stringify([{ id: 'p1', key: 'CORE' }]), {
      status: 200,
      headers: { 'content-type': 'application/json' },
    });
  };

  const env = { BACKEND_ORIGIN: 'https://bugtrack-api.onrender.com/' };

  // 1. CSRF bootstrap
  const csrfRes = await onRequest({
    request: new Request('https://bugtrack.pages.dev/api/v1/auth/csrf/'),
    env,
  });
  assert.equal(csrfRes.status, 200);
  assert.equal(csrfRes.headers.getSetCookie().length, 1);
  assert.match(csrfRes.headers.getSetCookie()[0], /csrftoken=csrf-xyz/);

  // 2. Login forwarding multi-Set-Cookie + Origin + stripping cf-*/host
  const loginRes = await onRequest({
    request: new Request('https://bugtrack.pages.dev/api/v1/auth/login/', {
      method: 'POST',
      headers: {
        host: 'bugtrack.pages.dev',
        'cf-ray': '12345',
        origin: 'https://bugtrack.pages.dev',
        'x-csrftoken': 'csrf-xyz',
        cookie: 'csrftoken=csrf-xyz',
        'content-type': 'application/json',
      },
      body: JSON.stringify({ email: 'a@b.com', password: 'secret' }),
    }),
    env,
  });
  assert.equal(loginRes.status, 200);
  const loginCookies = loginRes.headers.getSetCookie();
  assert.equal(loginCookies.length, 2);
  assert.match(loginCookies[1], /refresh_token=jwt-refresh-1/);
  assert.ok(!loginCookies[1].includes('Domain=bugtrack-api.onrender.com'));
  assert.match(loginCookies[1], /HttpOnly/);
  assert.match(loginCookies[1], /SameSite=Strict/);
  assert.match(loginCookies[1], /Path=\/api\/v1\/auth\//);

  const loginCallHeaders = new Headers(capturedCalls[1].init.headers);
  assert.equal(loginCallHeaders.get('host'), null);
  assert.equal(loginCallHeaders.get('cf-ray'), null);
  assert.equal(loginCallHeaders.get('origin'), 'https://bugtrack.pages.dev');
  assert.equal(loginCallHeaders.get('x-forwarded-host'), 'bugtrack.pages.dev');
  assert.equal(loginCallHeaders.get('x-forwarded-proto'), 'https');

  // 3. Refresh forwarding cookie & CSRF header
  const refreshRes = await onRequest({
    request: new Request('https://bugtrack.pages.dev/api/v1/auth/refresh/', {
      method: 'POST',
      headers: {
        cookie: 'csrftoken=csrf-rotated; refresh_token=jwt-refresh-1',
        'x-csrftoken': 'csrf-rotated',
        origin: 'https://bugtrack.pages.dev',
      },
    }),
    env,
  });
  assert.equal(refreshRes.status, 200);
  const refreshBody = await refreshRes.json();
  assert.equal(refreshBody.access_token, 'jwt-access-2');
  assert.match(refreshRes.headers.getSetCookie()[0], /refresh_token=jwt-refresh-2/);

  // 4. Protected GET request with Bearer token
  const projectsRes = await onRequest({
    request: new Request('https://bugtrack.pages.dev/api/v1/projects/', {
      method: 'GET',
      headers: {
        authorization: 'Bearer jwt-access-2',
      },
    }),
    env,
  });
  assert.equal(projectsRes.status, 200);
  const authHeaders = new Headers(capturedCalls[3].init.headers);
  assert.equal(authHeaders.get('authorization'), 'Bearer jwt-access-2');

  // 5. Binary download passthrough
  const dlRes = await onRequest({
    request: new Request('https://bugtrack.pages.dev/api/v1/projects/p1/issues/i1/attachments/a1/download/', {
      headers: { authorization: 'Bearer jwt-access-2' },
    }),
    env,
  });
  assert.equal(dlRes.status, 200);
  assert.equal(dlRes.headers.get('content-disposition'), 'attachment; filename="log.txt"');
  const dlBytes = new Uint8Array(await dlRes.arrayBuffer());
  assert.deepEqual(Array.from(dlBytes), [1, 2, 3, 4]);

  // 6. Logout forwarding cleared cookie
  const logoutRes = await onRequest({
    request: new Request('https://bugtrack.pages.dev/api/v1/auth/logout/', {
      method: 'POST',
      headers: {
        authorization: 'Bearer jwt-access-2',
        cookie: 'refresh_token=jwt-refresh-2; csrftoken=csrf-rotated',
        'x-csrftoken': 'csrf-rotated',
      },
    }),
    env,
  });
  assert.equal(logoutRes.status, 200);
  assert.match(logoutRes.headers.getSetCookie()[0], /Max-Age=0/);
});
