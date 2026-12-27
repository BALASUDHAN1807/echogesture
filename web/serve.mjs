/* Shows dist/ on http://localhost:8080 with the same safety headers as the real site. */
import { createReadStream } from "node:fs";
import { readFile, stat } from "node:fs/promises";
import { createServer } from "node:http";
import { extname, normalize } from "node:path";

const root = new URL("dist/", import.meta.url).pathname;
const rules = JSON.parse(await readFile(new URL("vercel.json", import.meta.url))).headers;
const types = { ".html": "text/html; charset=utf-8", ".js": "text/javascript", ".mjs": "text/javascript", ".css": "text/css", ".json": "application/json", ".svg": "image/svg+xml", ".wasm": "application/wasm", ".woff2": "font/woff2", ".webmanifest": "application/manifest+json" };

const port = Number(process.env.PORT ?? 8080);
createServer(async (request, response) => {
  try {
    const path = normalize(decodeURIComponent(new URL(request.url, "http://x").pathname));
    const file = root + (path.endsWith("/") ? `${path}index.html` : path);
    const { size } = await stat(file);
    for (const { source, headers } of rules) if (new RegExp(`^${source}$`).test(path)) for (const { key, value } of headers) response.setHeader(key, value);
    response.writeHead(200, { "Content-Type": types[extname(file)] ?? "application/octet-stream", "Content-Length": size });
    createReadStream(file).pipe(response);
  } catch {
    response.writeHead(404).end("Not found");
  }
}).listen(port, () => console.log(`http://localhost:${port}`));
