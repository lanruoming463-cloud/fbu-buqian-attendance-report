# -*- coding: utf-8 -*-
"""探查 zt0021832 GAO HE 在 12-19~12-21 源文件及当前 HTML 中的记录。"""
import json
from collections import Counter
import pandas as pd
import _inject_1025 as I25

WS = r"C:/Users/zt25337/WorkBuddy/2026-08-20-09-25-58"
GONG = 'zt0021832'
FORMAL = r"D:/Documents/Desktop/AI做每月人力数据/T+1确认及时性/正式工/12月/正式工-考勤记录-12.19-12.21-及时性.xlsx"

df = pd.read_excel(FORMAL, sheet_name='考勤记录')
print("columns:", list(df.columns)[:20])
sub = df[df.astype(str).apply(lambda c: c.str.contains(GONG, case=False, na=False)).any(axis=1)]
print("raw rows matching:", len(sub))
print(sub.to_string(max_cols=20))

frecs, fu = I25.build_formal_recs(FORMAL)
hits = [r for r in frecs if r['gong'] == GONG]
print("\nbuild hits:", len(hits))
for r in hits:
    print(" ", r)
print("fu hits:", [x for x in fu if GONG in str(x['row'])])

html = open(WS + "/补签流程_补签统计.html", encoding='utf-8').read()
pre = "const formalAttPayload = "; i = html.find(pre); nl = html.find("\n", i)
fp = json.loads(html[i:nl][len(pre):].rstrip().rstrip(";"))
print("\n=== HTML payload ===")
print("days tail:", fp['days'][-5:])
for d in fp['days']:
    if d < '2026-12-01': continue
    rows = [r for rows in fp['empIndex'].values() for r in rows if r[1] == GONG and r[5] == d]
    if rows:
        print(" empIndex", d, rows)
for d in sorted(fp['data'].keys()):
    if not d.startswith('2026-12'): continue
    blk = fp['data'][d]
    for e in blk.get('detail', []):
        if e.get('region') == '意大利区':
            print(" detail", d, e)
            break
