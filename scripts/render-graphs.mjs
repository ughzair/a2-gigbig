// Render docs/GRAPHS.md mermaid blocks to PNG locally (no external service).
import { chromium } from "@playwright/test";
import { readFileSync } from "node:fs";

const blocks = [...readFileSync("../../docs/GRAPHS.md", "utf8").matchAll(/```mermaid\n([\s\S]*?)```/g)].map((m) => m[1]);
const names = ["bid_graph", "conversation_graph"];
const browser = await chromium.launch();
const page = await browser.newPage({ deviceScaleFactor: 2 });
for (const [i, code] of blocks.entries()) {
  await page.setContent("<body style='margin:0;background:white'><div id=g style='display:inline-block'></div></body>");
  await page.addScriptTag({ path: "node_modules/mermaid/dist/mermaid.min.js" });
  await page.evaluate(async (src) => {
    window.mermaid.initialize({ startOnLoad: false, theme: "neutral" });
    const { svg } = await window.mermaid.render("m", src);
    const host = document.getElementById("g");
    host.innerHTML = svg;
    const el = host.querySelector("svg");
    el.style.width = el.viewBox.baseVal.width + "px";
    el.style.maxWidth = "none";
  }, code);
  await page.locator("#g").screenshot({ path: `../../docs/images/${names[i]}.png` });
}
await browser.close();
