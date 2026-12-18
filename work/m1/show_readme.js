const { chromium } = require('C:/Users/12821/Documents/Codex/2026-12-17/ppt-master-voice-studio-hyperframe-c/work/pwcheck/node_modules/playwright-core');
const fs = require('fs');

(async () => {
  const md = fs.readFileSync('C:/Users/12821/Documents/Codex/2026-12-17/hyperframes-html/graph-library/README.md', 'utf-8');
  const html = `<!doctype html><html><head><meta charset="utf-8"><style>
    body{font-family:"Microsoft YaHei",sans-serif;max-width:860px;margin:40px auto;padding:0 20px;background:#F4F8FF;color:#1A2740;line-height:1.7}
    h1{color:#5B8DD9;border-bottom:2px solid #B5CCF3;padding-bottom:10px}
    h2{color:#3E5C8A;margin-top:28px}
    pre{background:#fff;border:1px solid #D8E4F5;border-radius:8px;padding:14px;overflow-x:auto}
    code{font-family:Consolas,monospace;background:#EDF4FF;padding:1px 5px;border-radius:4px}
    table{border-collapse:collapse;width:100%}
    td,th{border:1px solid #D8E4F5;padding:6px 12px;text-align:left}
    th{background:#EDF4FF}
  </style></head><body><pre>${md.replace(/</g,'&lt;').replace(/>/g,'&gt;')}</pre></body></html>`;
  fs.writeFileSync('C:/Users/12821/Documents/Codex/2026-12-17/hyperframes-html/work/m1/_readme.html', html);

  const browser = await chromium.launch({ executablePath: 'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe', headless: true, args: ['--disable-gpu'] });
  const page = await (await browser.newContext({ viewport: { width: 920, height: 1200 } })).newPage();
  await page.goto('file:///C:/Users/12821/Documents/Codex/2026-12-17/hyperframes-html/work/m1/_readme.html');
  await page.waitForTimeout(500);
  await page.screenshot({ path: 'C:/Users/12821/Documents/Codex/2026-12-17/hyperframes-html/work/m1/readme_shot.png', type: 'png', fullPage: true });
  console.log('done');
  await browser.close();
})();
