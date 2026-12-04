const { chromium } = require('playwright');
(async () => {
  const browser = await chromium.launch();
  const page = await browser.newPage();
  page.on('pageerror', e => console.log('PAGEERROR:', e.message));
  page.on('console', m => { if (m.type() === 'error') console.log('CONSOLE-ERR:', m.text()); });
  await page.goto('file:///C:/Users/zt25337/WorkBuddy/2026-08-20-09-25-58/%E8%A1%A5%E7%AD%BE%E6%B5%81%E7%A8%8B_%E8%A1%A5%E7%AD%BE%E7%BB%9F%E8%AE%A1.html');
  await page.waitForTimeout(2500);

  // 当前默认视图：formalPayload(补签率-正式工)
  const info = await page.evaluate(() => ({
    title: document.getElementById('hdrTitle') ? document.getElementById('hdrTitle').textContent : '',
    months: months,
    mode: mode, selected: selected, daySel: daySel,
  }));
  console.log('== default view ==', JSON.stringify(info));

  // 切到正式工考勤确认及时率（genPayload 视图）
  await page.evaluate(() => { showCell('formal', 'att'); });
  await page.waitForTimeout(800);
  const genInfo = await page.evaluate(() => ({
    genMode: genMode, genSel: genSel,
    genMonths: genPayload.months, daysLast: genPayload.days.slice(-2),
    cardsText: Array.from(document.querySelectorAll('#genCards .card')).map(c => c.textContent.replace(/\s+/g,' ').trim()).slice(0,4),
  }));
  console.log('== formal att view ==', JSON.stringify(genInfo));

  // 按天下拉：检查 12 月分组
  await page.evaluate(() => { genMode='day'; toggleGenDropdownShared(); });
  await page.waitForTimeout(300);
  const ddGroups = await page.evaluate(() => Array.from(document.querySelectorAll('#dropdown .group')).map(g => g.textContent));
  console.log('== gen day dropdown groups ==', JSON.stringify(ddGroups));
  // 点 12 月分组下第一个日期项（12月2日）
  const dec2Clicked = await page.evaluate(() => {
    const items = Array.from(document.querySelectorAll('#dropdown .item'));
    const t = items.find(x => x.textContent.indexOf('12月2日') >= 0);
    if (!t) return false;
    t.click(); return true;
  });
  await page.waitForTimeout(600);
  const dec2 = await page.evaluate(() => ({
    genDayStart: genDayStart,
    cards: Array.from(document.querySelectorAll('#genCards .card')).map(c => c.textContent.replace(/\s+/g,' ').trim()).slice(0,4),
    topCap: document.getElementById('genSecTopCap') ? document.getElementById('genSecTopCap').textContent.slice(0,80) : '',
  }));
  console.log('== after click 12-2 ==', dec2Clicked, JSON.stringify(dec2));

  // 按月模式：切换到 2026-12
  await page.evaluate(() => { closeDropdown(); genMode='month'; genSel='2026-12'; renderGen(genPayload); });
  await page.waitForTimeout(600);
  const decMonth = await page.evaluate(() => ({
    genSel: genSel,
    cards: Array.from(document.querySelectorAll('#genCards .card')).map(c => c.textContent.replace(/\s+/g,' ').trim()).slice(0,4),
    btnLabel: document.getElementById('btnPicker') ? document.getElementById('btnPicker').textContent : '',
  }));
  console.log('== gen month 2026-12 ==', JSON.stringify(decMonth));
  // 月下拉列表
  await page.evaluate(() => { toggleGenDropdownShared(); });
  await page.waitForTimeout(300);
  const monItems = await page.evaluate(() => Array.from(document.querySelectorAll('#dropdown .item')).map(x => x.textContent));
  console.log('== gen month dropdown items ==', JSON.stringify(monItems));
  await page.evaluate(() => closeDropdown());

  // 切劳务工考勤视图
  await page.evaluate(() => { showCell('labor', 'att'); });
  await page.waitForTimeout(800);
  const attInfo = await page.evaluate(() => ({
    attendMode: attendMode, attendSel: attendSel,
    months: attendPayload.months,
    cards: Array.from(document.querySelectorAll('.card')).map(c => c.textContent.replace(/\s+/g,' ').trim()).slice(0,5),
  }));
  console.log('== labor att view ==', JSON.stringify(attInfo));
  // 劳务工月下拉
  await page.evaluate(() => { toggleAttendDropdownShared(); });
  await page.waitForTimeout(300);
  const attMon = await page.evaluate(() => Array.from(document.querySelectorAll('#dropdown .item')).map(x => x.textContent));
  console.log('== labor month dropdown ==', JSON.stringify(attMon));
  // 选 2026年12月
  await page.evaluate(() => {
    const it = Array.from(document.querySelectorAll('#dropdown .item')).find(x => x.textContent.indexOf('2026年12月') >= 0);
    if (it) it.click();
  });
  await page.waitForTimeout(600);
  const attDec = await page.evaluate(() => ({
    attendSel: attendSel,
    cards: Array.from(document.querySelectorAll('.card')).map(c => c.textContent.replace(/\s+/g,' ').trim()).slice(0,5),
    label: typeof updateAttendDateLabel === 'function' && document.getElementById('btnAttPicker') ? document.getElementById('btnAttPicker').textContent : '',
  }));
  console.log('== labor month 2026-12 ==', JSON.stringify(attDec));

  await browser.close();
})().catch(e => { console.error('FATAL', e); process.exit(1); });
