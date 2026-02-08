/**
 * Production server: static files + API proxy to api-gateway.
 */
const dist = import.meta.dir + "/dist";
const API_GATEWAY = process.env.API_GATEWAY_URL || "http://api-gateway:8000";

const server = Bun.serve({
  port: 3000,
  async fetch(req) {
    const url = new URL(req.url);
    if (url.pathname.startsWith("/api")) {
      const backend = `${API_GATEWAY}${url.pathname}${url.search}`;
      return fetch(backend, {
        method: req.method,
        headers: req.headers,
        body: req.method !== "GET" && req.method !== "HEAD" ? req.body : undefined,
      });
    }
    const path = dist + (url.pathname === "/" ? "/index.html" : url.pathname);
    const file = Bun.file(path);
    if (await file.exists()) {
      return new Response(file);
    }
    return new Response(Bun.file(dist + "/index.html"));
  },
});

console.log("Frontend running on http://localhost:" + server.port);
