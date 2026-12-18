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

  // 切到图片区
  await page.click('[data-goto="img"]');
  await page.waitForTimeout(500);

  // 默认显示本地图（第一个源）
  await page.screenshot({ path: 'm2_local.png', type: 'png' });
  const localSrc = await page.locator('#img-frame-0 img').getAttribute('src');
  console.log('LOCAL src prefix:', localSrc.slice(0, 30));

  // 切到网图
  await page.click('.img-switch button[data-key="网图"]');
  await page.waitForTimeout(1500);
  await page.screenshot({ path: 'm2_web.png', type: 'png' });
  const webImg = await page.locator('#img-frame-0 img').count();
  console.log('WEB img count:', webImg);

  // 切到渲染图
  await page.click('.img-switch button[data-key="渲染"]');
  await page.waitForTimeout(1500);
  await page.screenshot({ path: 'm2_render.png', type: 'png' });
  const renderSrc = await page.locator('#img-frame-0 img').getAttribute('src');
  console.log('RENDER src prefix:', renderSrc.slice(0, 30));

  console.log('done');
  await browser.close();
})();
