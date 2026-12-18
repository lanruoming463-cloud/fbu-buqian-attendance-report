# -*- coding: utf-8 -*-
"""探查 12-16 三份源文件的日期分布。"""
import pandas as pd
from collections import Counter
import _inject_1025 as I25

FORMAL = r"D:/Documents/Desktop/AI做每月人力数据/T+1确认及时性/正式工/12月/正式工-考勤记录-12.16-及时性.xlsx"
LABOR  = r"D:/Documents/Desktop/AI做每月人力数据/T+1确认及时性/劳务工/12月/劳务工-考勤记录-12.16-及时性（不含洛杉矶19号仓）.xlsx"
LA19   = r"D:/Documents/Desktop/AI做每月人力数据/T+1确认及时性/劳务工/12月/劳务工-考勤记录-12.15-及时性（仅洛杉矶19号仓）.xlsx"

print("===== FORMAL raw =====")
df = pd.read_excel(FORMAL, sheet_name='考勤记录')
dd = pd.to_datetime(df['考勤日期'], errors='coerce')
print("all dates:", dict(sorted(Counter(dd.dt.strftime('%Y-%m-%d')).items())))
frecs, fu = I25.build_formal_recs(FORMAL)
print("build_formal_recs dates:", dict(sorted(Counter(r['date'] for r in frecs).items())))
print("untimely rows:", len(fu))

print("\n===== LABOR non-LA19 raw =====")
lrecs_all, lu_all = I25.read_labor_recs(LABOR, exclude_la19=True, read_only=True)
print("raw dates:", dict(sorted(Counter(r['date'] for r in lrecs_all).items())))
print("rows:", len(lrecs_all), "LA19 rows:", sum(1 for r in lrecs_all if r['wh']==I25.LA19_WH))

print("\n===== LA19 专用 =====")
arecs_all, au_all = I25.read_labor_recs(LA19, exclude_la19=False, read_only=False)
print("all wh:", dict(Counter(r['wh'] for r in arecs_all).most_common(5)))
la = [r for r in arecs_all if r['wh']==I25.LA19_WH]
print("LA19 dates:", dict(sorted(Counter(r['date'] for r in la).items())))
print("LA19 rows:", len(la), "unc:", sum(r['yqr']-r['sjqr'] for r in la), "ldk:", sum(r['ldk'] for r in la))
