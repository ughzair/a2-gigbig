import { spawn, execSync } from "node:child_process";
import { chromium } from "@playwright/test";
import path from "node:path";

const root = path.resolve("../..");
const py = path.join(root, ".venv/Scripts/python.exe");
const server = process.argv[2];
const proc = spawn("npx", ["-y", "@modelcontextprotocol/inspector@0.17.2", `"${py}"`, "-m", `mcp_servers.${server}.server`],
  { shell: true, cwd: root, env: { ...process.env, MCP_AUTO_OPEN_ENABLED: "false", PYTHONPATH: root } });
let url = "";
const seen = (d) => { const m = String(d).match(/http:\/\/localhost:6274\S*MCP_PROXY_AUTH_TOKEN=\w+/); if (m) url = m[0]; };
proc.stdout.on("data", seen); proc.stderr.on("data", seen);
for (let i = 0; i < 120 && !url; i++) await new Promise((r) => setTimeout(r, 1000));
let code = 0;
try {
  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width: 1400, height: 900 } });
  await page.goto(url);
  await page.waitForTimeout(2000);
  await page.getByRole("button", { name: "Connect", exact: true }).click();
  await page.getByRole("tab", { name: "Tools" }).click({ timeout: 90000 });
  await page.getByRole("button", { name: "List Tools" }).click();
  await page.waitForTimeout(4000);
  await page.screenshot({ path: `../../docs/images/inspector-${server}.png` });
  console.log("saved", server);
  await browser.close();
} catch (e) { console.log("failed", server, e.message.slice(0, 200)); code = 1; }
try { execSync(`taskkill /pid ${proc.pid} /t /f`, { stdio: "ignore" }); } catch {}
try { execSync(`powershell -NoProfile -Command "Get-NetTCPConnection -State Listen -LocalPort 6274,6277 -EA SilentlyContinue | % { Stop-Process -Id $_.OwningProcess -Force }"`, { stdio: "ignore" }); } catch {}
process.exit(code);
