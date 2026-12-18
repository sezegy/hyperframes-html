const { chromium } = require('C:/Users/12821/Documents/Codex/2026-12-17/ppt-master-voice-studio-hyperframe-c/work/pwcheck/node_modules/playwright-core');

(async () => {
  const browser = await chromium.launch({
    executablePath: 'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe',
    headless: true,
    args: ['--disable-gpu', '--hide-scrollbars']
  });
  const ctx = await browser.newContext({ viewport: { width: 1400, height: 900 } });
  const page = await ctx.newPage();
  page.on('pageerror', e => console.log('PAGEERROR:', e.message));
  page.on('console', m => { if (m.type() === 'error') console.log('CONSOLE ERROR:', m.text()); });

  await page.goto('file:///C:/Users/12821/Documents/Codex/2026-12-17/hyperframes-html/work/m1/output.html', { waitUntil: 'networkidle' });

  // 动画早期：0.8s（节点已出现，描线刚开始）
  await page.evaluate(() => { const a = document.getAnimations(); });
  await page.waitForTimeout(800);
  await page.screenshot({ path: 'v3_anim_08s.png', type: 'png' });

  // 动画中期：2.2s（描线完成，光点流动中）
  await page.waitForTimeout(1400);
  await page.screenshot({ path: 'v3_anim_22s.png', type: 'png' });

  // 圈选
  await page.click('[data-goto="pick"]');
  await page.waitForTimeout(500);
  await page.locator('.part').first().click();
  await page.waitForTimeout(400);
  await page.screenshot({ path: 'v3_pick.png', type: 'png' });

  // 问答
  await page.click('[data-goto="qa"]');
  await page.waitForTimeout(500);
  await page.locator('.opt[data-qi="0"][data-val="no"]').click();
  await page.waitForTimeout(300);
  await page.locator('.opt[data-qi="2"][data-oi="1"]').click();
  await page.waitForTimeout(300);
  await page.screenshot({ path: 'v3_qa.png', type: 'png' });

  const fb0 = await page.locator('#fb-0').textContent();
  console.log('Q1 FB:', fb0.trim());
  console.log('done');
  await browser.close();
})();
