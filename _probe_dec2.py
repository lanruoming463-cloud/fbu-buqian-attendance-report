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

    page.evaluate("showCell('labor','att')")
    page.wait_for_timeout(800)
    # 劳务工考勤视图的卡片在 #attendCards（或类似容器）内；先找劳务工考勤卡片容器
    r = page.evaluate("""() => {
        // 找 viewAttend 内的卡片
        const va = document.getElementById('viewAttend');
        const cards = va ? Array.from(va.querySelectorAll('.card')).map(c=>c.textContent.replace(/\\s+/g,' ').trim()) : [];
        return {cards: cards.slice(0,5), attendSel: attendSel};
    }""")
    print('== labor att (month=2026-12 default) ==', json.dumps(r, ensure_ascii=False))
    # 12月聚合应为 yqr 4707+7417=12124, sjqr 4586+6764=11350, unc 121+653=774
    # 切回11月对比
    page.evaluate("attendSel='2026-11'; renderAttend()")
    page.wait_for_timeout(500)
    r11 = page.evaluate("""() => {
        const va = document.getElementById('viewAttend');
        const cards = va ? Array.from(va.querySelectorAll('.card')).map(c=>c.textContent.replace(/\\s+/g,' ').trim()) : [];
        return cards.slice(0,5);
    }""")
    print('== labor att month=2026-11 ==', json.dumps(r11, ensure_ascii=False))
    # 12月Top榜（月榜）
    page.evaluate("attendSel='2026-12'; renderAttend()")
    page.wait_for_timeout(500)
    top = page.evaluate("""() => {
        const cap = document.getElementById('attTopCap') || {};
        const rows = Array.from(document.querySelectorAll('#attTopBody tr')).slice(0,6).map(tr=>tr.textContent.replace(/\\s+/g,' ').trim());
        return {cap: cap.textContent || '', rows: rows};
    }""")
    print('== labor 12月Top榜 ==', json.dumps(top, ensure_ascii=False))
    b.close()
