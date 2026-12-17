# -*- coding: utf-8 -*-
"""核对 zt0023211 / 2026-12-08 整条剔除（分子分母都剔除）的 delta。
源文件: 正式工-考勤记录-12.8-及时性.xlsx
口径 = FORMAL_ATT_EXCLUDE_DATES 整条剔除: total/normal/abnormal/untimely 全减。
"""
import json
import _inject_1025 as I25

WS = r"C:\Users\zt25337\WorkBuddy\2026-08-20-09-25-58"
HTML = WS + r"\补签流程_补签统计.html"
SRC = r"D:\Documents\Desktop\AI做每月人力数据\T+1确认及时性\正式工\12月\正式工-考勤记录-12.8-及时性.xlsx"
D = '2026-12-08'
GONG = 'zt0023211'


def extract(html, name):
    pre = "const %s = " % name
    i = html.find(pre)
    if i < 0:
        pre = "var %s = " % name
        i = html.find(pre)
    nl = html.find("\n", i)
    return json.loads(html[i:nl][len(pre):].rstrip().rstrip(";"))


# 1. 源文件原始行
import pandas as pd
df = pd.read_excel(SRC, sheet_name='考勤记录')
df['_d'] = pd.to_datetime(df['考勤日期'], errors='coerce')
rows = df[(df['工号'].astype(str).str.strip() == GONG) &
          (df['_d'].dt.strftime('%Y-%m-%d') == D)]
print("=== 源文件原始行 (%s / %s): %d 行 ===" % (GONG, D, len(rows)))
for _, r in rows.iterrows():
    print("  三级=%s | 四级=%s | 五级(仓)=%s | 六级(组)=%s" % (
        r.get('三级部门'), r.get('四级部门'), r.get('五级部门'), r.get('六级部门')))
    print("  考勤状态=%s | 异常备注=%s | 首打卡=%s | 末打卡=%s | 星期=%s | 班次=%s" % (
        r.get('考勤状态'), r.get('异常备注'), r.get('首打卡'), r.get('末打卡'),
        r.get('星期'), r.get('当前班次')))

# 2. 真源判定后的 rec（按当前白名单/剔除规则）
recs, untimely_rows = I25.build_formal_recs(SRC)
hit = [r for r in recs if r['gong'] == GONG and r['date'] == D]
print("\n=== build_formal_recs 判定后命中: %d 条 ===" % len(hit))
for r in hit:
    print("  ", r)

# 3. HTML 12-08 日块现状
html = open(HTML, encoding='utf-8').read()
fp = extract(html, "formalAttPayload")
blk = fp['data'][D]
print("\n=== HTML 12-08 日块 total ===", blk['total'])
# 找对应 detail/warehouse/group
for r in hit:
    key_detail = [e for e in blk['detail'] if e.get('major') == r['major'] and e.get('region') == r['region']]
    key_wh = [e for e in blk['warehouse'] if e.get('major') == r['major'] and e.get('region') == r['region'] and e.get('wh') == r['wh']]
    key_grp = [e for e in blk['group'] if e.get('major') == r['major'] and e.get('region') == r['region'] and e.get('wh') == r['wh'] and e.get('group') == r['grp']]
    key_maj = [e for e in blk['major'] if e.get('name') == r['major']]
    print("\n  major(%s): %s" % (r['major'], key_maj))
    print("  detail(%s): %s" % (r['region'], key_detail))
    print("  warehouse(%s): %s" % (r['wh'], key_wh))
    print("  group(%s/%s): %s" % (r['wh'], r['grp'], key_grp))

# 4. empIndex / Top 是否有该人
print("\n=== empIndex 命中 ===")
for gk, rows2 in fp.get('empIndex', {}).items():
    m = [x for x in rows2 if str(x[1]).strip() == GONG and str(x[5])[:10] == D]
    if m:
        print("  ", gk, m)
print("=== topEmpIndex 命中 ===")
for gk, lst in fp.get('topEmpIndex', {}).items():
    for e in lst:
        if str(e.get('gong', '')).strip() == GONG:
            print("  ", gk, e)
print("=== topEmpIndexM 命中 ===")
for ym, by in fp.get('topEmpIndexM', {}).items():
    for gk, lst in by.items():
        for e in lst:
            if str(e.get('gong', '')).strip() == GONG:
                print("  ", ym, gk, e)
