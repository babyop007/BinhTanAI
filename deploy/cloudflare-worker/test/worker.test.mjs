import test from "node:test";
import assert from "node:assert/strict";
import worker from "../src/index.js";

function makeAssets(body = "<!doctype html><title>Bình Tân AI</title>", contentType = "text/html; charset=utf-8") {
  return {
    async fetch() {
      return new Response(body, {
        status: 200,
        headers: { "Content-Type": contentType },
      });
    },
  };
}

test("serves static assets with security headers and no-store on HTML", async () => {
  const res = await worker.fetch(new Request("https://binhtan-ai.workers.dev/"), {
    ASSETS: makeAssets(),
    BACKEND_VM_URL: "",
  });
  assert.equal(res.status, 200);
  assert.equal(res.headers.get("x-frame-options"), "DENY");
  assert.equal(res.headers.get("x-content-type-options"), "nosniff");
  assert.equal(res.headers.get("referrer-policy"), "no-referrer");
  assert.equal(res.headers.get("cache-control"), "no-store");
  assert.match(res.headers.get("content-security-policy"), /default-src 'self'/);
  assert.match(await res.text(), /Bình Tân AI/);
});

test("returns clear 503 when BACKEND_VM_URL is not configured", async () => {
  const res = await worker.fetch(new Request("https://binhtan-ai.workers.dev/api/home"), {
    ASSETS: makeAssets(),
    BACKEND_VM_URL: "",
  });
  assert.equal(res.status, 503);
  const data = await res.json();
  assert.match(data.detail, /BACKEND_VM_URL/);
});

test("rejects oversized request bodies with 413 before hitting backend", async () => {
  const res = await worker.fetch(
    new Request("https://binhtan-ai.workers.dev/api/import", {
      method: "POST",
      headers: { "Content-Length": "7000000", "X-BT": "1" },
      body: "small",
    }),
    { ASSETS: makeAssets(), BACKEND_VM_URL: "https://vm.example.com" }
  );
  assert.equal(res.status, 413);
});

test("proxies /api/chat with forwarded headers, gateway key, and preserves Set-Cookie", async () => {
  const realFetch = globalThis.fetch;
  let captured = null;
  globalThis.fetch = async (url, init) => {
    captured = { url, init };
    const headers = new Headers({ "Content-Type": "application/json" });
    headers.append("Set-Cookie", "bt=tok123; HttpOnly; SameSite=Strict; Secure");
    return new Response(JSON.stringify({ intent: "definition", rattle: { verdict: "pass" } }), {
      status: 200,
      headers,
    });
  };
  try {
    const res = await worker.fetch(
      new Request("https://binhtan-ai.workers.dev/api/chat", {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          "X-BT": "1",
          Origin: "https://binhtan-ai.workers.dev",
          Cookie: "prev=1",
        },
        body: JSON.stringify({ q: "BHYT là gì?" }),
      }),
      {
        ASSETS: makeAssets(),
        BACKEND_VM_URL: "https://vm.example.com/",
        GATEWAY_SECRET: "gw-secret-test",
        RETRY_DELAY_MS: 0,
      }
    );
    assert.equal(res.status, 200);
    assert.equal(captured.url, "https://vm.example.com/api/chat");
    assert.equal(captured.init.headers.get("x-bt"), "1");
    assert.equal(captured.init.headers.get("cookie"), "prev=1");
    assert.equal(captured.init.headers.get("origin"), "https://binhtan-ai.workers.dev");
    assert.equal(captured.init.headers.get("x-bt-gateway-key"), "gw-secret-test");
    assert.equal(captured.init.headers.get("x-forwarded-proto"), "https");
    assert.equal(captured.init.headers.get("x-forwarded-host"), "binhtan-ai.workers.dev");
    assert.match(res.headers.get("set-cookie") || "", /bt=tok123/);
    const json = await res.json();
    assert.equal(json.rattle.verdict, "pass");
  } finally {
    globalThis.fetch = realFetch;
  }
});

test("retries once on cold-start 503 and returns 200", async () => {
  const realFetch = globalThis.fetch;
  let calls = 0;
  globalThis.fetch = async () => {
    calls += 1;
    if (calls === 1) return new Response("waking", { status: 503 });
    return new Response(JSON.stringify({ ok: true }), {
      status: 200,
      headers: { "Content-Type": "application/json" },
    });
  };
  try {
    const res = await worker.fetch(new Request("https://binhtan-ai.workers.dev/healthz"), {
      ASSETS: makeAssets(),
      BACKEND_VM_URL: "https://vm.example.com",
      RETRY_DELAY_MS: 0,
    });
    assert.equal(calls, 2);
    assert.equal(res.status, 200);
    assert.deepEqual(await res.json(), { ok: true });
  } finally {
    globalThis.fetch = realFetch;
  }
});

test("/api/cloud-status reports reachability without leaking VM URL or secret", async () => {
  const realFetch = globalThis.fetch;
  globalThis.fetch = async (url, init) => {
    assert.equal(url, "https://secret-vm.example.com/healthz");
    assert.equal(init.headers["x-bt-gateway-key"], "ultra-secret");
    return new Response(JSON.stringify({ ok: true, mongo: true, leanVerified: true, rattle: true }), {
      status: 200,
      headers: { "Content-Type": "application/json" },
    });
  };
  try {
    const res = await worker.fetch(new Request("https://binhtan-ai.workers.dev/api/cloud-status"), {
      ASSETS: makeAssets(),
      BACKEND_VM_URL: "https://secret-vm.example.com",
      GATEWAY_SECRET: "ultra-secret",
    });
    assert.equal(res.status, 200);
    const text = await res.text();
    assert.doesNotMatch(text, /secret-vm\.example\.com/);
    assert.doesNotMatch(text, /ultra-secret/);
    const data = JSON.parse(text);
    assert.equal(data.backendConfigured, true);
    assert.equal(data.backendReachable, true);
    assert.equal(data.health.leanVerified, true);
  } finally {
    globalThis.fetch = realFetch;
  }
});

test("scheduled cron pings /healthz with gateway header to keep VM warm", async () => {
  const realFetch = globalThis.fetch;
  let pingUrl = "";
  let pingKey = "";
  let waited = false;
  globalThis.fetch = async (url, init) => {
    pingUrl = url;
    pingKey = init.headers["x-bt-gateway-key"];
    return new Response("ok", { status: 200 });
  };
  try {
    await worker.scheduled(
      {},
      { BACKEND_VM_URL: "https://vm.example.com/", GATEWAY_SECRET: "cron-secret" },
      { waitUntil: (p) => { waited = true; return p; } }
    );
    assert.equal(waited, true);
    assert.equal(pingUrl, "https://vm.example.com/healthz");
    assert.equal(pingKey, "cron-secret");
  } finally {
    globalThis.fetch = realFetch;
  }
});
