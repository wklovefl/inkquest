/**
 * 生成 README 截图（可选开发工具，应用本身不需要 Node）。
 *
 *   npm install
 *   npx playwright install chromium   # 或使用本机 Edge（脚本会自动回退）
 *   npm run shots
 *
 * 需要服务已在 http://127.0.0.1:8000 运行。
 */
import path from "node:path";
import { fileURLToPath } from "node:url";
import { chromium } from "playwright";

const here = path.dirname(fileURLToPath(import.meta.url));
const out = path.resolve(here, "../docs/assets");
const base = process.env.INKQUEST_URL || "http://127.0.0.1:8000";

async function launch() {
  try {
    return await chromium.launch();
  } catch {
    console.log("bundled chromium missing, falling back to local Edge");
    return await chromium.launch({ channel: "msedge" });
  }
}

const browser = await launch();
const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });
page.on("console", (m) => { if (m.type() === "error") console.log("console-error:", m.text()); });

await page.goto(base, { waitUntil: "networkidle" });
await page.waitForTimeout(1500);
await page.screenshot({ path: path.join(out, "shelf.png") });
console.log("shelf ok");

const ash = page.locator(".book", { hasText: "灰烬庄园的午夜钟声" });
await ash.getByRole("button", { name: "进入" }).click();
await page.waitForTimeout(1500);
await page.screenshot({ path: path.join(out, "interrogation-empty.png") });
console.log("game ok");

await page.fill("#chatInput", "你昨晚在哪里？");
await page.click("#btnSend");
await page.waitForTimeout(9000);
await page.screenshot({ path: path.join(out, "interrogation.png") });
console.log("chat ok");

await page.click("#btnSearch");
await page.waitForTimeout(1500);
const clue = page.locator(".ev").first();
if (await clue.count()) {
  await clue.click();
  await page.waitForTimeout(9000);
}
await page.screenshot({ path: path.join(out, "evidence.png") });
console.log("evidence ok");

await page.click("#btnBack");
await page.waitForTimeout(1000);
const mist = page.locator(".book", { hasText: "雾港三封信" });
await mist.getByRole("button", { name: "校对" }).click();
await page.waitForTimeout(1200);
await page.screenshot({ path: path.join(out, "review.png") });
console.log("review ok");

await browser.close();
