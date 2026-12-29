const SECURITY_HEADERS = {
  "X-Content-Type-Options": "nosniff",
  "X-Frame-Options": "DENY",
  "Referrer-Policy": "no-referrer",
  "Content-Security-Policy":
    "default-src 'self'; img-src 'self' data: blob:; style-src 'self' 'unsafe-inline'; object-src 'none'; base-uri 'none'; form-action 'self'; frame-ancestors 'none'",
};

const MAX_BODY_BYTES = 6500000;
const DEFAULT_RETRY_DELAY_MS = 2500;
const FORWARDED_REQ_HEADERS = [
  "content-type",
  "cookie",
  "accept",
  "accept-language",
  "x-bt",
  "origin",
];

function applySecurityHeaders(response, { noStore = false } = {}) {
  const headers = new Headers(response.headers);
  for (const [k, v] of Object.entries(SECURITY_HEADERS)) {
    headers.set(k, v);
  }
  if (noStore) {
    headers.set("Cache-Control", "no-store");
  }
  return new Response(response.body, {
    status: response.status,
    statusText: response.statusText,
    headers,
  });
}

function jsonResponse(payload, status = 200) {
  return applySecurityHeaders(
    new Response(JSON.stringify(payload), {
      status,
      headers: { "Content-Type": "application/json; charset=utf-8" },
    }),
    { noStore: true }
  );
}

function normalizedBackend(env) {
  const raw = String(env?.BACKEND_VM_URL || "").trim().replace(/\/+$/, "");
  return raw;
}

function sleep(ms) {
  if (!ms || ms <= 0) return Promise.resolve();
  return new Promise((resolve) => setTimeout(resolve, ms));
}

function buildUpstreamHeaders(request, url, env) {
  const headers = new Headers();
  for (const name of FORWARDED_REQ_HEADERS) {
    const val = request.headers.get(name);
    if (val !== null) headers.set(name, val);
  }
  headers.set("x-forwarded-proto", "https");
  headers.set("x-forwarded-host", url.host);
  const gw = String(env?.GATEWAY_SECRET || "").trim();
  if (gw) {
    headers.set("x-bt-gateway-key", gw);
  }
  return headers;
}

async function fetchWithRetry(targetUrl, init, env) {
  const delay = Number.isFinite(Number(env?.RETRY_DELAY_MS))
    ? Number(env.RETRY_DELAY_MS)
    : DEFAULT_RETRY_DELAY_MS;
  try {
    const res = await fetch(targetUrl, init);
    if (res.status === 502 || res.status === 503 || res.status === 504) {
      await sleep(delay);
      return await fetch(targetUrl, init);
    }
    return res;
  } catch (err) {
    await sleep(delay);
    return await fetch(targetUrl, init);
  }
}

function copyProxyResponse(upstream) {
  const headers = new Headers();
  for (const [k, v] of upstream.headers.entries()) {
    const lower = k.toLowerCase();
    if (lower === "set-cookie" || lower === "transfer-encoding") continue;
    headers.set(k, v);
  }
  if (typeof upstream.headers.getSetCookie === "function") {
    for (const cookie of upstream.headers.getSetCookie()) {
      headers.append("Set-Cookie", cookie);
    }
  } else {
    const sc = upstream.headers.get("set-cookie");
    if (sc) headers.append("Set-Cookie", sc);
  }
  return applySecurityHeaders(
    new Response(upstream.body, {
      status: upstream.status,
      statusText: upstream.statusText,
      headers,
    }),
    { noStore: true }
  );
}

async function handleCloudStatus(env) {
  const backend = normalizedBackend(env);
  if (!backend) {
    return jsonResponse({
      worker: "binhtan-ai",
      backendConfigured: false,
      backendReachable: false,
      health: null,
    });
  }
  const headers = {};
  const gw = String(env?.GATEWAY_SECRET || "").trim();
  if (gw) headers["x-bt-gateway-key"] = gw;
  try {
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), 8000);
    const res = await fetch(`${backend}/healthz`, {
      method: "GET",
      headers,
      signal: controller.signal,
    }).finally(() => clearTimeout(timer));
    const health = res.ok ? await res.json().catch(() => null) : null;
    return jsonResponse({
      worker: "binhtan-ai",
      backendConfigured: true,
      backendReachable: res.ok,
      health,
    });
  } catch {
    return jsonResponse({
      worker: "binhtan-ai",
      backendConfigured: true,
      backendReachable: false,
      health: null,
    });
  }
}

function shouldProxy(pathname) {
  return (
    pathname === "/api" ||
    pathname.startsWith("/api/") ||
    pathname === "/claude-ai" ||
    pathname.startsWith("/claude-ai/") ||
    pathname === "/healthz"
  );
}

export default {
  async fetch(request, env) {
    const url = new URL(request.url);

    if (request.method === "GET" && url.pathname === "/api/cloud-status") {
      return await handleCloudStatus(env);
    }

    if (shouldProxy(url.pathname)) {
      const backend = normalizedBackend(env);
      if (!backend) {
        return jsonResponse(
          {
            detail:
              "Máy ảo backend chưa được gắn vào Cloudflare Worker (thiếu BACKEND_VM_URL).",
          },
          503
        );
      }

      const contentLength = Number(request.headers.get("content-length") || "0");
      if (Number.isFinite(contentLength) && contentLength > MAX_BODY_BYTES) {
        return jsonResponse({ detail: "Tệp quá lớn." }, 413);
      }

      const method = request.method.toUpperCase();
      let body;
      if (method !== "GET" && method !== "HEAD") {
        const buf = await request.arrayBuffer();
        if (buf.byteLength > MAX_BODY_BYTES) {
          return jsonResponse({ detail: "Tệp quá lớn." }, 413);
        }
        body = buf;
      }

      const targetUrl = `${backend}${url.pathname}${url.search}`;
      const headers = buildUpstreamHeaders(request, url, env);
      try {
        const upstream = await fetchWithRetry(
          targetUrl,
          { method, headers, body, redirect: "manual" },
          env
        );
        return copyProxyResponse(upstream);
      } catch {
        return jsonResponse(
          {
            detail:
              "Máy ảo Bình Tân AI đang khởi động hoặc tạm thời không phản hồi. Vui lòng thử lại sau vài giây.",
          },
          503
        );
      }
    }

    if (request.method === "GET" || request.method === "HEAD") {
      const assetRes = await env.ASSETS.fetch(request);
      const ct = assetRes.headers.get("content-type") || "";
      return applySecurityHeaders(assetRes, {
        noStore: ct.includes("text/html") || url.pathname === "/",
      });
    }

    return jsonResponse({ detail: "Phương thức không được hỗ trợ." }, 405);
  },

  async scheduled(event, env, ctx) {
    const backend = normalizedBackend(env);
    if (!backend) return;
    const headers = {};
    const gw = String(env?.GATEWAY_SECRET || "").trim();
    if (gw) headers["x-bt-gateway-key"] = gw;
    const ping = fetch(`${backend}/healthz`, { method: "GET", headers }).catch(
      () => null
    );
    if (ctx && typeof ctx.waitUntil === "function") {
      ctx.waitUntil(ping);
    } else {
      await ping;
    }
  },
};
