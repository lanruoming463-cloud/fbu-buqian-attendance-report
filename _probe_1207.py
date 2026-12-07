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

    # 正式工考勤：默认按月=12月
    page.evaluate("showCell('formal','att')")
    page.wait_for_timeout(700)
    g = page.evaluate("""() => {
        const va=document.getElementById('viewGen');
        const cards=va?Array.from(va.querySelectorAll('.card')).map(c=>c.textContent.replace(/\\s+/g,' ').trim()).slice(0,4):[];
        return {sel:genSel, cards:cards};
    }""")
    print('formal month 12:', json.dumps(g, ensure_ascii=False))
    # 按天12-3
    page.evaluate("toggleGenDropdownShared()")
    page.wait_for_timeout(250)
    ok = page.evaluate("""() => { const it=Array.from(document.querySelectorAll('#dropdown .item')).find(x=>x.textContent.indexOf('12月3日')>=0); if(!it) return false; it.click(); return true; }""")
    page.wait_for_timeout(500)
    g2 = page.evaluate("""() => {
        const va=document.getElementById('viewGen');
        const cards=va?Array.from(va.querySelectorAll('.card')).map(c=>c.textContent.replace(/\\s+/g,' ').trim()).slice(0,4):[];
        return {day:genDayStart, cards:cards};
    }""")
    print('formal day 12-3 clicked:', ok, json.dumps(g2, ensure_ascii=False))

    # 劳务工考勤：月=12月
    page.evaluate("closeDropdown(); showCell('labor','att')")
    page.wait_for_timeout(700)
    a = page.evaluate("""() => {
        const va=document.getElementById('viewAttend');
        const cards=va?Array.from(va.querySelectorAll('.card')).map(c=>c.textContent.replace(/\\s+/g,' ').trim()).slice(0,4):[];
        return {sel:attendSel, cards:cards};
    }""")
    print('labor month 12:', json.dumps(a, ensure_ascii=False))
    # 12-02 日（LA19并入后）
    page.evaluate("attendMode='day'; attendDayStart=attendDayEnd='2026-12-02'; renderAttend()")
    page.wait_for_timeout(500)
    a2 = page.evaluate("""() => {
        const va=document.getElementById('viewAttend');
        const cards=va?Array.from(va.querySelectorAll('.card')).map(c=>c.textContent.replace(/\\s+/g,' ').trim()).slice(0,4):[];
        return {day:attendDayStart, cards:cards};
    }""")
    print('labor day 12-2 (LA19 merged):', json.dumps(a2, ensure_ascii=False))
    # 12-03 日
    page.evaluate("attendDayStart=attendDayEnd='2026-12-03'; renderAttend()")
    page.wait_for_timeout(500)
    a3 = page.evaluate("""() => {
        const va=document.getElementById('viewAttend');
        const cards=va?Array.from(va.querySelectorAll('.card')).map(c=>c.textContent.replace(/\\s+/g,' ').trim()).slice(0,4):[];
        return {day:attendDayStart, cards:cards};
    }""")
    print('labor day 12-3:', json.dumps(a3, ensure_ascii=False))
    # 12月Top榜
    page.evaluate("attendMode='month'; attendSel='2026-12'; renderAttend()")
    page.wait_for_timeout(500)
    top = page.evaluate("""() => Array.from(document.querySelectorAll('#attTopBody tr')).slice(0,3).map(tr=>tr.textContent.replace(/\\s+/g,' ').trim())""")
    print('labor 12 Top:', json.dumps(top, ensure_ascii=False))
    b.close()
