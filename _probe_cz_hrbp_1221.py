# -*- coding: utf-8 -*-
"""探查 12-21 捷克区HRBP部 正式工考勤异常明细。"""
import json
import pandas as pd
import _inject_1025 as I25

WS = r"C:/Users/zt25337/WorkBuddy/2026-08-20-09-25-58"
SRC = r"D:/Documents/Desktop/AI做每月人力数据/T+1确认及时性/正式工/12月/正式工-考勤记录-12.19-12.21-及时性.xlsx"
D = '2026-12-21'

df = pd.read_excel(SRC, sheet_name='考勤记录')
dd = pd.to_datetime(df['考勤日期'], errors='coerce').dt.strftime('%Y-%m-%d')
sub = df[(dd == D) & (df['四级部门'].astype(str) == '捷克区HRBP部')]
print("raw rows 捷克区HRBP部 12-21:", len(sub))
print(sub[['姓名','工号','四级部门','五级部门','六级部门','考勤状态','异常备注','备注','补签状态']].to_string())

recs, fu = I25.build_formal_recs(SRC)
hits = [r for r in recs if r['date'] == D and r['region'] == '捷克区HRBP部']
print("\nbuild recs 捷克区HRBP部 12-21:", len(hits))
from collections import Counter
print("by wh/grp:", Counter((r['wh'], r['grp']) for r in hits))
print("abn/untimely:", sum(r['abnormal'] for r in hits), sum(r['untimely'] for r in hits))
print("abnormal rows:", [r for r in hits if r['abnormal'] or r['untimely']])
print("fu hits:", [x for x in fu if x['gk'].startswith('欧洲区|捷克区HRBP部|') and str(x['row'][5])[:10] == D])

html = open(WS + "/补签流程_补签统计.html", encoding='utf-8').read()
pre = "const formalAttPayload = "; i = html.find(pre); nl = html.find("\n", i)
fp = json.loads(html[i:nl][len(pre):].rstrip().rstrip(";"))
blk = fp['data'][D]
print("\n=== HTML 12-21 ===")
print("total:", blk['total'])
print("detail 捷克区HRBP部:", [e for e in blk['detail'] if e['region'] == '捷克区HRBP部'])
print("warehouse 捷克区HRBP部:", [e for e in blk['warehouse'] if e['region'] == '捷克区HRBP部'])
print("group 捷克区HRBP部:", [e for e in blk['group'] if e['region'] == '捷克区HRBP部'])
