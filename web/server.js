// Serves the built website, passes /api to the Python API, and starts that API if API_URL is not set.
import { spawn } from "node:child_process";
import { existsSync } from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import express from "express";
import { createProxyMiddleware } from "http-proxy-middleware";

const here = path.dirname(fileURLToPath(import.meta.url));
const root = path.dirname(here);
const dist = path.join(here, "dist");
const port = Number(process.env.PORT || 3000);
const apiPort = process.env.API_PORT || "8010";
const target = process.env.API_URL || `http://127.0.0.1:${apiPort}`;

if (!existsSync(dist)) {
  console.error("The website has not been built yet. Run: npm run build");
  process.exit(1);
}

if (!process.env.API_URL) {
  const python = [".venv/Scripts/python.exe", ".venv/bin/python"].map((p) => path.join(root, p)).find(existsSync);
  if (!python) {
    console.error("No Python environment found in .venv. See the README.");
    process.exit(1);
  }
  const api = spawn(python, [path.join(root, "src", "api", "main.py")], {
    stdio: ["pipe", "inherit", "inherit"], // the API stops when this pipe closes, however we exit
    env: { ...process.env, API_PORT: apiPort, STOP_WITH_PARENT: "1" },
  });
  api.on("exit", (code) => {
    console.error(`The Python API stopped (code ${code}).`);
    process.exit(1);
  });
  for (const signal of ["SIGINT", "SIGTERM"]) process.on(signal, () => process.exit(0));
  process.on("exit", () => api.kill());
}

const app = express();
app.disable("x-powered-by");
app.use(
  createProxyMiddleware({
    target,
    pathFilter: "/api",
    on: {
      error: (_err, _req, res) => {
        if (!res.headersSent) res.writeHead?.(502, { "Content-Type": "application/json" });
        res.end(JSON.stringify({ detail: "The app is still starting. Please try again in a moment." }));
      },
    },
  }),
);
app.use(express.static(dist));
app.listen(port, "127.0.0.1", () => console.log(`Dawn is running at http://localhost:${port}`));
