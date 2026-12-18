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

  // 1) 动画：等时间线播到中途，截图看文字是否入场
  await page.waitForTimeout(2500);
  await page.screenshot({ path: 's1_anim.png', type: 'png' });
  const animTitle = await page.locator('.s-title').textContent();
  console.log('ANIM TITLE:', animTitle.trim());

  // 2) 圈选：切到圈选区，点第一个部件，截图看高亮+信息面板
  await page.click('[data-goto="pick"]');
  await page.waitForTimeout(500);
  await page.locator('.part').first().click();
  await page.waitForTimeout(400);
  await page.screenshot({ path: 's2_pick_clicked.png', type: 'png' });
  const panel = await page.locator('#info-panel').textContent();
  console.log('PICK PANEL:', panel.trim());

  // 遮名自测
  await page.click('#selftest-btn');
  await page.waitForTimeout(400);
  await page.screenshot({ path: 's2b_pick_hidden.png', type: 'png' });
  const hiddenCount = await page.locator('.p-label.hidden').count();
  console.log('HIDDEN LABELS:', hiddenCount);

  // 3) 问答：切到问答区
  await page.click('[data-goto="qa"]');
  await page.waitForTimeout(500);
  await page.screenshot({ path: 's3_qa_blank.png', type: 'png' });

  // 判断题 Q1 点"错/否"，选择题 Q3 点正确选项
  await page.locator('.opt[data-qi="0"][data-val="no"]').click();
  await page.waitForTimeout(300);
  await page.locator('.opt[data-qi="2"][data-oi="1"]').click();
  await page.waitForTimeout(300);
  await page.screenshot({ path: 's3_qa_answered.png', type: 'png' });
  const fb0 = await page.locator('#fb-0').textContent();
  const fb2 = await page.locator('#fb-2').textContent();
  console.log('Q1 FB:', fb0.trim());
  console.log('Q3 FB:', fb2.trim());

  console.log('done');
  await browser.close();
})();
