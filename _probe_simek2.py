# -*- coding: utf-8 -*-
"""分析 zt0021912（Šimek David）在当前 HTML payload 中的分布，为整月整条剔除做准备。"""
import json, glob
import pandas as pd
import _inject_1025 as I25
from collections import defaultdict

WS = r"C:/Users/zt25337/WorkBuddy/2026-08-20-09-25-58"
GONG = 'zt0021912'
SRC_DIR = r"D:/Documents/Desktop/AI做每月人力数据/T+1确认及时性/正式工/12月"

# 1. 源文件：按 date 汇总该人 12 月贡献（build_formal_recs 会应用白名单/剔除规则）
recs_by_date = {}
for f in sorted(glob.glob(SRC_DIR + "/正式工-考勤记录-12*.xlsx")):
    recs, _ = I25.build_formal_recs(f)
    for r in recs:
        if r['gong'] == GONG and r['date'].startswith('2026-12'):
            recs_by_date[r['date']] = r
print("=== 源文件 build_formal_recs: zt0021912 12月记录（按日去重）===")
tot = defaultdict(int)
for d in sorted(recs_by_date):
    r = recs_by_date[d]
    print("  %s  major=%s region=%s wh=%s grp=%s | total=%d normal=%d abn=%d unt=%d" % (
        d, r['major'], r['region'], r['wh'], r['grp'], r['total'], r['normal'], r['abnormal'], r['untimely']))
    for k in ('total','normal','abnormal','untimely'):
        tot[k] += r[k]
print("  合计:", dict(tot), "(12月天数:", len(recs_by_date), ")")

# 2. HTML payload：empIndex 命中
html = open(WS + "/补签流程_补签统计.html", encoding='utf-8').read()
pre = "const formalAttPayload = "
i = html.find(pre); nl = html.find("\n", i)
fp = json.loads(html[i:nl][len(pre):].rstrip().rstrip(";"))
print("\n=== empIndex 命中 zt0021912 ===")
emp_hits = []
for gk, rows in fp.get('empIndex', {}).items():
    m = [r for r in rows if str(r[1]).strip() == GONG]
    if m:
        emp_hits.append((gk, m))
        print("  ", gk, m)
print("  命中行数:", sum(len(m) for _, m in emp_hits))

print("\n=== Top 榜命中 ===")
for tk in ('topEmpIndex',):
    for gk, lst in fp.get(tk, {}).items():
        for e in lst:
            if str(e.get('gong','')).strip() == GONG:
                print("  ", tk, gk, e)
for ym, by in fp.get('topEmpIndexM', {}).items():
    for gk, lst in by.items():
        for e in lst:
            if str(e.get('gong','')).strip() == GONG:
                print("  ", 'topEmpIndexM', ym, gk, e)

# 3. 各日块 total 现状（12月）
print("\n=== 12月日块 total（前后对照基准）===")
dec_days = [d for d in fp['days'] if d.startswith('2026-12')]
for d in dec_days:
    b = fp['data'][d]['total']
    print("  %s total=%d abn=%d unt=%d timely=%d" % (d, b['total'], b['abnormal'], b['untimely'], b['timely']))
