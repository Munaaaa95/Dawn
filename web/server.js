// Serves the built website, passes /api to the Python API, and starts that API if API_URL is not set.
// With --phone it also opens a secure (https) address for phones on the same Wi-Fi.
import { spawn, spawnSync } from "node:child_process";
import { existsSync, readFileSync } from "node:fs";
import https from "node:https";
import { networkInterfaces } from "node:os";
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

const python = [".venv/Scripts/python.exe", ".venv/bin/python"].map((p) => path.join(root, p)).find(existsSync);
if (!process.env.API_URL) {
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
app.use((req, res, next) => {
  req.headers["x-forwarded-proto"] = req.socket.encrypted ? "https" : "http"; // decides if the sign-in cookie is https-only
  res.set({ "X-Content-Type-Options": "nosniff", "X-Frame-Options": "DENY", "Referrer-Policy": "no-referrer" });
  next();
});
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

if (process.argv.includes("--phone")) {
  // only the home-network address is opened, not VPNs or anything else this computer is connected to
  const home = /^(192\.168\.|10\.|172\.(1[6-9]|2\d|3[01])\.)/;
  const virtual = /vethernet|virtual|vmware|docker|wsl|tailscale|zerotier|vpn/i;
  const address =
    process.env.PHONE_ADDRESS ||
    Object.entries(networkInterfaces())
      .filter(([name]) => !virtual.test(name))
      .sort(([a], [b]) => /wi-?fi|wlan/i.test(b) - /wi-?fi|wlan/i.test(a))
      .flatMap(([, all]) => all)
      .find((a) => a.family === "IPv4" && !a.internal && home.test(a.address))?.address;
  const made = address && python && spawnSync(python, [path.join(root, "src", "api", "certificate.py"), address], { encoding: "utf8" });
  if (!address) console.error("Phone mode: no Wi-Fi address was found. Connect to Wi-Fi and start Dawn again.");
  else if (made?.status !== 0) console.error(`Phone mode: the certificate could not be made.\n${made?.stderr || "No Python environment found."}`);
  else {
    const cert = made.stdout.trim();
    const phonePort = Number(process.env.PHONE_PORT || 3443);
    https
      .createServer({ cert: readFileSync(cert), key: readFileSync(path.join(path.dirname(cert), "dawn-key.pem")) }, app)
      .on("error", (e) => console.error(`Phone mode could not start: ${e.message}`))
      .listen(phonePort, address, () =>
        console.log(
          `On your phone, on the same Wi-Fi, open https://${address}:${phonePort}\n` +
            "It will warn that the connection is not private, because this computer made its own certificate. Choose to continue.\n" +
            "Anyone on this Wi-Fi can open Dawn while this is running, so use it only on a network you trust.",
        ),
      );
  }
}
