# -*- coding: utf-8 -*-
"""探查 12-17 相关源文件的日期分布。"""
import pandas as pd
from collections import Counter
import _inject_1025 as I25

FORMAL = r"D:/Documents/Desktop/AI做每月人力数据/T+1确认及时性/正式工/12月/正式工-考勤记录-12.17-及时性.xlsx"
LABOR  = r"D:/Documents/Desktop/AI做每月人力数据/T+1确认及时性/劳务工/12月/劳务工-考勤记录-12.17-及时性（不含洛杉矶19号仓）.xlsx"
LABOR16 = r"D:/Documents/Desktop/AI做每月人力数据/T+1确认及时性/劳务工/12月/劳务工-考勤记录-12.16-及时性（不含洛杉矶19号仓）.xlsx"
LA19   = r"D:/Documents/Desktop/AI做每月人力数据/T+1确认及时性/劳务工/12月/劳务工-考勤记录-12.16-及时性（仅洛杉矶19号仓）.xlsx"

print("===== FORMAL 12.17 =====")
df = pd.read_excel(FORMAL, sheet_name='考勤记录')
dd = pd.to_datetime(df['考勤日期'], errors='coerce')
print("all dates:", dict(sorted(Counter(dd.dt.strftime('%Y-%m-%d')).items())))
frecs, fu = I25.build_formal_recs(FORMAL)
print("build dates:", dict(sorted(Counter(r['date'] for r in frecs).items())), "untimely rows:", len(fu))

print("\n===== LABOR non-LA19 12.17 =====")
lrecs, lu = I25.read_labor_recs(LABOR, exclude_la19=True, read_only=True)
print("raw dates:", dict(sorted(Counter(r['date'] for r in lrecs).items())))
print("rows:", len(lrecs), "LA19 rows:", sum(1 for r in lrecs if r['wh']==I25.LA19_WH))

print("\n===== LABOR non-LA19 12.16 (上批已注入, 核对是否重复) =====")
l16, _ = I25.read_labor_recs(LABOR16, exclude_la19=True, read_only=True)
print("raw dates:", dict(sorted(Counter(r['date'] for r in l16).items())))

print("\n===== LA19 专用 12.16 =====")
a, au = I25.read_labor_recs(LA19, exclude_la19=False, read_only=False)
la = [r for r in a if r['wh']==I25.LA19_WH]
print("all wh:", dict(Counter(r['wh'] for r in a).most_common(5)))
print("LA19 dates:", dict(sorted(Counter(r['date'] for r in la).items())))
print("LA19 rows:", len(la), "unc:", sum(r['yqr']-r['sjqr'] for r in la), "ldk:", sum(r['ldk'] for r in la))
