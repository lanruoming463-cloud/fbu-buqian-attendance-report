# -*- coding: utf-8 -*-
"""定位 Šimek David（捷克区，zt00219…）12 月所有正式工记录。"""
import glob, json
import pandas as pd
import _inject_1025 as I25

WS = r"C:/Users/zt25337/WorkBuddy/2026-08-20-09-25-58"
SRC_DIR = r"D:/Documents/Desktop/AI做每月人力数据/T+1确认及时性/正式工/12月"

# 1. 从源文件扫描
files = sorted(glob.glob(SRC_DIR + "/正式工-考勤记录-12*.xlsx"))
print("source files:", len(files))
found = []
for f in files:
    df = pd.read_excel(f, sheet_name='考勤记录')
    mask = df['姓名'].astype(str).str.contains('imek|David', case=False, na=False) | \
           df['工号'].astype(str).str.startswith('zt00219')
    sub = df[mask]
    for _, r in sub.iterrows():
        d = pd.to_datetime(r['考勤日期'], errors='coerce')
        found.append((f.split('/')[-1], str(r['姓名']), str(r['工号']),
                      d.strftime('%Y-%m-%d') if pd.notna(d) else '?',
                      str(r.get('四级部门')), str(r.get('五级部门')), str(r.get('六级部门')),
                      str(r.get('考勤状态')), str(r.get('异常备注')), str(r.get('首打卡')), str(r.get('末打卡'))))

print("\n=== 源文件命中 (Šimek David 或 zt00219*) ===")
for x in found:
    print("  ", x)

# 2. 从 HTML payload empIndex 找
html = open(WS + "/补签流程_补签统计.html", encoding='utf-8').read()
pre = "const formalAttPayload = "
i = html.find(pre); nl = html.find("\n", i)
fp = json.loads(html[i:nl][len(pre):].rstrip().rstrip(";"))
print("\n=== empIndex 命中 (imek / David / zt00219) ===")
for gk, rows in fp.get('empIndex', {}).items():
    for r in rows:
        s = ' '.join(str(x) for x in r)
        if 'imek' in s or 'David' in s or 'zt00219' in s:
            print("  ", gk, r)
# Top 榜
print("\n=== topEmpIndex / topEmpIndexM 命中 ===")
for tk in ('topEmpIndex',):
    for gk, lst in fp.get(tk, {}).items():
        for e in lst:
            s = json.dumps(e, ensure_ascii=False)
            if 'imek' in s or 'David' in s or 'zt00219' in s:
                print("  ", tk, gk, e)
for ym, by in fp.get('topEmpIndexM', {}).items():
    for gk, lst in by.items():
        for e in lst:
            s = json.dumps(e, ensure_ascii=False)
            if 'imek' in s or 'David' in s or 'zt00219' in s:
                print("  ", tk, ym, gk, e)
