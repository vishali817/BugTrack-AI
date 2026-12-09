/**
 * Cloudflare Pages Function: Same-Origin /api/* Proxy to Django (Render).
 *
 * Forwards all browser /api/* requests on the Cloudflare Pages origin directly
 * to the upstream Render Django backend so JWT refresh cookies (HttpOnly,
 * SameSite=Strict, Path=/api/v1/auth/) and CSRF cookies remain strictly
 * first-party / same-origin.
 */

export interface ProxyEnv {
  BACKEND_ORIGIN?: string;
}

export interface PagesFunctionContext {
  request: Request;
  env: ProxyEnv;
}

const HOP_BY_HOP_REQUEST_HEADERS = new Set([
  'host',
  'connection',
  'keep-alive',
  'proxy-authenticate',
  'proxy-authorization',
  'te',
  'trailer',
  'transfer-encoding',
  'upgrade',
  'cf-connecting-ip',
  'cf-ipcountry',
  'cf-ray',
  'cf-visitor',
  'cf-ew-via',
  'cdn-loop',
]);

const HOP_BY_HOP_RESPONSE_HEADERS = new Set([
  'connection',
  'keep-alive',
  'proxy-authenticate',
  'proxy-authorization',
  'te',
  'trailer',
  'transfer-encoding',
  'upgrade',
]);

function jsonErrorResponse(status: number, code: string, message: string): Response {
  return new Response(
    JSON.stringify({
      error: {
        code,
        message,
      },
    }),
    {
      status,
      headers: {
        'Content-Type': 'application/json',
      },
    }
  );
}

/**
 * Extract all Set-Cookie headers safely across Cloudflare Workers & Node Fetch runtimes.
 */
export function extractSetCookieHeaders(headers: Headers): string[] {
  const withGetSetCookie = headers as Headers & { getSetCookie?: () => string[] };
  if (typeof withGetSetCookie.getSetCookie === 'function') {
    return withGetSetCookie.getSetCookie();
  }
  const single = headers.get('set-cookie');
  return single ? [single] : [];
}

/**
 * Strip any explicit Domain= attribute on forwarded cookies so the browser
 * binds them to the same-origin Cloudflare Pages host rather than the Render origin.
 */
export function sanitizeForwardedSetCookie(cookieHeader: string): string {
  return cookieHeader.replace(/;\s*domain=[^;]*/gi, '');
}

export async function onRequest(context: PagesFunctionContext): Promise<Response> {
  const rawOrigin = (context.env.BACKEND_ORIGIN || '').trim().replace(/\/+$/, '');
  if (!rawOrigin || !/^https?:\/\/[^/]+$/i.test(rawOrigin)) {
    return jsonErrorResponse(
      502,
      'PROXY_MISCONFIGURED',
      'BACKEND_ORIGIN environment variable is missing or invalid.'
    );
  }

  const incomingUrl = new URL(context.request.url);
  if (!incomingUrl.pathname.startsWith('/api/')) {
    return jsonErrorResponse(404, 'NOT_FOUND', 'Route not handled by API proxy.');
  }

  const targetUrl = `${rawOrigin}${incomingUrl.pathname}${incomingUrl.search}`;

  const forwardedHeaders = new Headers();
  context.request.headers.forEach((value, key) => {
    if (!HOP_BY_HOP_REQUEST_HEADERS.has(key.toLowerCase())) {
      forwardedHeaders.set(key, value);
    }
  });

  // Preserve original client host/scheme metadata for Django proxy checks
  forwardedHeaders.set('x-forwarded-host', incomingUrl.host);
  forwardedHeaders.set('x-forwarded-proto', incomingUrl.protocol.replace(':', ''));

  const method = context.request.method.toUpperCase();
  const hasBody = method !== 'GET' && method !== 'HEAD';

  let upstreamResponse: Response;
  try {
    const requestInit: RequestInit & { duplex?: 'half' } = {
      method,
      headers: forwardedHeaders,
      redirect: 'manual',
    };

    if (hasBody && context.request.body !== null) {
      requestInit.body = context.request.body;
      requestInit.duplex = 'half';
    }

    upstreamResponse = await fetch(targetUrl, requestInit);
  } catch {
    return jsonErrorResponse(
      502,
      'BAD_GATEWAY',
      'Unable to reach upstream backend API service.'
    );
  }

  const responseHeaders = new Headers();
  upstreamResponse.headers.forEach((value, key) => {
    const lower = key.toLowerCase();
    if (lower !== 'set-cookie' && !HOP_BY_HOP_RESPONSE_HEADERS.has(lower)) {
      responseHeaders.set(key, value);
    }
  });

  for (const cookie of extractSetCookieHeaders(upstreamResponse.headers)) {
    responseHeaders.append('Set-Cookie', sanitizeForwardedSetCookie(cookie));
  }

  return new Response(upstreamResponse.body, {
    status: upstreamResponse.status,
    statusText: upstreamResponse.statusText,
    headers: responseHeaders,
  });
}
