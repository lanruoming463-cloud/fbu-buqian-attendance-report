# -*- coding: utf-8 -*-
"""诊断 (2026-11-30): 三份源文件统计 + 温哥华2/3仓 11-23/24/25 正式工异常分布。"""
import os, json
import _inject_1025 as I25
from collections import Counter, defaultdict

WS = r"C:\Users\zt25337\WorkBuddy\2026-08-20-09-25-58"
HTML = WS + r"\补签流程_补签统计.html"
FORMAL = r"D:\Documents\Desktop\AI做每月人力数据\T+1确认及时性\正式工\11月\正式工-考勤记录-11.26-及时性.xlsx"
LA19   = r"D:\Documents\Desktop\AI做每月人力数据\T+1确认及时性\劳务工\11月\劳务工-考勤记录-11.25-及时性（仅洛杉矶19号仓）.xlsx"
LABOR  = r"D:\Documents\Desktop\AI做每月人力数据\T+1确认及时性\劳务工\11月\劳务工-考勤记录-11.26-及时性（不含洛杉矶19号仓）.xlsx"

def extract(html, name):
    pre = "const %s = " % name; i = html.find(pre)
    if i < 0: pre = "var %s = " % name; i = html.find(pre)
    nl = html.find("\n", i)
    return json.loads(html[i:nl][len(pre):].rstrip().rstrip(";"))

html = open(HTML, encoding='utf-8').read()
fp = extract(html, 'formalAttPayload'); ap = extract(html, 'attendPayload')
print("HTML size:", os.path.getsize(HTML))
print("FORMAL days 末尾6:", fp['days'][-6:])
print("FORMAL 11月月块:", fp['data']['2026-11']['total'])
print("ATTEND days 末尾6:", ap['days'][-6:])
print()
for label, path in [('正式工11.26', FORMAL), ('LA19 11.25', LA19), ('非LA19 11.26', LABOR)]:
    print(label, "exists:", os.path.exists(path), "size:", os.path.getsize(path) if os.path.exists(path) else 0)

fr, fu = I25.build_formal_recs(FORMAL)
print("\n正式工 行数:", len(fr), "未及时:", sum(r['untimely'] for r in fr), "日期:", sorted(set(r['date'] for r in fr)))
la, lu = I25.read_labor_recs(LA19, exclude_la19=False, read_only=False)
la = [r for r in la if r['wh'] == I25.LA19_WH]
print("\nLA19 行数:", len(la), "未确认:", sum(r['yqr'] - r['sjqr'] for r in la), "ldk:", sum(r['ldk'] for r in la),
      "日期:", sorted(set(r['date'] for r in la)), "已在payload?", [(d, d in ap['data']) for d in sorted(set(r['date'] for r in la))])
lr, lunc = I25.read_labor_recs(LABOR, exclude_la19=True, read_only=True)
print("\n非LA19 行数:", len(lr), "未确认:", sum(r['yqr'] - r['sjqr'] for r in lr), "ldk:", sum(r['ldk'] for r in lr),
      "日期:", sorted(set(r['date'] for r in lr)), "LA19行(应0):", sum(1 for r in lr if r['wh'] == I25.LA19_WH))

# ========== 温哥华2号仓/3号仓 11-23/24/25 正式工异常明细 ==========
DATES = ('2026-11-23','2026-11-24','2026-11-25')
WHS = ('温哥华2号仓','温哥华3号仓')
print("\n========== 温哥华2/3仓 11-23/24/25 正式工 empIndex 异常明细 ==========")
tot = Counter()
gk_detail = defaultdict(list)
for gk, rows in fp['empIndex'].items():
    for r in rows:
        if str(r[5])[:10] in DATES and any(w in gk for w in WHS):
            d = str(r[5])[:10]; wh = gk.split('|')[2]
            tot[(wh,d)] += 1
            gk_detail[(wh,d,gk)].append((r[0],r[1],r[11] if len(r)>11 else ''))
for (wh,d),n in sorted(tot.items()):
    print(f"  {wh} {d}: {n} 条异常明细")
print("  合计:", sum(tot.values()))
print("\n  按(仓,日期,组)分组:")
for (wh,d,gk),rows in sorted(gk_detail.items()):
    print(f"    {wh} {d} [{gk}] : {len(rows)}条")
    for nm,gong,reason in rows[:3]: print(f"       {gong} {nm} {reason}")

print("\n========== 各日日块中温哥华2/3仓节点（major/detail/warehouse/group）==========")
for d in DATES:
    b = fp['data'][d]
    print(f"\n  --- {d} total: {b['total']} ---")
    for lvl in ('major','detail','warehouse','group'):
        hits=[e for e in b.get(lvl,[]) if any(w in str(e) for w in WHS)]
        if hits:
            print(f"    {lvl}:")
            for e in hits: print("      ",json.dumps(e,ensure_ascii=False))

print("\n========== 温哥华2/3仓人员是否进Top榜 ==========")
vg = set()
for gk, rows in fp['empIndex'].items():
    if any(w in gk for w in WHS):
        for r in rows:
            if str(r[5])[:10] in DATES: vg.add(str(r[1]).strip())
print("  涉及工号数:", len(vg))
for tk in ('topEmpIndex',):
    for gk,lst in fp.get(tk,{}).items():
        hit=[e for e in lst if str(e.get('gong','')).strip() in vg]
        if hit: print("   ",tk,gk,json.dumps(hit,ensure_ascii=False))
for gk,lst in fp.get('topEmpIndexM',{}).get('2026-11',{}).items():
    hit=[e for e in lst if str(e.get('gong','')).strip() in vg]
    if hit: print("    topEmpIndexM/2026-11",gk,json.dumps(hit,ensure_ascii=False))
