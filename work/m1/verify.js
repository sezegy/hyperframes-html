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
  await page.waitForTimeout(1500);
  await page.screenshot({ path: 'm1_top.png', type: 'png' });

  // 圈选
  await page.click('[data-goto="pick"]');
  await page.waitForTimeout(600);
  await page.screenshot({ path: 'm1_pick.png', type: 'png' });

  // 问答
  await page.click('[data-goto="qa"]');
  await page.waitForTimeout(600);
  await page.screenshot({ path: 'm1_qa.png', type: 'png' });

  // 测试圈选点击：点第一个部件
  const firstPart = page.locator('.part').first();
  if (await firstPart.count()) {
    await firstPart.click();
    await page.waitForTimeout(300);
    const panelText = await page.locator('#info-panel').textContent();
    console.log('DIAGRAM CLICK ->', panelText.trim());
  }

  // 测试问答：点第一个判断题的"错/否"
  const opt = page.locator('.opt[data-qi="0"][data-val="no"]');
  if (await opt.count()) {
    await opt.click();
    await page.waitForTimeout(300);
    const fb = await page.locator('#fb-0').textContent();
    console.log('QA FEEDBACK ->', fb.trim());
  }

  console.log('done');
  await browser.close();
})();
