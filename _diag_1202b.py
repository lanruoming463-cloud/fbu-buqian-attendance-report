# -*- coding: utf-8 -*-
"""诊断 (2026-12-02 第二批): 11.28-11.30 三份源文件 + 当前 HTML 基线 + LI KUN 白名单生效检查。"""
import os, json
import _inject_1025 as I25

WS = r"C:\Users\zt25337\WorkBuddy\2026-08-20-09-25-58"
HTML = WS + r"\补签流程_补签统计.html"
FORMAL = r"D:\Documents\Desktop\AI做每月人力数据\T+1确认及时性\正式工\11月\正式工-考勤记录-11.28-11.30-及时性.xlsx"
LA19   = r"D:\Documents\Desktop\AI做每月人力数据\T+1确认及时性\劳务工\11月\劳务工-考勤记录-11.27-及时性（仅洛杉矶19号仓）.xlsx"
LABOR  = r"D:\Documents\Desktop\AI做每月人力数据\T+1确认及时性\劳务工\11月\劳务工-考勤记录-11.28-11.30及时性（不含洛杉矶19号仓）.xlsx"

def extract(html, name):
    pre = "const %s = " % name; i = html.find(pre)
    if i < 0: pre = "var %s = " % name; i = html.find(pre)
    nl = html.find("\n", i)
    return json.loads(html[i:nl][len(pre):].rstrip().rstrip(";"))

html = open(HTML, encoding='utf-8').read()
fp = extract(html, 'formalAttPayload'); ap = extract(html, 'attendPayload')
print("HTML size:", os.path.getsize(HTML))
print("FORMAL days 末尾5:", fp['days'][-5:])
print("FORMAL 11月月块:", fp['data']['2026-11']['total'])
print("ATTEND days 末尾5:", ap['days'][-5:])
for label, path in [('正式工11.28-11.30', FORMAL), ('LA19 11.27', LA19), ('非LA19 11.28-11.30', LABOR)]:
    print(label, "exists:", os.path.exists(path), "size:", os.path.getsize(path) if os.path.exists(path) else 0)

fr, fu = I25.build_formal_recs(FORMAL)
print("\n正式工 行数:", len(fr), "未及时:", sum(r['untimely'] for r in fr), "日期:", sorted(set(r['date'] for r in fr)))
print("  已在payload的日:", [d for d in sorted(set(r['date'] for r in fr)) if d in fp['data']])
hit = [r for r in fr if r['gong'] == 'zt0022434' and r['date'] == '2026-11-30']
print("  LI KUN/11-30 读源结果:", [(r['wh'], r['grp'], r['normal'], r['abnormal'], r['untimely']) for r in hit])
saved = set(I25.FORMAL_ATT_DATE_WHITELIST)
I25.FORMAL_ATT_DATE_WHITELIST = saved - {('zt0022434', '2026-11-30')}
raw, _ = I25.build_formal_recs(FORMAL)
I25.FORMAL_ATT_DATE_WHITELIST = saved
hit_raw = [r for r in raw if r['gong'] == 'zt0022434' and r['date'] == '2026-11-30']
print("  LI KUN/11-30 未加白名单时:", [(r['wh'], r['grp'], r['normal'], r['abnormal'], r['untimely']) for r in hit_raw])

la, lu = I25.read_labor_recs(LA19, exclude_la19=False, read_only=False)
la = [r for r in la if r['wh'] == I25.LA19_WH]
print("\nLA19 行数:", len(la), "未确认:", sum(r['yqr'] - r['sjqr'] for r in la), "ldk:", sum(r['ldk'] for r in la),
      "日期:", sorted(set(r['date'] for r in la)),
      "已在payload?", [(d, d in ap['data']) for d in sorted(set(r['date'] for r in la))])
lr, lunc = I25.read_labor_recs(LABOR, exclude_la19=True, read_only=True)
print("\n非LA19 行数:", len(lr), "未确认:", sum(r['yqr'] - r['sjqr'] for r in lr), "ldk:", sum(r['ldk'] for r in lr),
      "日期:", sorted(set(r['date'] for r in lr)), "LA19行(应0):", sum(1 for r in lr if r['wh'] == I25.LA19_WH))
