/** 直接从仓库内的离线网页导出三张高清图。 */
const { chromium } = require("playwright");
const path = require("node:path");
const { pathToFileURL } = require("node:url");
const fs = require("node:fs/promises");
const assert = require("node:assert/strict");

async function main() {
  const site = path.join(__dirname, "docs");
  const output = path.join(site, "figures");
  await fs.mkdir(output, { recursive: true });
  const browser = await chromium.launch({
    channel: process.env.BROWSER_CHANNEL || undefined,
  });
  try {
    const page = await browser.newPage({
      viewport: { width: 1360, height: 940 },
      deviceScaleFactor: 2.5,
      reducedMotion: "reduce",
    });
    const errors = [];
    page.on("pageerror", (e) => errors.push(e.message));
    await page.goto(pathToFileURL(path.join(site, "index.html")).href);
    assert.deepEqual(errors, []);
    assert.equal(await page.locator("#tiles button").count(), 78);
    await page.evaluate(() => {
      document.querySelector("#heatTabs").style.display = "none";
      document
        .querySelector("#calendar .head")
        .insertAdjacentHTML(
          "beforeend",
          '<span class="eyeline">2021 年 1 月 — 2026 年 12 月 9 日　｜　沪市 A 股</span>',
        );
    });
    await page.addStyleTag({
      content: `
      .sheet {border:none; border-radius:0; padding:32px 35px; min-height:675px}
      .heatmap>* {height:55px}
      .sheetfooter {font-size:14px}
      .heatkeys {font-size:15px}
    `,
    });
    const save = (selector, name) =>
      page.locator(selector).screenshot({ path: path.join(output, name) });
    await save("#performance", "overview.png");
    await save("#calendar", "monthly.png");
    await page.evaluate(() => {
      document.querySelectorAll("#heatTabs button")[2].click();
      document.querySelector("#calendar h2").textContent =
        "沪市价值优选　相对沪深300 月度收益差";
    });
    assert.match(await page.innerText("#monthinfo"), /48 \/ 71/);
    await save("#calendar", "excess.png");
    assert.deepEqual(errors, []);
    console.log("已导出回测总览、月度收益热力图和月度收益差图。");
  } finally {
    await browser.close();
  }
}
main().catch((e) => {
  console.error(e);
  process.exitCode = 1;
});
