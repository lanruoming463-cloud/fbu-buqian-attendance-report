# -*- coding: utf-8 -*-
"""探查 12-24 三份源文件日期分布 + 当前 HTML 基线 + 异常表状态。"""
import json, os, hashlib
from collections import Counter
import pandas as pd
import _inject_1025 as I25

WS = r"C:/Users/zt25337/WorkBuddy/2026-08-20-09-25-58"
FORMAL = r"D:/Documents/Desktop/AI做每月人力数据/T+1确认及时性/正式工/12月/正式工-考勤记录-12.24-及时性.xlsx"
LABOR  = r"D:/Documents/Desktop/AI做每月人力数据/T+1确认及时性/劳务工/12月/劳务工-考勤记录-12.24-及时性（不含洛杉矶19号仓）.xlsx"
LA19   = r"D:/Documents/Desktop/AI做每月人力数据/T+1确认及时性/劳务工/12月/劳务工-考勤记录-12.23-及时性（仅洛杉矶19号仓）.xlsx"

print("===== FORMAL 12.24 =====")
df = pd.read_excel(FORMAL, sheet_name='考勤记录')
dd = pd.to_datetime(df['考勤日期'], errors='coerce')
print("all dates:", dict(sorted(Counter(dd.dt.strftime('%Y-%m-%d')).items())))
frecs, fu = I25.build_formal_recs(FORMAL)
print("build dates:", dict(sorted(Counter(r['date'] for r in frecs).items())), "untimely rows:", len(fu))
print("fu date col idx5:", dict(sorted(Counter(str(x['row'][5])[:10] for x in fu).items())))
print("zt0021832 hits:", [(r['date'], r['normal'], r['abnormal'], r['untimely']) for r in frecs if r['gong']=='zt0021832'])

print("\n===== LABOR non-LA19 12.24 =====")
lrecs, lu = I25.read_labor_recs(LABOR, exclude_la19=True, read_only=True)
print("raw dates:", dict(sorted(Counter(r['date'] for r in lrecs).items())))
print("rows:", len(lrecs), "LA19 rows:", sum(1 for r in lrecs if r['wh']==I25.LA19_WH))
print("lu rows:", len(lu), "dates:", dict(sorted(Counter(str(x['row'][-1])[:10] for x in lu).items())))

print("\n===== LA19 专用 12.23 =====")
a, au = I25.read_labor_recs(LA19, exclude_la19=False, read_only=False)
la = [r for r in a if r['wh']==I25.LA19_WH]
print("LA19 dates:", dict(sorted(Counter(r['date'] for r in la).items())))
for d in sorted(set(r['date'] for r in la)):
    rs = [r for r in la if r['date']==d]
    print("  %s rows=%d unc=%d ldk=%d" % (d, len(rs), sum(r['yqr']-r['sjqr'] for r in rs), sum(r['ldk'] for r in rs)))
print("au rows:", len(au), "dates:", dict(sorted(Counter(str(x['row'][-1])[:10] for x in au).items())))

print("\n===== current HTML baseline =====")
html = open(WS + "/补签流程_补签统计.html", encoding='utf-8').read()
pre = "const formalAttPayload = "; i = html.find(pre); nl = html.find("\n", i)
fp = json.loads(html[i:nl][len(pre):].rstrip().rstrip(";"))
pre = "const attendPayload = "; i = html.find(pre); nl = html.find("\n", i)
ap = json.loads(html[i:nl][len(pre):].rstrip().rstrip(";"))
print("formal days tail:", fp['days'][-5:], "labor days tail:", ap['days'][-5:])
for d in ('2026-12-21','2026-12-22','2026-12-23'):
    print(" ", d, "labor:", ap['data'][d]['total'], "LA19 node:", [e for e in ap['data'][d]['warehouse'] if e.get('wh')==I25.LA19_WH])
print("months:", fp['months'], ap['months'])
print("HTML mtime:", __import__('time').strftime('%Y-%m-%d %H:%M:%S', __import__('time').localtime(os.path.getmtime(WS + "/补签流程_补签统计.html"))))
if os.path.exists(WS + "/_exc_state.json"):
    print("_exc_state:", open(WS + "/_exc_state.json", encoding='utf-8').read().strip())
if os.path.exists(WS + "/att_exceptions.json"):
    print("att_exceptions mtime:", __import__('time').strftime('%Y-%m-%d %H:%M:%S', __import__('time').localtime(os.path.getmtime(WS + "/att_exceptions.json"))))
    d = json.load(open(WS + "/att_exceptions.json", encoding='utf-8'))
    print("scraped_at:", d.get('scraped_at'))
    for k in ('formal','labor'):
        c = Counter((r.get('date'), r.get('action')) for r in d[k] if str(r.get('date','')) >= '2026-12-19')
        print(" ", k, dict(sorted(c.items())))
