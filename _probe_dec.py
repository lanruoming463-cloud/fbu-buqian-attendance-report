# -*- coding: utf-8 -*-
from playwright.sync_api import sync_playwright
import json

URL = 'file:///C:/Users/zt25337/WorkBuddy/2026-08-20-09-25-58/%E8%A1%A5%E7%AD%BE%E6%B5%81%E7%A8%8B_%E8%A1%A5%E7%AD%BE%E7%BB%9F%E8%AE%A1.html'

with sync_playwright() as p:
    b = p.chromium.launch(executable_path=r'C:/Program Files/Google/Chrome/Application/chrome.exe')
    page = b.new_page()
    page.on('pageerror', lambda e: print('PAGEERROR:', e))
    page.goto(URL)
    page.wait_for_timeout(2500)

    info = page.evaluate("() => ({title: (document.getElementById('hdrTitle')||{}).textContent, months: months, mode: mode, selected: selected})")
    print('== default(补签率-正式工) ==', json.dumps(info, ensure_ascii=False))

    # 切到正式工考勤确认及时率
    page.evaluate("showCell('formal','att')")
    page.wait_for_timeout(800)
    g = page.evaluate("""() => ({
        genMode: genMode, genSel: genSel, months: genPayload.months,
        daysLast: genPayload.days.slice(-2),
        cards: Array.from(document.querySelectorAll('#genCards .card')).map(c=>c.textContent.replace(/\\s+/g,' ').trim()).slice(0,4),
        picker: (document.getElementById('btnPicker')||{}).textContent,
    })""")
    print('== formal att default(month=2026-11?) ==', json.dumps(g, ensure_ascii=False))

    # 按天下拉分组
    page.evaluate("genMode='day'; toggleGenDropdownShared()")
    page.wait_for_timeout(300)
    groups = page.evaluate("Array.from(document.querySelectorAll('#dropdown .group')).map(g=>g.textContent)")
    print('== gen day dropdown groups ==', json.dumps(groups, ensure_ascii=False))
    # 点 12月2日
    ok = page.evaluate("""() => { const items=Array.from(document.querySelectorAll('#dropdown .item'));
        const t=items.find(x=>x.textContent.indexOf('12月2日')>=0); if(!t) return false; t.click(); return true; }""")
    page.wait_for_timeout(600)
    g2 = page.evaluate("""() => ({
        genDayStart: genDayStart,
        cards: Array.from(document.querySelectorAll('#genCards .card')).map(c=>c.textContent.replace(/\\s+/g,' ').trim()).slice(0,4),
        picker: (document.getElementById('btnPicker')||{}).textContent,
        topCap: (document.getElementById('genSecTopCap')||{}).textContent,
    })""")
    print('== after click 12月2日 ==', ok, json.dumps(g2, ensure_ascii=False))

    # 按月模式 2026-12
    page.evaluate("closeDropdown(); genMode='month'; genSel='2026-12'; renderGen(genPayload)")
    page.wait_for_timeout(600)
    g3 = page.evaluate("""() => ({
        genSel: genSel,
        cards: Array.from(document.querySelectorAll('#genCards .card')).map(c=>c.textContent.replace(/\\s+/g,' ').trim()).slice(0,4),
        picker: (document.getElementById('btnPicker')||{}).textContent,
        topCap: (document.getElementById('genSecTopCap')||{}).textContent.slice(0,100),
    })""")
    print('== gen month 2026-12 ==', json.dumps(g3, ensure_ascii=False))
    # 月下拉
    page.evaluate("toggleGenDropdownShared()")
    page.wait_for_timeout(300)
    mon = page.evaluate("Array.from(document.querySelectorAll('#dropdown .item')).map(x=>x.textContent)")
    print('== gen month dropdown ==', json.dumps(mon, ensure_ascii=False))
    page.evaluate("closeDropdown()")

    # 劳务工考勤视图
    page.evaluate("showCell('labor','att')")
    page.wait_for_timeout(800)
    a = page.evaluate("""() => ({
        attendMode: attendMode, attendSel: attendSel, months: attendPayload.months,
        picker: (document.getElementById('btnAttPicker')||document.getElementById('btnPicker')||{}).textContent,
    })""")
    print('== labor att default ==', json.dumps(a, ensure_ascii=False))
    page.evaluate("toggleAttendDropdownShared()")
    page.wait_for_timeout(300)
    amon = page.evaluate("Array.from(document.querySelectorAll('#dropdown .item')).map(x=>x.textContent)")
    print('== labor month dropdown ==', json.dumps(amon, ensure_ascii=False))
    ok2 = page.evaluate("""() => { const it=Array.from(document.querySelectorAll('#dropdown .item')).find(x=>x.textContent.indexOf('2026年12月')>=0); if(!it) return false; it.click(); return true; }""")
    page.wait_for_timeout(600)
    a2 = page.evaluate("""() => ({
        attendSel: attendSel,
        cards: Array.from(document.querySelectorAll('.card')).map(c=>c.textContent.replace(/\\s+/g,' ').trim()).slice(0,5),
    })""")
    print('== labor month 2026-12 clicked ==', ok2, json.dumps(a2, ensure_ascii=False))

    b.close()
