import os
import pandas as pd
import numpy as np
import json
import re
from datetime import datetime, time as dt_time

SRCS = [r"D:/Documents/Downloads/补签流程-6月.xlsx", r"D:/Documents/Downloads/补签流程-7月.xlsx",
        r"D:/Documents/Downloads/补签流程-8月-正式工.xlsx", r"D:/Documents/Downloads/补签流程-9月-正式工.xlsx"]
ROSTER = r"D:/Documents/Downloads/花名册 - 2026-08-24T185145.634.xlsx"
OUT_XLSX = r"C:/Users/zt25337/WorkBuddy/2026-08-20-09-25-58/补签流程_补签统计.xlsx"
OUT_HTML = r"C:/Users/zt25337/WorkBuddy/2026-08-20-09-25-58/补签流程_补签统计.html"

KEEP = ['已完成', '审批中']
WEEKDAYS = ['周日', '周一', '周二', '周三', '周四', '周五', '周六']

# 架构排序（用户指定）：大区顺序 + 各区域顺序
MAJOR_ORDER = ['美洲区', '欧洲区', '亚太区', 'FBU HRBP Dept.']
REGION_ORDER = {
    '美洲区': ['新泽西区', '加州区', '亚特兰大区', '芝加哥区', '萨凡纳区', '达拉斯区', '迈阿密区',
             '休斯顿区', '西雅图区', '诺福克区', '印第安纳区', '加拿大区', '墨西哥区',
             '美洲区行政部', '美洲区交付管理部'],
    '欧洲区': ['英国区', '德国区', '捷克区', '法国区', '波兰区', '西班牙区', '意大利区',
             '欧洲区行政部', '欧洲区交付管理部'],
    '亚太区': ['澳洲区', '日本区', '韩国区'],
    'FBU HRBP Dept.': ['新泽西区HRBP部', '加州区HRBP部', '亚特兰大区HRBP部', '芝加哥区HRBP部',
                     '萨凡纳区HRBP部', '达拉斯区HRBP部', '迈阿密区HRBP部', '休斯顿区HRBP部',
                     '西雅图区HRBP部', '诺福克区HRBP部', '印第安纳区HRBP部', '加拿大区HRBP部',
                     '墨西哥区HRBP部', '美洲支持HRBP组',
                     '英国区HRBP部', '德国区HRBP部', '捷克区HRBP部', '法国区HRBP部',
                     '波兰区HRBP部', '西班牙区HRBP部', '意大利区HRBP部',
                     '澳洲区HRBP部', '日本区HRBP部', '韩国区HRBP部'],
}
MAJOR_IDX = {m: i for i, m in enumerate(MAJOR_ORDER)}
def region_idx(major, region, major_order=MAJOR_ORDER, region_order=REGION_ORDER):
    lst = region_order.get(major, [])
    return lst.index(region) if region in lst else len(lst)

def wh_num(name):
    """从仓/组名称（如 '新泽西10号仓'、'美东5号仓'、'部门直属'）提取内嵌数字用于自然排序。
    有数字则取第一个整数；无数字（如部门直属）返回极大值以排末尾。"""
    m = re.search(r'(\d+)', str(name))
    return int(m.group(1)) if m else 10**9

def agg_period(df, major_order=MAJOR_ORDER, region_order=REGION_ORDER):
    MAJOR_IDX_L = {m: i for i, m in enumerate(major_order)}
    total = len(df)
    done = int((df['审批状态'] == '已完成').sum())
    ing = int((df['审批状态'] == '审批中').sum())
    major = df.groupby('三级部门')['审批状态'].value_counts().unstack(fill_value=0)
    for s in KEEP:
        if s not in major.columns:
            major[s] = 0
    major['total'] = major['已完成'] + major['审批中']
    major = major.reset_index()
    major['__o'] = major['三级部门'].map(MAJOR_IDX_L).fillna(len(major_order)).astype(int)
    major = major.sort_values(['__o', 'total'], ascending=[True, False]).drop(columns='__o').reset_index(drop=True)
    major['pct'] = (major['total'] / total * 100).round(1) if total else 0.0
    major_map = major.set_index('三级部门')['total'].to_dict()

    det = df.groupby(['三级部门', '四级部门', '审批状态']).size().unstack(fill_value=0)
    for s in KEEP:
        if s not in det.columns:
            det[s] = 0
    det['total'] = det['已完成'] + det['审批中']
    det = det.reset_index()
    det['pctMajor'] = (det['total'] / det['三级部门'].map(major_map) * 100).round(1)
    det['__mo'] = det['三级部门'].map(MAJOR_IDX_L).fillna(len(major_order)).astype(int)
    det['__ro'] = [region_idx(m, r, major_order, region_order) for m, r in zip(det['三级部门'], det['四级部门'])]
    det = det.sort_values(['__mo', '__ro']).drop(columns=['__mo', '__ro']).reset_index(drop=True)

    # 仓维度（五级部门）：空值统一归为“部门直属”；第三版块不展示 HRBP 数据
    wdf = df[df['三级部门'] != 'FBU HRBP Dept.'].copy()
    wdf['五级部门'] = wdf['五级部门'].fillna('部门直属')
    wh = wdf.groupby(['三级部门', '四级部门', '五级部门', '审批状态']).size().unstack(fill_value=0)
    for s in KEEP:
        if s not in wh.columns:
            wh[s] = 0
    wh['total'] = wh['已完成'] + wh['审批中']
    wh = wh.reset_index()
    region_full_tot = df.groupby(['三级部门', '四级部门']).size().rename('region_full')
    wh = wh.merge(region_full_tot.reset_index(), on=['三级部门', '四级部门'], how='left')
    wh['pctRegion'] = (wh['total'] / wh['region_full'] * 100).round(1)
    wh['__mo'] = wh['三级部门'].map(MAJOR_IDX_L).fillna(len(major_order)).astype(int)
    wh['__ro'] = [region_idx(m, r, major_order, region_order) for m, r in zip(wh['三级部门'], wh['四级部门'])]
    wh['__wn'] = wh['五级部门'].map(wh_num)
    wh = wh.sort_values(['__mo', '__ro', '__wn', 'total'], ascending=[True, True, True, False]).drop(columns=['__mo', '__ro', '__wn', 'region_full']).reset_index(drop=True)
    warehouse = wh.rename(columns={'三级部门': 'major', '四级部门': 'region', '五级部门': 'wh'}).to_dict('records')

    # 组维度（六级部门）：空值统一归为“部门直属”；第四版块不展示 HRBP 数据
    gdf = df[df['三级部门'] != 'FBU HRBP Dept.'].copy()
    gdf['六级部门'] = gdf['六级部门'].fillna('部门直属')
    grp = gdf.groupby(['三级部门', '四级部门', '五级部门', '六级部门', '审批状态']).size().unstack(fill_value=0)
    for s in KEEP:
        if s not in grp.columns:
            grp[s] = 0
    grp['total'] = grp['已完成'] + grp['审批中']
    grp = grp.reset_index()
    wh_full = gdf.groupby(['三级部门', '四级部门', '五级部门']).size().rename('wh_full')
    grp = grp.merge(wh_full.reset_index(), on=['三级部门', '四级部门', '五级部门'], how='left')
    grp['pctWh'] = (grp['total'] / grp['wh_full'] * 100).round(1)
    grp['__mo'] = grp['三级部门'].map(MAJOR_IDX_L).fillna(len(major_order)).astype(int)
    grp['__ro'] = [region_idx(m, r, major_order, region_order) for m, r in zip(grp['三级部门'], grp['四级部门'])]
    grp = grp.sort_values(['__mo', '__ro', '五级部门', 'total'], ascending=[True, True, True, False]).drop(columns=['__mo', '__ro', 'wh_full']).reset_index(drop=True)
    groupp = grp.rename(columns={'三级部门': 'major', '四级部门': 'region', '五级部门': 'wh', '六级部门': 'group'}).to_dict('records')

    return {
        'total': total, 'done': done, 'ing': ing,
        'major': major.rename(columns={'三级部门': 'name'}).to_dict('records'),
        'detail': det.rename(columns={'三级部门': 'major', '四级部门': 'region'}).to_dict('records'),
        'warehouse': warehouse,
        'group': groupp
    }

def agg_period_labor(df, major_order=MAJOR_ORDER, region_order=REGION_ORDER):
    """劳务工专用聚合（求和口径）。

    补签合计 = Σ应补签数
    已完成   = Σ已补签数（实际补签数）
    未完成   = 补签合计 − 已完成 = Σ应补签数 − Σ实际补签数
    输出结构与 agg_period 完全一致（保留 '已完成'/'审批中'/'total' 键），
    供 JS aggRange 直接复用，无需改动前端聚合逻辑。
    """
    MAJOR_IDX_L = {m: i for i, m in enumerate(major_order)}
    def _spct(num, den):
        return round(num / den * 100, 1) if den else 0.0
    total = float(df['应补签数'].sum())
    done = float(df['实际补签数'].sum())
    ing = total - done

    # major
    g = df.groupby('三级部门').agg(ybq=('应补签数', 'sum'), ybj=('实际补签数', 'sum'))
    g['已完成'] = g['ybj']; g['审批中'] = g['ybq'] - g['ybj']; g['total'] = g['ybq']
    g = g.reset_index()
    g['__o'] = g['三级部门'].map(MAJOR_IDX_L).fillna(len(major_order)).astype(int)
    g = g.sort_values(['__o', 'total'], ascending=[True, False]).drop(columns='__o').reset_index(drop=True)
    g['pct'] = g.apply(lambda r: _spct(r['total'], total), axis=1)
    major_map = g.set_index('三级部门')['total'].to_dict()

    # detail
    gd = df.groupby(['三级部门', '四级部门']).agg(ybq=('应补签数', 'sum'), ybj=('实际补签数', 'sum'))
    gd['已完成'] = gd['ybj']; gd['审批中'] = gd['ybq'] - gd['ybj']; gd['total'] = gd['ybq']
    gd = gd.reset_index()
    gd['pctMajor'] = gd.apply(lambda r: _spct(r['total'], major_map.get(r['三级部门'], 0)), axis=1)
    gd['__mo'] = gd['三级部门'].map(MAJOR_IDX_L).fillna(len(major_order)).astype(int)
    gd['__ro'] = [region_idx(m, r, major_order, region_order) for m, r in zip(gd['三级部门'], gd['四级部门'])]
    gd = gd.sort_values(['__mo', '__ro']).drop(columns=['__mo', '__ro']).reset_index(drop=True)

    # warehouse（劳务工无 HRBP 部门，不做剔除）
    wdf = df.copy()
    wdf['五级部门'] = wdf['五级部门'].fillna('部门直属')
    gw = wdf.groupby(['三级部门', '四级部门', '五级部门']).agg(ybq=('应补签数', 'sum'), ybj=('实际补签数', 'sum'))
    gw['已完成'] = gw['ybj']; gw['审批中'] = gw['ybq'] - gw['ybj']; gw['total'] = gw['ybq']
    gw = gw.reset_index()
    region_full = df.groupby(['三级部门', '四级部门']).agg(rf=('应补签数', 'sum')).reset_index()
    region_full_map = region_full.set_index(['三级部门', '四级部门'])['rf'].to_dict()
    gw['pctRegion'] = gw.apply(lambda r: _spct(r['total'], region_full_map.get((r['三级部门'], r['四级部门']), 0)), axis=1)
    gw['__mo'] = gw['三级部门'].map(MAJOR_IDX_L).fillna(len(major_order)).astype(int)
    gw['__ro'] = [region_idx(m, r, major_order, region_order) for m, r in zip(gw['三级部门'], gw['四级部门'])]
    gw['__wn'] = gw['五级部门'].map(wh_num)
    gw = gw.sort_values(['__mo', '__ro', '__wn', 'total'], ascending=[True, True, True, False]).drop(columns=['__mo', '__ro', '__wn']).reset_index(drop=True)
    warehouse = gw.rename(columns={'三级部门': 'major', '四级部门': 'region', '五级部门': 'wh'}).to_dict('records')

    # group
    gdf = df.copy()
    gdf['六级部门'] = gdf['六级部门'].fillna('部门直属')
    gg = gdf.groupby(['三级部门', '四级部门', '五级部门', '六级部门']).agg(ybq=('应补签数', 'sum'), ybj=('实际补签数', 'sum'))
    gg['已完成'] = gg['ybj']; gg['审批中'] = gg['ybq'] - gg['ybj']; gg['total'] = gg['ybq']
    gg = gg.reset_index()
    wh_full = gdf.groupby(['三级部门', '四级部门', '五级部门']).agg(wf=('应补签数', 'sum')).reset_index()
    wh_full_map = wh_full.set_index(['三级部门', '四级部门', '五级部门'])['wf'].to_dict()
    gg['pctWh'] = gg.apply(lambda r: _spct(r['total'], wh_full_map.get((r['三级部门'], r['四级部门'], r['五级部门']), 0)), axis=1)
    gg['__mo'] = gg['三级部门'].map(MAJOR_IDX_L).fillna(len(major_order)).astype(int)
    gg['__ro'] = [region_idx(m, r, major_order, region_order) for m, r in zip(gg['三级部门'], gg['四级部门'])]
    gg = gg.sort_values(['__mo', '__ro', '五级部门', 'total'], ascending=[True, True, True, False]).drop(columns=['__mo', '__ro']).reset_index(drop=True)
    groupp = gg.rename(columns={'三级部门': 'major', '四级部门': 'region', '五级部门': 'wh', '六级部门': 'group'}).to_dict('records')

    return {
        'total': total, 'done': done, 'ing': ing,
        'major': g.rename(columns={'三级部门': 'name'}).to_dict('records'),
        'detail': gd.rename(columns={'三级部门': 'major', '四级部门': 'region'}).to_dict('records'),
        'warehouse': warehouse,
        'group': groupp
    }

# load (合并 6月 + 7月 两份数据源)
pdf = pd.concat([pd.read_excel(f) for f in SRCS], ignore_index=True)
sub = pdf[pdf['审批状态'].isin(KEEP)].copy()
# 正式工补签率 大区/区域收窄口径（2026-10-10 与「正式工考勤确认及时率」gen 视图保持一致）：
# 仅保留 美洲区/欧洲区/亚太区 三大区 + FBU HRBP Dept.（HRBP 部），其余「其他」大区整类剔除；
# HRBP 部内剔除 国内HRBP组、美洲支持bp组(美洲支持HRBP组)、欧亚支持bp组、欧亚支持HRBP组。
EXCLUDE_MAJORS = ['海外销售部', 'FBU财务部', '渠道管理部', 'LD 法务部', 'FBU技术部', '平台业务部', '品牌客户部']
EXCLUDE_REGIONS = ['国内HRBP组', '美洲支持HRBP组', '美洲支持bp组', '欧亚支持bp组', '欧亚支持HRBP组']
sub = sub[~sub['三级部门'].isin(EXCLUDE_MAJORS)].copy()
sub = sub[~sub['四级部门'].isin(EXCLUDE_REGIONS)].copy()
# 西班牙区「补签事由=其他」统一按客观原因处理，从补签合计统计整体剔除（2026-10-19 口径调整：用户确认选"整体剔除"）
sub = sub[~((sub['四级部门'].astype(str).str.strip() == '西班牙区') & (sub['补签事由'].astype(str).str.strip() == '其他'))].copy()
sub['补签日期_dt'] = pd.to_datetime(sub['补签日期'], errors='coerce')
sub['ym'] = sub['补签日期_dt'].dt.strftime('%Y-%m')
sub['ymd'] = sub['补签日期_dt'].dt.strftime('%Y-%m-%d')

# 从花名册匹配职位（按工号），未匹配到显示为「—」
roster = pd.read_excel(ROSTER, usecols=['工号', '职位', '职级'])
roster = roster.dropna(subset=['工号', '职位'])
roster = roster.drop_duplicates('工号', keep='first')
roster['工号'] = roster['工号'].astype(str)
pos_map = roster.set_index('工号')['职位'].to_dict()
lvl_map = {k: (str(v).strip() if pd.notna(v) else '—') for k, v in roster.set_index('工号')['职级'].items()}
sub['职位'] = sub['工号'].astype(str).map(pos_map).fillna('—')

# Top10 剔除规则：
#  1) 补签事由 == "入职当天"
#  2) 备注表明因客观情况无法打卡：无打卡机/考勤机、机器故障/损坏、系统问题、闸机故障、消防、
#     无工牌/工卡（无卡无法打卡）等。以下关键词（中英文）视为客观无法打卡。
import re as _re
def is_top_exclude(reason, remark):
    reason = '' if pd.isna(reason) else str(reason).strip()
    if reason == '入职当天':
        return True
    if pd.isna(remark):
        return False
    r = str(remark).strip().lower()
    if not r:
        return False
    obj_patterns = [
        # 无打卡机 / 无考勤机
        r'没有打卡机', r'无打卡机', r'没有考勤机', r'无考勤机',
        # 英文 no machine / no id
        r'no\s*clock', r'no\s*punch', r'no\s*attend', r'no\s*badge', r'no\s*id\b', r'not\s*id',
        # 打卡机/考勤机/闸机 故障损坏
        r'(打卡机|考勤机|闸机).{0,4}(异常|故障|坏|问题|没反应|损坏|失灵|坏了)',
        r'(clock|punch|time\s*clock|attendance)\s*machine.{0,20}(issue|problem|fault|error|fail|broken|not working|didn.?t work|malfunction)',
        # 系统问题
        r'系统问题', r'系统故障', r'系统异常',
        r'system\s*(issue|problem|error|down|fail|crash|not working)',
        # 无法打卡 / 未能正常打卡
        r'无法打卡', r'暂时无法打卡', r'不能打卡', r'没法打卡', r'未能正常打卡', r'无法签到', r'无法上班打卡', r'无法考勤',
        r'cannot\s*clock', r'can.?t\s*clock', r'unable\s*to\s*clock', r'fail\s*to\s*clock', r'no\s*clock\s*in',
        # 消防（区域封锁无法打卡）
        r'消防',
        # 西班牙语入职 / 司机在外跑业务（均属客观无法打卡）
        r'nuevo\s*ingreso', r'\bingreso\b', r'司机在外', r'在外跑业务', r'在外面跑业务', r'在外跑单',
        # 工牌/工卡/id 卡（无卡无法打卡）
        r'id\s*card', r'inactive\s*id', r'lost\s*card', r'forgot\s*card',
        r'工[牌卡].{0,6}(没|未|丢失|丢)', r'(没|未|丢失|丢).{0,4}工[牌卡]', r'没有工[牌卡]', r'无工[牌卡]',
    ]
    return any(_re.search(p, r) for p in obj_patterns)

sub['top_exclude'] = sub.apply(lambda x: is_top_exclude(x['补签事由'], x['备注']), axis=1)
print(f"[Top10剔除] 标记为剔除的记录数: {int(sub['top_exclude'].sum())} / {len(sub)}")

# overall (for Excel)
g_major = sub.groupby('三级部门')['审批状态'].value_counts().unstack(fill_value=0)
for s in KEEP:
    if s not in g_major.columns:
        g_major[s] = 0
g_major['补签合计'] = g_major['已完成'] + g_major['审批中']
g_major = g_major.sort_values('补签合计', ascending=False).reset_index()
g_major['占总体比'] = (g_major['补签合计'] / g_major['补签合计'].sum() * 100).round(1)
g_major['__o'] = g_major['三级部门'].map(MAJOR_IDX).fillna(len(MAJOR_ORDER)).astype(int)
g_major = g_major.sort_values('__o').drop(columns='__o').reset_index(drop=True)
cnt = sub.groupby(['三级部门', '四级部门', '审批状态']).size().unstack(fill_value=0)
for s in KEEP:
    if s not in cnt.columns:
        cnt[s] = 0
cnt['补签合计'] = cnt['已完成'] + cnt['审批中']
cnt = cnt.reset_index()
major_tot = g_major.set_index('三级部门')['补签合计'].to_dict()
cnt['占大区比'] = (cnt['补签合计'] / cnt['三级部门'].map(major_tot) * 100).round(1)
cnt['__mo'] = cnt['三级部门'].map(MAJOR_IDX).fillna(len(MAJOR_ORDER)).astype(int)
cnt['__ro'] = [region_idx(m, r) for m, r in zip(cnt['三级部门'], cnt['四级部门'])]
cnt = cnt.sort_values(['__mo', '__ro']).drop(columns=['__mo', '__ro']).reset_index(drop=True)

# ===================== 正式工补签率（考勤为基）数据 =====================
# 复用已校验口径（_gen_formal_attend_rate.py → _formal_attend_rate.json）：
# 分母 = 范围内考勤总记录数（人日）；分子 = 已补签通过的人日（JOIN 补签流程 审批状态=已完成，
# 剔除 西班牙区 补签事由=其他 及 客观原因：考勤机故障/网络/工牌/系统/消防/司机在外/入职当天等）。
# 经用户确认（2026-10-21）：主报表正式工补签率板块由「流程为基」切换为「考勤为基」。
_ATT_JSON = os.path.join(os.path.dirname(OUT_HTML), '_formal_attend_rate.json')
with open(_ATT_JSON, encoding='utf-8') as _f:
    _att = json.load(_f)

_HRBP = 'FBU HRBP Dept.'
def _att_block(block):
    """把已校验口径的月份块转换为 render() 兼容结构（复用 已完成/审批中/total/pct/rate 键名，装入考勤为基数值）。"""
    out = {'total': block['total']['den'], 'done': block['total']['num'], 'ing': 0, 'rate': block['total']['rate']}
    out['major'] = [
        {'name': r['name'], '已完成': r['num'], '审批中': 0, 'total': r['den'], 'pct': r['pct_total'], 'rate': r['rate']}
        for r in block['major']
    ]
    out['detail'] = [
        {'major': r['major'], 'region': r['region'], '已完成': r['num'], '审批中': 0, 'total': r['den'], 'pctMajor': r['pct_major'], 'rate': r['rate']}
        for r in block['detail']
    ]
    out['warehouse'] = [
        {'major': r['major'], 'region': r['region'], 'wh': r['wh'], '已完成': r['num'], '审批中': 0, 'total': r['den'], 'pctRegion': r['pct_region'], 'rate': r['rate']}
        for r in block['warehouse'] if r['major'] != _HRBP
    ]
    out['group'] = [
        {'major': r['major'], 'region': r['region'], 'wh': r['wh'], 'group': r['group'], '已完成': r['num'], '审批中': 0, 'total': r['den'], 'pctWh': r['pct_wh'], 'rate': r['rate']}
        for r in block['group'] if r['major'] != _HRBP
    ]
    return out

data = {}
for _ym in ['2026-06', '2026-07', '2026-08', '2026-09']:
    data[_ym] = _att_block(_att['data'][_ym])
months = ['2026-06', '2026-07', '2026-08', '2026-09']
days = []   # 考勤为基：仅按月呈现（日级考勤源跨 6-9 月不连续，正式工补签率日/周视图不提供）

# Excel
with pd.ExcelWriter(OUT_XLSX, engine='openpyxl') as xw:
    # ===== 正式工补签率板块（考勤为基）：全部 sheet 改由 _formal_attend_rate.json 驱动，与网页版同口径 =====
    # 跨 2026-06 ~ 2026-09 累加；分母=考勤记录总数（人日），分子=已补签通过人日。
    _MONTHS = ['2026-06', '2026-07', '2026-08', '2026-09']
    _maj, _det, _wh, _gp = {}, {}, {}, {}
    _emps = []
    for _ym in _MONTHS:
        _b = _att['data'][_ym]
        for r in _b['major']:
            a = _maj.setdefault(r['name'], {'num': 0, 'den': 0}); a['num'] += r['num']; a['den'] += r['den']
        for r in _b['detail']:
            a = _det.setdefault((r['major'], r['region']), {'num': 0, 'den': 0}); a['num'] += r['num']; a['den'] += r['den']
        for r in _b['warehouse']:
            if r['major'] == _HRBP: continue
            a = _wh.setdefault((r['major'], r['region'], r['wh']), {'num': 0, 'den': 0}); a['num'] += r['num']; a['den'] += r['den']
        for r in _b['group']:
            if r['major'] == _HRBP: continue
            a = _gp.setdefault((r['major'], r['region'], r['wh'], r['group']), {'num': 0, 'den': 0}); a['num'] += r['num']; a['den'] += r['den']
        for _e in _b['emp']:
            _emps.append({'major': _e['major'], 'region': _e['region'], 'wh': _e['wh'], 'group': _e['group'],
                          'gong': str(_e['gong']), 'name': _e['name'], 'days': _e['days']})

    _grand_den = sum(v['den'] for v in _maj.values())
    _grand_num = sum(v['num'] for v in _maj.values())

    note = pd.DataFrame({
        '说明': [
            '数据来源：补签流程-6~9月.xlsx 与 考勤记录（6~9月）按(工号,考勤日期) JOIN；口径（考勤为基）见下。',
            f'生成时间：{datetime.now().strftime("%Y-%m-%d %H:%M")}',
            '【正式工补签率板块（考勤为基）】分母 = 范围内考勤总记录数（人日，含封存，按 工号+考勤日期 去重）；分子 = 考勤记录中「已补签通过」的人日（JOIN 补签流程 审批状态=已完成），并剔除：① 西班牙区 补签事由=其他（整体）；② 客观原因（考勤机故障/网络/工牌/系统/消防/司机在外/入职当天等）。',
            '补签率 = 已补签数 ÷ 考勤记录总数 × 100%。跨 2026-06~09 累加。',
            '已剔除大区（整类）：海外销售部、FBU财务部、渠道管理部、LD 法务部、FBU技术部、平台业务部、品牌客户部；已剔除区域（HRBP部内）：国内HRBP组、美洲支持HRBP组、美洲支持bp组、欧亚支持bp组、欧亚支持HRBP组。',
            '维度：三级部门（大区）× 四级部门（区域）× 五级部门（仓）× 六级部门（组）。加拿大区归入美洲区。',
            '组下员工明细（考勤为基，日级）：每条=该员工某天被补签通过的考勤人日，含补签日期/补签事由/备注，职位取自花名册，审批状态=已完成。',
            '各区补签 Top10 员工（考勤为基）：按 大区×区域×工号 聚合补签天数（>3 天），各区取前 10，并标主属仓/主属组。',
            '考勤确认及时率（正式工/劳务工）看板：见 sheet「考勤确认及时性_*」。劳务工数据源为《劳务工工时》考勤 sheet（2026-06~07 两份，约 41 万行）；区域归入三大区，口径同正式工考勤确认及时率。及时确认率下降代表及时性变差。',
            '劳务工补签率（考勤为基，与正式工同口径）：见 sheet「劳务工_大区汇总 / 劳务工_大区_区域明细 / 劳务工_区域_仓明细 / 劳务工_区域_仓_组明细 / 劳务工_组下员工明细 / 劳务工_各区补签Top10员工」。分母=考勤记录总数（人日，全量考勤行），分子=已补签数（首/末打卡补签时间非空，剔除 入职当天/初次报道/首次报道、西班牙区-其他、日本区-提前打卡、备注客观因素）。9月按《劳务工-补签记录-9月.xls》补签原因匹配考勤表计算；6-8月暂无补签记录文件，仅按修改原因剔除客观因素。',
        ]
    })
    note.to_excel(xw, sheet_name='说明', index=False)

    # 大区汇总（考勤为基）
    _rows = []
    for name, v in _maj.items():
        _rows.append({'大区': name, '考勤记录总数': v['den'], '已补签数': v['num'],
                      '补签率': round(v['num'] / v['den'] * 100, 1) if v['den'] else 0})
    _g = pd.DataFrame(_rows)
    _g['__o'] = _g['大区'].map(MAJOR_IDX).fillna(len(MAJOR_ORDER)).astype(int)
    _g = _g.sort_values('__o').drop(columns='__o').reset_index(drop=True)
    _g.to_excel(xw, sheet_name='大区汇总', index=False)

    # 大区_区域明细
    _rows = []
    for (maj, reg), v in _det.items():
        _rows.append({'大区': maj, '区域': reg, '考勤记录总数': v['den'], '已补签数': v['num'],
                      '补签率': round(v['num'] / v['den'] * 100, 1) if v['den'] else 0})
    _c = pd.DataFrame(_rows)
    _c['__mo'] = _c['大区'].map(MAJOR_IDX).fillna(len(MAJOR_ORDER)).astype(int)
    _c['__ro'] = [region_idx(m, r) for m, r in zip(_c['大区'], _c['区域'])]
    _c = _c.sort_values(['__mo', '__ro']).drop(columns=['__mo', '__ro']).reset_index(drop=True)
    _c.to_excel(xw, sheet_name='大区_区域明细', index=False)

    # 区域_仓明细
    _rows = []
    for (maj, reg, wh), v in _wh.items():
        _rows.append({'大区': maj, '区域': reg, '仓': wh, '考勤记录总数': v['den'], '已补签数': v['num'],
                      '补签率': round(v['num'] / v['den'] * 100, 1) if v['den'] else 0})
    _w = pd.DataFrame(_rows)
    _w['__mo'] = _w['大区'].map(MAJOR_IDX).fillna(len(MAJOR_ORDER)).astype(int)
    _w['__ro'] = [region_idx(m, r) for m, r in zip(_w['大区'], _w['区域'])]
    _w = _w.sort_values(['__mo', '__ro', '已补签数'], ascending=[True, True, False]).drop(columns=['__mo', '__ro']).reset_index(drop=True)
    _w.to_excel(xw, sheet_name='区域_仓明细', index=False)

    # 区域_仓_组明细
    _rows = []
    for (maj, reg, wh, gp), v in _gp.items():
        _rows.append({'大区': maj, '区域': reg, '仓': wh, '组': gp, '考勤记录总数': v['den'], '已补签数': v['num'],
                      '补签率': round(v['num'] / v['den'] * 100, 1) if v['den'] else 0})
    _p = pd.DataFrame(_rows)
    _p['__mo'] = _p['大区'].map(MAJOR_IDX).fillna(len(MAJOR_ORDER)).astype(int)
    _p['__ro'] = [region_idx(m, r) for m, r in zip(_p['大区'], _p['区域'])]
    _p = _p.sort_values(['__mo', '__ro', '仓', '已补签数'], ascending=[True, True, True, False]).drop(columns=['__mo', '__ro']).reset_index(drop=True)
    _p.to_excel(xw, sheet_name='区域_仓_组明细', index=False)

    # 组下员工明细（考勤为基，日级）：每条=该员工某天被补签通过的考勤人日，含补签日期/事由/备注
    _edet = []
    for _ym in _MONTHS:
        for _e in _att['data'][_ym]['emp_detail']:
            _g = str(_e['gong'])
            _edet.append({'大区': _e['major'], '区域': _e['region'], '仓': _e['wh'], '组': _e['group'],
                          '姓名': _e['name'], '工号': _g, '职位': pos_map.get(_g, '—'),
                          '补签日期': _e['date'], '补签事由': _e['reason'], '备注': _e['remark'], '审批状态': '已完成'})
    _ed = pd.DataFrame(_edet)
    # JSON 中空仓/组被 astype(str) 转成 'nan' 字符串，统一归为「部门直属」；备注清空
    _ed['仓'] = _ed['仓'].replace(['nan', 'None', 'NaN', ''], '部门直属')
    _ed['组'] = _ed['组'].replace(['nan', 'None', 'NaN', ''], '部门直属')
    _ed['备注'] = _ed['备注'].replace(['nan', 'None', 'NaN'], '')
    _ed['__mo'] = _ed['大区'].map(MAJOR_IDX).fillna(len(MAJOR_ORDER)).astype(int)
    _ed['__ro'] = [region_idx(m, r) for m, r in zip(_ed['大区'], _ed['区域'])]
    _ed = _ed.sort_values(['__mo', '__ro', '仓', '组', '工号', '补签日期']).drop(columns=['__mo', '__ro']).reset_index(drop=True)
    _ed.to_excel(xw, sheet_name='组下员工明细', index=False)

    # 各区补签 Top10 员工（考勤为基，补签天数>3）
    _top = {}
    for e in _emps:
        k = (e['major'], e['region'], e['gong'], e['name'])
        o = _top.setdefault(k, {'days': 0, 'wh': {}, 'gp': {}})
        o['days'] += e['days']
        o['wh'][e['wh']] = o['wh'].get(e['wh'], 0) + e['days']
        o['gp'][e['group']] = o['gp'].get(e['group'], 0) + e['days']
    def _pick(obj):
        best, bc = '', -1
        for kk, vv in obj.items():
            if vv > bc or (vv == bc and str(kk) < str(best)):
                best, bc = kk, vv
        return best
    _by_reg = {}
    for (maj, reg, gong, name), o in _top.items():
        _by_reg.setdefault((maj, reg), []).append({'大区': maj, '区域': reg, '姓名': name, '工号': gong,
                                                    '职位': pos_map.get(gong, '—'), '主属仓': _pick(o['wh']), '主属组': _pick(o['gp']),
                                                    '补签天数': o['days']})
    _tp = []
    for (maj, reg), lst in _by_reg.items():
        lst = sorted([x for x in lst if x['补签天数'] > 3], key=lambda x: (-x['补签天数'], x['姓名']))[:10]
        for idx, x in enumerate(lst, 1):
            x['排名'] = idx
        _tp.extend(lst)
    _td = pd.DataFrame(_tp) if _tp else pd.DataFrame(columns=['大区', '区域', '排名', '姓名', '工号', '职位', '主属仓', '主属组', '补签天数'])
    if not _td.empty:
        _td['__mo'] = _td['大区'].map(MAJOR_IDX).fillna(len(MAJOR_ORDER)).astype(int)
        _td['__ro'] = [region_idx(m, r) for m, r in zip(_td['大区'], _td['区域'])]
        _td = _td.sort_values(['__mo', '__ro', '排名']).drop(columns=['__mo', '__ro']).reset_index(drop=True)
    _td.to_excel(xw, sheet_name='各区补签Top10员工', index=False)


print("Excel 已生成:", OUT_XLSX)

# 员工明细（考勤为基，日级）：每条 = 一名员工某天被补签通过的考勤人日（含补签日期/事由/备注）。
# 供第四板块「点击组展开员工」与第五板块「Top10」使用（weight=1，天数=行数累加）；职位从花名册按工号匹配（pos_map）。
# V24.7 瘦身：不再下发全部 allEmp 原始明细（9841 条×16 字段≈4.4MB），改为构建期预计算
# empIndexM（按月，位置数组，匹配 FORMAL_EMP_HEADERS）、empCount（全期合计，用于"共N人"展示）、topEmpIndexM（按月 Top10）。
# 前端 toggleEmp 原生支持位置数组渲染，钻取/Top10 行为与旧版完全一致。
_att_emp = []
def _clean(v):
    v = str(v).strip()
    return '' if v in ('nan', 'None', 'NaN') else v
for _ym in ['2026-06', '2026-07', '2026-08', '2026-09']:
    for _e in _att['data'][_ym]['emp_detail']:
        _g = str(_e['gong'])
        _att_emp.append({
            'major': _e['major'], 'region': _e['region'],
            'wh': _clean(_e['wh']) or '部门直属', 'group': _clean(_e['group']) or '部门直属',
            '姓名': _e['name'], '工号': _g, '职位': pos_map.get(_g, '—'),
            '补签日期': _e['date'], '补签事由': _clean(_e['reason']), '备注': _clean(_e['remark']),
            '考勤日期': _e['date'], 'ym': _ym, 'ymd': _e['date'], 'weight': 1,
            '审批状态': '已完成', 'top_exclude': False,
        })

EMP_DETAIL_CAP = 50
_FORMAL_EMP_FIELDS = ['姓名', '工号', '职位', '补签日期', '补签事由', '备注', '审批状态']
_emp_idx_m, _emp_count, _top_m = {}, {}, {}
for _r in _att_emp:
    _ym = _r['ym']
    _k = f"{_r['major']}|{_r['region']}|{_r['wh']}|{_r['group']}"
    _emp_count[_k] = _emp_count.get(_k, 0) + 1
    _ei = _emp_idx_m.setdefault(_ym, {})
    if len(_ei.get(_k, [])) < EMP_DETAIL_CAP:
        _ei.setdefault(_k, []).append([_r.get(f, '') for f in _FORMAL_EMP_FIELDS])
for _ym in _emp_idx_m:
    for _k in _emp_idx_m[_ym]:
        _emp_idx_m[_ym][_k].sort(key=lambda e: e[3], reverse=True)  # 按 补签日期 降序
_top_cnt = defaultdict(lambda: defaultdict(dict))
_PER = lambda: {'count': 0, 'done': 0, 'ing': 0, 'name': '', 'gong': '', 'zhiwei': '', 'wh': defaultdict(int), 'group': defaultdict(int)}
for _r in _att_emp:
    _ym = _r['ym']; _rk = f"{_r['major']}|{_r['region']}"; _gid = _r['工号'] or ('__name__' + _r['姓名'])
    _o = _top_cnt[_ym][_rk].setdefault(_gid, _PER())
    _o['count'] += 1; _o['done'] += 1
    _o['name'] = _r['姓名']; _o['gong'] = _r['工号']; _o['zhiwei'] = _r['职位']
    _o['wh'][_r['wh']] += 1; _o['group'][_r['group']] += 1
def _pick_max(d):
    _best = ''; _bc = -1
    for _kk in d:
        if d[_kk] > _bc or (d[_kk] == _bc and _kk < _best):
            _best = _kk; _bc = d[_kk]
    return _best or '部门直属'
for _ym in _top_cnt:
    _tm = {}
    for _rk, _gmap in _top_cnt[_ym].items():
        _lst = [{'count': _o['count'], 'done': _o['done'], 'ing': _o['ing'], 'name': _o['name'],
                 'gong': _o['gong'], 'zhiwei': _o['zhiwei'], 'wh': _pick_max(_o['wh']), 'group': _pick_max(_o['group'])}
                for _o in _gmap.values()]
        _lst = [x for x in _lst if x['count'] > 3]
        _lst.sort(key=lambda x: (-x['count'], (x['name'] or '')))
        _tm[_rk] = _lst[:10]
    _top_m[_ym] = _tm

# 正式工 emp 明细表列定义（供前端 data-driven 渲染，考勤为基日级明细）
FORMAL_EMP_KEYS = ['姓名', '工号', '职位', '补签日期', '补签事由', '备注', '审批状态']
FORMAL_EMP_HEADERS = ['姓名', '工号', '职位', '补签日期', '补签事由', '备注', '审批状态']
FORMAL_SUBTITLE = '维度：三级部门（大区）× 四级部门（区域）　|　口径（考勤为基）：补签率 = 已补签通过考勤人日 ÷ 范围内考勤总记录数（人日）；已剔除 西班牙区 补签事由=其他 及 客观原因（考勤机故障/网络/工牌/系统/消防/司机在外/入职当天等）'

# ===================== 劳务工数据源（独立于正式工，结构对齐便于前端复用） =====================
LABOR_SRCS = [r'D:/Documents/Downloads/劳务工补签-6月.xlsx', r'D:/Documents/Downloads/劳务工补签-7月.xlsx',
               r'D:/Documents/Downloads/考勤确认及时性劳务工（08.01-08.31）-.xlsx',
               r'D:/Documents/Downloads/考勤确认及时性劳务工（09.01-09.30）.xlsx']
LABOR_SHEET = '劳务工-考勤表'
LABOR_ARCH_SHEET = '劳务工架构'

def build_labor_payload():
    """从劳务工考勤表构建与正式工同构的 payload。
    劳务工无「补签申请」概念，定义「补签记录」= 实际补签数 > 0 的每日考勤行。
    大区按区域名显式规则判断：欧洲区/亚太区/其余→美洲区。"""
    # 1) 区域 -> 大区 映射（显式规则，兼容「英国/英国区」两种写法）
    EUROPE_BASE = {'英国', '德国', '捷克', '法国', '波兰', '西班牙', '意大利'}
    APAC_BASE = {'澳洲', '日本', '韩国'}
    MAJOR_ORDER_L = ['美洲区', '欧洲区', '亚太区']

    def region_to_major(r):
        r = str(r).strip()
        base = r[:-1] if r.endswith('区') else r
        if base in EUROPE_BASE:
            return '欧洲区'
        if base in APAC_BASE:
            return '亚太区'
        return '美洲区'  # 其余全部归入美洲区

    # 2) 逐文件流式读取「劳务工-考勤表」：用 openpyxl read_only 模式逐行读取，
    #    仅保留所需列且 实际补签数 > 0，避免 53 列 × 20万行 一次性载入撑爆内存
    from openpyxl import load_workbook
    _labor_cols = ['工号', '员工名称', '工种', '区域', '仓库', '组', '考勤日期', '班次',
                   '首打卡补签时间', '末打卡补签时间', '休息开始补签时间', '休息结束补签时间',
                   '异常原因', '修改原因', '实际补签数', '应打卡数', '应补签数']
    frames = []
    for f in LABOR_SRCS:
        wb = load_workbook(f, read_only=True, data_only=True)
        ws = wb[LABOR_SHEET]
        it = ws.iter_rows(values_only=True)
        header = list(next(it))
        cidx = {name: i for i, name in enumerate(header)}
        jcols = [cidx[c] for c in _labor_cols]
        recs = {c: [] for c in _labor_cols}
        for row in it:
            for c, j in zip(_labor_cols, jcols):
                recs[c].append(row[j] if j < len(row) else None)
        wb.close()
        frames.append(pd.DataFrame(recs))
    L = pd.concat(frames, ignore_index=True)
    L['三级部门'] = L['区域'].astype(str).map(region_to_major)

    # 按显式规则得到大区排序与区域排序（区域顺序复用正式工架构顺序 REGION_ORDER，并在末尾补上没有列出的区域）
    all_regions_set = set(L['区域'].dropna().astype(str).unique())
    major_order_l = [m for m in MAJOR_ORDER_L if m in set(L['三级部门'])]
    region_order_l = {}
    for m in major_order_l:
        ordered = [r for r in REGION_ORDER.get(m, []) if r in all_regions_set]
        extras = [r for r in all_regions_set if region_to_major(r) == m and r not in ordered]
        extras.sort()
        region_order_l[m] = ordered + extras
    L = L.rename(columns={'区域': '四级部门', '仓库': '五级部门', '组': '六级部门',
                          '员工名称': '姓名', '工种': '职位', '异常原因': '补签事由', '修改原因': '备注'})
    L['六级部门'] = L['六级部门'].fillna('部门直属')
    L['五级部门'] = L['五级部门'].fillna('部门直属')
    L['补签事由'] = L['补签事由'].fillna('')
    L['备注'] = L['备注'].fillna('')
    L['职位'] = L['职位'].fillna('—')
    L['班次'] = L['班次'].fillna('')
    # 数值列统一转换（原始可能为字符串）
    L['实际补签数'] = pd.to_numeric(L['实际补签数'], errors='coerce').fillna(0)
    L['应打卡数'] = pd.to_numeric(L['应打卡数'], errors='coerce').fillna(0)
    L['应补签数'] = pd.to_numeric(L['应补签数'], errors='coerce').fillna(0)
    # 格式化补签时间：合并首打卡/末打卡/休息开始/休息结束四个补签时间字段的非空值
    _time_cols = ['首打卡补签时间', '末打卡补签时间', '休息开始补签时间', '休息结束补签时间']
    def _fmt_time(v):
        if pd.isna(v) or v is None or v == '':
            return ''
        if isinstance(v, (datetime, dt_time)):
            return v.strftime('%H:%M')
        s = str(v).strip()
        if s.lower() in ('', 'nan', 'none'):
            return ''
        # 若源表已为 HH:MM:SS 字符串，截断为 HH:MM
        if re.match(r'^\d{1,2}:\d{2}:\d{2}$', s):
            return s[:-3]
        return s
    for c in _time_cols:
        L[c] = L[c].apply(_fmt_time)
    # 封顶规则：一个人一天的应补签数合计最大为 2（对应上下班两次打卡），
    # 按 (工号, 考勤日期) 将应补签数合计截断为 2；实际补签数（已补签数）同步不超过封顶后的应补签数，保持 未完成 >= 0
    L = L.sort_values(['工号', '考勤日期']).reset_index(drop=True)
    _g = L.groupby(['工号', '考勤日期'])['应补签数']
    _cum = _g.cumsum()
    _prev = _cum - L['应补签数']
    L['应补签数'] = np.minimum((2 - _prev).clip(lower=0), L['应补签数'])
    L['实际补签数'] = np.minimum(L['实际补签数'], L['应补签数'])
    # 补签记录 = 应补签数 > 0 或 实际补签数 > 0（任一涉及补签的行均纳入求和）
    L['is_record'] = (L['应补签数'] > 0) | (L['实际补签数'] > 0)
    L['dt'] = pd.to_datetime(L['考勤日期'], errors='coerce')
    L['ym'] = L['dt'].dt.strftime('%Y-%m')
    L['ymd'] = L['dt'].dt.strftime('%Y-%m-%d')

    # ===== 劳务工补签率（考勤为基）：与正式工同口径（2026-10-21 重构） =====
    # 分母 = 考勤记录总数（人日，= 全量考勤行数）；分子 = 已补签数（首打卡补签时间 或 末打卡补签时间 非空 且 非客观因素）。
    # 客观因素剔除：复用 is_top_exclude(补签事由, 备注)（无打卡机/考勤机/闸机故障/消防/无工牌/入职当天 等）。
    L['is_repair'] = ((L['首打卡补签时间'].astype(str).str.strip() != '')
                      | (L['末打卡补签时间'].astype(str).str.strip() != ''))
    L['top_exclude'] = L.apply(lambda x: is_top_exclude(x['补签事由'], x['备注']), axis=1)
    L['done_repair'] = L['is_repair'] & (~L['top_exclude'])

    # ===== 9月新剔除口径（2026-10-22 更新）：以《劳务工-补签记录-9月.xls》补签原因为准 =====
    # ① 按 工号+打卡时间→考勤日期 匹配考勤表取「区域」，并要求该考勤行首/末打卡补签时间非空（补签已落账）；
    # ② 剔除：补签原因=入职当天（含初次报道/首次报道）全部剔除；西班牙区+补签原因=其他 剔除；
    #    日本区+补签原因=提前打卡 剔除；其余按「备注」客观因素（is_top_exclude）剔除；
    # ③ 按 (工号,考勤日期) 去重为「补签人日」计入已补签数。
    # 6/7/8 月暂无补签记录文件，维持旧口径（仅按修改原因剔除客观因素），待文件补齐后统一重算。
    BUQIAN_REC_LABOR = r'D:/Documents/Downloads/劳务工-补签记录-9月.xls'
    if os.path.exists(BUQIAN_REC_LABOR):
        def _clean_reason(v):
            s = '' if pd.isna(v) else str(v).strip()
            return '' if s in ('--', 'nan', 'None') else s
        _br = pd.read_excel(BUQIAN_REC_LABOR, sheet_name='OTWS - 打卡数据')
        _br = _br[_br['打卡方式'].astype(str).str.strip() == '补签'].copy()
        _br['_kd'] = pd.to_datetime(_br['打卡时间'], errors='coerce').dt.strftime('%Y-%m-%d')
        _br = _br[_br['_kd'].str.startswith('2026-09')]
        _s9 = L[L['ym'] == '2026-09']
        _att_key = set()      # (工号, 考勤日期) 且首/末打卡补签时间非空
        _region_key = {}
        for _g, _d, _rg, _h1, _h2 in zip(_s9['工号'].astype(str).str.strip(), _s9['ymd'],
                                         _s9['四级部门'].astype(str).str.strip(),
                                         _s9['首打卡补签时间'].astype(str), _s9['末打卡补签时间'].astype(str)):
            _k = (_g, _d)
            _region_key[_k] = _rg
            if _h1.strip() not in ('', 'nan', 'None') or _h2.strip() not in ('', 'nan', 'None'):
                _att_key.add(_k)
        _ONBOARD = {'入职当天', '初次报道', '首次报道', '新人报道', '报道'}
        _valid9 = set()
        _excl9 = {}
        for _g, _kd, _reason, _remark in zip(_br['工号'].astype(str).str.strip(), _br['_kd'],
                                             _br['补签原因'], _br['备注']):
            _k = (_g, _kd)
            if _k not in _att_key:
                continue
            _rg = _region_key.get(_k, '')
            _rr = _clean_reason(_reason)
            if _rr in _ONBOARD:
                _excl9['入职当天/报道'] = _excl9.get('入职当天/报道', 0) + 1
                continue
            if _rg == '西班牙区' and _rr == '其他':
                _excl9['西班牙区-其他'] = _excl9.get('西班牙区-其他', 0) + 1
                continue
            if _rg == '日本区' and _rr == '提前打卡':
                _excl9['日本区-提前打卡'] = _excl9.get('日本区-提前打卡', 0) + 1
                continue
            if is_top_exclude(_reason, _remark):
                _excl9['备注客观因素'] = _excl9.get('备注客观因素', 0) + 1
                continue
            _valid9.add(_k)
        _mask9 = (L['ym'] == '2026-09')
        _keys9 = list(zip(L.loc[_mask9, '工号'].astype(str).str.strip(), L.loc[_mask9, 'ymd']))
        L.loc[_mask9, 'done_repair'] = [k in _valid9 for k in _keys9]
        print(f"[劳务工9月新口径] 匹配考勤行且有补签时间后剔除: {_excl9}；有效补签人日(全区域去重): {len(_valid9)}")

    def agg_period_labor_att(sub):
        """劳务工考勤为基聚合（与 _att_block / render 同结构）。
        sub: 某范围（月/日）内的全量考勤行（含 done_repair 列）。
        返回 {total(den), done(num), ing:0, rate, major/detail/warehouse/group}。
        """
        MAJOR_IDX_L = {m: i for i, m in enumerate(major_order_l)}
        def _spct(num, den):
            return round(num / den * 100, 1) if den else 0.0
        total = int(len(sub))
        done = int(sub['done_repair'].sum())
        out = {'total': total, 'done': done, 'ing': 0, 'rate': _spct(done, total)}

        # major（大区）
        den_m = sub.groupby('三级部门').size()
        num_m = sub.groupby('三级部门')['done_repair'].sum()
        major = []
        for name in den_m.index:
            dn = int(den_m[name]); nm = int(num_m.get(name, 0))
            major.append({'name': name, '已完成': nm, '审批中': 0, 'total': dn,
                          'pct': _spct(nm, total), 'rate': _spct(nm, dn)})
        major_map = {r['name']: r['total'] for r in major}
        major.sort(key=lambda r: (MAJOR_IDX_L.get(r['name'], len(major_order_l)), -r['total']))

        # detail（区域）
        den_d = sub.groupby(['三级部门', '四级部门']).size()
        num_d = sub.groupby(['三级部门', '四级部门'])['done_repair'].sum()
        detail = []
        for (mj, rg) in den_d.index:
            dn = int(den_d[(mj, rg)]); nm = int(num_d.get((mj, rg), 0))
            detail.append({'major': mj, 'region': rg, '已完成': nm, '审批中': 0, 'total': dn,
                           'pctMajor': _spct(nm, major_map.get(mj, 0)), 'rate': _spct(nm, dn)})
        region_map = {(r['major'], r['region']): r['total'] for r in detail}
        detail.sort(key=lambda r: (MAJOR_IDX_L.get(r['major'], len(major_order_l)),
                                   region_idx(r['major'], r['region'], major_order_l, region_order_l)))

        # warehouse（仓）
        sub_w = sub.copy(); sub_w['五级部门'] = sub_w['五级部门'].fillna('部门直属')
        den_w = sub_w.groupby(['三级部门', '四级部门', '五级部门']).size()
        num_w = sub_w.groupby(['三级部门', '四级部门', '五级部门'])['done_repair'].sum()
        warehouse = []
        for (mj, rg, wh) in den_w.index:
            dn = int(den_w[(mj, rg, wh)]); nm = int(num_w.get((mj, rg, wh), 0))
            warehouse.append({'major': mj, 'region': rg, 'wh': wh, '已完成': nm, '审批中': 0, 'total': dn,
                               'pctRegion': _spct(nm, region_map.get((mj, rg), 0)), 'rate': _spct(nm, dn)})
        wh_map = {(r['major'], r['region'], r['wh']): r['total'] for r in warehouse}
        warehouse.sort(key=lambda r: (MAJOR_IDX_L.get(r['major'], len(major_order_l)),
                                      region_idx(r['major'], r['region'], major_order_l, region_order_l),
                                      wh_num(r['wh']), -r['total']))

        # group（组）
        sub_g = sub.copy(); sub_g['五级部门'] = sub_g['五级部门'].fillna('部门直属')
        sub_g['六级部门'] = sub_g['六级部门'].fillna('部门直属')
        den_g = sub_g.groupby(['三级部门', '四级部门', '五级部门', '六级部门']).size()
        num_g = sub_g.groupby(['三级部门', '四级部门', '五级部门', '六级部门'])['done_repair'].sum()
        groupp = []
        for (mj, rg, wh, gp) in den_g.index:
            dn = int(den_g[(mj, rg, wh, gp)]); nm = int(num_g.get((mj, rg, wh, gp), 0))
            groupp.append({'major': mj, 'region': rg, 'wh': wh, 'group': gp, '已完成': nm, '审批中': 0, 'total': dn,
                           'pctWh': _spct(nm, wh_map.get((mj, rg, wh), 0)), 'rate': _spct(nm, dn)})
        groupp.sort(key=lambda r: (MAJOR_IDX_L.get(r['major'], len(major_order_l)),
                                   region_idx(r['major'], r['region'], major_order_l, region_order_l),
                                   r['wh'], -r['total']))

        out['major'] = major; out['detail'] = detail; out['warehouse'] = warehouse; out['group'] = groupp
        return out

    # 3) 聚合数据（板块一~四：考勤为基，分母=考勤记录总数，分子=已补签数）
    # 劳务工补签率仅按月维度呈现（与正式工考勤为基口径保持一致，不提供日/周视图，隐藏日/周切换组件）。
    months_l = sorted(L['ym'].dropna().unique())
    days_l = []
    data_l = {}
    for m in months_l:
        data_l[m] = agg_period_labor_att(L[L['ym'] == m])

    # 4) 员工明细（板块四下钻）：已补签的考勤人日（done_repair=True），每条=该员工某天被补签通过的考勤人日。
    #    保留「首打卡补签时间」「末打卡补签时间」两列（休息补签时间不展示）。
    #    为压缩 HTML 体积，明细改用「位置数组」存储
    #    [姓名, 工号, 工种, 考勤日期, 班次, 首打卡补签时间, 末打卡补签时间]，前端按 empHeaders 顺序渲染。
    #    每组按考勤日期降序裁剪为前 EMP_DETAIL_CAP 条（报表展示用，全量见 Excel「组下员工明细」），
    #    并通过 empCount 记录每组真实总条数用于展示。
    L_done = L[L['done_repair']].copy()
    def _join_time(s):
        return '; '.join(sorted(set(x for x in s if x)))
    empagg = L_done.groupby(['三级部门', '四级部门', '五级部门', '六级部门',
                             '姓名', '工号', '职位', '考勤日期', '班次'], as_index=False).agg(
        首打卡补签时间=('首打卡补签时间', _join_time),
        末打卡补签时间=('末打卡补签时间', _join_time),
    )
    empagg['考勤日期'] = empagg['考勤日期'].astype(str)
    empagg = empagg.sort_values('考勤日期', ascending=False)

    EMP_DETAIL_CAP = 50
    empIndex = {}
    empCount = {}
    for _, r in empagg.iterrows():
        k = f"{r['三级部门']}|{r['四级部门']}|{r['五级部门']}|{r['六级部门']}"
        empCount[k] = empCount.get(k, 0) + 1
        if len(empIndex.get(k, [])) < EMP_DETAIL_CAP:
            empIndex.setdefault(k, []).append([
                r['姓名'], r['工号'], r['职位'],
                r['考勤日期'], r['班次'], r['首打卡补签时间'], r['末打卡补签时间'],
            ])

    # 5) 各区 Top10 员工（板块五，考勤为基：补签天数 = 该员工已补签考勤人日数，>3 天纳入；跨月累计口径）
    topagg = L_done.groupby(['三级部门', '四级部门', '工号', '姓名', '职位']).agg(
        补签天数=('done_repair', 'sum'),
        主属仓=('五级部门', lambda s: s.value_counts().sort_index().idxmax()),
        主属组=('六级部门', lambda s: s.value_counts().sort_index().idxmax()),
    ).reset_index()
    topEmpIndex = {}
    for (maj, reg), g in topagg.groupby(['三级部门', '四级部门']):
        g = g[g['补签天数'] > 3].sort_values('补签天数', ascending=False).head(10)
        arr = [{'count': int(rr['补签天数']), 'done': int(rr['补签天数']), 'ing': 0,
                'name': rr['姓名'], 'gong': rr['工号'], 'gongzhong': rr['职位'],
                'wh': rr['主属仓'], 'group': rr['主属组']} for _, rr in g.iterrows()]
        topEmpIndex[f"{maj}|{reg}"] = arr

    # 按月 Top10（板块五随月份筛选联动，按月维度展示而非累计）
    topEmpIndexM = {}
    for ym_, sub_m in L_done.groupby('ym'):
        tg_m = sub_m.groupby(['三级部门', '四级部门', '工号', '姓名', '职位']).agg(
            补签天数=('done_repair', 'sum'),
            主属仓=('五级部门', lambda s: s.value_counts().sort_index().idxmax()),
            主属组=('六级部门', lambda s: s.value_counts().sort_index().idxmax()),
        ).reset_index()
        idx_m = {}
        for (maj, reg), g in tg_m.groupby(['三级部门', '四级部门']):
            g = g[g['补签天数'] > 3].sort_values('补签天数', ascending=False).head(10)
            idx_m[f"{maj}|{reg}"] = [{'count': int(rr['补签天数']), 'done': int(rr['补签天数']), 'ing': 0,
                                      'name': rr['姓名'], 'gong': rr['工号'], 'gongzhong': rr['职位'],
                                      'wh': rr['主属仓'], 'group': rr['主属组']} for _, rr in g.iterrows()]
        topEmpIndexM[ym_] = idx_m

    LABOR_EMP_KEYS = ['姓名', '工号', '工种', '考勤日期', '班次', '首打卡补签时间', '末打卡补签时间']
    LABOR_EMP_HEADERS = ['姓名', '工号', '工种', '考勤日期', '班次', '首打卡补签时间', '末打卡补签时间']
    LABOR_SUBTITLE = '维度：大区（劳务工架构）× 区域　|　口径（考勤为基，与正式工一致）：补签率 = 已补签数 ÷ 考勤记录总数（人日）；分母=全量考勤记录数，分子=首/末打卡补签时间非空且剔除 入职当天/西班牙区-其他/日本区-提前打卡/备注客观因素 的人日（9月起按补签记录文件口径）'

    LABOR_NOTE = """
    <div class="note-section">
      <div class="note-label">数据来源</div>
      <ul class="note-list">
        <li>合并 <code>劳务工补签-6月.xlsx</code>、<code>劳务工补签-7月.xlsx</code>、<code>考勤确认及时性劳务工（08.01-08.31）-.xlsx</code>、<code>考勤确认及时性劳务工（09.01-09.30）.xlsx</code> 的「劳务工-考勤表」sheet（均含 8/9 月补签率数据；下载文件名含「考勤确认及时性」但内部结构为劳务工-考勤表，与补签率模块口径一致）。</li>
        <li>劳务工无「补签申请」概念，本报告以「劳务工-考勤表」全量行作为考勤记录（人日）。<strong>已补签数</strong> = 该行「首打卡补签时间」或「末打卡补签时间」非空（即发生过补签），且剔除以下项后的人日数：<strong>① 补签原因=入职当天（含初次报道/首次报道）→ 全部剔除；② 西班牙区 补签原因=其他 → 剔除；③ 日本区 补签原因=提前打卡 → 剔除；④ 其余按「备注」剔除客观因素（无打卡机/考勤机/闸机故障/系统问题/消防/无工牌/司机在外 等）</strong>。</li>
        <li><strong>9月新口径</strong>：2026-09 月的补签原因取自《劳务工-补签记录-9月.xls》（OTWS 打卡数据），按「工号 + 打卡时间对应考勤日期」匹配考勤表确认区域，并要求该考勤行首/末打卡补签时间非空（补签已落账），按上述规则剔除后以（工号，考勤日期）去重计入已补签数。<strong>6/7/8 月暂无补签记录文件，暂维持旧口径（仅按修改原因剔除客观因素）</strong>，待补签记录文件补齐后统一重算。</li>
        <li><strong>大区映射规则</strong>：欧洲区 = 英国/德国/捷克/法国/波兰/西班牙/意大利；亚太区 = 澳洲/日本/韩国；其余区域统一归入美洲区。</li>
      </ul>
    </div>
    <div class="note-divider"></div>
    <div class="note-section">
      <div class="note-label">板块说明（考勤为基，与正式工口径一致）</div>
      <ul class="note-list">
        <li><strong>板块一~四</strong>：分母 = 考勤记录总数（人日，= 全量考勤行数）；分子 = 已补签数（首/末打卡补签时间非空且非客观因素）。其中 <strong>考勤记录总数 = 全部考勤人日</strong>、<strong>已补签数 = 已补签通过人日</strong>、<strong>补签率 = 已补签数 ÷ 考勤记录总数</strong>。结构与正式工一致（大区×区域×仓×组），不展示「应打卡合计 / 未完成」等冗余列。</li>
        <li><strong>剔除规则（2026-10-22 更新）</strong>：与正式工逻辑一致并新增区域特例——补签原因=入职当天（初次报道/首次报道）全部剔除；<strong>西班牙区 补签原因=其他</strong> 整体剔除；<strong>日本区 补签原因=提前打卡</strong> 剔除；其余按「备注」客观因素复用 is_top_exclude 剔除（无打卡机/考勤机/闸机故障/系统问题/消防/无工牌/司机在外 等视为客观无法打卡，从已补签数中剔除）。9月补签原因取自补签记录文件；6-8月暂按修改原因剔除客观因素。</li>
        <li><strong>板块四下钻</strong>：点击组可展开该组下已补签员工明细（每条=该员工某天被补签通过的考勤人日），展示姓名、工号、工种、考勤日期、班次、首打卡补签时间、末打卡补签时间。同一天同一班次的多条记录会合并为一行。</li>
        <li><strong>板块五 Top10</strong>：按区域取已补签考勤天数（人日）前 10 名员工（<strong>补签天数 &gt; 3 天</strong>，按所选月份统计，随顶部日期筛选联动，按月维度展示），附带主属仓、主属组。</li>
      </ul>
    </div>
    """

    # Excel 用：考勤为基全量聚合（跨月累加，与正式工 6 个补签率 sheet 同结构）
    _full = agg_period_labor_att(L)
    _emp_detail = L_done[['三级部门', '四级部门', '五级部门', '六级部门', '姓名', '工号', '职位', '考勤日期', '补签事由', '备注']].copy()
    _emp_detail['五级部门'] = _emp_detail['五级部门'].replace(['', 'nan', 'None', 'NaN'], '部门直属')
    _emp_detail['六级部门'] = _emp_detail['六级部门'].replace(['', 'nan', 'None', 'NaN'], '部门直属')
    _emp_detail['备注'] = _emp_detail['备注'].replace(['nan', 'None', 'NaN'], '')
    _emp_detail = _emp_detail.rename(columns={'三级部门': '大区', '四级部门': '区域', '五级部门': '仓', '六级部门': '组',
                                               '姓名': '姓名', '工号': '工号', '职位': '职位',
                                               '考勤日期': '考勤日期', '补签事由': '补签事由', '备注': '备注'})
    _emp_detail['审批状态'] = '已完成'
    _emp_detail = _emp_detail[['大区', '区域', '仓', '组', '姓名', '工号', '职位', '考勤日期', '补签事由', '备注', '审批状态']].to_dict('records')
    att_excel = {
        'major': _full['major'], 'detail': _full['detail'],
        'warehouse': _full['warehouse'], 'group': _full['group'],
        'emp_detail': _emp_detail, 'top': topEmpIndex,
    }

    return {
        'months': months_l, 'days': days_l, 'data': data_l,
        'empIndex': empIndex, 'empCount': empCount, 'topEmpIndex': topEmpIndex,
        'topEmpIndexM': topEmpIndexM,
        'empKeys': LABOR_EMP_KEYS, 'empHeaders': LABOR_EMP_HEADERS,
        'type': 'labor', 'subtitle': LABOR_SUBTITLE, 'noteHtml': LABOR_NOTE,
        'att_excel': att_excel,
    }

# 释放正式工阶段的大对象（pdf/sub 等原始明细），避免与劳务工读取叠加触发 OOM
import gc as _gc
for _v in ('pdf', 'sub', 'emp_all', 'roster', 'g_major', 'cnt'):
    if _v in globals():
        del globals()[_v]
_gc.collect()

labor_payload = build_labor_payload()

# ===== 劳务工补签率（考勤为基）Excel sheet：追加到同一工作簿，与正式工 6 个补签率 sheet 同结构 =====
_LMAJOR_ORDER = ['美洲区', '欧洲区', '亚太区']
_lmaj_idx = {m: i for i, m in enumerate(_LMAJOR_ORDER)}
_lx = labor_payload['att_excel']
with pd.ExcelWriter(OUT_XLSX, engine='openpyxl', mode='a', if_sheet_exists='new') as xw2:
    # 大区汇总
    _lm = pd.DataFrame([{'大区': r['name'], '考勤记录总数': r['total'], '已补签数': r['已完成'], '补签率': r['rate']} for r in _lx['major']])
    _lm['__o'] = _lm['大区'].map(_lmaj_idx).fillna(len(_LMAJOR_ORDER)).astype(int)
    _lm = _lm.sort_values('__o').drop(columns='__o').reset_index(drop=True)
    _lm.to_excel(xw2, sheet_name='劳务工_大区汇总', index=False)
    # 大区_区域明细
    _ld = pd.DataFrame([{'大区': r['major'], '区域': r['region'], '考勤记录总数': r['total'], '已补签数': r['已完成'], '补签率': r['rate']} for r in _lx['detail']])
    _ld['__o'] = _ld['大区'].map(_lmaj_idx).fillna(len(_LMAJOR_ORDER)).astype(int)
    _ld = _ld.sort_values(['__o', '区域']).drop(columns='__o').reset_index(drop=True)
    _ld.to_excel(xw2, sheet_name='劳务工_大区_区域明细', index=False)
    # 区域_仓明细
    _lw = pd.DataFrame([{'大区': r['major'], '区域': r['region'], '仓': r['wh'], '考勤记录总数': r['total'], '已补签数': r['已完成'], '补签率': r['rate']} for r in _lx['warehouse']])
    _lw['__o'] = _lw['大区'].map(_lmaj_idx).fillna(len(_LMAJOR_ORDER)).astype(int)
    _lw = _lw.sort_values(['__o', '区域', '仓']).drop(columns='__o').reset_index(drop=True)
    _lw.to_excel(xw2, sheet_name='劳务工_区域_仓明细', index=False)
    # 区域_仓_组明细
    _lg = pd.DataFrame([{'大区': r['major'], '区域': r['region'], '仓': r['wh'], '组': r['group'], '考勤记录总数': r['total'], '已补签数': r['已完成'], '补签率': r['rate']} for r in _lx['group']])
    _lg['__o'] = _lg['大区'].map(_lmaj_idx).fillna(len(_LMAJOR_ORDER)).astype(int)
    _lg = _lg.sort_values(['__o', '区域', '仓', '组']).drop(columns='__o').reset_index(drop=True)
    _lg.to_excel(xw2, sheet_name='劳务工_区域_仓_组明细', index=False)
    # 组下员工明细（考勤为基，每条=已补签通过考勤人日）
    _le = pd.DataFrame(_lx['emp_detail'])
    if not _le.empty:
        _le['__o'] = _le['大区'].map(_lmaj_idx).fillna(len(_LMAJOR_ORDER)).astype(int)
        _le = _le.sort_values(['__o', '区域', '仓', '组', '工号', '考勤日期']).drop(columns='__o').reset_index(drop=True)
    _le.to_excel(xw2, sheet_name='劳务工_组下员工明细', index=False)
    # 各区补签 Top10 员工（考勤为基：补签天数>3）
    _lt = []
    for rk, emps in _lx['top'].items():
        maj, reg = rk.split('|')
        for i, e in enumerate(emps, 1):
            _lt.append({'大区': maj, '区域': reg, '排名': i, '姓名': e['name'], '工号': e['gong'],
                        '职位': e.get('gongzhong', '—'), '主属仓': e['wh'], '主属组': e['group'], '补签天数': e['count']})
    _lt_df = pd.DataFrame(_lt) if _lt else pd.DataFrame(columns=['大区', '区域', '排名', '姓名', '工号', '职位', '主属仓', '主属组', '补签天数'])
    if not _lt_df.empty:
        _lt_df['__o'] = _lt_df['大区'].map(_lmaj_idx).fillna(len(_LMAJOR_ORDER)).astype(int)
        _lt_df = _lt_df.sort_values(['__o', '区域', '排名']).drop(columns='__o').reset_index(drop=True)
    _lt_df.to_excel(xw2, sheet_name='劳务工_各区补签Top10员工', index=False)
print("Excel（劳务工补签率·考勤为基）已追加:", OUT_XLSX)

# att_excel 仅用于 Excel 追加，不随 laborPayload 序列化进 HTML（避免体积膨胀 ~20MB 导致妙搭发布超限）
labor_payload.pop('att_excel', None)
del _lx

# ===== 考勤确认及时性（劳务工）看板数据 =====
ATTEND_FILES = {
    '2026-07': r"D:/Documents/Downloads/考勤确认及时性劳务工（07.01-07.31）(1).xlsx",
    '2026-06': r"D:/Documents/Downloads/考勤确认及时性劳务工（06.01-06.30）(1).xlsx",
}
ATTEND_PERIOD_LABELS = {'2026-07': '本期 2026-07', '2026-06': '上期 2026-06'}
# 劳务工考勤确认及时性（v2 明细）数据源（2026-09-15 起）：改用《劳务工工时》Excel 的「考勤」sheet
LABOR_GS_FILES = [
    r"D:/【每月数据处理！！】/3.工时数据处理/2026/6月（新）/1 数据收集/2.劳务工工时-20260702.xlsx",
    r"D:/【每月数据处理！！】/3.工时数据处理/2026/7月（新）/1 数据收集/2.劳务工工时-20260803.xlsx",
    r"D:/Documents/Desktop/AI做每月人力数据/T+1确认及时性/劳务工/劳务工-考勤记录-10.1-10.6-及时性.xlsx",
    r"D:/Documents/Desktop/AI做每月人力数据/T+1确认及时性/劳务工/劳务工-考勤记录-10.7-及时性.xlsx",
    r"D:/Documents/Desktop/AI做每月人力数据/T+1确认及时性/劳务工/劳务工-考勤记录-10.8-及时性.xlsx",
    r"D:/Documents/Desktop/AI做每月人力数据/T+1确认及时性/劳务工/劳务工-考勤记录-10.9-及时性.xlsx",
    r"D:/Documents/Desktop/AI做每月人力数据/T+1确认及时性/劳务工/劳务工-考勤记录-10.10-10.12-及时性.xlsx",
    r"D:/Documents/Desktop/AI做每月人力数据/T+1确认及时性/劳务工/劳务工-考勤记录-10.13-及时性.xlsx",
    r"D:/Documents/Desktop/AI做每月人力数据/T+1确认及时性/劳务工/劳务工-考勤记录-10.14-及时性.xlsx",
    r"D:/Documents/Desktop/AI做每月人力数据/T+1确认及时性/劳务工/劳务工-考勤记录-10.15-及时性.xlsx",
]
# 劳务工考勤确认「指定日期剔除」（用户 2026-10-22）：法国区四位劳务工对应日期考勤数据剔除（仅剔除指定日期，不影响其他日期）
LABOR_ATT_EXCLUDE_DATES = {
    ('FR083014', '2026-10-19'), ('FR091493', '2026-10-18'),
    ('FR086719', '2026-10-14'), ('FR092791', '2026-10-14'),
    ('FR093742', '2026-10-20'), ('FR092978', '2026-10-21'),
}
# 劳务工考勤确认率「按(工号,日期)不计未确认异常」白名单（与正式工 FORMAL_ATT_DATE_WHITELIST 同语义）：
# 保留考勤总数、计为已确认(sjqr=yqr, unconfirmed=0)，不计入未确认/未及时名单。
# SAV056776 / Grace Fnu / 萨凡纳5号仓 / 售后组 / 2026-11-10。
LABOR_ATT_DATE_WHITELIST = {
    ('SAV056776', '2026-11-10'),
    ('FR091592', '2026-11-09'),  # KANTE Aboubakari / 法国区巴黎7号仓交运组 / 下班未打卡,迟到18分钟（用户 2026-11-25 剔除异常）
    ('FR091667', '2026-12-09'),  # CISSE Demba / 法国区巴黎6号仓入库组 / 早退444分钟（用户 2026-12-11 剔除异常）
}
# 劳务工按(区域,日期)批量白名单：该区域该日全部未确认一律计为已确认（保留总数）。用户 2026-11-24：法国区 2026-11-10 全天劳务工不算异常。
LABOR_ATT_REGION_DATE_WHITELIST = {
    ('法国区', '2026-11-10'),
}
# 劳务工按(仓库,组,月份)整条剔除（分子分母全剔除）：用户 2026-11-19 指定
# 德国区 杜塞尔多夫20号仓 GOFO组 2026-11 全月（原 11-16 白名单作废）。
LABOR_ATT_WH_GROUP_EXCLUDE = {
    ('杜塞尔多夫20号仓', 'GOFO组', '2026-11'),
}
def _labor_att_excl(gong, date):
    g = str(gong).strip()
    if g == 'zt0021903' and str(date).startswith('2026-10'):   # 离职剔除（仅 10 月）
        return True
    if (g, str(date)[:10]) in LABOR_ATT_EXCLUDE_DATES:
        return True
    return False
ATTEND_MAJOR_ORDER = ['美洲区', '欧洲区', '亚太区', 'FBU HRBP Dept.']
# 考勤确认及时性 sheet 的「区域」口径与劳务工架构不同（如新泽西区/加州区/休斯顿区），按已知归属归入三大区
REGION_TO_MAJOR = {
    '亚特兰大区': '美洲区', '休斯顿区': '美洲区', '加州区': '美洲区', '加拿大区': '美洲区',
    '新泽西区': '美洲区', '芝加哥区': '美洲区', '萨凡纳区': '美洲区', '达拉斯区': '美洲区', '迈阿密区': '美洲区',
    '西雅图区': '美洲区', '诺福克区': '美洲区', '印第安纳区': '美洲区', '墨西哥区': '美洲区',
    '德国区': '欧洲区', '捷克区': '欧洲区', '法国区': '欧洲区', '波兰区': '欧洲区', '英国区': '欧洲区', '西班牙区': '欧洲区',
    '意大利区': '欧洲区',
    '澳洲区': '亚太区', '日本区': '亚太区', '韩国区': '亚太区',
}
# 收集未命中映射的区域，构建结束时告警，避免新增区域被静默归入「其他」
_UNMAPPED_REGIONS = {}


def _read_attend_sheet(path):
    from openpyxl import load_workbook
    wb = load_workbook(path, read_only=True, data_only=True)
    ws = wb['考勤确认及时性']
    recs = []
    for row in ws.iter_rows(values_only=True):
        reg, wh = row[1], row[2]
        if isinstance(wh, str) and wh != 'check' and isinstance(row[3], (int, float)):
            recs.append({
                '区域': reg, '仓库': wh,
                '应打卡次数': int(row[3] or 0),
                '实际打卡数': int(row[4] or 0),
                '应补签数': int(row[5] or 0),
                '已补签数': int(row[6] or 0),
                '考勤应确认数': int(row[7] or 0),
                '考勤实际确认数': int(row[8] or 0),
            })
    wb.close()
    return recs


def _agg_attend(recs):
    def block(rows):
        ydk = sum(r['应打卡次数'] for r in rows)
        ybq = sum(r['应补签数'] for r in rows)
        ybqd = sum(r['已补签数'] for r in rows)
        yqr = sum(r['考勤应确认数'] for r in rows)
        sjqr = sum(r['考勤实际确认数'] for r in rows)
        bqr = (ybq / ydk) if ydk else None
        qrl = (sjqr / yqr) if yqr else None
        return {'ydk': ydk, 'ybq': ybq, 'ybqd': ybqd, 'yqr': yqr, 'sjqr': sjqr, 'bqr': bqr, 'qrl': qrl}

    total = block(recs)
    major_map, region_map, wh_map = {}, {}, {}
    for r in recs:
        reg = r['区域']
        if reg and reg not in REGION_TO_MAJOR:
            _UNMAPPED_REGIONS[reg] = _UNMAPPED_REGIONS.get(reg, 0) + 1
        maj = REGION_TO_MAJOR.get(reg, '其他')
        major_map.setdefault(maj, []).append(r)
        region_map.setdefault((maj, r['区域']), []).append(r)
        wh_map.setdefault((maj, r['区域'], r['仓库']), []).append(r)
    major = [dict(major=m, **block(rs)) for m, rs in major_map.items()]
    region = [dict(major=m, region=rg, **block(rs)) for (m, rg), rs in region_map.items()]
    wh = [dict(major=m, region=rg, wh=w, **block(rs)) for (m, rg, w), rs in wh_map.items()]
    return {'total': total, 'major': major, 'region': region, 'wh': wh}


def build_attend_payload():
    periods_data = {k: _agg_attend(_read_attend_sheet(p)) for k, p in ATTEND_FILES.items()}
    # 区域排序：取两期并集，按本期(2026-07)应打卡次数降序
    base = periods_data['2026-07']
    reg_y = {}
    for r in base['region']:
        reg_y[(r['major'], r['region'])] = r['ydk']
    for k in periods_data:
        for r in periods_data[k]['region']:
            reg_y.setdefault((r['major'], r['region']), 0)
    region_order = {}
    for maj in ATTEND_MAJOR_ORDER:
        regs = sorted({rg for (m, rg) in reg_y if m == maj},
                      key=lambda rg: -reg_y.get((maj, rg), 0))
        region_order[maj] = regs
    # 仓排序：按本期应打卡次数降序
    wh_order = {}
    wh_y = {w['wh']: w['ydk'] for w in base['wh']}
    for r in base['wh']:
        wh_order.setdefault(r['major'] + '|' + r['region'], []).append(r['wh'])
    for k in wh_order:
        wh_order[k].sort(key=lambda w: -wh_y.get(w, 0))
    ATTEND_NOTE = (
        "<ul class='note-list'>"
        "<li><strong>数据来源</strong>：《考勤确认及时性劳务工（07.01-07.31）》与《考勤确认及时性劳务工（06.01-06.30）》的「考勤确认及时性」sheet，按区域×仓库聚合。</li>"
        "<li><strong>维度</strong>：区域按归属归入三大区（美洲区 / 欧洲区 / 亚太区）；加拿大区归入美洲区。区域口径与劳务工架构表存在差异（如新泽西区、加州区），已按物理仓归属对齐至三大区。</li>"
        "<li><strong>口径</strong>：补签率 = 应补签数 ÷ 应打卡次数；考勤确认率 = 考勤实际确认数 ÷ 考勤应确认数；各层级比率均按汇总值重算（非直接取源表行内比率）。应打卡次数 = 上下班卡×2。</li>"
        "<li><strong>对比</strong>：本期 = 2026-07，上期 = 2026-06；表格与卡片中「上」为上期值，Δpp 为百分点变化（补签率上升、考勤确认率下降均代表及时性变差）。</li>"
        "<li><strong>交互</strong>：点击「对比视图 / 本期 / 上期」切换；点击区域行可展开其下各仓明细。</li>"
        "</ul>"
    )
    return {
        'type': 'attend',
        'title': '考勤确认及时率（劳务工）',
        'subtitle': '维度：三大区 × 区域 × 仓　|　口径：补签率=应补签数÷应打卡次数，考勤确认率=考勤实际确认数÷考勤应确认数',
        'majorOrder': ATTEND_MAJOR_ORDER,
        'regionOrder': region_order,
        'whOrder': wh_order,
        'periods': [{'key': k, 'label': ATTEND_PERIOD_LABELS[k]} for k in ['2026-07', '2026-06']],
        'curKey': '2026-07', 'prevKey': '2026-06',
        'data': periods_data,
        'noteHtml': ATTEND_NOTE,
    }


# ===== 考勤确认及时性（劳务工）看板 v2：逐人逐日下钻（劳务工-考勤表）=====
# 复用 ATTEND_FILES；维度同 v1，但数据来自「劳务工-考勤表」逐日记录，支持选到具体日期 + 大区→区域→仓→组下钻
ATTEND_METRICS = ['ydk', 'sjk', 'ybq', 'sjq', 'yqr', 'sjqr', 'ldk']
ATTEND_METRIC_LABELS = {
    'ydk': '应打卡数', 'sjk': '实际打卡数', 'ybq': '应补签数', 'sjq': '实际补签数',
    'yqr': '应确认数', 'sjqr': '实际确认数', 'ldk': '漏打卡数',
}


def _read_attend_detail(path):
    from openpyxl import load_workbook
    wb = load_workbook(path, read_only=True, data_only=True)
    ws = wb['劳务工-考勤表']
    recs = []
    for row in ws.iter_rows(values_only=True):
        wh = row[7]
        d = row[10]
        if not (isinstance(wh, str) and wh) or not d:
            continue
        reg = row[6] if isinstance(row[6], str) else ''
        if reg and reg not in REGION_TO_MAJOR:
            _UNMAPPED_REGIONS[reg] = _UNMAPPED_REGIONS.get(reg, 0) + 1
        grp = row[8] if isinstance(row[8], str) and row[8] else '部门直属'
        try:
            recs.append({
                'date': str(d)[:10],
                'major': REGION_TO_MAJOR.get(reg, '其他'),
                'region': reg, 'wh': wh, 'grp': grp,
                'gong': row[3], 'name': row[2],
                'zg': row[4] if isinstance(row[4], str) else '',
                'ydk': int(row[44] or 0), 'sjk': int(row[45] or 0),
                'ybq': int(row[46] or 0), 'sjq': int(row[47] or 0),
                'yqr': int(row[48] or 0), 'sjqr': int(row[49] or 0),
                'ldk': int(row[50] or 0),
            })
        except Exception:
            continue
    wb.close()
    # 应补签数封顶：同一员工同一天合计最大 2（对应上下班两次打卡）
    from collections import defaultdict
    cap = defaultdict(lambda: [0, 0])
    out = []
    for r in recs:
        k = (r['gong'], r['date'])
        uy, us = cap[k]
        ny = min(uy + r['ybq'], 2)
        ns = min(us + r['sjq'], ny)
        rr = dict(r)
        rr['ybq'] = ny - uy
        rr['sjq'] = ns - us
        cap[k] = [ny, ns]
        out.append(rr)
    return out


def _read_attend_detail_gs(path):
    """从《劳务工工时》的「考勤」sheet 逐人逐日读取（该表无辅助列，按原始列推导指标）：
    考勤总数 yqr = 1/行；已确认数 sjqr = 确认状态 ∈ {已确认, 已复核}；
    应打卡数 ydk = 2/行（上下班各 1 次）；实际打卡数 sjk = 首/末打卡时间非空数（补签后已回填）；
    应补签数 ybq = 实际补签数 = 首/末补签时间非空数（补签后打卡时间已回填，未补签缺口本表不可见，按 0 计）；
    漏打卡数 ldk = ydk − sjk（本表基本为 0）。"""
    from openpyxl import load_workbook
    wb = load_workbook(path, read_only=True, data_only=True)
    ws = wb['考勤']
    recs = []
    untimely_details = []

    def _nz(v):
        return isinstance(v, str) and v.strip() != ''

    def _s(v, t=False):
        # None/空串 → '—'；时间对象 → HH:MM；其余转字符串
        if v is None:
            return '—'
        if isinstance(v, str):
            return v.strip() or '—'
        if t and hasattr(v, 'strftime'):
            return v.strftime('%H:%M')
        return str(v)

    for row in ws.iter_rows(values_only=True):
        wh = row[7]
        d = row[10]
        if not (isinstance(wh, str) and wh) or not d:
            continue
        ds = str(d)[:10]
        if not _re.match(r'^\d{4}-\d{2}-\d{2}$', ds):   # 跳过表头等非数据行
            continue
        reg = row[6] if isinstance(row[6], str) else ''
        if reg and reg not in REGION_TO_MAJOR:
            _UNMAPPED_REGIONS[reg] = _UNMAPPED_REGIONS.get(reg, 0) + 1
        grp = row[8] if isinstance(row[8], str) and row[8] else '部门直属'
        if (wh, grp, ds[:7]) in LABOR_ATT_WH_GROUP_EXCLUDE:   # 按(仓,组,月)整条剔除（分子分母全减）
            continue
        sjk = int(_nz(row[20])) + int(_nz(row[21]))          # 首/末打卡时间
        sq = int(_nz(row[31])) + int(_nz(row[34]))           # 首/末打卡补签时间
        qr = row[35] if isinstance(row[35], str) else ''     # 确认状态
        if (str(row[3]).strip(), ds) in LABOR_ATT_DATE_WHITELIST or (reg, ds) in LABOR_ATT_REGION_DATE_WHITELIST:
            qr = '已确认'   # 白名单：保留总数、计为已确认（含按区域批量白名单，如法国区11-10全天）
        recs.append({
            'date': ds,
            'major': REGION_TO_MAJOR.get(reg, '其他'),
            'region': reg, 'wh': wh, 'grp': grp,
            'gong': row[3], 'name': row[2],
            'zg': row[4] if isinstance(row[4], str) else '',
            'ydk': 2, 'sjk': sjk, 'ybq': sq, 'sjq': sq,
            'yqr': 1, 'sjqr': 1 if qr in ('已确认', '已复核') else 0,
            'ldk': 2 - sjk,
        })
        if qr not in ('已确认', '已复核'):
            untimely_details.append({
                'major': REGION_TO_MAJOR.get(reg, '其他'), 'region': reg, 'wh': wh, 'grp': grp,
                'date': ds,
                'row': [_s(row[2]), _s(row[3]), _s(row[4]), ds, _s(row[18]),
                        _s(row[20], t=True), _s(row[21], t=True), _s(qr),
                        _s(row[36]), _s(row[38])],
            })
    wb.close()
    # 应补签数封顶：同一员工同一天合计最大 2（对应上下班两次打卡）
    from collections import defaultdict
    cap = defaultdict(lambda: [0, 0])
    out = []
    for r in recs:
        k = (r['gong'], r['date'])
        uy, us = cap[k]
        ny = min(uy + r['ybq'], 2)
        ns = min(us + r['sjq'], ny)
        rr = dict(r)
        rr['ybq'] = ny - uy
        rr['sjq'] = ns - us
        cap[k] = [ny, ns]
        out.append(rr)
    return out, untimely_details


def _agg_attend_day(recs):
    major, detail, wh, grp = {}, {}, {}, {}
    for r in recs:
        m, rg, w, g = r['major'], r['region'], r['wh'], r['grp']
        for key, store, base in (
            (m, major, {'name': m}),
            ((m, rg), detail, {'major': m, 'region': rg}),
            ((m, rg, w), wh, {'major': m, 'region': rg, 'wh': w}),
            ((m, rg, w, g), grp, {'major': m, 'region': rg, 'wh': w, 'group': g}),
        ):
            e = store.get(key)
            if e is None:
                e = dict(base)
                store[key] = e
            for f in ATTEND_METRICS:
                e[f] = e.get(f, 0) + r[f]
    total = {f: sum(x.get(f, 0) for x in major.values()) for f in ATTEND_METRICS}
    # 按汇总值重算：未确认数 = 应确认数 - 实际确认数
    total['unconfirmed'] = total.get('yqr', 0) - total.get('sjqr', 0)
    for store in (major, detail, wh, grp):
        for e in store.values():
            e['unconfirmed'] = e.get('yqr', 0) - e.get('sjqr', 0)
    return {'total': total, 'major': list(major.values()),
            'detail': list(detail.values()), 'warehouse': list(wh.values()),
            'group': list(grp.values())}


def build_attend_payload_v2():
    all_recs = []
    untimely_details = []
    for p in LABOR_GS_FILES:
        _recs, _uts = _read_attend_detail_gs(p)
        # 离职员工剔除（用户 2026-10-22）：西班牙区 ZHANG NAN / zt0021903 已于 2026-09 底离职，剔除其 2026-10 全部考勤确认率数据
        # 指定日期剔除（用户 2026-10-22）：法国区四位劳务工对应日期考勤数据剔除
        _recs = [x for x in _recs if not _labor_att_excl(x['gong'], x['date'])]
        for x in _recs:
            if (str(x['gong']).strip(), str(x['date'])[:10]) in LABOR_ATT_DATE_WHITELIST:
                x['sjqr'] = x.get('yqr', x.get('sjqr', 0))   # 白名单：保留总数、计为已确认
        _uts = [u for u in _uts if not _labor_att_excl(u['row'][1], u['date'])]
        _uts = [u for u in _uts if not (str(u['row'][1]).strip(), str(u['date'])[:10]) in LABOR_ATT_DATE_WHITELIST]
        all_recs.extend(_recs)
        untimely_details.extend(_uts)
    if _UNMAPPED_REGIONS:
        print('[警告] 以下区域未命中 REGION_TO_MAJOR，已被归入「其他」，请补映射：')
        for k, v in sorted(_UNMAPPED_REGIONS.items(), key=lambda x: -x[1]):
            print(f'    {k!r}  {v} 行')
    # 按日分组
    from collections import defaultdict
    by_day = defaultdict(list)
    for r in all_recs:
        by_day[r['date']].append(r)
    days_l = sorted(by_day)
    months_l = sorted({d[:7] for d in days_l})
    data_l = {}
    for d in days_l:
        _blk = _agg_attend_day(by_day[d])
        # 压缩：劳务工及时率日块仅保留 未确认数(unconfirmed>0) 的 仓/组 行（与正式工及时率日块同口径——
        # 有未及时确认人员的仓/组才展示明细，无的不展示；大区/区域两级全量保留保证合计正确）。
        # 该视图日/周/月均由前端 aggRangeAttend 聚合日块渲染，故此过滤对三种模式一致生效。
        # 未压缩时日块仓/组 8454/36193 行(119天口径) 占 7.13MB，过滤后约 -96%。
        _blk['warehouse'] = [w for w in _blk['warehouse'] if w.get('unconfirmed', 0) > 0]
        _blk['group'] = [g for g in _blk['group'] if g.get('unconfirmed', 0) > 0]
        data_l[d] = _blk

    # 员工明细（全期，按 大区|区域|仓|组 聚合，每组限 50 条；下钻展示用）
    emp_agg = defaultdict(lambda: {'name': '', 'zg': '', 'ydk': 0, 'sjk': 0, 'ybq': 0,
                                    'sjq': 0, 'yqr': 0, 'sjqr': 0, 'ldk': 0})
    for r in all_recs:
        k = (r['major'], r['region'], r['wh'], r['grp'], r['gong'])
        a = emp_agg[k]
        a['name'] = r['name']
        a['zg'] = r['zg']
        for f in ATTEND_METRICS:
            a[f] += r[f]
    EMP_DETAIL_CAP = 50
    empIndex, empCount = {}, {}
    for (m, rg, w, g, gong), a in emp_agg.items():
        gk = f"{m}|{rg}|{w}|{g}"
        empCount[gk] = empCount.get(gk, 0) + 1
        if len(empIndex.get(gk, [])) < EMP_DETAIL_CAP:
            _unc = a['yqr'] - a['sjqr']
            _rate = round(a['sjqr'] / a['yqr'] * 100, 1) if a['yqr'] else 0
            empIndex.setdefault(gk, []).append(
                [a['name'], gong, a['zg'], a['yqr'], a['sjqr'], _unc, _rate])
    ATTEND_EMP_HEADERS = ['姓名', '工号', '工种', '考勤总数', '已确认数', '未确认数', '及时确认率(%)']

    # 组行角标：未及时确认明细索引（按 大区|区域|仓|组 分组，每组最多 50 条，全量计数另存；行尾附 ym/ymd 供前端按时间范围过滤）
    ATT_UNTIMELY_HEADERS = ['姓名', '工号', '工种', '考勤日期', '班次', '首打卡时间', '末打卡时间',
                            '确认状态', '考勤状态', '考勤异常原因']
    att_emp_index, att_emp_count = {}, {}
    for u in untimely_details:
        k = u['major'] + '|' + u['region'] + '|' + u['wh'] + '|' + u['grp']
        att_emp_count[k] = att_emp_count.get(k, 0) + 1
        if len(att_emp_index.get(k, [])) < EMP_DETAIL_CAP:
            att_emp_index.setdefault(k, []).append(u['row'] + [u['date'][:7], u['date']])
    for _k in att_emp_index:
        att_emp_index[_k].sort(key=lambda e: e[-1], reverse=True)  # 按考勤日期降序
    print('[劳务工及时率] 组角标未及时明细：%d 条，覆盖 %d 个组' % (
        sum(att_emp_count.values()), len(att_emp_count)))

    # Top 员工（按 大区|区域 聚合，未确认数（确认状态非 已确认/已复核）降序取前 10）
    top_by = defaultdict(list)
    for (m, rg, w, g, gong), a in emp_agg.items():
        top_by[(m, rg)].append({'name': a['name'], 'gong': gong, 'zg': a['zg'],
                                'wh': w, 'group': g, 'unc': a['yqr'] - a['sjqr']})
    topEmpIndex = {}
    for (m, rg), lst in top_by.items():
        lst = [x for x in lst if x['unc'] > 3]
        lst.sort(key=lambda x: -x['unc'])
        topEmpIndex[f"{m}|{rg}"] = lst[:10]

    # 劳务工考勤准确率 Top10：按漏打卡数（ldk）排序
    top_by_ldk = defaultdict(list)
    for (m, rg, w, g, gong), a in emp_agg.items():
        top_by_ldk[(m, rg)].append({'name': a['name'], 'gong': gong, 'zg': a['zg'],
                                    'wh': w, 'group': g, 'ldk': a['ldk']})
    topEmpIndexLdk = {}
    for (m, rg), lst in top_by_ldk.items():
        lst = [x for x in lst if x['ldk'] > 3]
        lst.sort(key=lambda x: -x['ldk'])
        topEmpIndexLdk[f"{m}|{rg}"] = lst[:10]

    # 按月 Top10（用户 2026-10-10：板块五随月份筛选联动，按月维度展示而非累计）
    _emp_m = defaultdict(lambda: defaultdict(lambda: dict({'name': '', 'zg': ''}, **{f: 0 for f in ATTEND_METRICS})))
    for r in all_recs:
        a = _emp_m[r['date'][:7]][(r['major'], r['region'], r['wh'], r['grp'], r['gong'])]
        a['name'] = r['name']
        a['zg'] = r['zg']
        for f in ATTEND_METRICS:
            a[f] += r[f]
    topEmpIndexM, topEmpIndexLdkM = {}, {}
    for ym_, emp_m in _emp_m.items():
        tb_m, tl_m = defaultdict(list), defaultdict(list)
        for (m, rg, w, g, gong), a in emp_m.items():
            tb_m[(m, rg)].append({'name': a['name'], 'gong': gong, 'zg': a['zg'],
                                  'wh': w, 'group': g, 'unc': a['yqr'] - a['sjqr']})
            tl_m[(m, rg)].append({'name': a['name'], 'gong': gong, 'zg': a['zg'],
                                  'wh': w, 'group': g, 'ldk': a['ldk']})
        i1, i2 = {}, {}
        for (m, rg), lst in tb_m.items():
            lst = [x for x in lst if x['unc'] > 3]
            lst.sort(key=lambda x: -x['unc'])
            i1[f"{m}|{rg}"] = lst[:10]
        for (m, rg), lst in tl_m.items():
            lst = [x for x in lst if x['ldk'] > 3]
            lst.sort(key=lambda x: -x['ldk'])
            i2[f"{m}|{rg}"] = lst[:10]
        topEmpIndexM[ym_] = i1
        topEmpIndexLdkM[ym_] = i2

    ATTEND_SUBTITLE = ('维度：三大区 × 区域 × 仓 × 组（逐人逐日）　|　'
                       '口径：考勤确认及时率 = 已确认数 ÷ 考勤总数；'
                       '未确认数 = 考勤总数 − 已确认数')
    ATTEND_NOTE_V2 = """
    <div class="note-section">
      <div class="note-label">数据来源</div>
      <ul class="note-list">
        <li>六/七月考勤来自两份《劳务工工时》Excel（2.劳务工工时-20260702 / 20260803）的「考勤」sheet；十月考勤来自《劳务工-考勤记录-10.1-10.6-及时性》《劳务工-考勤记录-10.7-及时性》《劳务工-考勤记录-10.8-及时性》《劳务工-考勤记录-10.9-及时性》《劳务工-考勤记录-10.10-10.12-及时性》《劳务工-考勤记录-10.13-及时性》《劳务工-考勤记录-10.14-及时性》《劳务工-考勤记录-10.15-及时性》的「考勤」sheet（均为 2026-10.1–10.15 逐人逐日原始考勤记录）。</li>
        <li>区域按物理仓归属归入三大区（美洲区 / 欧洲区 / 亚太区；加拿大区归美洲区），与劳务工架构口径一致。</li>
      </ul>
    </div>
    <div class="note-divider"></div>
    <div class="note-section">
      <div class="note-label">板块说明</div>
      <ul class="note-list">
        <li><strong>板块一~四</strong>：按所选日期/月份对 考勤总数 / 已确认数 / 未确认数 求和，结构同正式工考勤确认及时率看板（大区×区域×仓×组）。</li>
        <li><strong>考勤确认及时率</strong>：考勤总数 = 考勤记录条数（每人每日 1 条）；已确认数 = 确认状态为「已确认 / 已复核」的记录数；未确认数 = 考勤总数 − 已确认数（含「未确认 / 已驳回」）；及时确认率 = 已确认数 ÷ 考勤总数（均按所选范围汇总值重算）。</li>
        <li><strong>板块四下钻</strong>：点击组可展开该组「未及时确认」员工明细（姓名/工号/工种/考勤日期/班次/首末打卡/确认状态/考勤状态/考勤异常原因），随日期/月份筛选联动，按考勤日期降序，每组最多展示 50 条。</li>
        <li><strong>板块五 Top10</strong>：按区域取未确认数前 10 名员工，<strong>按所选月份统计（随顶部日期筛选联动，按月维度展示）</strong>，附主属仓、主属组。</li>
      </ul>
    </div>
    """
    return {
        'type': 'laborAtt',
        'title': '考勤确认及时率（劳务工）',
        'subtitle': ATTEND_SUBTITLE,
        'majorOrder': ATTEND_MAJOR_ORDER,
        'regionOrder': REGION_ORDER,
        'months': months_l, 'days': days_l, 'data': data_l,
        'empIndex': att_emp_index, 'empCount': att_emp_count, 'topEmpIndex': topEmpIndex,
        'topEmpIndexM': topEmpIndexM,
        'topEmpIndexLdk': topEmpIndexLdk,
        'topEmpIndexLdkM': topEmpIndexLdkM,
        'empHeaders': ATT_UNTIMELY_HEADERS,
        'metrics': ATTEND_METRICS, 'metricLabels': ATTEND_METRIC_LABELS,
        'cols': [
            {'key': 'yqr', 'label': '考勤总数'},
            {'key': 'sjqr', 'label': '已确认数'},
            {'key': 'unconfirmed', 'label': '未确认数'},
            {'pct': True, 'num': 'sjqr', 'den': 'yqr', 'label': '及时确认率'},
        ],
        'noteHtml': ATTEND_NOTE_V2,
    }


attend_payload = build_attend_payload_v2()
attend_json = json.dumps(attend_payload, ensure_ascii=False, separators=(',', ':'))

# ===== 考勤确认及时性（劳务工）看板数据写入 Excel（在已生成的 xlsx 上追加 sheet）=====
# 注意：Excel 用 v1 聚合结构（按 2026-07 / 2026-06 两期），HTML 用 v2 逐日下钻结构
import pandas as pd
_attd = build_attend_payload()['data']
_ac, _ap = _attd['2026-07'], _attd['2026-06']

def _pct(v):
    return None if v is None else round(v * 100, 1)

def _attend_df(level):
    cm = {(x['major'], x.get('region'), x.get('wh')): x for x in _ac[level]}
    pm = {(x['major'], x.get('region'), x.get('wh')): x for x in _ap[level]}
    keys = sorted(set(cm) | set(pm),
                  key=lambda k: (ATTEND_MAJOR_ORDER.index(k[0]) if k[0] in ATTEND_MAJOR_ORDER else 99, str(k[1])))
    rows = []
    for k in keys:
        c, p = cm.get(k), pm.get(k)
        r = {'大区': k[0]}
        if level in ('region', 'wh'):
            r['区域'] = k[1]
        if level == 'wh':
            r['仓'] = k[2]
        r['应打卡次数(本期)'] = c['ydk'] if c else None
        r['应补签数(本期)'] = c['ybq'] if c else None
        r['补签率(本期)%'] = _pct(c['bqr']) if c else None
        r['考勤确认率(本期)%'] = _pct(c['qrl']) if c else None
        r['应打卡次数(上期)'] = p['ydk'] if p else None
        r['应补签数(上期)'] = p['ybq'] if p else None
        r['补签率(上期)%'] = _pct(p['bqr']) if p else None
        r['考勤确认率(上期)%'] = _pct(p['qrl']) if p else None
        r['补签率Δpp'] = round((c['bqr'] - p['bqr']) * 100, 1) if (c and p and c['bqr'] is not None and p['bqr'] is not None) else None
        r['考勤确认率Δpp'] = round((c['qrl'] - p['qrl']) * 100, 1) if (c and p and c['qrl'] is not None and p['qrl'] is not None) else None
        rows.append(r)
    return pd.DataFrame(rows)

_att_major = _attend_df('major')
_att_region = _attend_df('region')
_att_wh = _attend_df('wh')
_tot = {'大区': '合计', '应打卡次数(本期)': _ac['total']['ydk'], '应补签数(本期)': _ac['total']['ybq'],
        '补签率(本期)%': _pct(_ac['total']['bqr']), '考勤确认率(本期)%': _pct(_ac['total']['qrl']),
        '应打卡次数(上期)': _ap['total']['ydk'], '应补签数(上期)': _ap['total']['ybq'],
        '补签率(上期)%': _pct(_ap['total']['bqr']), '考勤确认率(上期)%': _pct(_ap['total']['qrl']),
        '补签率Δpp': round((_ac['total']['bqr'] - _ap['total']['bqr']) * 100, 1),
        '考勤确认率Δpp': round((_ac['total']['qrl'] - _ap['total']['qrl']) * 100, 1)}
_att_major = pd.concat([_att_major, pd.DataFrame([_tot])], ignore_index=True)

from openpyxl import load_workbook as _load_wb
_wbx = _load_wb(OUT_XLSX)
for _sn in ('考勤确认及时性_大区', '考勤确认及时性_区域', '考勤确认及时性_仓'):
    if _sn in _wbx.sheetnames:
        del _wbx[_sn]
_wbx.save(OUT_XLSX)
with pd.ExcelWriter(OUT_XLSX, engine='openpyxl', mode='a', if_sheet_exists='replace') as xw:
    _att_major.to_excel(xw, sheet_name='考勤确认及时性_大区', index=False)
    _att_region.to_excel(xw, sheet_name='考勤确认及时性_区域', index=False)
    _att_wh.to_excel(xw, sheet_name='考勤确认及时性_仓', index=False)
print("Excel 已追加考勤确认及时性 sheet（大区/区域/仓）")

# ===== 正式工 考勤确认及时性（数据源：正式工-考勤记录）=====
# 口径（用户确认 2026-09-04）：
#   未及时确认考勤 = 考勤状态=异常 且 (异常备注 不含 迟到/早退)；及时确认率 = (考勤总数 - 未及时确认) ÷ 考勤总数（分母为全部考勤）
#   维度：三级部门=大区；四级部门=区域（去 HRBP部/行政部/渠道部/交付管理部/商务部/财务部 后缀后归入三大区）；五级=仓；六级=组
FORMAL_ATT_FILES = [
    r'D:\Documents\Downloads\正式工-7月考勤记录.xlsx',
    r'D:\Documents\Downloads\正式工-6月考勤记录.xlsx',
    r'D:\Documents\Desktop\AI做每月人力数据\T+1确认及时性\正式工\正式工-考勤记录-10.1-10.6-及时性.xlsx',
    r'D:\Documents\Desktop\AI做每月人力数据\T+1确认及时性\正式工\正式工-考勤记录-10.7-及时性.xlsx',
    r'D:\Documents\Desktop\AI做每月人力数据\T+1确认及时性\正式工\正式工-考勤记录-10.8-及时性.xlsx',
    r'D:\Documents\Desktop\AI做每月人力数据\T+1确认及时性\正式工\正式工-考勤记录-10.9-及时性.xlsx',
    r'D:\Documents\Desktop\AI做每月人力数据\T+1确认及时性\正式工\正式工-考勤记录-10.10-10.12-及时性.xlsx',
    r'D:\Documents\Desktop\AI做每月人力数据\T+1确认及时性\正式工\正式工-考勤记录-10.13-及时性.xlsx',
    r'D:\Documents\Desktop\AI做每月人力数据\T+1确认及时性\正式工\正式工-考勤记录-10.14-及时性.xlsx',
    r'D:\Documents\Desktop\AI做每月人力数据\T+1确认及时性\正式工\正式工-考勤记录-10.15-及时性.xlsx',
]
FORMAL_ATT_SHEET = '考勤记录'


def _formal_major(l3, l4):
    l3 = str(l3).strip()
    l4 = str(l4).strip()
    if l3 in ('欧洲区', '美洲区', '亚太区'):
        return l3
    core = _re.sub(r'(HRBP部|行政部|渠道部|交付管理部|商务部|财务部)$', '', l4)
    if core in ('欧洲区', '美洲区', '亚太区'):
        return core
    if core in REGION_TO_MAJOR:
        return REGION_TO_MAJOR[core]
    for _maj in ('欧洲区', '美洲区', '亚太区'):
        if l4.startswith(_maj):
            return _maj
    return '其他'


def _fs(v):
    """NaN 安全转字符串"""
    return str(v).strip() if pd.notna(v) else ''


FORMAL_UNTIMELY_DETAILS = []  # 未及时确认员工明细（用于组行角标展开，2026-09-18）

# 正式工 HRBP 大区剔除组（用户 2026-10-10 口径）：国内HRBP组、美洲支持bp组(美洲支持HRBP组)、欧亚支持bp组 不纳入
FORMAL_HRBP_EXCLUDE = {'国内HRBP组', '美洲支持HRBP组', '美洲支持bp组', '欧亚支持bp组', '欧亚支持HRBP组'}
# 正式工「其他」大区（非三大区/非HRBP）整类剔除（用户 2026-10-10 口径）
FORMAL_OTHER_MAJORS = {'海外销售部', '渠道管理部', 'LD 法务部', 'FBU技术部', '平台业务部', '品牌客户部'}
# 正式工考勤确认「白名单」员工（用户 2026-10-16）：该员工会申请白名单，其考勤确认统一算 正常/及时，不计入异常与未及时确认
FORMAL_ATT_WHITELIST = {'zt0022905'}
# 正式工考勤确认「离职剔除」员工（用户 2026-10-22）：西班牙区 ZHANG NAN / zt0021903 已于 2026-09 底离职，剔除其 2026-10 全部考勤确认率数据（仅 10 月，6/7 月在职不受影响）
FORMAL_ATT_EXCLUDE_OCT = {'zt0021903'}
# 正式工考勤确认「全期剔除」员工（用户 2026-10-27）：张剑卫（David）/ zt0022056 整体考勤数据剔除，不计入考勤确认及时率分母及未及时确认名单（6/7/10 月全期）
FORMAL_ATT_EXCLUDE_EMPS = {'zt0022056'}
# 正式工考勤确认「按(工号,日期)整条剔除」（用户 2026-11-17）：该员工该日整条考勤数据从分母剔除
# （total/normal/abnormal/untimely 全不计，与 FORMAL_ATT_DATE_WHITELIST 的"保留总数计正常"口径不同）。
# zt0021853 / Ullah Asad / 意大利区米兰1号仓拣货组：2026-11-13、2026-11-16。
FORMAL_ATT_EXCLUDE_DATES = {('zt0021853', '2026-11-13'), ('zt0021853', '2026-11-16'), ('zt0021853', '2026-11-20'), ('zt0021853', '2026-11-23'), ('zt0022107', '2026-11-04'), ('zt0022107', '2026-11-05'), ('zt0022107', '2026-11-06'), ('zt0022107', '2026-11-09'), ('zt0022107', '2026-11-10'), ('zt0023211', '2026-12-08')}  # 2026-12-17 Romain POUSSET 法国区巴黎5号仓入库组 12-08 缺少首打卡和末打卡 整条剔除(分子分母都减)
# 2026-12-21 Šimek David zt0021912 捷克区卡派组 2026-12 整月整条剔除(分子分母全减): FORMAL_ATT_EXCLUDE_MONTHS = {('zt0021912','2026-12')}
FORMAL_ATT_EXCLUDE_MONTHS = {('zt0021912','2026-12')}
# 正式工按(五级部门=仓库, 日期)整条剔除（分子分母全减）：用户 2026-11-26 指定 法国区 巴黎2号仓 11-24 全天正式工数据剔除。
FORMAL_ATT_WH_DATE_EXCLUDE = {('巴黎2号仓', '2026-11-24')}
# 正式工按(仓库,日期区间)白名单（异常改正常/及时,保留总数）：用户 2026-11-30 指定 温哥华2号仓/3号仓 11-23~25。
FORMAL_ATT_WH_RANGE_WHITELIST = [
    ('温哥华2号仓', '2026-11-23', '2026-11-25'),
    ('温哥华3号仓', '2026-11-23', '2026-11-25'),
]
# 正式工按(区域,日期)白名单：该区域该日全部考勤记录不算异常（异常改正常/计及时，保留 total）。
# 用户 2026-12-16：休斯顿区 2026-12-12 全天不算异常。
FORMAL_ATT_REGION_DATE_WHITELIST = {
    ('休斯顿区', '2026-12-12'),
}
# 正式工「离职后整条剔除」(用户 2026-11-18): 工号->离职生效日, 该日(含)及之后整条考勤数据从分母剔除。
# zt0023023 / Sen YANG / 法国区巴黎6号仓理货组: 2026-11-16(含)及之后已离职。
FORMAL_ATT_LEAVE_FROM = {'zt0023023': '2026-11-16'}
# 正式工考勤确认「指定日期白名单」（用户 2026-10-22）：特定员工特定日期考勤人工确认为及时（保留记录、计为正常/及时，不计未确认）。
#   西班牙区 Chen Peng / zt0021580 于 2026-10-19 异常(缺少首打卡)经核实为及时确认。
FORMAL_ATT_DATE_WHITELIST = {'zt0022345','2026-12-01', ('zt0020906','2026-11-10'), ('zt0021580','2026-10-19'), ('zt0022176','2026-11-02'), ('zt0022348','2026-11-09'), ('zt0022348','2026-11-10'), ('zt0022754','2026-11-13'), ('zt0023023','2026-11-03'), ('zt0023345','2026-11-16'),
    # 用户 2026-11-24：Ying HUANG zt15752 11月5条 + Yixuan DU zt0023339 11月3条 + 法国区11-10其他3人（异常改正常/及时）
    ('zt15752','2026-11-02'), ('zt15752','2026-11-03'), ('zt15752','2026-11-04'), ('zt15752','2026-11-05'), ('zt15752','2026-11-16'),
    ('zt0023339','2026-11-18'), ('zt0023339','2026-11-19'), ('zt0023339','2026-11-20'),
    ('zt0022766','2026-11-10'), ('zt0022976','2026-11-10'), ('zt0021413','2026-11-10'),
    # 用户 2026-12-02：4 人指定日期考勤异常不算异常（异常改正常/及时，保留 total）
    ('zt0018866','2026-11-21'), ('zt0023140','2026-11-21'), ('zt0019128','2026-11-20'), ('zt0022434','2026-11-30'),
    # 用户 2026-12-03：zt0023278 Jiatong CAI（法国区）11-02/03/29 考勤异常剔除算及时
    ('zt0023278','2026-11-02'), ('zt0023278','2026-11-03'), ('zt0023278','2026-11-29'),
    # 2026-12-07: IQBAL NASIR zt0022053 12-03/12-04, SHAO SHENGZHU zt0021992 12-02 attendance anomaly whitelist (keep total, normal+timely)
    ('zt0022053','2026-12-03'), ('zt0022053','2026-12-04'), ('zt0021992','2026-12-02'),
    # 2026-12-08: SULUN FUNG zt0018937 (Canada Toronto-8 picking) 12-01/02/03 attendance anomaly whitelist
    ('zt0018937','2026-12-01'), ('zt0018937','2026-12-02'), ('zt0018937','2026-12-03')}
# 2026-12-07: ALFIO D'URSO zt0022348 whole Dec 2026 attendance anomaly whitelist
FORMAL_ATT_MONTH_WHITELIST = {('zt0022348','2026-12')}
# 直接上级休假豁免白名单（用户 2026-12-03）：上级休假≤24h且员工考勤日期在休假区间内→异常改正常/及时，保留total。
# 命中清单由休假流程-11月.xlsx + 花名册-11月.xlsx + 正式工不及时明细求交得到，固化在 JSON 真源文件。
try:
    with open(WS + r'\_leave_exempt_rules.json', encoding='utf-8') as _f:
        FORMAL_LEAVE_EXEMPT = {(str(x[0]).strip(), str(x[1]).strip()) for x in json.load(_f)}
except Exception:
    FORMAL_LEAVE_EXEMPT = set()


def _build_formal_recs():
    recs = []
    excluded = {'财务部': 0, '四级部门为空': 0, 'HRBP剔除-国内/支持组': 0, '其他(非三大区/HRBP)': 0, '离职剔除-10月': 0}
    for f in FORMAL_ATT_FILES:
        df = pd.read_excel(f, sheet_name=FORMAL_ATT_SHEET)
        df['_d'] = pd.to_datetime(df['考勤日期'], errors='coerce')
        for _, r in df.iterrows():
            d = r['_d']
            if pd.isna(d):
                continue
            # 空部门保持 ''，避免 str(NaN) 产生 'nan' 区域
            l3 = str(r['三级部门']).strip() if pd.notna(r['三级部门']) else ''
            l4 = str(r['四级部门']).strip() if pd.notna(r['四级部门']) else ''
            # 剔除财务部（FBU财务部 / ××区财务部），口径：考勤确认及时率不看财务（用户确认 2026-09-17）
            if ('财务部' in l3) or ('财务部' in l4):
                excluded['财务部'] += 1
                continue
            if l3 == 'FBU HRBP Dept.':
                # HRBP 部单独成大区；剔除 国内HRBP组、美洲支持bp组(美洲支持HRBP组)、欧亚支持bp组（用户 2026-10-10 口径）
                if l4 in FORMAL_HRBP_EXCLUDE:
                    excluded['HRBP剔除-国内/支持组'] += 1
                    continue
                major = 'FBU HRBP Dept.'
                region = l4
            else:
                # 四级部门为空无法归属区域，剔除（即此前区域下拉里出现的 "nan"，用户确认 2026-09-17）
                if not l4:
                    excluded['四级部门为空'] += 1
                    continue
                major = _formal_major(l3, l4)
                # 其他大区（海外销售部/渠道管理部/LD法务部/FBU技术部/平台业务部/品牌客户部等）整类剔除（用户 2026-10-10 口径）
                if major == '其他' or l3 in FORMAL_OTHER_MAJORS:
                    excluded['其他(非三大区/HRBP)'] += 1
                    continue
                core = _re.sub(r'(HRBP部|行政部|渠道部|交付管理部|商务部|财务部)$', '', l4)
                region = core if core else l4
            wh = r['五级部门'] if pd.notna(r['五级部门']) else '部门直属'
            grp = r['六级部门'] if pd.notna(r['六级部门']) else '部门直属'
            gong = str(r['工号']) if pd.notna(r['工号']) else ''
            # 全期剔除员工（用户 2026-10-27）：张剑卫（David）/ zt0022056 整体考勤数据剔除，不计入考勤确认及时率分母及未及时确认名单
            if gong in FORMAL_ATT_EXCLUDE_EMPS:
                excluded['全期剔除'] = excluded.get('全期剔除', 0) + 1
                continue
            # 按(工号,日期)整条剔除（用户 2026-11-17）：该员工该日整条数据从分母剔除
            if (gong, d.strftime('%Y-%m-%d')) in FORMAL_ATT_EXCLUDE_DATES:
                excluded['指定日期整条剔除'] = excluded.get('指定日期整条剔除', 0) + 1
                continue
            if (gong, d.strftime('%Y-%m')) in FORMAL_ATT_EXCLUDE_MONTHS:  # 按(工号,月)整条剔除（用户 2026-12-21 zt0021912 12月）
                excluded['指定月份整条剔除'] = excluded.get('指定月份整条剔除', 0) + 1
                continue
            if (wh, d.strftime('%Y-%m-%d')) in FORMAL_ATT_WH_DATE_EXCLUDE:  # 按(仓,日期)整条剔除（用户 2026-11-26 巴黎2号仓11-24）
                excluded['指定仓日期整条剔除'] = excluded.get('指定仓日期整条剔除', 0) + 1
                continue
            # 离职后整条剔除（用户 2026-11-18）：该日(含)及之后不计入分母
            if gong in FORMAL_ATT_LEAVE_FROM and d.strftime('%Y-%m-%d') >= FORMAL_ATT_LEAVE_FROM[gong]:
                excluded['离职后整条剔除'] = excluded.get('离职后整条剔除', 0) + 1
                continue
            # 离职员工剔除（用户 2026-10-22）：西班牙区 ZHANG NAN / zt0021903 已于 2026-09 底离职，剔除其 2026-10 全部考勤确认率数据
            if gong in FORMAL_ATT_EXCLUDE_OCT and d.strftime('%Y-%m') == '2026-10':
                excluded['离职剔除-10月'] = excluded['离职剔除-10月'] + 1
                continue
            status = str(r['考勤状态'])
            is_abn = (status == '异常')
            untimely = False
            if is_abn:
                yc = str(r['异常备注'])
                bz = str(r['备注'])
                has_lc = ('迟到' in yc or '早退' in yc or '迟到' in bz or '早退' in bz)
                untimely = not has_lc
                # 捷克区特殊口径（用户 2026-10-10）：首打卡与末打卡均为空时视为及时确认，不计入未及时
                if untimely and region == '捷克区':
                    _fc = r['首打卡'] if pd.notna(r['首打卡']) else ''
                    _lc = r['末打卡'] if pd.notna(r['末打卡']) else ''
                    if not str(_fc).strip() and not str(_lc).strip():
                        untimely = False
                # 新口径（用户 2026-10-13）：异常记录若首打卡与末打卡均存在、且异常说明为空白（空或「空白」），视为已及时确认，不计入未及时
                if untimely:
                    _fc2 = _fs(r['首打卡']); _lc2 = _fs(r['末打卡'])
                    _yc2 = _fs(r['异常备注'])
                    if _fc2 and _lc2 and (_yc2 == '' or _yc2 == '空白'):
                        untimely = False
            # 白名单员工（用户 2026-10-16）：统一算 正常/及时，不计入异常与未及时确认
            if gong in FORMAL_ATT_WHITELIST:
                status = '正常'; is_abn = False; untimely = False
            # 指定日期白名单（用户 2026-10-22）：特定员工特定日期考勤算作及时确认（保留记录、计为正常）
            if (gong, d.strftime('%Y-%m-%d')) in FORMAL_ATT_DATE_WHITELIST:
                status = '正常'; is_abn = False; untimely = False
            if (gong, d.strftime('%Y-%m')) in FORMAL_ATT_MONTH_WHITELIST:
                status = '正常'; is_abn = False; untimely = False
            # 按(仓库,日期区间)白名单（用户 2026-11-30 温哥华2/3仓11-23~25）：异常改正常/及时，保留总数
            if any(wh == w and frm <= d.strftime('%Y-%m-%d') <= to for w, frm, to in FORMAL_ATT_WH_RANGE_WHITELIST):
                status = '正常'; is_abn = False; untimely = False
            # 按(区域,日期)白名单（用户 2026-12-16 休斯顿区12-12）：异常改正常/及时，保留总数
            if (region, d.strftime('%Y-%m-%d')) in FORMAL_ATT_REGION_DATE_WHITELIST:
                status = '正常'; is_abn = False; untimely = False
            # 直接上级休假≤24h豁免（用户 2026-12-03）
            if (gong, d.strftime('%Y-%m-%d')) in FORMAL_LEAVE_EXEMPT:
                status = '正常'; is_abn = False; untimely = False
            recs.append({
                'major': major, 'region': region, 'wh': str(wh), 'grp': str(grp),
                'name': str(r['姓名']) if pd.notna(r['姓名']) else '',
                'gong': gong,
                'date': d.strftime('%Y-%m-%d'), 'ym': d.strftime('%Y-%m'),
                'total': 1, 'normal': 1 if status == '正常' else 0,
                'abnormal': 1 if is_abn else 0, 'untimely': 1 if untimely else 0,
            })
            if untimely:
                gong_id = _fs(r['工号'])
                FORMAL_UNTIMELY_DETAILS.append({
                    'major': major, 'region': region, 'wh': str(wh), 'grp': str(grp),
                    'ym': d.strftime('%Y-%m'), 'ymd': d.strftime('%Y-%m-%d'),
                    # 行字段顺序与 GEN_EMP_HEADERS 一致：姓名 工号 部门 职位 职级 考勤日期 星期 当前班次 首打卡 末打卡 考勤状态 异常备注
                    'row': [
                        _fs(r['姓名']), gong_id, _fs(r['四级部门']),
                        pos_map.get(gong_id, '—'), lvl_map.get(gong_id, '—'),
                        d.strftime('%Y-%m-%d'), _fs(r['星期']), _fs(r['当前班次']),
                        _fs(r['首打卡']), _fs(r['末打卡']), _fs(r['考勤状态']), _fs(r['异常备注']),
                    ],
                })
    print('[正式工及时率] 剔除记录：', excluded)
    return recs


def _agg_formal(recs, keys):
    from collections import defaultdict
    by_day = defaultdict(list)
    by_month = defaultdict(list)
    for r in recs:
        by_day[r['date']].append(r)
        by_month[r['ym']].append(r)

    def agg(store):
        major, detail, wh, grp = {}, {}, {}, {}
        for r in store:
            m, rg, w, g = r['major'], r['region'], r['wh'], r['grp']
            for key, st, base in (
                (m, major, {'name': m}),
                (m + '|' + rg, detail, {'major': m, 'region': rg}),
                (m + '|' + rg + '|' + w, wh, {'major': m, 'region': rg, 'wh': w}),
                (m + '|' + rg + '|' + w + '|' + g, grp, {'major': m, 'region': rg, 'wh': w, 'group': g}),
            ):
                e = st.get(key)
                if e is None:
                    e = dict(base)
                    st[key] = e
                for kk in keys:
                    e[kk] = e.get(kk, 0) + r[kk]
        tot = {kk: sum(x.get(kk, 0) for x in major.values()) for kk in keys}
        return {'total': tot, 'major': list(major.values()), 'detail': list(detail.values()),
                'warehouse': list(wh.values()), 'group': list(grp.values())}

    data = {}
    for d, rs in by_day.items():
        data[d] = agg(rs)
    for m, rs in by_month.items():
        data[m] = agg(rs)
    return data, sorted(by_day), sorted(by_month)


_formal_recs = _build_formal_recs()
_formal_keys = ['total', 'normal', 'abnormal', 'untimely']
_formal_data, _formal_days, _formal_months = _agg_formal(_formal_recs, _formal_keys)
# formalAtt 需 timely = total - untimely（用于及时确认率分子）
for _blk in _formal_data.values():
    for _lvl in ('major', 'detail', 'warehouse', 'group'):
        for _r in _blk[_lvl]:
            _r['timely'] = _r['total'] - _r['untimely']
    _blk['total']['timely'] = _blk['total']['total'] - _blk['total']['untimely']
def _build_formal_top(recs, metric, min_val=0):
    from collections import defaultdict
    agg = defaultdict(lambda: {'name': '', 'gong': '', 'major': '', 'region': '', 'wh': '', 'group': '',
                                 'pos': '—', 'total': 0, 'abnormal': 0, 'untimely': 0})
    for r in recs:
        k = (r['major'], r['region'], r['wh'], r['grp'], r['gong'])
        a = agg[k]
        a['name'] = r['name']; a['gong'] = r['gong']
        a['major'] = r['major']; a['region'] = r['region']; a['wh'] = r['wh']; a['group'] = r['grp']
        a['pos'] = pos_map.get(r['gong'], '—')
        a['total'] += r['total']; a['abnormal'] += r['abnormal']; a['untimely'] += r['untimely']
    by_region = defaultdict(list)
    for a in agg.values():
        by_region[(a['major'], a['region'])].append(a)
    top = {}
    for (m, rg), lst in by_region.items():
        lst = [x for x in lst if x[metric] > min_val]
        lst.sort(key=lambda x: -x[metric])
        top[f"{m}|{rg}"] = lst[:10]
    return top

_formal_top_untimely = _build_formal_top(_formal_recs, 'untimely', min_val=3)

# 按月 Top10（用户 2026-10-10：板块五随月份筛选联动，按月维度展示而非累计）
_formal_top_untimely_m = {}
for _ym in sorted({r['ym'] for r in _formal_recs}):
    _formal_top_untimely_m[_ym] = _build_formal_top(
        [r for r in _formal_recs if r['ym'] == _ym], 'untimely', min_val=3)

# 组行角标：未及时确认员工明细索引（按 大区|区域|仓|组 分组，每组最多 50 条，全量计数另存）
GEN_EMP_HEADERS = ['姓名', '工号', '部门', '职位', '职级', '考勤日期', '星期',
                   '当前班次', '首打卡时间', '末打卡时间', '考勤状态', '异常备注']
GEN_EMP_CAP = 50
gen_emp_index, gen_emp_count = {}, {}
for _u in FORMAL_UNTIMELY_DETAILS:
    _k = _u['major'] + '|' + _u['region'] + '|' + _u['wh'] + '|' + _u['grp']
    gen_emp_count[_k] = gen_emp_count.get(_k, 0) + 1
    if len(gen_emp_index.get(_k, [])) < GEN_EMP_CAP:
        gen_emp_index.setdefault(_k, []).append(_u['row'] + [_u['ym'], _u['ymd']])
for _k in gen_emp_index:
    gen_emp_index[_k].sort(key=lambda e: e[-1], reverse=True)  # 按考勤日期降序
print('[正式工及时率] 组角标未及时明细：%d 条，覆盖 %d 个组' % (
    len(FORMAL_UNTIMELY_DETAILS), len(gen_emp_count)))

# formalAtt：按天/按周同样保留仓/组明细（用户 2026-10-10：按天/按周有未及时确认人员的仓/组需展示，
# 无数据的区域自然不出现）。
# 妙搭产物限体积（29MB 发布被拒）：日/周键仅保留 未及时确认>0 的 仓/组 行（月键全量保留；
# 大区/区域层级全量保留保证合计与表头正确——仓合计取自仓行完整 total，不受过滤影响）。
_formal_data_att = {}
for _k, _blk in _formal_data.items():
    if _k in _formal_months:
        _formal_data_att[_k] = _blk  # 月键：全量
        continue
    _nb = {'total': _blk['total'], 'major': _blk['major'], 'detail': _blk['detail']}
    _nb['warehouse'] = [w for w in _blk['warehouse'] if w.get('untimely', 0) > 0]
    _nb['group'] = [g for g in _blk['group'] if g.get('untimely', 0) > 0]
    _formal_data_att[_k] = _nb

FORMAL_NOTE = (
    "<ul class='note-list'>"
    "<li><strong>数据来源</strong>：合并 <code>正式工-7月考勤记录.xlsx</code>、<code>正式工-6月考勤记录.xlsx</code> 与 <code>正式工-考勤记录-10.1-10.6-及时性.xlsx</code>、<code>正式工-考勤记录-10.7-及时性.xlsx</code>、<code>正式工-考勤记录-10.8-及时性.xlsx</code>、<code>正式工-考勤记录-10.9-及时性.xlsx</code>、<code>正式工-考勤记录-10.10-10.12-及时性.xlsx</code>、<code>正式工-考勤记录-10.13-及时性.xlsx</code>、<code>正式工-考勤记录-10.14-及时性.xlsx</code>、<code>正式工-考勤记录-10.15-及时性.xlsx</code> 的「考勤记录」sheet（逐人逐日原始考勤，覆盖 2026-06、2026-07、2026-10（10.1–10.15）；注：2026-08~09 在独立 T+1 日更看板，本主体报表暂未合并）。</li>"
    "<li><strong>维度</strong>：三级部门=大区（欧洲区/美洲区/亚太区/FBU HRBP Dept.）；四级部门=区域（去除 HRBP部/行政部/渠道部/交付管理部/商务部/财务部 后缀后按物理仓归属归入三大区；HRBP 各部单独成大区，区域保留「××区HRBP部」原名）；五级部门=仓；六级部门=组。<strong>数据范围（2026-10-10 口径收窄）</strong>：仅取 <strong>美洲区、欧洲区、亚太区</strong> 三大区下各区域，以及 HRBP 数据；HRBP 不含 <strong>国内HRBP组、美洲支持bp组（美洲支持HRBP组）、欧亚支持bp组</strong>；<strong>「其他」大区整类剔除</strong>（海外销售部、渠道管理部、LD 法务部、FBU技术部、平台业务部、品牌客户部及三级部门为空等无法归属三大区/HRBP 的记录）；财务部（FBU财务部）整部剔除不展示；四级部门为空、无法归属区域的记录剔除。</li>"
    "<li><strong>考勤确认及时率</strong>：未及时确认 = 考勤状态=异常 且 异常备注不含「迟到/早退」（即缺卡类：缺少首打卡/末打卡等）；及时确认率 = (考勤总数 − 未及时确认) ÷ 考勤总数（分母为全部考勤，约为 98%）。迟到/早退视为已及时确认。<strong>捷克区特殊口径（2026-10-10 起）</strong>：首打卡与末打卡均为空的缺卡记录（异常备注「缺少首打卡和末打卡」等）视为及时确认，不计入未及时确认。<strong>新口径（2026-10-13 起）</strong>：异常记录若首打卡与末打卡均存在、且异常说明（异常备注）为空白（空或「空白」），视为已及时确认，不计入未及时确认。<strong>白名单员工（2026-10-16 起）</strong>：工号 zt0022905 已申请白名单，其考勤确认统一计为 正常/及时，不计入异常与未及时确认（无论源数据考勤状态为何）。</li>"
    "<li><strong>交互</strong>：点击「按天/按月」或选择月份/日期切换时间范围（按天/按周视图同样提供仓/组明细，无数据的仓/组自然不展示）；点击大区/区域/仓行可逐级下钻至组；组行带角标，点击可展开该组「未及时确认」员工明细（姓名/工号/部门/职位/职级/考勤日期/星期/当前班次/首末打卡/考勤状态/异常备注；职位、职级取自 2026-08-24 花名册按工号匹配，未匹配显示「—」，每组最多展示 50 条、按考勤日期降序）。</li>"
    "</ul>"
)

formal_att_payload = {
    'type': 'formalAtt', 'title': '考勤确认及时率（正式工）',
    'subtitle': '维度：大区×区域×仓×组 | 口径：未及时确认=异常且异常备注不含迟到/早退；及时确认率=(考勤总数−未及时确认)÷考勤总数',
    'majorOrder': ATTEND_MAJOR_ORDER, 'regionOrder': REGION_ORDER, 'months': _formal_months, 'days': _formal_days, 'data': _formal_data_att,
    'aggKeys': ['total', 'untimely', 'timely'],
    'cols': [
        {'key': 'total', 'label': '考勤总数'},
        {'key': 'timely', 'label': '已确认数'},
        {'key': 'untimely', 'label': '未及时确认'},
        {'pct': True, 'num': 'timely', 'den': 'total', 'label': '及时确认率'},
    ],
    'noteHtml': FORMAL_NOTE,
    'empIndex': gen_emp_index, 'empCount': gen_emp_count,
    'empHeaders': GEN_EMP_HEADERS,
    'topEmpIndex': _formal_top_untimely,
    'topEmpIndexM': _formal_top_untimely_m,
    'topMetric': 'untimely',
    'topMetricLabel': '未及时确认',
    'topCaption': '五、各区 Top10 员工（按区域内员工未及时确认考勤数排序，随顶部月份筛选联动）',
}
formal_att_json = json.dumps(formal_att_payload, ensure_ascii=False, separators=(',', ':'))
print("[正式工] 考勤总数=%d 正常=%d 异常=%d 未及时确认=%d 准确率=%.1f%% 及时确认率=%.1f%%" % (
    sum(_formal_data[m]['total']['total'] for m in _formal_months),
    sum(_formal_data[m]['total']['normal'] for m in _formal_months),
    sum(_formal_data[m]['total']['abnormal'] for m in _formal_months),
    sum(_formal_data[m]['total']['untimely'] for m in _formal_months),
    sum(_formal_data[m]['total']['normal'] for m in _formal_months) / sum(_formal_data[m]['total']['total'] for m in _formal_months) * 100,
    (sum(_formal_data[m]['total']['total'] for m in _formal_months) - sum(_formal_data[m]['total']['untimely'] for m in _formal_months)) / sum(_formal_data[m]['total']['total'] for m in _formal_months) * 100,
))


# HTML with interactive day/month picker
json_data = json.dumps({
    'months': months, 'days': days, 'data': data,
    'empIndexM': _emp_idx_m, 'empCount': _emp_count, 'topEmpIndex': {}, 'topEmpIndexM': _top_m,
    'empKeys': FORMAL_EMP_KEYS, 'empHeaders': FORMAL_EMP_HEADERS,
    'type': 'formal', 'subtitle': FORMAL_SUBTITLE,
}, ensure_ascii=False, separators=(',', ':'))

labor_json = json.dumps(labor_payload, ensure_ascii=False, separators=(',', ':'))

html_template = """<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>补签率统计</title>
<style>
*{{box-sizing:border-box}}
body{{font-family:-apple-system,"Microsoft YaHei",sans-serif;margin:0;background:#f5f7fa;color:#1f2937;padding:28px}}
.wrap{{max-width:1100px;margin:0 auto}}
/* 顶部导航：一级=板块（准确率/及时性/补签），二级=人员类型（正式工/劳务工） */
.top-nav{{display:flex;align-items:center;justify-content:space-between;gap:14px;background:#fff;border-radius:14px;padding:12px 16px;margin-bottom:16px;box-shadow:0 1px 3px rgba(0,0,0,.08);flex-wrap:wrap}}
.top-nav-left{{display:flex;align-items:center;gap:10px;min-width:0}}
.top-nav-icon{{width:32px;height:32px;border-radius:50%;background:linear-gradient(135deg,#2563eb,#60a5fa);color:#fff;display:flex;align-items:center;justify-content:center;font-size:16px;flex-shrink:0}}
.top-nav-title{{display:flex;flex-direction:column;min-width:0}}
.top-nav-title strong{{font-size:15px;color:#111;font-weight:700;white-space:nowrap}}
.top-nav-title small{{font-size:11px;color:#6b7280;margin-top:1px}}
.top-nav-tabs{{display:flex;align-items:center;gap:6px;background:#f1f5f9;border-radius:24px;padding:4px;flex-shrink:0}}
.top-nav-tabs button{{border:none;background:transparent;color:#475569;font-size:13px;cursor:pointer;padding:7px 16px;border-radius:20px;transition:.15s;font-weight:500}}
.top-nav-tabs button.active{{background:#2563eb;color:#fff;font-weight:600;box-shadow:0 2px 6px rgba(37,99,235,.25)}}
.top-nav-tabs button:not(.active):hover{{background:#e2e8f0;color:#1e293b}}
/* 正式工（考勤为基）与劳务工均展示补签率列 */
.rate{{font-weight:700;color:#b45309}}
.view-panel.hidden{{display:none}}
.view-placeholder{{display:flex;flex-direction:column;align-items:center;justify-content:center;gap:14px;padding:80px 20px;background:#fff;border-radius:14px;box-shadow:0 1px 3px rgba(0,0,0,.08);text-align:center}}
.view-placeholder .ph-icon{{width:56px;height:56px;border-radius:50%;background:#eff6ff;color:#2563eb;display:flex;align-items:center;justify-content:center;font-size:24px}}
.view-placeholder .ph-title{{font-size:16px;font-weight:600;color:#1e2937}}
.view-placeholder .ph-text{{font-size:13px;color:#6b7280;max-width:360px;line-height:1.6}}
.header{{display:block;margin-bottom:8px}}
h1{{font-size:22px;margin:0 0 4px}}
.sub{{color:#6b7280;font-size:13px}}

/* controls below subtitle */
.controls{{display:flex;align-items:center;gap:10px;flex-wrap:wrap;margin:12px 0 18px}}
.nav{{display:flex;align-items:center;gap:8px;background:#2563eb;padding:5px;border-radius:30px;box-shadow:0 2px 8px rgba(37,99,235,.25)}}
.nav button{{border:none;background:transparent;color:#dbeafe;font-size:13px;cursor:pointer;padding:7px 14px;border-radius:20px;transition:.15s}}
.nav button.active{{background:#fff;color:#2563eb;font-weight:600}}
.nav button:hover{{color:#fff}}
.nav button.active:hover{{color:#2563eb}}
.nav .arrow{{font-size:18px;line-height:1;padding:5px 10px}}
.picker-wrap{{position:relative}}
#btnPicker,#genBtnPicker,#attBtnPicker{{background:#fff;color:#2563eb;font-weight:600;padding:7px 14px;border-radius:20px;display:flex;align-items:center;gap:6px}}
#btnPicker::after,#genBtnPicker::after,#attBtnPicker::after{{content:"▾";font-size:10px}}
.day-range{{display:flex;align-items:center;gap:8px;background:#fff;padding:5px 10px 5px 12px;border-radius:24px;box-shadow:0 2px 8px rgba(37,99,235,.15);font-size:13px}}
.day-range .range-label{{color:#6b7280;font-size:12px;white-space:nowrap}}
.day-range input[type="date"]{{border:1px solid #e5e7eb;border-radius:8px;padding:5px 8px;font-size:13px;color:#111;background:#fff;font-family:inherit;outline:none}}
.day-range input[type="date"]:focus{{border-color:#2563eb}}
.day-range .range-sep{{color:#9ca3af}}
.day-range .range-quick{{color:#2563eb;cursor:pointer;font-size:12px;margin-left:4px;white-space:nowrap}}
.day-range .range-quick:hover{{text-decoration:underline}}
.dropdown{{position:absolute;top:calc(100% + 8px);right:0;background:#fff;border-radius:14px;box-shadow:0 12px 32px rgba(0,0,0,.18);max-height:360px;overflow:auto;min-width:172px;z-index:100;padding:6px;border:1px solid #eef0f3;transform-origin:top right;animation:ddPop .16s ease-out}}
.dropdown.hidden{{display:none}}
.dropdown .item{{padding:9px 14px;font-size:13px;cursor:pointer;white-space:nowrap;border-radius:8px;margin:2px 0;transition:background .12s,color .12s}}
.dropdown .item:hover{{background:#eff6ff}}
.dropdown .item.active{{background:#2563eb;color:#fff;font-weight:600;box-shadow:0 2px 6px rgba(37,99,235,.35)}}
.dropdown .item.weekend{{color:#f59e0b}}
.dropdown .item.weekend.active{{color:#fff}}
.dropdown .group{{padding:10px 12px 5px;font-size:11px;color:#9ca3af;font-weight:700;letter-spacing:.04em}}
.dropdown::-webkit-scrollbar{{width:8px}}
.dropdown::-webkit-scrollbar-thumb{{background:#d1d5db;border-radius:8px}}
.dropdown::-webkit-scrollbar-thumb:hover{{background:#9ca3af}}
@keyframes ddPop{{from{{opacity:0;transform:translateY(-6px) scale(.97)}}to{{opacity:1;transform:translateY(0) scale(1)}}}}
.dropdown .item-region{{padding:6px 14px;font-size:12.5px;cursor:pointer}}
.dropdown .item-region:hover{{background:#eff6ff}}
#btnRegion,#genBtnRegion,#attBtnRegion{{background:#fff;color:#2563eb;font-weight:600;padding:7px 14px;border-radius:20px;display:flex;align-items:center;gap:6px;border:none;cursor:pointer;box-shadow:0 2px 8px rgba(37,99,235,.15)}}
#btnRegion::after,#genBtnRegion::after,#attBtnRegion::after{{content:"▾";font-size:10px}}
.region-dropdown{{width:1000px;max-height:620px;overflow:hidden;border-radius:12px;padding:0}}
.region-dropdown .rd-header{{display:flex;align-items:center;gap:10px;padding:12px 16px;background:#2563eb;color:#fff;font-weight:600;font-size:14px}}
.region-dropdown .rd-header small{{font-weight:400;opacity:.85;font-size:12px}}
.region-dropdown .rd-body{{display:flex;gap:0;max-height:calc(620px - 44px);overflow:auto;padding:14px 16px}}
.region-dropdown .rd-col{{flex:1;min-width:0;display:flex;flex-direction:column;border-right:1px solid #eef0f3;padding:0 12px}}
.region-dropdown .rd-col:last-child{{border-right:none}}
.region-dropdown .rd-col-header{{display:flex;align-items:baseline;gap:8px;padding-bottom:10px;margin-bottom:8px;border-bottom:2px solid #e5e7eb}}
.region-dropdown .rd-col-title{{font-size:15px;font-weight:700;color:#111;cursor:pointer}}
.region-dropdown .rd-col-title:hover{{color:#2563eb}}
.region-dropdown .rd-col-tag{{font-size:11px;color:#9ca3af}}
.region-dropdown .rd-list{{display:flex;flex-direction:column;gap:12px}}
.region-dropdown .rd-region{{padding-bottom:10px;border-bottom:1px solid #f3f4f6}}
.region-dropdown .rd-region:last-child{{border-bottom:none}}
.region-dropdown .rd-region-title{{font-size:13px;font-weight:600;color:#111;cursor:pointer;margin-bottom:6px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}}
.region-dropdown .rd-region-title:hover{{color:#2563eb}}
.region-dropdown .rd-sub{{font-size:11px;color:#9ca3af;margin:4px 0 3px}}
.region-dropdown .rd-tags{{display:flex;flex-wrap:wrap;gap:5px}}
.region-dropdown .rd-tag{{font-size:11.5px;padding:3px 8px;border-radius:5px;cursor:pointer;white-space:nowrap}}
.region-dropdown .rd-tag-wh{{background:#eff6ff;color:#2563eb}}
.region-dropdown .rd-tag-wh:hover{{background:#dbeafe}}
.region-dropdown .rd-tag-grp{{background:#f3f4f6;color:#475569}}
.region-dropdown .rd-tag-grp:hover{{background:#e5e7eb;color:#111}}
.region-dropdown .rd-empty{{font-size:12px;color:#9ca3af;padding:6px 8px}}

.cards{{display:flex;gap:14px;margin-bottom:24px;flex-wrap:wrap}}
.section-tabs{{display:flex;gap:8px;margin-bottom:18px;flex-wrap:wrap;background:#fff;padding:8px;border-radius:12px;box-shadow:0 1px 3px rgba(0,0,0,.08)}}
.section-tabs button{{border:none;background:transparent;color:#475569;font-size:13px;padding:8px 14px;border-radius:8px;cursor:pointer;transition:.15s}}
.section-tabs button:hover{{background:#f3f4f6;color:#111}}
.section-tabs button.active{{background:#2563eb;color:#fff;font-weight:600}}
.rp-grid{{display:flex;flex-direction:column;gap:10px}}
.rp-block{{border:1px solid #eef0f3;border-radius:10px;overflow:hidden;background:#fff}}
.rp-block-header{{display:flex;align-items:center;justify-content:space-between;padding:10px 14px;background:#eff6ff;user-select:none}}
.rp-block-title{{font-weight:700;font-size:13px;color:#2563eb;cursor:pointer}}
.rp-block-title:hover{{text-decoration:underline}}
.rp-block-icon{{font-size:11px;color:#64748b;cursor:pointer}}
.rp-block-body{{padding:12px 14px;background:#fff}}
.rp-block-body.collapsed{{display:none}}
.rp-region-block{{margin-bottom:10px}}
.rp-region-block:last-child{{margin-bottom:0}}
.rp-region-header{{display:flex;align-items:center;justify-content:space-between;margin-bottom:6px}}
.rp-region-title{{font-weight:600;font-size:12.5px;color:#374151;cursor:pointer;width:fit-content}}
.rp-region-title:hover{{color:#2563eb;text-decoration:underline}}
.rp-region-icon{{font-size:11px;color:#64748b;cursor:pointer;margin-left:6px}}
.rp-region-body.collapsed{{display:none}}
.rp-warehouses{{display:flex;flex-wrap:wrap;gap:5px}}
.rp-wh{{font-size:11.5px;color:#475569;padding:3px 8px;background:#f3f4f6;border-radius:5px;cursor:pointer;white-space:nowrap}}
.rp-wh:hover{{background:#dbeafe;color:#2563eb}}
.rp-major{{font-weight:700;font-size:13px;color:#2563eb;padding:6px 10px;background:#eff6ff;border-radius:8px;white-space:nowrap;display:inline-block;width:fit-content}}
.rp-regions{{display:flex;flex-wrap:wrap;gap:6px}}
.rp-region{{font-size:12px;color:#475569;padding:4px 10px;background:#f3f4f6;border-radius:6px;white-space:nowrap}}
.card{{flex:1;min-width:150px;background:#fff;border-radius:12px;padding:16px 18px;box-shadow:0 1px 3px rgba(0,0,0,.08)}}
.card .v{{font-size:26px;font-weight:700}}
.card .l{{font-size:12px;color:#6b7280;margin-top:4px}}
.card.red .v{{color:#dc2626}}
.card.amber .v{{color:#d97706}}
.card.blue .v{{color:#2563eb}}

/* 单表结构：thead 内 th 使用 sticky；wrapper 用 clip-path 圆角，不裁剪 sticky */
.table-wrapper{{margin-bottom:26px;border-radius:12px;box-shadow:0 1px 3px rgba(0,0,0,.08);clip-path:inset(0 round 12px);background:#fff}}
table{{width:100%;border-collapse:collapse;background:#fff}}
th,td{{padding:10px 12px;text-align:left;font-size:13px;border-bottom:1px solid #eef0f3;vertical-align:middle}}
th{{background:#f0f3f8;font-weight:600;color:#374151;position:-webkit-sticky;position:sticky;top:0;z-index:10}}
/* 五大板块表头冻结增强 */
#tableMajor thead th,#tableDetail thead th,#tableWh thead th,#tableGrp thead th,#tableTop thead th{{top:0}}
/* Top10 固定列宽，避免不同区域行混排导致列宽重算、视觉上错行 */
#tableTop{{table-layout:fixed}}
/* Top10 美化：全部居中对齐 + 均衡列宽 + 指标列高亮（补签率 正式工/劳务工共用 tableTop） */
#tableTop th,#tableTop td{{text-align:center}}
#tableTop th:nth-child(1),#tableTop td:nth-child(1){{width:5%}}
#tableTop th:nth-child(2),#tableTop td:nth-child(2){{width:11%}}
#tableTop th:nth-child(3),#tableTop td:nth-child(3){{width:12%}}
#tableTop th:nth-child(4),#tableTop td:nth-child(4){{width:14%}}
#tableTop th:nth-child(5),#tableTop td:nth-child(5){{width:14%}}
#tableTop th:nth-child(6),#tableTop td:nth-child(6){{width:15%}}
#tableTop th:nth-child(7),#tableTop td:nth-child(7){{width:11%}}
#tableTop th:nth-child(8),#tableTop td:nth-child(8){{width:9%}}
#tableTop th:nth-child(9),#tableTop td:nth-child(9){{width:9%}}
#tableTop .top-emp-row td{{white-space:nowrap!important;word-break:keep-all!important;overflow:hidden!important;text-overflow:ellipsis!important;font-variant-numeric:tabular-nums}}
#tableTop .top-emp-row td.num{{font-weight:600;color:#1d4ed8}}
#tableTop .top-emp-row td:nth-child(8),#tableTop .top-emp-row td:nth-child(9){{color:#475569;font-weight:400}}
#tableTop th:nth-child(7){{color:#1d4ed8}}
#tableTop tr.major-row-t td,#tableTop tr.region-row-t td{{text-align:left;padding-left:14px}}
#genTableTop{{table-layout:fixed}}
#genTableTop th:nth-child(1),#genTableTop td:nth-child(1){{width:40px}}
#genTableTop th:nth-child(2),#genTableTop td:nth-child(2){{width:16%}}
#genTableTop th:nth-child(3),#genTableTop td:nth-child(3){{width:13%}}
#genTableTop th:nth-child(4),#genTableTop td:nth-child(4){{width:13%}}
#genTableTop th:nth-child(5),#genTableTop td:nth-child(5){{width:13%}}
#genTableTop th:nth-child(6),#genTableTop td:nth-child(6){{width:13%}}
#genTableTop .top-emp-row td{{white-space:nowrap!important;word-break:keep-all!important;overflow:hidden!important;text-overflow:ellipsis!important}}
/* Top10 美化：全部居中对齐 + 均衡列宽 + 指标列高亮（正式工 genTableTop / 劳务工 tableAttTop） */
#genTableTop th,#genTableTop td,#tableAttTop th,#tableAttTop td{{text-align:center}}
#genTableTop th:nth-child(1),#genTableTop td:nth-child(1),#tableAttTop th:nth-child(1),#tableAttTop td:nth-child(1){{width:6%}}
#genTableTop th:nth-child(2),#genTableTop td:nth-child(2),#tableAttTop th:nth-child(2),#tableAttTop td:nth-child(2){{width:15%}}
#genTableTop th:nth-child(3),#genTableTop td:nth-child(3),#tableAttTop th:nth-child(3),#tableAttTop td:nth-child(3){{width:13%}}
#genTableTop th:nth-child(4),#genTableTop td:nth-child(4),#tableAttTop th:nth-child(4),#tableAttTop td:nth-child(4){{width:17%}}
#genTableTop th:nth-child(5),#genTableTop td:nth-child(5),#tableAttTop th:nth-child(5),#tableAttTop td:nth-child(5){{width:17%}}
#genTableTop th:nth-child(6),#genTableTop td:nth-child(6),#tableAttTop th:nth-child(6),#tableAttTop td:nth-child(6){{width:15%}}
#genTableTop th:nth-child(7),#genTableTop td:nth-child(7),#tableAttTop th:nth-child(7),#tableAttTop td:nth-child(7){{width:12%}}
#genTableTop td.num,#tableAttTop td.num{{text-align:center;font-weight:600;color:#1d4ed8;font-variant-numeric:tabular-nums}}
#genTableTop th:last-child,#tableAttTop th:last-child{{color:#1d4ed8}}
#genTableTop tr.major-row-gt td,#genTableTop tr.region-row-gt td,#tableAttTop tr.att-major td{{text-align:left;padding-left:14px}}
/* JS 兜底：克隆 thead 为 fixed，兼容 CSS sticky 不生效的环境 */
.sticky-header-clone{{position:fixed!important;top:0;display:none;z-index:10000!important;overflow:hidden;box-shadow:0 2px 8px rgba(0,0,0,.12);border-radius:0 0 10px 10px}}
.sticky-header-clone .clone-table{{width:100%;border-collapse:collapse;background:#f0f3f8;margin-bottom:0;box-shadow:none;border-radius:0}}
.sticky-header-clone .clone-table th{{padding:10px 12px;text-align:left;font-size:13px;border-bottom:1px solid #eef0f3;background:#f0f3f8;font-weight:600;color:#374151;position:static}}
td.num{{text-align:right;font-variant-numeric:tabular-nums}}
tr.grp{{background:#eef4fb;font-weight:700;cursor:pointer}}
tr.subgrp{{background:#f7fafc;font-weight:600;color:#334155;cursor:pointer}}
tr.grp:hover{{background:#e4edf8}}
tr.subgrp:hover{{background:#eef3f8}}
td.indent{{padding-left:30px;color:#475569}}
td.indent2{{padding-left:54px;color:#64748b}}
.fold-icon{{display:inline-block;width:14px;font-size:11px;color:#64748b}}
.hidden{{display:none}}
.bar{{background:#eef0f3;border-radius:6px;height:14px;width:120px;overflow:hidden}}
.bar-fill{{display:block;height:100%;background:linear-gradient(90deg,#2563eb,#60a5fa);border-radius:6px}}
.bar>span{{display:block;height:100%;background:linear-gradient(90deg,#2563eb,#60a5fa);border-radius:6px;min-width:2px}}
caption{{caption-side:top;text-align:left;font-weight:700;font-size:15px;padding:14px 12px 8px;color:#111}}
/* 说明板块：信息卡片 + 分区 + 图标列表 */
.note{{background:linear-gradient(180deg,#f8fbff 0%,#f0f6ff 100%);border-radius:14px;padding:18px 20px;font-size:12.5px;color:#475569;box-shadow:0 1px 3px rgba(37,99,235,.08);border:1px solid #dbeafe}}
.note-header{{display:flex;align-items:center;gap:8px;margin-bottom:14px;padding-bottom:12px;border-bottom:1px solid #bfdbfe;cursor:pointer;user-select:none}}
.note-icon{{width:22px;height:22px;border-radius:50%;background:#2563eb;color:#fff;font-size:13px;font-weight:700;display:flex;align-items:center;justify-content:center;flex-shrink:0}}
.note-title{{font-size:14px;font-weight:700;color:#1e40af;letter-spacing:.2px}}
.note-fold{{margin-left:auto;font-size:12px;color:#64748b;transition:transform .2s ease;flex-shrink:0}}
.note-header.collapsed{{margin-bottom:0;padding-bottom:0;border-bottom:none}}
.note-header.collapsed .note-fold{{transform:rotate(-90deg)}}
.note-body.collapsed{{display:none}}
.note-body{{display:flex;flex-direction:column;gap:14px;overflow:hidden;transition:max-height .25s ease;max-height:2000px}}
.note-body.collapsed{{display:none}}
.note-section{{display:flex;flex-direction:column;gap:6px}}
.note-label{{display:inline-flex;align-items:center;gap:5px;width:fit-content;font-size:11px;font-weight:600;color:#2563eb;background:#fff;border:1px solid #bfdbfe;border-radius:6px;padding:3px 8px;margin-bottom:2px}}
.note-label::before{{content:'';width:5px;height:5px;border-radius:50%;background:#2563eb}}
.note-list{{margin:0;padding-left:0;list-style:none;display:flex;flex-direction:column;gap:5px}}
.note-list li{{position:relative;padding-left:16px;line-height:1.6}}
.note-list li::before{{content:'';position:absolute;left:4px;top:8px;width:5px;height:5px;border-radius:50%;background:#93c5fd}}
.note-list li strong{{color:#1f2937;font-weight:600}}
.note-list li code{{font-family:inherit;font-size:11.5px;color:#2563eb;background:#eff6ff;padding:1px 5px;border-radius:4px;border:1px solid #dbeafe}}
.note-divider{{height:1px;background:linear-gradient(90deg,transparent,#bfdbfe,transparent);margin:2px 0}}
.empty{{color:#9ca3af;font-style:italic}}
.indent3{{padding-left:78px;color:#7c8694}}
.emp-subrow td{{background:#fafcff;padding:0}}
.emp-table{{width:100%;border-collapse:collapse;font-size:12px;margin:6px 0}}
.emp-table thead th,.emp-table tbody th{{background:#eef4fb;font-weight:600;color:#475569;padding:6px 10px;border-bottom:1px solid #e3e8f0;position:static}}
.emp-table td{{padding:5px 10px;border-bottom:1px solid #f0f3f8;color:#334155}}
.emp-count{{font-size:11px;color:#94a3b8;margin-left:6px}}
</style></head><body><div class="wrap">
<div class="top-nav">
  <div class="top-nav-left">
    <div class="top-nav-icon"><svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="10"></circle><line x1="2" y1="12" x2="22" y2="12"></line><path d="M12 2a15.3 15.3 0 0 1 4 10 15.3 15.3 0 0 1-4 10 15.3 15.3 0 0 1-4-10 15.3 15.3 0 0 1 4-10z"></path></svg></div>
    <div class="top-nav-title">
      <strong>FBU 交付前台 · 考勤</strong>
      <small>考勤确认及时率 / 补签 · 全球三大区</small>
    </div>
  </div>
  <div class="top-nav-tabs">
    <button id="secAtt" class="active" onclick="showCell(curWt, 'att')">考勤确认及时率</button>
    <button id="secSign" onclick="showCell(curWt, 'sign')">补签率</button>
    <span class="nav-sep"></span>
    <button id="wtFormal" class="active" onclick="showCell('formal', curSec)">正式工</button>
    <button id="wtLabor" onclick="showCell('labor', curSec)">劳务工</button>
  </div>
</div>

<div class="controls" id="globalControls" style="margin:0 0 16px">
<div class="nav">
<button id="btnDay">按天</button>
<button id="btnWeek">按周</button>
<button id="btnMonth" class="active">按月</button>
<button id="btnPrev" class="arrow">‹</button>
<div class="picker-wrap" id="periodPickerWrap">
<button id="btnPicker">2026年7月</button>
<div id="dropdown" class="dropdown hidden"></div>
</div>
<button id="btnNext" class="arrow">›</button>
</div>
<div class="picker-wrap">
<button id="btnRegion">FBU交付前台</button>
<div id="regionDropdown" class="dropdown region-dropdown hidden">
<div class="rp-grid" id="rpGrid"></div>
</div>
</div>
</div>

<div class="view-panel" id="viewFormal">
<div class="header">
<h1 id="hdrTitle">正式工补签率（考勤为基）</h1>
<div class="sub" id="hdrSub">维度：三级部门（大区）× 四级部门（区域）　|　口径：审批状态 = 已完成 + 审批中</div>
</div>

<div class="section-tabs" id="sectionTabs">
<button data-target="secMajor" class="active">大区汇总</button>
<button data-target="secDetail">区域明细</button>
<button data-target="secWh">仓明细</button>
<button data-target="secGrp">组明细</button>
<button data-target="secTop">Top10 员工</button>
</div>

<div class="cards">
<div class="card"><div class="v" id="cTotal">0</div><div class="l" id="cTotalL">补签合计（条）</div></div>
<div class="card red"><div class="v" id="cDone">0</div><div class="l" id="cDoneL">已完成</div></div>
<div class="card amber"><div class="v" id="cIng">0</div><div class="l" id="cIngL">审批中</div></div>
<div class="card blue"><div class="v" id="cMajors">0</div><div class="l">大区数</div></div>
</div>

<div class="table-section" id="secMajor">
<div class="section-caption">一、大区（三级部门）汇总</div>
<div class="table-wrapper">
<table id="tableMajor"><thead><tr><th>大区</th><th>补签合计</th><th>已完成</th><th>审批中</th><th class='rate-col'>补签率</th><th>补签率图例</th></tr></thead><tbody id="majorBody"></tbody></table>
</div>
</div>

<div class="table-section" id="secDetail">
<div class="section-caption">二、大区 × 区域（三级部门 × 四级部门）明细</div>
<div class="table-wrapper">
<table id="tableDetail"><thead><tr><th>区域（四级部门）</th><th>补签合计</th><th>已完成</th><th>审批中</th><th class='rate-col'>补签率</th><th>补签率图例</th></tr></thead><tbody id="detailBody"></tbody></table>
</div>
</div>

<div class="table-section" id="secWh">
<div class="section-caption">三、大区 × 区域 × 仓（三级部门 × 四级部门 × 五级部门）补签明细</div>
<div class="table-wrapper">
<table id="tableWh"><thead><tr><th>仓（五级部门）</th><th>补签合计</th><th>已完成</th><th>审批中</th><th class='rate-col'>补签率</th><th>补签率图例</th></tr></thead><tbody id="whBody"></tbody></table>
</div>
</div>

<div class="table-section" id="secGrp">
<div class="section-caption">四、大区 × 区域 × 仓 × 组（三级部门 × 四级部门 × 五级部门 × 六级部门）补签明细　<small style="font-weight:400;color:#64748b">点击组可展开组内员工</small></div>
<div class="table-wrapper">
<table id="tableGrp"><thead><tr><th>组（六级部门）</th><th>补签合计</th><th>已完成</th><th>审批中</th><th class='rate-col'>补签率</th><th>补签率图例</th></tr></thead><tbody id="grpBody"></tbody></table>
</div>
</div>

<div class="table-section" id="secTop">
<div class="section-caption" id="secTopCap">五、各区补签 Top10 员工（按区域内员工补签数排序，含已完成+审批中）　<small style="font-weight:400;color:#64748b">点击大区/区域可展开或收起 Top 员工</small></div>
<div class="table-wrapper">
<table id="tableTop"><thead><tr id="topHeadRow"><th>排名</th><th>姓名</th><th>工号</th><th id="thTopZhiwei">职位</th><th>主属仓</th><th>主属组</th><th>补签数</th><th>已完成</th><th id="thTopIng">审批中</th></tr></thead><tbody id="topBody"></tbody></table>
</div>
</div>

<div class="note">
  <div class="note-header" id="noteHeader" onclick="toggleNote()">
    <div class="note-icon">i</div>
    <div class="note-title">数据说明</div>
    <div class="note-fold" id="noteFold">▾</div>
  </div>
  <div class="note-body">
    <div class="note-section">
      <div class="note-label">数据来源</div>
      <ul class="note-list">
        <li>合并 正式工 2026-06 / 07 / 08 / 09 月考勤记录（人日级原始考勤），按 (工号, 考勤日期) 天然去重，无重复计数。</li>
        <li><strong>数据范围</strong>：考勤为基补签率覆盖 2026-06 / 07 / 08 / 09（全月；缺补签状态列的月份统一以 JOIN 法取数）。</li>
        <li>已剔除整类大区：海外销售部、FBU财务部、渠道管理部、LD 法务部、FBU技术部、平台业务部、品牌客户部；HRBP 部内剔除：国内HRBP组、美洲支持bp组、欧亚支持bp组、欧亚支持HRBP组。</li>
      </ul>
    </div>
    <div class="note-section">
      <div class="note-label">交互方式</div>
      <ul class="note-list">
        <li>点击右上角 <strong>「按月」</strong>，可切换 6 / 7 / 8 / 9 月查看对应月份的正式工补签率分布（考勤为基：按天 / 按周视图不提供）。</li>
      </ul>
    </div>
    <div class="note-section">
      <div class="note-label">口径定义（考勤为基）</div>
      <ul class="note-list">
        <li><strong>考勤记录总数</strong> = 范围内全部考勤人日（含封存），即该大区/区域/仓/组的考勤总记录数。</li>
        <li><strong>已补签数</strong> = 考勤记录中「已补签通过」的人日：与《补签流程》按 (工号, 考勤日期) JOIN，取 审批状态=已完成，再剔除 ① 西班牙区 补签事由=其他（整体剔除）② 备注/事由属客观原因（考勤机故障、网络不好、工牌、系统问题、消防、司机在外、入职当天等）。</li>
        <li><strong>补签率</strong> = 已补签数 ÷ 考勤记录总数 × 100%。</li>
        <li><strong>大区</strong> = 三级部门，<strong>区域</strong> = 四级部门；加拿大区已归入美洲区（数据中三级部门=美洲区、四级部门=加拿大区）。仓 = 五级部门，组 = 六级部门（空值归为「部门直属」）。第三、四板块不展示 FBU HRBP Dept. 数据。</li>
        <li>职位从 2026-08-24 花名册按工号匹配，未匹配到显示为 <strong>—</strong>。</li>
      </ul>
    </div>
    <div class="note-section">
      <div class="note-label">第四板块 · 大区×区域×仓×组</div>
      <ul class="note-list">
        <li>下钻到 <strong>组（六级部门）</strong>，点击任意组行可展开该组下员工明细（日级）：姓名、工号、职位、补签日期、补签事由、备注、审批状态。</li>
        <li>空组显示为 <strong>部门直属</strong>。</li>
      </ul>
    </div>
    <div class="note-section">
      <div class="note-label">第五板块 · 各区补签 Top10 员工</div>
      <ul class="note-list">
        <li>按区域聚合员工已补签考勤天数，各区取前 10 名（已补签天数 &gt; 3），附带职位、主属仓、主属组。</li>
        <li><strong>主属仓 / 主属组</strong>：该员工在该区域下已补签天数最多的仓/组；并列时按名称字母序取第一个。</li>
      </ul>
    </div>
  </div>
</div>
</div>

</div>
</div>

<div class="wrap">
<div class="view-panel" id="viewGen" style="display:none">
<div class="header">
<h1 id="genTitle">考勤确认及时率（正式工）</h1>
<div class="sub" id="genSub"></div>
</div>
<div class="section-tabs" id="genSectionTabs">
<button data-target="genSecMajor" class="active">大区汇总</button>
<button data-target="genSecDetail">区域明细</button>
<button data-target="genSecWh">仓明细</button>
<button data-target="genSecGrp">组明细</button>
<button data-target="genSecTop">Top10 员工</button>
</div>
<div class="cards" id="genCards"></div>
<div class="table-section" id="genSecMajor"><div class="section-caption">一、大区（三级部门）汇总</div><div class="table-wrapper"><table id="genTableMajor"><thead><tr id="genMajorHead"></tr></thead><tbody id="genMajorBody"></tbody></table></div></div>
<div class="table-section" id="genSecDetail"><div class="section-caption">二、大区 × 区域（三级部门 × 四级部门）明细</div><div class="table-wrapper"><table id="genTableDetail"><thead><tr id="genDetailHead"></tr></thead><tbody id="genDetailBody"></tbody></table></div></div>
<div class="table-section" id="genSecWh"><div class="section-caption">三、大区 × 区域 × 仓（三级部门 × 四级部门 × 五级部门）明细</div><div class="table-wrapper"><table id="genTableWh"><thead><tr id="genWhHead"></tr></thead><tbody id="genWhBody"></tbody></table></div></div>
<div class="table-section" id="genSecGrp"><div class="section-caption">四、大区 × 区域 × 仓 × 组（三级部门 × 四级部门 × 五级部门 × 六级部门）明细　<small style="font-weight:400;color:#64748b">点击大区 / 区域 / 仓组头可折叠或展开下级明细</small></div><div class="table-wrapper"><table id="genTableGrp"><thead><tr id="genGrpHead"></tr></thead><tbody id="genGrpBody"></tbody></table></div></div>
<div class="table-section" id="genSecTop"><div class="section-caption" id="genSecTopCap">五、各区 Top10 员工</div><div class="table-wrapper"><table id="genTableTop"><thead><tr id="genTopHead"></tr></thead><tbody id="genTopBody"></tbody></table></div></div>
<div class="note"><div class="note-header" data-notebody="genNoteBody" onclick="toggleNoteById(this)"><div class="note-icon">i</div><div class="note-title">数据说明</div><div class="note-fold">▾</div></div><div class="note-body" id="genNoteBody"></div></div>
</div>

<script>
const formalPayload = {json_data};
const laborPayload = {labor_json};
const formalAttPayload = {formal_att_json};
let payload = formalPayload;
let genPayload = null;
let formalNoteHtml = '';
let months = payload.months;
let days = payload.days;
let data = payload.data;
let C = 6;
const WEEKDAYS = {weekdays};

let mode = 'month'; // 'day' | 'week' | 'month'
let selected = months[months.length - 1];
let daySel = days.length ? days[days.length - 1] : '';
let weekSel = '';

function fmt(n) {{ return Number(n).toLocaleString(); }}
function parseDate(ymd) {{ return new Date(ymd + 'T00:00:00'); }}
function constrainDay(d) {{
  if (!d || days.includes(d)) return d || days[0];
  for (let i = days.length - 1; i >= 0; i--) {{ if (days[i] <= d) return days[i]; }}
  return days[0];
}}
function monthLabel(m) {{ const [y, mo] = m.split('-'); return y + '年' + parseInt(mo, 10) + '月'; }}
function dayLabel(d, withYear=false) {{
  const dt = parseDate(d);
  const [y, mo, da] = d.split('-');
  return (withYear ? y + '年' : '') + parseInt(mo, 10) + '月' + parseInt(da, 10) + '日 ' + WEEKDAYS[dt.getDay()];
}}
function addDaysStr(d, n) {{ const dt = parseDate(d); dt.setDate(dt.getDate() + n); const y = dt.getFullYear(), m = dt.getMonth() + 1, da = dt.getDate(); return y + '-' + (m < 10 ? '0' + m : m) + '-' + (da < 10 ? '0' + da : da); }}
function weekStartOf(d) {{ const dt = parseDate(d); const wd = dt.getDay(); const diff = (wd === 0 ? -6 : 1 - wd); dt.setDate(dt.getDate() + diff); const y = dt.getFullYear(), m = dt.getMonth() + 1, da = dt.getDate(); return y + '-' + (m < 10 ? '0' + m : m) + '-' + (da < 10 ? '0' + da : da); }}
function weeksOf(daysArr) {{ const seen = {{}}; daysArr.forEach(d => {{ seen[weekStartOf(d)] = true; }}); return Object.keys(seen).sort().map(s => [s, addDaysStr(s, 6)]); }}
function weekLabel(start, end) {{ return dayLabel(start, true) + ' ~ ' + dayLabel(end, true); }}
function aggRange(start, end) {{
  const rangeDays = days.filter(d => d >= start && d <= end);
  if (!rangeDays.length) return {{ total: 0, done: 0, ing: 0, major: [], detail: [], warehouse: [], group: [], rateTotal: 0, ydkTotal: 0, ybqTotal: 0 }};
  const majorMap = {{}}, detailMap = {{}}, whMap = {{}}, grpMap = {{}};
  let total = 0, done = 0, ing = 0, ydkTotal = 0, ybqTotal = 0;
  rangeDays.forEach(d => {{
    const day = data[d];
    if (!day) return;
    total += day.total || 0; done += day.done || 0; ing += day.ing || 0;
    ydkTotal += day.ydkTotal || 0; ybqTotal += day.ybqTotal || 0;
    (day.major || []).forEach(r => {{
      if (!majorMap[r.name]) majorMap[r.name] = {{ name: r.name, '已完成': 0, '审批中': 0, total: 0, ydk: 0, ybq: 0, __order: Object.keys(majorMap).length }};
      majorMap[r.name]['已完成'] += r['已完成'] || 0;
      majorMap[r.name]['审批中'] += r['审批中'] || 0;
      majorMap[r.name].total += r.total || 0;
      majorMap[r.name].ydk += r.ydk || 0; majorMap[r.name].ybq += r.ybq || 0;
    }});
    (day.detail || []).forEach(r => {{
      const k = r.major + '|' + r.region;
      if (!detailMap[k]) detailMap[k] = {{ major: r.major, region: r.region, '已完成': 0, '审批中': 0, total: 0, ydk: 0, ybq: 0, __order: Object.keys(detailMap).length }};
      detailMap[k]['已完成'] += r['已完成'] || 0;
      detailMap[k]['审批中'] += r['审批中'] || 0;
      detailMap[k].total += r.total || 0;
      detailMap[k].ydk += r.ydk || 0; detailMap[k].ybq += r.ybq || 0;
    }});
    (day.warehouse || []).forEach(r => {{
      const k = r.major + '|' + r.region + '|' + r.wh;
      if (!whMap[k]) whMap[k] = {{ major: r.major, region: r.region, wh: r.wh, '已完成': 0, '审批中': 0, total: 0, ydk: 0, ybq: 0, __order: Object.keys(whMap).length }};
      whMap[k]['已完成'] += r['已完成'] || 0;
      whMap[k]['审批中'] += r['审批中'] || 0;
      whMap[k].total += r.total || 0;
      whMap[k].ydk += r.ydk || 0; whMap[k].ybq += r.ybq || 0;
    }});
    (day.group || []).forEach(r => {{
      const k = r.major + '|' + r.region + '|' + r.wh + '|' + r.group;
      if (!grpMap[k]) grpMap[k] = {{ major: r.major, region: r.region, wh: r.wh, group: r.group, '已完成': 0, '审批中': 0, total: 0, ydk: 0, ybq: 0, __order: Object.keys(grpMap).length }};
      grpMap[k]['已完成'] += r['已完成'] || 0;
      grpMap[k]['审批中'] += r['审批中'] || 0;
      grpMap[k].total += r.total || 0;
      grpMap[k].ydk += r.ydk || 0; grpMap[k].ybq += r.ybq || 0;
    }});
  }});
  const majorArr = Object.values(majorMap).sort((a, b) => a.__order - b.__order);
  majorArr.forEach(r => {{ r.pct = total ? parseFloat((r.total / total * 100).toFixed(1)) : 0; r.rate = r.total ? parseFloat((r['已完成'] / r.total * 100).toFixed(2)) : null; }});
  const majorTot = {{}}; majorArr.forEach(r => majorTot[r.name] = r.total);
  const detailArr = Object.values(detailMap).sort((a, b) => a.__order - b.__order);
  detailArr.forEach(r => {{ r.pctMajor = majorTot[r.major] ? parseFloat((r.total / majorTot[r.major] * 100).toFixed(1)) : 0; r.rate = r.total ? parseFloat((r['已完成'] / r.total * 100).toFixed(2)) : null; }});
  const regionTot = {{}}; detailArr.forEach(r => regionTot[r.major + '|' + r.region] = r.total);
  const whArr = Object.values(whMap).sort((a, b) => a.__order - b.__order);
  whArr.forEach(r => {{ r.pctRegion = regionTot[r.major + '|' + r.region] ? parseFloat((r.total / regionTot[r.major + '|' + r.region] * 100).toFixed(1)) : 0; r.rate = r.total ? parseFloat((r['已完成'] / r.total * 100).toFixed(2)) : null; }});
  const whTot = {{}}; whArr.forEach(r => whTot[r.major + '|' + r.region + '|' + r.wh] = r.total);
  const grpArr = Object.values(grpMap).sort((a, b) => a.__order - b.__order);
  grpArr.forEach(r => {{ r.pctWh = whTot[r.major + '|' + r.region + '|' + r.wh] ? parseFloat((r.total / whTot[r.major + '|' + r.region + '|' + r.wh] * 100).toFixed(1)) : 0; r.rate = r.total ? parseFloat((r['已完成'] / r.total * 100).toFixed(2)) : null; }});
  return {{ total, done, ing, major: majorArr, detail: detailArr, warehouse: whArr, group: grpArr, rateTotal: total ? parseFloat((done / total * 100).toFixed(2)) : null, rate: total ? parseFloat((done / total * 100).toFixed(2)) : null, ydkTotal, ybqTotal }};
}}
function currentData() {{ if (mode === 'day') return aggRange(daySel, daySel); if (mode === 'week') return aggRange(weekSel, addDaysStr(weekSel, 6)); return data[selected] || {{ total: 0, done: 0, ing: 0, major: [], detail: [], warehouse: [], group: [] }}; }}
function dateInRange(ymd) {{ if (mode === 'month') return ymd.startsWith(selected); if (mode === 'week') return ymd >= weekSel && ymd <= addDaysStr(weekSel, 6); return ymd === daySel; }}
function monthInRange(ym) {{ if (mode === 'month') return ym === selected; if (mode === 'week') {{ var ws = weekSel.slice(0,7), we = addDaysStr(weekSel, 6).slice(0,7); return ym >= ws && ym <= we; }} return ym === daySel.slice(0,7); }}

function setMode(m) {{
  mode = m;
  document.getElementById('btnDay').classList.toggle('active', mode === 'day');
  document.getElementById('btnWeek').classList.toggle('active', mode === 'week');
  document.getElementById('btnMonth').classList.toggle('active', mode === 'month');
  if (!days.length) {{ render(); return; }}
  if (mode === 'day') {{
    if (!daySel || !days.includes(daySel)) daySel = days[days.length - 1];
  }} else if (mode === 'week') {{
    var wk = weeksOf(days);
    if (!weekSel || !wk.some(function(w){{ return w[0] === weekSel; }})) weekSel = wk.length ? wk[wk.length - 1][0] : '';
  }} else {{
    if (!selected || !months.includes(selected)) selected = months[months.length - 1];
  }}
  render();
}}

function step(delta) {{
  if (mode === 'month') {{
    const list = months;
    let idx = list.indexOf(selected);
    if (idx === -1) {{ selected = list[list.length - 1]; }}
    else {{
      idx = Math.max(0, Math.min(list.length - 1, idx + delta));
      selected = list[idx];
    }}
  }} else if (mode === 'week') {{
    var wk = weeksOf(days);
    let idx = wk.findIndex(function(w){{ return w[0] === weekSel; }});
    if (idx === -1) weekSel = wk.length ? wk[wk.length - 1][0] : '';
    else {{ idx = Math.max(0, Math.min(wk.length - 1, idx + delta)); weekSel = wk[idx][0]; }}
  }} else {{
    let idx = days.indexOf(daySel);
    if (idx === -1) daySel = days[days.length - 1];
    else {{ idx = Math.max(0, Math.min(days.length - 1, idx + delta)); daySel = days[idx]; }}
  }}
  render();
}}

function renderPicker() {{
  const btn = document.getElementById('btnPicker');
  if (mode === 'day') btn.textContent = dayLabel(daySel, true);
  else if (mode === 'week') btn.textContent = weekLabel(weekSel, addDaysStr(weekSel, 6));
  else btn.textContent = monthLabel(selected);
  const dd = document.getElementById('dropdown');
  dd.innerHTML = '';
  if (mode === 'day') {{
    const grouped = {{}};
    days.forEach(d => {{ const m = d.slice(0, 7); (grouped[m] = grouped[m] || []).push(d); }});
    [...months].reverse().forEach(m => {{
      if (!grouped[m]) return;
      const g = document.createElement('div'); g.className = 'group'; g.textContent = monthLabel(m); dd.appendChild(g);
      [...grouped[m]].reverse().forEach(d => {{
        const el = document.createElement('div');
        el.className = 'item' + (d === daySel ? ' active' : '');
        el.textContent = dayLabel(d);
        el.onclick = () => {{ daySel = d; render(); closeDropdown(); }};
        dd.appendChild(el);
      }});
    }});
  }} else if (mode === 'week') {{
    const wk = weeksOf(days);
    wk.slice().reverse().forEach(w => {{
      const el = document.createElement('div');
      el.className = 'item' + (w[0] === weekSel ? ' active' : '');
      el.textContent = weekLabel(w[0], w[1]);
      el.onclick = () => {{ weekSel = w[0]; render(); closeDropdown(); }};
      dd.appendChild(el);
    }});
  }} else {{
    [...months].reverse().forEach(m => {{
      const el = document.createElement('div');
      el.className = 'item' + (m === selected ? ' active' : '');
      el.textContent = monthLabel(m);
      el.onclick = () => {{ selected = m; render(); closeDropdown(); }};
      dd.appendChild(el);
    }});
  }}
}}

function render() {{
  renderPicker();
  const d = currentData();
  const isAtt = payload.type === 'formal' || payload.type === 'labor';   // 正式工 / 劳务工 补签率 = 考勤为基
  const showRate = true;                      // 正式工 / 劳务工 均展示补签率
  const showYdk = false;                      // 劳务工不再展示「应打卡合计」（与正式工考勤为基结构一致）
  const showIng = !isAtt;                     // 考勤为基无「审批中 / 未完成」列
  const labelTotal = isAtt ? '考勤记录总数' : '补签合计';
  const labelDone = isAtt ? '已补签数' : '已完成';
  const ingLabel = '审批中';                  // showIng=false 时未使用
  const rateCell = (r) => showRate ? `<td class='num rate'>${{r.rate != null ? r.rate + '%' : (r.total ? (r['已完成'] / r.total * 100).toFixed(2) + '%' : '—')}}</td>` : '';
  const rateTh = showRate ? "<th>补签率</th>" : '';
  const ydkCell = (r) => showYdk ? `<td class='num ydk'>${{r.ydk != null ? fmt(r.ydk) : '—'}}</td>` : '';
  const ydkTh = showYdk ? "<th>应打卡合计</th>" : '';
  const ingCell = (r) => showIng ? `<td class='num'>${{r['审批中']}}</td>` : '';
  // 图例条宽度 = 补签率（与左侧补签率列同值；rate 缺失时按 已完成/total 兜底）
  const barW = (r) => Math.min(100, r.rate != null ? r.rate : (r.total ? (r['已完成'] / r.total * 100) : 0));
  const headCols = (firstLabel) => `<th>${{firstLabel}}</th>${{ydkTh}}<th>${{labelTotal}}</th><th>${{labelDone}}</th>${{showIng ? `<th>${{ingLabel}}</th>` : ''}}${{rateTh}}<th>补签率图例</th>`;
  // 动态列数（用于空行/合计行的 colspan）：首列 + 应打卡 + 总数 + 已完成 + 审批中 + 补签率 + 图例
  C = 4 + (showYdk ? 1 : 0) + (showIng ? 1 : 0) + (showRate ? 1 : 0);
  document.querySelector('#tableMajor thead tr').innerHTML = headCols('大区');
  document.querySelector('#tableDetail thead tr').innerHTML = headCols('区域（四级部门）');
  document.querySelector('#tableWh thead tr').innerHTML = headCols('仓（五级部门）');
  document.querySelector('#tableGrp thead tr').innerHTML = headCols('组（六级部门）');
  const thTopZhiwei = document.getElementById('thTopZhiwei');
  if (thTopZhiwei) thTopZhiwei.textContent = payload.type === 'labor' ? '工种' : '职位';
  document.getElementById('cTotal').textContent = fmt(d.total);
  document.getElementById('cDone').textContent = fmt(d.done);
  document.getElementById('cIng').textContent = isAtt ? (d.rate != null ? d.rate + '%' : '—') : fmt(d.ing);
  document.getElementById('cMajors').textContent = d.major.length;

  const mb = document.getElementById('majorBody');
  if (!d.total) {{
    mb.innerHTML = `<tr><td colspan='${{C}}' class='empty'>该时间范围无数据</td></tr>`;
  }} else {{
    mb.innerHTML = d.major.map(r => {{
      const bar = `<div class='bar'><span style='width:${{barW(r)}}%'></span></div>`;
      return `<tr data-major="${{attrEsc(r.name)}}"><td>${{esc(r.name)}}</td>${{ydkCell(r)}}<td class='num'>${{fmt(r.total)}}</td><td class='num'>${{r['已完成']}}</td>${{ingCell(r)}}${{rateCell(r)}}<td>${{bar}}</td></tr>`;
    }}).join('');
  }}

  const db = document.getElementById('detailBody');
  if (!d.total) {{
    db.innerHTML = `<tr><td colspan='${{C}}' class='empty'>该时间范围无数据</td></tr>`;
  }} else {{
    let cur = null, html = '';
    d.detail.forEach(r => {{
      if (r.major !== cur) {{
        cur = r.major;
        const mt = d.major.find(x => x.name === cur).total;
        html += `<tr class='grp major-row2' data-major="${{cur}}" data-expanded="true" onclick="toggleMajor2(this)"><td colspan='${{C}}'><span class='fold-icon'>▾</span> ${{cur}}（大区合计 ${{fmt(mt)}}）</td></tr>`;
      }}
      const bar = `<div class='bar'><span style='width:${{barW(r)}}%'></span></div>`;
      html += `<tr class='region-row2' data-major="${{attrEsc(cur)}}" data-region="${{attrEsc(r.region)}}"><td class='indent'>${{esc(r.region)}}</td>${{ydkCell(r)}}<td class='num'>${{fmt(r.total)}}</td><td class='num'>${{r['已完成']}}</td>${{ingCell(r)}}${{rateCell(r)}}<td>${{bar}}</td></tr>`;
    }});
    db.innerHTML = html;
  }}

  renderRegionPanel();

  const wb = document.getElementById('whBody');
  if (!d.warehouse || !d.warehouse.length) {{
    wb.innerHTML = `<tr><td colspan='${{C}}' class='empty'>该时间范围无仓明细数据</td></tr>`;
  }} else {{
    let curMajor = null, curRegion = null, html = '';
    d.warehouse.forEach(r => {{
      if (r.major !== curMajor) {{
        curMajor = r.major;
        curRegion = null;
        const mt = d.major.find(x => x.name === curMajor).total;
        html += `<tr class='grp major-row' data-major="${{curMajor}}" data-expanded="true" onclick="toggleMajor(this)"><td colspan='${{C}}'><span class='fold-icon'>▾</span> ${{curMajor}}（大区合计 ${{fmt(mt)}}）</td></tr>`;
      }}
      if (r.region !== curRegion) {{
        curRegion = r.region;
        const rt = (d.detail.find(x => x.major === curMajor && x.region === curRegion) || {{}}).total || 0;
        html += `<tr class='subgrp region-row' data-major="${{curMajor}}" data-region="${{curRegion}}" data-expanded="true" onclick="toggleRegion(this)"><td colspan='${{C}}'><span class='fold-icon'>▾</span> ${{curRegion}}（区域合计 ${{fmt(rt)}}）</td></tr>`;
      }}
      const bar = `<div class='bar'><span style='width:${{barW(r)}}%'></span></div>`;
      html += `<tr class='wh-row' data-major="${{curMajor}}" data-region="${{curRegion}}"><td class='indent2'>${{r.wh}}</td>${{ydkCell(r)}}<td class='num'>${{fmt(r.total)}}</td><td class='num'>${{r['已完成']}}</td>${{ingCell(r)}}${{rateCell(r)}}<td>${{bar}}</td></tr>`;
    }});
    wb.innerHTML = html;
  }}

  if (payload.type === 'labor') {{
    empIndex = payload.empIndex || {{}};
    var _ymTop = (mode === 'month') ? (selected || '') : ((mode === 'week') ? (weekSel || '').slice(0, 7) : (daySel || '').slice(0, 7));
    var _tmTop = payload.topEmpIndexM || {{}};
    topEmpIndex = (_ymTop && _tmTop[_ymTop]) ? _tmTop[_ymTop] : (payload.topEmpIndex || {{}});
    var capTop = document.getElementById('secTopCap');
    if (capTop && _ymTop) capTop.innerHTML = '五、各区补签 Top10 员工（按区域内员工已补签考勤天数排序，>3 天）　<small style="font-weight:400;color:#2563eb">统计月份：' + monthLabel(_ymTop) + '</small>　<small style="font-weight:400;color:#64748b">点击大区/区域可展开或收起 Top 员工</small>';
  }} else {{
    var _ymTop2 = (mode === 'month') ? (selected || '') : ((mode === 'week') ? (weekSel || '').slice(0, 7) : (daySel || '').slice(0, 7));
    empIndex = (payload.empIndexM && _ymTop2 && payload.empIndexM[_ymTop2]) ? payload.empIndexM[_ymTop2] : {{}};
    topEmpIndex = (payload.topEmpIndexM && _ymTop2 && payload.topEmpIndexM[_ymTop2]) ? payload.topEmpIndexM[_ymTop2] : (payload.topEmpIndex || {{}});
    var capTop2 = document.getElementById('secTopCap');
    if (capTop2 && _ymTop2) capTop2.innerHTML = '五、各区补签 Top10 员工（按区域内员工已补签考勤天数排序）　<small style="font-weight:400;color:#2563eb">统计月份：' + monthLabel(_ymTop2) + '</small>　<small style="font-weight:400;color:#64748b">点击大区/区域可展开或收起 Top 员工</small>';
  }}

  const gb = document.getElementById('grpBody');
  if (!d.group || !d.group.length) {{
    gb.innerHTML = `<tr><td colspan='${{C}}' class='empty'>该时间范围无组明细数据</td></tr>`;
  }} else {{
    let curMajor = null, curRegion = null, curWh = null, html = '';
    d.group.forEach(r => {{
      if (r.major !== curMajor) {{
        curMajor = r.major; curRegion = null; curWh = null;
        const mt = d.major.find(x => x.name === curMajor).total;
        html += `<tr class='grp major-row-g' data-major="${{curMajor}}" data-expanded="true" onclick="toggleMajorG(this)"><td colspan='${{C}}'><span class='fold-icon'>▾</span> ${{curMajor}}（大区合计 ${{fmt(mt)}}）</td></tr>`;
      }}
      if (r.region !== curRegion) {{
        curRegion = r.region; curWh = null;
        const rt = (d.detail.find(x => x.major === curMajor && x.region === curRegion) || {{}}).total || 0;
        html += `<tr class='subgrp region-row-g' data-major="${{curMajor}}" data-region="${{curRegion}}" data-expanded="true" onclick="toggleRegionG(this)"><td colspan='${{C}}'><span class='fold-icon'>▾</span> ${{curRegion}}（区域合计 ${{fmt(rt)}}）</td></tr>`;
      }}
      if (r.wh !== curWh) {{
        curWh = r.wh;
        const wt = (d.warehouse.find(x => x.major === curMajor && x.region === curRegion && x.wh === curWh) || {{}}).total || 0;
        html += `<tr class='subgrp3 wh-row-g' data-major="${{curMajor}}" data-region="${{curRegion}}" data-wh="${{curWh}}" data-expanded="true" onclick="toggleWhG(this)"><td colspan='${{C}}'><span class='fold-icon'>▾</span> ${{curWh}}（仓合计 ${{fmt(wt)}}）</td></tr>`;
      }}
      const bar = `<div class='bar'><span style='width:${{barW(r)}}%'></span></div>`;
      html += `<tr class='group-row' data-major="${{attrEsc(curMajor)}}" data-region="${{attrEsc(curRegion)}}" data-wh="${{attrEsc(curWh)}}" data-group="${{attrEsc(r.group)}}" data-expanded="false" onclick="toggleEmp(this)"><td class='indent3'><span class='fold-icon'>▸</span> ${{esc(r.group)}} <span class='emp-count'>（点击展开员工）</span></td>${{ydkCell(r)}}<td class='num'>${{fmt(r.total)}}</td><td class='num'>${{r['已完成']}}</td>${{ingCell(r)}}${{rateCell(r)}}<td>${{bar}}</td></tr>`;
    }});
    gb.innerHTML = html;
  }}

  const tb = document.getElementById('topBody');
  const topCols = isAtt
    ? ['排名','姓名','工号','职位','主属仓','主属组','补签天数']
    : ['排名','姓名','工号','职位','主属仓','主属组','补签数','已完成','审批中'];
  const topColCount = topCols.length;
  const topHead = document.getElementById('topHeadRow');
  if (topHead) topHead.innerHTML = topCols.map(c => `<th>${{esc(c)}}</th>`).join('');
  if (!d.total) {{
    tb.innerHTML = "<tr><td colspan='" + topColCount + "' class='empty'>该时间范围无数据</td></tr>";
  }} else {{
    let curMajor = null, html = '';
    d.detail.forEach(r => {{
      if (r.major !== curMajor) {{
        curMajor = r.major;
        html += `<tr class='grp major-row-t' data-major="${{attrEsc(curMajor)}}" data-expanded="true" onclick="toggleMajorT(this)"><td colspan='${{topColCount}}'><span class='fold-icon'>▾</span> ${{esc(curMajor)}}</td></tr>`;
      }}
      const rk = r.major + '|' + r.region;
      const emps = topEmpIndex[rk] || [];
      html += `<tr class='subgrp region-row-t' data-major="${{attrEsc(curMajor)}}" data-region="${{attrEsc(r.region)}}" data-expanded="true" onclick="toggleRegionT(this)"><td colspan='${{topColCount}}'><span class='fold-icon'>▾</span> ${{r.region}}（区域合计 ${{fmt(r.total)}}）<span class='emp-count'>　Top ${{emps.length}} 员工</span></td></tr>`;
      emps.forEach((e, i) => {{
        const zg = payload.type === 'labor' ? (e.gongzhong || '—') : (e.zhiwei || '—');
        if (isAtt) {{
          html += `<tr class='top-emp-row' data-major="${{attrEsc(curMajor)}}" data-region="${{attrEsc(r.region)}}"><td class='num'>${{i+1}}</td><td>${{esc(e.name)}}</td><td>${{esc(e.gong)}}</td><td style="white-space:nowrap">${{esc(zg)}}</td><td style="white-space:nowrap">${{esc(e.wh)}}</td><td style="white-space:nowrap">${{esc(e.group)}}</td><td class='num'>${{fmt(e.count)}}</td></tr>`;
        }} else {{
          html += `<tr class='top-emp-row' data-major="${{attrEsc(curMajor)}}" data-region="${{attrEsc(r.region)}}"><td class='num'>${{i+1}}</td><td>${{esc(e.name)}}</td><td>${{esc(e.gong)}}</td><td style="white-space:nowrap">${{esc(zg)}}</td><td style="white-space:nowrap">${{esc(e.wh)}}</td><td style="white-space:nowrap">${{esc(e.group)}}</td><td class='num'>${{fmt(e.count)}}</td><td class='num'>${{e.done}}</td><td class='num'>${{e.ing}}</td></tr>`;
        }}
      }});
      if (!emps.length) {{
        html += `<tr class='top-emp-row' data-major="${{attrEsc(curMajor)}}" data-region="${{attrEsc(r.region)}}"><td class='indent2 empty' colspan='${{topColCount}}'>该区域无补签次数大于3次的员工</td></tr>`;
      }}
    }});
    tb.innerHTML = html;
  }}
  setupStickyHeaders();
}}

function updateIcon(row) {{
  const icon = row.querySelector('.fold-icon');
  if (icon) icon.textContent = row.dataset.expanded === 'true' ? '▾' : '▸';
}}
function setRegionState(major, region, collapsed) {{
  const row = document.querySelector(`#whBody tr.region-row[data-major="${{major}}"][data-region="${{region}}"]`);
  if (!row) return;
  row.dataset.expanded = collapsed ? 'false' : 'true';
  updateIcon(row);
  document.querySelectorAll(`#whBody tr.wh-row[data-major="${{major}}"][data-region="${{region}}"]`).forEach(w => w.classList.toggle('hidden', collapsed));
}}
function setMajorState(major, collapsed) {{
  const row = document.querySelector(`#whBody tr.major-row[data-major="${{major}}"]`);
  if (!row) return;
  row.dataset.expanded = collapsed ? 'false' : 'true';
  updateIcon(row);
  document.querySelectorAll(`#whBody tr.region-row[data-major="${{major}}"]`).forEach(r => r.classList.toggle('hidden', collapsed));
  if (collapsed) {{
    document.querySelectorAll(`#whBody tr.wh-row[data-major="${{major}}"]`).forEach(w => w.classList.add('hidden'));
  }} else {{
    document.querySelectorAll(`#whBody tr.region-row[data-major="${{major}}"]`).forEach(r => {{
      const regCollapsed = r.dataset.expanded === 'false';
      document.querySelectorAll(`#whBody tr.wh-row[data-major="${{major}}"][data-region="${{r.dataset.region}}"]`).forEach(w => w.classList.toggle('hidden', regCollapsed));
    }});
  }}
}}
function toggleMajor(row) {{ setMajorState(row.dataset.major, row.dataset.expanded !== 'false'); }}
function toggleRegion(row) {{ setRegionState(row.dataset.major, row.dataset.region, row.dataset.expanded !== 'false'); }}

function setMajorState2(major, collapsed) {{
  const row = document.querySelector(`#detailBody tr.major-row2[data-major="${{major}}"]`);
  if (!row) return;
  row.dataset.expanded = collapsed ? 'false' : 'true';
  updateIcon(row);
  document.querySelectorAll(`#detailBody tr.region-row2[data-major="${{major}}"]`).forEach(r => r.classList.toggle('hidden', collapsed));
}}
function toggleMajor2(row) {{ setMajorState2(row.dataset.major, row.dataset.expanded !== 'false'); }}

function whSortKey(w) {{
  if (w === '部门直属') return [-2, ''];
  const m = /^\\D*(\\d+)/.exec(String(w));
  if (m) return [parseInt(m[1], 10), ''];
  // 无数字职能部门按固定顺序排在数字仓之后
  if (w.includes('行政')) return [100000, '行政'];
  if (w.includes('渠道')) return [100001, '渠道'];
  if (w.includes('卡派')) return [100002, '卡派'];
  if (w.includes('管培')) return [100003, '管培'];
  return [100004, String(w)];
}}
function sortWarehouses(whs) {{
  return Array.from(new Set(whs)).sort((a, b) => {{
    const ka = whSortKey(a), kb = whSortKey(b);
    if (ka[0] !== kb[0]) return ka[0] - kb[0];
    return ka[1].localeCompare(kb[1]);
  }});
}}
function renderRegionPanel() {{
  const d = currentData();
  const grid = document.getElementById('rpGrid');
  if (!d.total) {{ grid.innerHTML = '<div class="rd-empty">该时间范围无数据</div>'; return; }}
  // build major -> regions map (detail is already sorted)
  const regMap = {{}};
  (d.detail || []).forEach(r => {{
    if (!regMap[r.major]) regMap[r.major] = new Set();
    regMap[r.major].add(r.region);
  }});
  // build region -> warehouses map
  const whMap = {{}};
  (d.warehouse || []).forEach(r => {{
    const key = r.major + '|' + r.region;
    if (!whMap[key]) whMap[key] = [];
    whMap[key].push(r.wh);
  }});
  // build region -> groups map (de-duplicate by wh+group)
  const grpMap = {{}};
  (d.group || []).forEach(r => {{
    const key = r.major + '|' + r.region;
    if (!grpMap[key]) grpMap[key] = [];
    const exists = grpMap[key].some(g => g.wh === r.wh && g.group === r.group);
    if (!exists) grpMap[key].push({{wh: r.wh, group: r.group}});
  }});
  const order = ['美洲区','欧洲区','亚太区','FBU HRBP Dept.'];
  let html = '<div class="rd-header">FBU 交付前台 <small>全球大区总览</small></div>';
  html += '<div class="rd-body">';
  order.forEach(major => {{
    const regs = Array.from(regMap[major] || []);
    html += `<div class="rd-col">`;
    html += `<div class="rd-col-header"><div class="rd-col-title" data-major="${{attrEsc(major)}}" onclick="goMajor(this)">${{esc(major)}}</div><div class="rd-col-tag">大区</div></div>`;
    html += `<div class="rd-list">`;
    if (regs.length) {{
      regs.forEach(r => {{
        html += `<div class="rd-region">`;
        html += `<div class="rd-region-title" data-major="${{attrEsc(major)}}" data-region="${{attrEsc(r)}}" onclick="goRegion2(this)">${{esc(r)}}</div>`;
        html += `</div>`;
      }});
    }} else {{
      html += `<div class="rd-empty">无区域数据</div>`;
    }}
    html += `</div></div>`;
  }});
  html += '</div>';
  grid.innerHTML = html;
}}
function esc(s) {{
  if (s == null) return '';
  if (typeof s !== 'string') s = String(s);
  return s.replace(/&/g, '&amp;').replace(/"/g, '&quot;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
}}
function attrEsc(s) {{
  // data-* 属性专用：只转义引号与尖括号，不包 HTML
  if (s == null) return '';
  if (typeof s !== 'string') s = String(s);
  return s.replace(/&/g, '&amp;').replace(/"/g, '&quot;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
}}
function closeRegionDropdown() {{ document.getElementById('regionDropdown').classList.add('hidden'); }}
function toggleRegionDropdown() {{ document.getElementById('regionDropdown').classList.toggle('hidden'); }}
function toggleRegionBlock(e, icon) {{
  if (e) e.stopPropagation();
  const header = icon.closest('.rp-block-header');
  const body = header.nextElementSibling;
  body.classList.toggle('collapsed');
  icon.textContent = body.classList.contains('collapsed') ? '▸' : '▾';
}}
function toggleRegionSubBlock(e, icon) {{
  if (e) e.stopPropagation();
  const body = icon.closest('.rp-region-block').querySelector('.rp-region-body');
  body.classList.toggle('collapsed');
  icon.textContent = body.classList.contains('collapsed') ? '▸' : '▾';
}}
function goWarehouse(el) {{
  const major = el.dataset.major;
  const region = el.dataset.region;
  const wh = el.dataset.wh;
  // expand major in warehouse table
  const mrow = document.querySelector(`#whBody tr.major-row[data-major="${{major}}"]`);
  if (mrow && mrow.dataset.expanded === 'false') toggleMajor(mrow);
  const rrow = document.querySelector(`#whBody tr.region-row[data-major="${{major}}"][data-region="${{region}}"]`);
  if (rrow && rrow.dataset.expanded === 'false') toggleRegion(rrow);
  const rows = document.querySelectorAll(`#whBody tr.wh-row[data-major="${{major}}"][data-region="${{region}}"]`);
  for (const row of rows) {{
    if (row.cells[0].textContent.trim() === wh) {{
      row.scrollIntoView({{ behavior:'smooth', block:'center' }});
      row.style.background = '#dbeafe';
      setTimeout(() => row.style.background = '', 1200);
      break;
    }}
  }}
}}
function goGroup(el) {{
  const major = el.dataset.major;
  const region = el.dataset.region;
  const wh = el.dataset.wh;
  const group = el.dataset.group;
  document.getElementById('secGrp').scrollIntoView({{ behavior:'smooth', block:'start' }});
  setMajorStateG(major, false);
  setRegionStateG(major, region, false);
  setWhStateG(major, region, wh, false);
  const rows = document.querySelectorAll(`#grpBody tr.group-row[data-major="${{major}}"][data-region="${{region}}"][data-wh="${{wh}}"]`);
  for (const row of rows) {{
    if (row.dataset.group === group) {{
      row.scrollIntoView({{ behavior:'smooth', block:'center' }});
      row.style.background = '#dbeafe';
      setTimeout(() => row.style.background = '', 1200);
      break;
    }}
  }}
}}

function goMajor(el) {{
  const major = el.dataset.major;
  const row = document.querySelector(`#majorBody tr[data-major="${{major}}"]`);
  if (row) {{
    row.scrollIntoView({{ behavior:'smooth', block:'center' }});
    row.style.background = '#dbeafe';
    setTimeout(() => row.style.background = '', 1200);
  }}
}}
function goRegion2(el) {{
  const major = el.dataset.major;
  const region = el.dataset.region;
  const mrow = document.querySelector(`#detailBody tr.major-row2[data-major="${{major}}"]`);
  if (mrow && mrow.dataset.expanded === 'false') toggleMajor2(mrow);
  const row = document.querySelector(`#detailBody tr.region-row2[data-major="${{major}}"][data-region="${{region}}"]`);
  if (row) {{
    row.scrollIntoView({{ behavior:'smooth', block:'center' }});
    row.style.background = '#dbeafe';
    setTimeout(() => row.style.background = '', 1200);
  }}
}}

let empIndex = {{}};
function buildEmpIndex() {{
  empIndex = {{}};
  const list = (payload.allEmp) || [];
  list.forEach(e => {{
    const ek = (mode === 'month') ? e.ym : e.ymd;
    if (mode === 'month' ? ek !== selected : !dateInRange(ek)) return;
    const k = e.major + '|' + e.region + '|' + e.wh + '|' + e.group;
    if (!empIndex[k]) empIndex[k] = [];
    empIndex[k].push(e);
  }});
}}
let topEmpIndex = {{}};
function buildTopEmp() {{
  topEmpIndex = {{}};
  const list = payload.allEmp || [];
  const cnt = {{}};
  list.forEach(e => {{
    const ek = (mode === 'month') ? e.ym : e.ymd;
    if (mode === 'month' ? ek !== selected : !dateInRange(ek)) return;
    if (e.top_exclude) return;  // 剔除：补签事由=入职当天，或 备注因客观情况无法打卡
    const rk = e.major + '|' + e.region;
    if (!cnt[rk]) cnt[rk] = {{}};
    const gid = e['工号'] || ('__name__' + (e['姓名'] || ''));
    if (!cnt[rk][gid]) cnt[rk][gid] = {{ count:0, done:0, ing:0, name:e['姓名']||'', gong:e['工号']||'', zhiwei:e['职位']||'—', whCount:{{}}, groupCount:{{}} }};
    const o = cnt[rk][gid];
    const w = e.weight || 1;
    o.count += w;
    if (e['审批状态'] === '已完成') o.done += w; else if (e['审批状态'] === '审批中') o.ing += w;
    const wh = e.wh || '部门直属';
    const gp = e.group || '部门直属';
    o.whCount[wh] = (o.whCount[wh] || 0) + w;
    o.groupCount[gp] = (o.groupCount[gp] || 0) + w;
  }});
  function pickMax(obj) {{
    let best = '', bestCnt = -1;
    for (const k in obj) {{
      if (obj[k] > bestCnt || (obj[k] === bestCnt && k.localeCompare(best) < 0)) {{ best = k; bestCnt = obj[k]; }}
    }}
    return best;
  }}
  for (const rk in cnt) {{
    const arr = Object.values(cnt[rk]).map(o => ({{
      count: o.count, done: o.done, ing: o.ing, name: o.name, gong: o.gong,
      zhiwei: o.zhiwei, wh: pickMax(o.whCount), group: pickMax(o.groupCount)
    }})).filter(o => o.count > 3).sort((a, b) => b.count - a.count || (a.name||'').localeCompare(b.name||''));
    topEmpIndex[rk] = arr.slice(0, 10);
  }}
}}
function setWhStateG(major, region, wh, collapsed) {{
  const row = document.querySelector(`#grpBody tr.wh-row-g[data-major="${{major}}"][data-region="${{region}}"][data-wh="${{wh}}"]`);
  if (!row) return;
  row.dataset.expanded = collapsed ? 'false' : 'true';
  updateIcon(row);
  document.querySelectorAll(`#grpBody tr.group-row[data-major="${{major}}"][data-region="${{region}}"][data-wh="${{wh}}"]`).forEach(w => {{
    w.classList.toggle('hidden', collapsed);
    if (collapsed) collapseEmp(w);
  }});
}}
function setRegionStateG(major, region, collapsed) {{
  const row = document.querySelector(`#grpBody tr.region-row-g[data-major="${{major}}"][data-region="${{region}}"]`);
  if (!row) return;
  row.dataset.expanded = collapsed ? 'false' : 'true';
  updateIcon(row);
  document.querySelectorAll(`#grpBody tr.wh-row-g[data-major="${{major}}"][data-region="${{region}}"]`).forEach(r => {{
    r.classList.toggle('hidden', collapsed);
    if (collapsed) setWhStateG(major, region, r.dataset.wh, true);
    else setWhStateG(major, region, r.dataset.wh, r.dataset.expanded === 'false');
  }});
}}
function setMajorStateG(major, collapsed) {{
  const row = document.querySelector(`#grpBody tr.major-row-g[data-major="${{major}}"]`);
  if (!row) return;
  row.dataset.expanded = collapsed ? 'false' : 'true';
  updateIcon(row);
  document.querySelectorAll(`#grpBody tr.region-row-g[data-major="${{major}}"]`).forEach(r => {{
    r.classList.toggle('hidden', collapsed);
    if (collapsed) setRegionStateG(major, r.dataset.region, true);
    else setRegionStateG(major, r.dataset.region, r.dataset.expanded === 'false');
  }});
}}
function toggleMajorG(row) {{ setMajorStateG(row.dataset.major, row.dataset.expanded !== 'false'); }}
function toggleRegionG(row) {{ setRegionStateG(row.dataset.major, row.dataset.region, row.dataset.expanded !== 'false'); }}
function toggleWhG(row) {{ setWhStateG(row.dataset.major, row.dataset.region, row.dataset.wh, row.dataset.expanded !== 'false'); }}
function setMajorStateT(major, collapsed) {{
  const row = document.querySelector(`#topBody tr.major-row-t[data-major="${{major}}"]`);
  if (!row) return;
  row.dataset.expanded = collapsed ? 'false' : 'true';
  updateIcon(row);
  document.querySelectorAll(`#topBody tr.region-row-t[data-major="${{major}}"]`).forEach(r => {{
    r.classList.toggle('hidden', collapsed);
    if (collapsed) setRegionStateT(major, r.dataset.region, true);
    else setRegionStateT(major, r.dataset.region, r.dataset.expanded === 'false');
  }});
}}
function setRegionStateT(major, region, collapsed) {{
  const row = document.querySelector(`#topBody tr.region-row-t[data-major="${{major}}"][data-region="${{region}}"]`);
  if (!row) return;
  row.dataset.expanded = collapsed ? 'false' : 'true';
  updateIcon(row);
  document.querySelectorAll(`#topBody tr.top-emp-row[data-major="${{major}}"][data-region="${{region}}"]`).forEach(w => w.classList.toggle('hidden', collapsed));
}}
function toggleMajorT(row) {{ setMajorStateT(row.dataset.major, row.dataset.expanded !== 'false'); }}
function toggleRegionT(row) {{ setRegionStateT(row.dataset.major, row.dataset.region, row.dataset.expanded !== 'false'); }}
function toggleEmp(row) {{
  const major = row.dataset.major, region = row.dataset.region, wh = row.dataset.wh, group = row.dataset.group;
  const k = major + '|' + region + '|' + wh + '|' + group;
  if (row.dataset.expanded === 'true') {{
    collapseEmp(row);
  }} else {{
    const emps = empIndex[k] || [];
    const empHeaders = payload.empHeaders || ['姓名','工号','工种','考勤日期','班次','首打卡补签时间','末打卡补签时间'];
    const unit = payload.type === 'labor' ? '条' : '人';
    const total = (payload.empCount && payload.empCount[k] != null) ? payload.empCount[k] : emps.length;
    let rows;
    if (emps.length) {{
      const isArr = Array.isArray(emps[0]);
      const thead = '<tr>' + empHeaders.map(h => `<th>${{esc(h)}}</th>`).join('') + '</tr>';
      const body = emps.map(e => {{
        if (isArr) return '<tr>' + e.map(v => `<td>${{esc(v || '')}}</td>`).join('') + '</tr>';
        const keys = payload.empKeys || empHeaders;
        return '<tr>' + keys.map(kk => `<td>${{esc(e[kk] || '')}}</td>`).join('') + '</tr>';
      }}).join('');
      rows = `<tr class='emp-subrow'><td colspan='${{C}}'><table class='emp-table'><thead>${{thead}}</thead><tbody>${{body}}</tbody></table></td></tr>`;
    }} else {{
      rows = `<tr class='emp-subrow'><td colspan='${{C}}' class='empty'>该组无员工明细</td></tr>`;
    }}
    row.insertAdjacentHTML('afterend', rows);
    row.dataset.expanded = 'true';
    const fi = row.querySelector('.fold-icon'); if (fi) fi.textContent = '▾';
    const ec = row.querySelector('.emp-count'); if (ec) ec.textContent = `（点击收起，共 ${{total}} ${{unit}}${{total > emps.length ? '，显示前 ' + emps.length + ' 条' : ''}}）`;
  }}
}}
function collapseEmp(row) {{
  if (row.dataset.expanded !== 'true') return;
  let nxt = row.nextElementSibling;
  while (nxt && nxt.classList.contains('emp-subrow')) {{
    const t = nxt; nxt = nxt.nextElementSibling; t.remove();
  }}
  row.dataset.expanded = 'false';
  const fi = row.querySelector('.fold-icon'); if (fi) fi.textContent = '▸';
  const ec = row.querySelector('.emp-count'); if (ec) ec.textContent = '（点击展开员工）';
}}

function closeDropdown() {{ document.getElementById('dropdown').classList.add('hidden'); }}
function scrollDropdownToActive(){{ var dd=document.getElementById('dropdown'); if(!dd) return; var a=dd.querySelector('.item.active'); if(a){{ try{{ a.scrollIntoView({{block:'center'}}); }}catch(e){{ dd.scrollTop=a.offsetTop-dd.offsetTop-8; }} }} }}
function toggleDropdown() {{ document.getElementById('dropdown').classList.toggle('hidden'); }}

// section tabs navigation
const sectionTabs = document.getElementById('sectionTabs');
const tabButtons = sectionTabs ? Array.from(sectionTabs.querySelectorAll('button')) : [];
const sectionIds = ['secMajor','secDetail','secWh','secGrp','secTop'];
function scrollToSection(id) {{
  const el = document.getElementById(id);
  if (!el) return;
  const headerOffset = 90;
  const top = el.getBoundingClientRect().top + window.pageYOffset - headerOffset;
  window.scrollTo({{ top, behavior: 'smooth' }});
  tabButtons.forEach(b => b.classList.toggle('active', b.dataset.target === id));
}}
function updateActiveTab() {{
  if (!sectionTabs) return;
  const headerOffset = 100;
  let activeId = sectionIds[0];
  for (const id of sectionIds) {{
    const el = document.getElementById(id);
    if (!el) continue;
    if (el.getBoundingClientRect().top <= headerOffset) activeId = id;
  }}
  tabButtons.forEach(b => b.classList.toggle('active', b.dataset.target === activeId));
}}
sectionTabs.addEventListener('click', e => {{
  const b = e.target.closest('button');
  if (!b) return;
  scrollToSection(b.dataset.target);
}});
window.addEventListener('scroll', updateActiveTab, {{ passive: true }});

// 通用板块（考勤确认及时性）Tab 导航
const genSectionTabs = document.getElementById('genSectionTabs');
const genTabButtons = genSectionTabs ? Array.from(genSectionTabs.querySelectorAll('button')) : [];
const genSectionIds = ['genSecMajor','genSecDetail','genSecWh','genSecGrp','genSecTop'];
function scrollToGenSection(id) {{
  const el = document.getElementById(id);
  if (!el) return;
  const headerOffset = 90;
  const top = el.getBoundingClientRect().top + window.pageYOffset - headerOffset;
  window.scrollTo({{ top, behavior: 'smooth' }});
  genTabButtons.forEach(b => b.classList.toggle('active', b.dataset.target === id));
}}
function updateActiveGenTab() {{
  if (!genSectionTabs) return;
  const headerOffset = 100;
  let activeId = genSectionIds[0];
  for (const id of genSectionIds) {{
    const el = document.getElementById(id);
    if (!el) continue;
    if (el.getBoundingClientRect().top <= headerOffset) activeId = id;
  }}
  genTabButtons.forEach(b => b.classList.toggle('active', b.dataset.target === activeId));
}}
if (genSectionTabs) {{
  genSectionTabs.addEventListener('click', e => {{
    const b = e.target.closest('button');
    if (!b) return;
    scrollToGenSection(b.dataset.target);
  }});
}}
window.addEventListener('scroll', updateActiveGenTab, {{ passive: true }});


// ===== 全局控件（顶栏唯一一套）：按当前激活视图分发 =====
function curViewKey(){{
  if (curSec === 'sign') return 'sign';
  return (curWt === 'labor') ? 'attend' : 'gen';
}}
function syncModeBtns(m){{
  ['btnDay','btnWeek','btnMonth'].forEach(function(id, i){{
    var el = document.getElementById(id);
    if (el) el.classList.toggle('active', m === ['day','week','month'][i]);
  }});
}}
function dispatchMode(m){{
  var v = curViewKey();
  if (v === 'sign') setMode(m);
  else if (v === 'gen') setModeGen(m);
  else setModeAttend(m);
}}
function dispatchStep(dir){{
  var v = curViewKey();
  if (v === 'sign') step(dir);
  else if (v === 'gen') stepGen(dir);
  else stepAttend(dir);
}}
function dispatchPicker(e){{
  e.stopPropagation(); closeRegionDropdown(); closeGenDropdown();
  var v = curViewKey();
  if (v === 'sign') toggleDropdown();
  else if (v === 'gen') toggleGenDropdownShared();
  else toggleAttendDropdownShared();
}}
function dispatchRegion(e){{
  e.stopPropagation(); closeDropdown(); closeGenDropdown();
  var v = curViewKey();
  if (v === 'sign') toggleRegionDropdown();
  else if (v === 'gen') toggleGenRegionShared();
  else toggleAttendRegionDropdown();
}}
document.getElementById('btnDay').onclick = () => dispatchMode('day');
document.getElementById('btnWeek').onclick = () => dispatchMode('week');
document.getElementById('btnMonth').onclick = () => dispatchMode('month');
document.getElementById('btnPrev').onclick = () => dispatchStep(-1);
document.getElementById('btnNext').onclick = () => dispatchStep(1);
document.getElementById('btnPicker').onclick = dispatchPicker;
document.getElementById('dropdown').onclick = (e) => e.stopPropagation();
document.getElementById('btnRegion').onclick = dispatchRegion;
document.getElementById('regionDropdown').onclick = (e) => e.stopPropagation();
document.addEventListener('click', () => {{ closeDropdown(); closeRegionDropdown(); closeGenDropdown(); closeGenRegionDropdown(); }});

// JS 兜底：克隆单表 thead 并 fixed 定位，兼容 CSS sticky 不生效的环境
const stickyHeaderClones = [];
function destroyStickyHeaders() {{
  stickyHeaderClones.forEach(o => {{ if (o.wrap) o.wrap.remove(); }});
  stickyHeaderClones.length = 0;
}}
function syncCloneWidths(table, cloneTable) {{
  const origThs = table.querySelectorAll('thead th');
  const cloneThs = cloneTable.querySelectorAll('thead th');
  origThs.forEach((th, i) => {{
    if (cloneThs[i]) {{
      const w = th.getBoundingClientRect().width + 'px';
      cloneThs[i].style.width = w;
      cloneThs[i].style.minWidth = w;
      cloneThs[i].style.maxWidth = w;
    }}
  }});
}}
function toggleNote() {{
  const h = document.getElementById('noteHeader');
  const b = document.querySelector('.note-body');
  if (!h || !b) return;
  const collapsed = h.classList.toggle('collapsed');
  b.classList.toggle('collapsed', collapsed);
}}
function toggleNoteById(h) {{
  var b = document.getElementById(h.getAttribute('data-notebody'));
  if (!b) return;
  var collapsed = h.classList.toggle('collapsed');
  b.classList.toggle('collapsed', collapsed);
}}
function roIdx(order, major, region) {{ var lst = (order || {{}})[major] || []; var i = lst.indexOf(region); return i < 0 ? 9999 : i; }}
function cmpRegionOrd(order, major, a, b) {{ var d = roIdx(order, major, a) - roIdx(order, major, b); return d !== 0 ? d : (a < b ? -1 : a > b ? 1 : 0); }}
function applyNote() {{
  const b = document.querySelector('.note-body');
  if (!b) return;
  if (payload.type === 'labor') {{ b.innerHTML = payload.noteHtml || ''; }}
  else if (formalNoteHtml) {{ b.innerHTML = formalNoteHtml; }}
}}
let genCurrentAgg = null;
function renderGenRegionPanel() {{
  const A = genCurrentAgg;
  const grid = document.getElementById('rpGrid');
  if (!grid) return;
  if (!A || !A.total) {{ grid.innerHTML = '<div class="rd-empty">该时间范围无数据</div>'; return; }}
  const regMap = {{}};
  (A.detail || []).forEach(r => {{ if (!regMap[r.major]) regMap[r.major] = new Set(); regMap[r.major].add(r.region); }});
  const order = ['美洲区','欧洲区','亚太区','FBU HRBP Dept.'];
  const roPanel = (typeof formalAttPayload !== 'undefined' && formalAttPayload.regionOrder) || {{}};
  let html = '<div class="rd-header">FBU 交付前台 <small>全球大区总览</small></div>';
  html += '<div class="rd-body">';
  order.forEach(major => {{
    const regs = Array.from(regMap[major] || []).sort(function(a,b){{ return cmpRegionOrd(roPanel, major, a, b); }});
    html += `<div class="rd-col">`;
    html += `<div class="rd-col-header"><div class="rd-col-title" data-major="${{attrEsc(major)}}" onclick="goGenMajor(this)">${{esc(major)}}</div><div class="rd-col-tag">大区</div></div>`;
    html += `<div class="rd-list">`;
    if (regs.length) {{
      regs.forEach(r => {{ html += `<div class="rd-region"><div class="rd-region-title" data-major="${{attrEsc(major)}}" data-region="${{attrEsc(r)}}" onclick="goGenRegion(this)">${{esc(r)}}</div></div>`; }});
    }} else {{
      html += `<div class="rd-empty">无区域数据</div>`;
    }}
    html += `</div></div>`;
  }});
  html += '</div>';
  grid.innerHTML = html;
}}
function goGenMajor(el) {{
  const major = el.dataset.major;
  const row = document.querySelector(`#genMajorBody tr.att-major[data-major="${{cssEsc(major)}}"]`);
  if (row) {{ row.scrollIntoView({{ behavior:'smooth', block:'center' }}); row.style.background = '#dbeafe'; setTimeout(() => row.style.background = '', 1200); }}
  closeGenRegionDropdown();
}}
function goGenRegion(el) {{
  const major = el.dataset.major;
  const region = el.dataset.region;
  const row = document.querySelector(`#genDetailBody tr.att-region[data-major="${{cssEsc(major)}}"][data-region="${{cssEsc(region)}}"]`);
  if (row) {{ row.scrollIntoView({{ behavior:'smooth', block:'center' }}); row.style.background = '#dbeafe'; setTimeout(() => row.style.background = '', 1200); }}
  closeGenRegionDropdown();
}}
function closeGenDropdown() {{ const d = document.getElementById('genDropdown'); if (d) d.classList.add('hidden'); }}
function closeGenRegionDropdown() {{ const d = document.getElementById('regionDropdown'); if (d) d.classList.add('hidden'); }}
function toggleGenRegionShared() {{
  var dd = document.getElementById('regionDropdown');
  if (!dd) return;
  if (!dd.classList.contains('hidden')) {{ dd.classList.add('hidden'); return; }}
  renderGenRegionPanel();
  dd.classList.remove('hidden');
}}

function setGenMajorStateT(major, collapsed) {{
  const row = document.querySelector(`#genTopBody tr.major-row-gt[data-major="${{cssEsc(major)}}"]`);
  if (!row) return;
  row.dataset.expanded = collapsed ? 'false' : 'true';
  updateIcon(row);
  document.querySelectorAll(`#genTopBody tr.region-row-gt[data-major="${{cssEsc(major)}}"]`).forEach(r => {{
    r.classList.toggle('hidden', collapsed);
    if (collapsed) setGenRegionStateT(major, r.dataset.region, true);
    else setGenRegionStateT(major, r.dataset.region, r.dataset.expanded === 'false');
  }});
}}
function setGenRegionStateT(major, region, collapsed) {{
  const row = document.querySelector(`#genTopBody tr.region-row-gt[data-major="${{cssEsc(major)}}"][data-region="${{cssEsc(region)}}"]`);
  if (!row) return;
  row.dataset.expanded = collapsed ? 'false' : 'true';
  updateIcon(row);
  document.querySelectorAll(`#genTopBody tr.top-emp-row[data-major="${{cssEsc(major)}}"][data-region="${{cssEsc(region)}}"]`).forEach(w => w.classList.toggle('hidden', collapsed));
}}
function toggleGenMajorT(row) {{ setGenMajorStateT(row.dataset.major, row.dataset.expanded !== 'false'); }}
function toggleGenRegionT(row) {{ setGenRegionStateT(row.dataset.major, row.dataset.region, row.dataset.expanded !== 'false'); }}

function genCurMonth(){{
  if (genMode === 'month') return genSel || (genPayload && genPayload.months && genPayload.months.length ? genPayload.months[genPayload.months.length - 1] : '');
  if (genMode === 'week') return (genWeekSel || '').slice(0, 7);
  return (genDayStart || genSel || '').slice(0, 7);
}}
function renderGenTop10(P) {{
  const tb = document.getElementById('genTopBody');
  const head = document.getElementById('genTopHead');
  const cap = document.getElementById('genSecTopCap');
  const ymTop = genCurMonth();
  const topIdx = (P.topEmpIndexM && ymTop && P.topEmpIndexM[ymTop]) ? P.topEmpIndexM[ymTop] : (P.topEmpIndex || {{}});
  if (cap) cap.innerHTML = (P.topCaption || '五、各区 Top10 员工') + (ymTop ? '　<small style="font-weight:400;color:#2563eb">统计月份：' + monthLabel(ymTop) + '</small>' : '');
  if (!tb) return;
  if (!P.topEmpIndex && !P.topEmpIndexM) {{ tb.innerHTML = `<tr><td colspan="7" class="empty">暂无员工排名数据</td></tr>`; if (head) head.innerHTML = '<th>排名</th><th>姓名</th><th>工号</th><th>职位</th><th>主属仓</th><th>主属组</th><th>指标</th>'; return; }}
  const metricKey = P.topMetric || 'val';
  const metricLabel = P.topMetricLabel || '指标';
  if (head) head.innerHTML = '<th>排名</th><th>姓名</th><th>工号</th><th>职位</th><th>主属仓</th><th>主属组</th><th>' + esc(metricLabel) + '</th>';
  const order = P.majorOrder || [];
  const keys = Object.keys(topIdx).sort(function(a, b){{
    const [ma, ra] = a.split('|'); const [mb, rb] = b.split('|');
    const oa = order.indexOf(ma), ob = order.indexOf(mb);
    if (oa !== ob) return (oa < 0 ? 99 : oa) - (ob < 0 ? 99 : ob);
    return ra.localeCompare(rb);
  }});
  let html = '', curMajor = null, curRegion = null;
  keys.forEach(function(k){{
    const [major, region] = k.split('|');
    const emps = topIdx[k];
    if (!emps || !emps.length) return;
    if (major !== curMajor) {{ curMajor = major; curRegion = null; html += `<tr class="grp major-row-gt" data-major="${{attrEsc(major)}}" data-expanded="true" onclick="toggleGenMajorT(this)"><td colspan="7"><span class="fold-icon">▾</span> ${{esc(major)}}</td></tr>`; }}
    if (region !== curRegion) {{ curRegion = region; html += `<tr class="subgrp region-row-gt" data-major="${{attrEsc(major)}}" data-region="${{attrEsc(region)}}" data-expanded="true" onclick="toggleGenRegionT(this)"><td colspan="7"><span class="fold-icon">▾</span> ${{esc(region)}}（Top ${{emps.length}} 员工）</td></tr>`; }}
    emps.forEach(function(e, i){{
      html += `<tr class="top-emp-row" data-major="${{attrEsc(major)}}" data-region="${{attrEsc(region)}}"><td class="num">${{i+1}}</td><td>${{esc(e.name || '')}}</td><td>${{esc(e.gong || '')}}</td><td style="white-space:nowrap">${{esc(e.pos || '—')}}</td><td>${{esc(e.wh || '—')}}</td><td>${{esc(e.group || '—')}}</td><td class="num">${{fmt(e[metricKey] || 0)}}</td></tr>`;
    }});
  }});
  tb.innerHTML = html || `<tr><td colspan="7" class="empty">该时间范围无数据</td></tr>`;
}}

var genEmpIdx = {{}};
function buildGenEmpIndex() {{
  genEmpIdx = {{}};
  var idx = formalAttPayload.empIndex || {{}};
  Object.keys(idx).forEach(function(k) {{
    idx[k].forEach(function(e) {{
      var ym = e[e.length - 2], ymd = e[e.length - 1];
      var inRange;
      if (genMode === 'month') inRange = (ym === genSel);
      else if (genMode === 'week') inRange = (ymd >= genWeekSel && ymd <= addDaysStr(genWeekSel, 6));
      else inRange = (ymd >= (genDayStart || '') && ymd <= (genDayEnd || ''));
      if (!inRange) return;
      if (!genEmpIdx[k]) genEmpIdx[k] = [];
      genEmpIdx[k].push(e);
    }});
  }});
}}
function toggleGenEmp(row) {{
  var P = formalAttPayload;
  var k = row.dataset.major + '|' + row.dataset.region + '|' + row.dataset.wh + '|' + row.dataset.group;
  if (row.dataset.expanded === 'true') {{ collapseGenEmp(row); return; }}
  var emps = genEmpIdx[k] || [];
  var heads = P.empHeaders || [];
  var colspan = P.cols.length + 2;
  var html;
  if (emps.length) {{
    var thead = '<tr>' + heads.map(function(h) {{ return '<th>' + esc(h) + '</th>'; }}).join('') + '</tr>';
    var body = emps.map(function(e) {{
      return '<tr>' + e.slice(0, heads.length).map(function(v) {{ return '<td>' + esc(v == null ? '' : v) + '</td>'; }}).join('') + '</tr>';
    }}).join('');
    html = '<tr class="emp-subrow"><td colspan="' + colspan + '"><table class="emp-table"><thead>' + thead + '</thead><tbody>' + body + '</tbody></table></td></tr>';
  }} else {{
    html = '<tr class="emp-subrow"><td colspan="' + colspan + '" class="empty">该时间范围内该组无未及时确认记录</td></tr>';
  }}
  row.insertAdjacentHTML('afterend', html);
  row.dataset.expanded = 'true';
  var fi = row.querySelector('.fold-icon'); if (fi) fi.textContent = '▾';
  var ec = row.querySelector('.emp-count');
  if (ec) ec.textContent = emps.length ? '（点击收起，当前范围 ' + emps.length + ' 条）' : '（未及时确认 0 条，点击展开）';
}}
function collapseGenEmp(row) {{
  if (row.dataset.expanded !== 'true') return;
  var nxt = row.nextElementSibling;
  while (nxt && nxt.classList.contains('emp-subrow')) {{ var t = nxt; nxt = nxt.nextElementSibling; t.remove(); }}
  row.dataset.expanded = 'false';
  var fi = row.querySelector('.fold-icon'); if (fi) fi.textContent = '▸';
  var k = row.dataset.major + '|' + row.dataset.region + '|' + row.dataset.wh + '|' + row.dataset.group;
  var cnt = (genEmpIdx[k] || []).length;
  var ec = row.querySelector('.emp-count');
  if (ec) ec.textContent = '（未及时确认 ' + cnt + ' 条，点击展开）';
}}
function renderGen(P) {{
  var titleEl = document.getElementById('genTitle'); if (titleEl) titleEl.textContent = P.title || '';
  var subEl = document.getElementById('genSub'); if (subEl) subEl.textContent = P.subtitle || '';
  var nb = document.getElementById('genNoteBody'); if (nb) nb.innerHTML = P.noteHtml || '';
  var barLabel = '及时确认率图例';   // renderGen 仅用于正式工考勤确认及时率
  function genHead(first){{ var h = '<th>' + first + '</th>'; P.cols.forEach(function(c){{ h += '<th>' + c.label + '</th>'; }}); return h + '<th>' + barLabel + '</th>'; }}
  var ghm1 = document.getElementById('genMajorHead'); if (ghm1) ghm1.innerHTML = genHead('大区');
  var ghm2 = document.getElementById('genDetailHead'); if (ghm2) ghm2.innerHTML = genHead('区域（四级部门）');
  var ghm3 = document.getElementById('genWhHead'); if (ghm3) ghm3.innerHTML = genHead('仓（五级部门）');
  var ghm4 = document.getElementById('genGrpHead'); if (ghm4) ghm4.innerHTML = genHead('组（六级部门）');
  if (genMode === 'month') {{ if (!genSel) genSel = P.months[P.months.length - 1]; }}
  else if (genMode === 'week') {{ if (!genWeekSel) genWeekSel = (weeksOf(P.days)[weeksOf(P.days).length - 1] || [''])[0]; }}
  else {{ if (!genDayStart) genDayStart = (P.days && P.days.length) ? P.days[0] : ''; if (!genDayEnd) genDayEnd = (P.days && P.days.length) ? P.days[P.days.length - 1] : ''; }}
  var AD = P.days || [], ADATA = P.data || {};
  var aggKeys;
  if (genMode === 'month') {{
    aggKeys = ADATA[genSel] ? [genSel] : AD.filter(function(d){{ return d.slice(0,7) === genSel; }});
    if (!aggKeys.length) aggKeys = [genSel];
  }} else if (genMode === 'week') {{
    var w0 = genWeekSel, w1 = addDaysStr(genWeekSel, 6);
    aggKeys = AD.filter(function(d){{ return d >= w0 && d <= w1; }});
    if (!aggKeys.length) aggKeys = [w0];
  }} else {{
    var agd0 = genDayStart || (AD[0]||''), agd1 = genDayEnd || (AD[AD.length-1]||'');
    aggKeys = AD.filter(function(d){{ return d >= agd0 && d <= agd1; }});
    if (!aggKeys.length) aggKeys = [agd0];
  }}
  var A = aggRangeGen(aggKeys, P);
  genCurrentAgg = A;
  buildGenEmpIndex();
  renderGenRegionPanel();
  var t = A.total;
  var cards = '';
  P.cols.forEach(function(c){{ cards += genCard(c, t); }});
  document.getElementById('genCards').innerHTML = cards;
  var mo = P.majorOrder || [];
  var roG = P.regionOrder || {{}};
  function rOrdG(r){{ return roIdx(roG, r.major, r.region); }}
  function sMaj(a,b){{ var ia=mo.indexOf(a.name), ib=mo.indexOf(b.name); if(ia!==ib) return (ia<0?99:ia)-(ib<0?99:ib); return 0; }}
  function sMajReg(a,b){{ var ia=mo.indexOf(a.major), ib=mo.indexOf(b.major); if(ia!==ib) return (ia<0?99:ia)-(ib<0?99:ib); var d=rOrdG(a)-rOrdG(b); if(d!==0) return d; return a.region<b.region?-1:a.region>b.region?1:0; }}
  var majors = A.major.slice().sort(sMaj);
  var details = A.detail.slice().sort(sMajReg);
  var whs = A.warehouse.slice().sort(function(a,b){{ var d=sMajReg(a,b); if(d!==0) return d; if(a.wh!==b.wh) return a.wh<b.wh?-1:1; return 0; }});
  var grps = A.group.slice().sort(function(a,b){{ var d=sMajReg(a,b); if(d!==0) return d; if(a.wh!==b.wh) return a.wh<b.wh?-1:1; if(a.group!==b.group) return a.group<b.group?-1:1; return 0; }});
  var majVal = function(o){{ return (P.type==='formalAtt') ? (o.total||0) : (o.yqr||0); }};
  var NCOL = P.cols.length + 2;
  var h1='';
  majors.forEach(function(m){{
    h1 += '<tr class="att-major" data-major="'+attrEsc(m.name)+'"><td>'+esc(m.name)+'</td>'+genCells(m,t,P)+'</tr>';
  }});
  document.getElementById('genMajorBody').innerHTML = h1;
  var h2='';
  var curM2=null, curMObj2=null;
  details.forEach(function(r){{
    if(r.major!==curM2){{
      curM2=r.major;
      curMObj2=majors.find(function(x){{return x.name===curM2;}})||{{}};
      h2 += '<tr class="grp ghd-m expanded" data-major="'+attrEsc(curM2)+'"><td colspan="'+NCOL+'"><span class="fold-icon">▾</span> '+esc(curM2)+'（大区合计 '+fmt(majVal(curMObj2))+'）</td></tr>';
    }}
    h2 += '<tr class="att-region" data-major="'+attrEsc(r.major)+'" data-region="'+attrEsc(r.region)+'"><td class="indent">'+esc(r.region)+'</td>'+genCells(r,curMObj2,P)+'</tr>';
  }});
  document.getElementById('genDetailBody').innerHTML = h2;
  var h3='';
  var curM3=null, curR3=null, curMObj3=null, curRObj3=null;
  whs.forEach(function(w){{
    if(w.major!==curM3){{
      curM3=w.major; curR3=null; curRObj3=null;
      curMObj3=majors.find(function(x){{return x.name===curM3;}})||{{}};
      h3 += '<tr class="grp ghd-m expanded" data-major="'+attrEsc(curM3)+'"><td colspan="'+NCOL+'"><span class="fold-icon">▾</span> '+esc(curM3)+'（大区合计 '+fmt(majVal(curMObj3))+'）</td></tr>';
    }}
    if(w.region!==curR3){{
      curR3=w.region;
      curRObj3=details.find(function(x){{return x.major===w.major&&x.region===w.region;}})||{{}};
      h3 += '<tr class="subgrp ghd-r expanded" data-major="'+attrEsc(w.major)+'" data-region="'+attrEsc(w.region)+'"><td colspan="'+NCOL+'"><span class="fold-icon">▾</span> '+esc(w.region)+'（区域合计 '+fmt(majVal(curRObj3))+'）</td></tr>';
    }}
    h3 += '<tr class="att-wh" data-major="'+attrEsc(w.major)+'" data-region="'+attrEsc(w.region)+'" data-wh="'+attrEsc(w.wh)+'"><td class="indent2">'+esc(w.wh)+'</td>'+genCells(w,curRObj3,P)+'</tr>';
  }});
  var emptyMsg = '<tr><td colspan="'+NCOL+'" style="padding:14px;text-align:center;color:#94a3b8;font-size:13px">该时间范围无仓 / 组数据</td></tr>';
  document.getElementById('genWhBody').innerHTML = whs.length ? h3 : emptyMsg;
  var h4='';
  var curM4=null, curR4=null, curW4=null, curWObj4=null;
  grps.forEach(function(g){{
    if(g.major!==curM4){{
      curM4=g.major; curR4=null; curW4=null; curWObj4=null;
      var mm4=majors.find(function(x){{return x.name===curM4;}})||{{}};
      h4 += '<tr class="grp ghd-m expanded" data-major="'+attrEsc(curM4)+'"><td colspan="'+NCOL+'"><span class="fold-icon">▾</span> '+esc(curM4)+'（大区合计 '+fmt(majVal(mm4))+'）</td></tr>';
    }}
    if(g.region!==curR4){{
      curR4=g.region; curW4=null; curWObj4=null;
      var rr4=details.find(function(x){{return x.major===g.major&&x.region===g.region;}})||{{}};
      h4 += '<tr class="subgrp ghd-r expanded" data-major="'+attrEsc(g.major)+'" data-region="'+attrEsc(g.region)+'"><td colspan="'+NCOL+'"><span class="fold-icon">▾</span> '+esc(g.region)+'（区域合计 '+fmt(majVal(rr4))+'）</td></tr>';
    }}
    if(g.wh!==curW4){{
      curW4=g.wh;
      curWObj4=whs.find(function(x){{return x.major===g.major&&x.region===g.region&&x.wh===g.wh;}})||{{}};
      h4 += '<tr class="subgrp3 ghd-w expanded" data-major="'+attrEsc(g.major)+'" data-region="'+attrEsc(g.region)+'" data-wh="'+attrEsc(g.wh)+'"><td colspan="'+NCOL+'"><span class="fold-icon">▾</span> '+esc(g.wh)+'（仓合计 '+fmt(majVal(curWObj4))+'）</td></tr>';
    }}
    var ek4 = g.major + '|' + g.region + '|' + g.wh + '|' + g.group;
    var gCnt = (genEmpIdx[ek4] || []).length;
    var gBadge = gCnt ? ' <span class="emp-count">（未及时确认 ' + gCnt + ' 条，点击展开）</span>' : '';
    h4 += '<tr class="att-grp" data-major="'+attrEsc(g.major)+'" data-region="'+attrEsc(g.region)+'" data-wh="'+attrEsc(g.wh)+'" data-group="'+attrEsc(g.group)+'" data-expanded="false" onclick="toggleGenEmp(this)"><td class="indent3"><span class="fold-icon">▸</span> '+esc(g.group)+gBadge+'</td>'+genCells(g,curWObj4,P)+'</tr>';
  }});
  document.getElementById('genGrpBody').innerHTML = grps.length ? h4 : emptyMsg;
  var genRangeLabel = genMode==='month' ? monthLabel(genSel) : (genMode==='week' ? weekLabel(genWeekSel, addDaysStr(genWeekSel, 6)) : (dayLabel(genDayStart)+(genDayStart!==genDayEnd?' ~ '+dayLabel(genDayEnd):'')));
  var pk = document.getElementById('btnPicker'); if (pk) pk.textContent = genRangeLabel;
  syncModeBtns(genMode);
  renderGenTop10(P);
  updateActiveGenTab();
}}
function genRate(r, c){{ return c.pct ? (r[c.den] ? (r[c.num]/r[c.den]*100) : null) : (r[c.key]||0); }}
function genFmt(c, v){{ if(!c.pct) return fmt(v); if(v==null) return '—'; var dig=(c.label&&(c.label.indexOf('及时确认率')>=0||c.label.indexOf('补签率')>=0))?2:1; return v.toFixed(dig)+'%'; }}
function genCard(c, t){{ var v=genRate(t,c); return '<div class="card"><div class="v">'+genFmt(c,v)+'</div><div class="l">'+c.label+'</div></div>'; }}
function genCells(r, parentTotal, P){{
  var html='';
  P.cols.forEach(function(c){{ html += '<td class="num">'+genFmt(c, genRate(r,c))+'</td>'; }});
  var pct;
  if (P.type === 'formalAtt') {{
    pct = r.total ? ((r.total - r.untimely) / r.total * 100) : 0;
  }} else {{
    var barKey = P.cols[0].key;
    pct = (parentTotal && parentTotal[barKey]) ? (r[barKey]/parentTotal[barKey]*100) : 0;
  }}
  var barDigits=2; html += '<td><div class="bar"><div class="bar-fill" style="width:'+pct.toFixed(barDigits)+'%"></div></div><span class="bar-num">'+pct.toFixed(barDigits)+'%</span></td>';
  return html;
}}
function aggRangeGen(keys_arr, P){{
  var ADATA = P.data, keys = P.aggKeys;
  var maj={{}}, det={{}}, wh={{}}, grp={{}}, tot={{}};
  keys.forEach(function(k){{ tot[k]=0; }});
  (keys_arr||[]).forEach(function(d){{
    var day = ADATA[d]; if (!day) return;
    keys.forEach(function(k){{ tot[k] += (day.total[k]||0); }});
    day.major.forEach(function(r){{ var k=r.name; if(!maj[k]) maj[k]={name:k}; keys.forEach(function(kk){{ maj[k][kk]=(maj[k][kk]||0)+(r[kk]||0); }}); }});
    day.detail.forEach(function(r){{ var k=r.major+'|'+r.region; if(!det[k]) det[k]={major:r.major,region:r.region}; keys.forEach(function(kk){{ det[k][kk]=(det[k][kk]||0)+(r[kk]||0); }}); }});
    day.warehouse.forEach(function(r){{ var k=r.major+'|'+r.region+'|'+r.wh; if(!wh[k]) wh[k]={major:r.major,region:r.region,wh:r.wh}; keys.forEach(function(kk){{ wh[k][kk]=(wh[k][kk]||0)+(r[kk]||0); }}); }});
    day.group.forEach(function(r){{ var k=r.major+'|'+r.region+'|'+r.wh+'|'+r.group; if(!grp[k]) grp[k]={major:r.major,region:r.region,wh:r.wh,group:r.group}; keys.forEach(function(kk){{ grp[k][kk]=(grp[k][kk]||0)+(r[kk]||0); }}); }});
  }});
  return {{total:tot, major:Object.values(maj), detail:Object.values(det), warehouse:Object.values(wh), group:Object.values(grp)}};
}}
function genHid(sel, hide){{ document.querySelectorAll(sel).forEach(function(r){{ r.classList.toggle('hidden', hide); }}); }}
function genAnyHid(sel){{ var a=document.querySelectorAll(sel); for(var i=0;i<a.length;i++){{ if(a[i].classList.contains('hidden')) return true; }} return false; }}
function genHIcon(h, expand){{ h.classList.toggle('expanded', expand); var ic=h.querySelector('.fold-icon'); if(ic) ic.textContent = expand ? '▾' : '▸'; }}
document.getElementById('genDetailBody').addEventListener('click', function(e){{
  var h = e.target.closest('tr.ghd-m'); if(!h) return;
  var sel = 'tr.att-region[data-major="' + cssEsc(h.getAttribute('data-major')) + '"]';
  var expand = genAnyHid(sel); genHid(sel, !expand); genHIcon(h, expand);
}});
document.getElementById('genWhBody').addEventListener('click', function(e){{
  var hm = e.target.closest('tr.ghd-m');
  if (hm) {{
    var maj = cssEsc(hm.getAttribute('data-major'));
    var sR = 'tr.ghd-r[data-major="' + maj + '"]';
    var sW = 'tr.att-wh[data-major="' + maj + '"]';
    var expand = genAnyHid(sR) || genAnyHid(sW);
    genHid(sR, !expand); genHid(sW, !expand);
    if (expand) {{
      document.querySelectorAll(sR).forEach(function(rh) {{
        if (rh.dataset.expanded === 'false') genHid('tr.att-wh[data-major="' + maj + '"][data-region="' + cssEsc(rh.getAttribute('data-region')) + '"]', true);
      }});
    }}
    genHIcon(hm, expand);
    return;
  }}
  var hr = e.target.closest('tr.ghd-r');
  if (hr) {{
    var s = 'tr.att-wh[data-major="' + cssEsc(hr.getAttribute('data-major')) + '"][data-region="' + cssEsc(hr.getAttribute('data-region')) + '"]';
    var expand2 = genAnyHid(s); genHid(s, !expand2); genHIcon(hr, expand2);
  }}
}});
document.getElementById('genGrpBody').addEventListener('click', function(e){{
  var hm = e.target.closest('tr.ghd-m');
  if (hm) {{
    var maj = cssEsc(hm.getAttribute('data-major'));
    var sR = 'tr.ghd-r[data-major="' + maj + '"]';
    var sW = 'tr.ghd-w[data-major="' + maj + '"]';
    var sG = 'tr.att-grp[data-major="' + maj + '"]';
    var expand = genAnyHid(sR) || genAnyHid(sW) || genAnyHid(sG);
    genHid(sR, !expand); genHid(sW, !expand); genHid(sG, !expand);
    if (expand) {{
      document.querySelectorAll(sR).forEach(function(rh) {{
        if (rh.dataset.expanded === 'false') {{
          var rg = cssEsc(rh.getAttribute('data-region'));
          genHid('tr.ghd-w[data-major="' + maj + '"][data-region="' + rg + '"]', true);
          genHid('tr.att-grp[data-major="' + maj + '"][data-region="' + rg + '"]', true);
        }}
      }});
      document.querySelectorAll(sW).forEach(function(wh2) {{
        if (wh2.dataset.expanded === 'false') {{
          genHid('tr.att-grp[data-major="' + maj + '"][data-region="' + cssEsc(wh2.getAttribute('data-region')) + '"][data-wh="' + cssEsc(wh2.getAttribute('data-wh')) + '"]', true);
        }}
      }});
    }}
    genHIcon(hm, expand);
    return;
  }}
  var hr = e.target.closest('tr.ghd-r');
  if (hr) {{
    var maj2 = cssEsc(hr.getAttribute('data-major')), rg2 = cssEsc(hr.getAttribute('data-region'));
    var sW2 = 'tr.ghd-w[data-major="' + maj2 + '"][data-region="' + rg2 + '"]';
    var sG2 = 'tr.att-grp[data-major="' + maj2 + '"][data-region="' + rg2 + '"]';
    var expand2 = genAnyHid(sW2) || genAnyHid(sG2);
    genHid(sW2, !expand2); genHid(sG2, !expand2);
    if (expand2) {{
      document.querySelectorAll(sW2).forEach(function(wh3) {{
        if (wh3.dataset.expanded === 'false') {{
          genHid('tr.att-grp[data-major="' + maj2 + '"][data-region="' + rg2 + '"][data-wh="' + cssEsc(wh3.getAttribute('data-wh')) + '"]', true);
        }}
      }});
    }}
    genHIcon(hr, expand2);
    return;
  }}
  var hw = e.target.closest('tr.ghd-w');
  if (hw) {{
    var s = 'tr.att-grp[data-major="' + cssEsc(hw.getAttribute('data-major')) + '"][data-region="' + cssEsc(hw.getAttribute('data-region')) + '"][data-wh="' + cssEsc(hw.getAttribute('data-wh')) + '"]';
    var expand3 = genAnyHid(s); genHid(s, !expand3); genHIcon(hw, expand3);
  }}
}});
function setModeGen(m){{
  if (m !== 'month' && (!genPayload || !genPayload.days || !genPayload.days.length)){{ alert('该板块仅支持按月查看'); return; }}
  genMode = m;
  syncModeBtns(m);
  renderGen(genPayload);
}}
function stepGen(dir){{ if(genMode==='month'){{ var i=genPayload.months.indexOf(genSel); i=Math.min(genPayload.months.length-1, Math.max(0, i+dir)); genSel=genPayload.months[i]; }} else if(genMode==='week'){{ var wk=weeksOf(genPayload.days); var i=wk.findIndex(function(w){{return w[0]===genWeekSel;}}); if(i<0) genWeekSel=wk.length?wk[wk.length-1][0]:''; else {{ i=Math.min(wk.length-1, Math.max(0, i+dir)); genWeekSel=wk[i][0]; }} }} else {{ var i=genPayload.days.indexOf(genDayStart); i=Math.min(genPayload.days.length-1, Math.max(0, i+dir)); genDayStart=genPayload.days[i]; genDayEnd=genPayload.days[i]; }} renderGen(genPayload); }}
function toggleGenDropdownShared(){{
  e = arguments.length ? arguments[0] : undefined; if (e) e.stopPropagation();
  var dd = document.getElementById('dropdown'); if(!dd) return;
  if(!dd.classList.contains('hidden')){{ dd.classList.add('hidden'); return; }}
  dd.innerHTML='';
  if(genMode==='day'){{
    var ggen = {{}};
    genPayload.days.forEach(function(d){{ var m=d.slice(0,7); (ggen[m]=ggen[m]||[]).push(d); }});
    genPayload.months.slice().reverse().forEach(function(m){{
      if(!ggen[m]) return;
      var gh=document.createElement('div'); gh.className='group'; gh.textContent=monthLabel(m); dd.appendChild(gh);
      ggen[m].slice().reverse().forEach(function(d){{ dd.appendChild(ddItem(dayLabel(d), function(){{ genDayStart=d; genDayEnd=d; renderGen(genPayload); closeDropdown(); }}, {{active:(d===genDayStart), weekend:isWeekendD(d)}})); }});
    }});
  }} else if(genMode==='week'){{
    var wk=weeksOf(genPayload.days);
    var wg=document.createElement('div'); wg.className='group'; wg.textContent='按周'; dd.appendChild(wg);
    wk.slice().reverse().forEach(function(w){{ dd.appendChild(ddItem(weekLabel(w[0],w[1]), function(){{ genWeekSel=w[0]; renderGen(genPayload); closeDropdown(); }}, {{active:(w[0]===genWeekSel)}})); }});
  }} else {{
    var mg=document.createElement('div'); mg.className='group'; mg.textContent='按月'; dd.appendChild(mg);
    genPayload.months.slice().reverse().forEach(function(m){{ dd.appendChild(ddItem(monthLabel(m), function(){{ genSel=m; renderGen(genPayload); closeDropdown(); }}, {{active:(m===genSel)}})); }});
  }}
  dd.classList.remove('hidden');
  scrollDropdownToActive();
}}

let curWt='formal', curSec='att';
let genMode='month', genSel='', genDayStart='', genDayEnd='', genWeekSel='';
function showCell(wt, sec) {{
  curWt = wt; curSec = sec;
  var vf = document.getElementById('viewFormal');
  var va = document.getElementById('viewAttend');
  var vg = document.getElementById('viewGen');
  var showFormal = (sec === 'sign');
  var showAtt = (wt === 'labor' && sec === 'att');
  var showGen = (wt === 'formal' && sec === 'att');
  if (vf) vf.style.display = showFormal ? 'block' : 'none';
  if (va) va.style.display = showAtt ? 'block' : 'none';
  if (vg) vg.style.display = showGen ? 'block' : 'none';
  ['wtFormal','wtLabor'].forEach(function(id){{ var e=document.getElementById(id); if(e) e.classList.toggle('active', id===(wt==='formal'?'wtFormal':'wtLabor')); }});
  ['secAtt','secSign'].forEach(function(id){{ var e=document.getElementById(id); if(e) e.classList.toggle('active', id===('sec'+sec.charAt(0).toUpperCase()+sec.slice(1))); }});
  if (showFormal) {{
    payload = (wt === 'formal') ? formalPayload : laborPayload;
    months = payload.months; days = payload.days; data = payload.data;
    var sub = document.getElementById('hdrSub'); if (sub) sub.textContent = payload.subtitle || '';
    var rbtn = document.getElementById('btnRegion'); if (rbtn) rbtn.textContent = 'FBU交付前台';
    var cTotalL = document.getElementById('cTotalL');
    var cDoneL = document.getElementById('cDoneL');
    var cIngL = document.getElementById('cIngL');
    var secTopCap = document.getElementById('secTopCap');
    var h1t = document.getElementById('hdrTitle');
    var bd = document.getElementById('btnDay'), bw = document.getElementById('btnWeek');
    if (wt === 'formal') {{
      if (cTotalL) cTotalL.textContent = '考勤记录总数（人日）';
      if (cDoneL) cDoneL.textContent = '已补签数';
      if (cIngL) cIngL.textContent = '补签率';
      if (secTopCap) secTopCap.innerHTML = '五、各区补签 Top10 员工（按区域内员工已补签考勤天数排序）　<small style="font-weight:400;color:#64748b">点击大区/区域可展开或收起 Top 员工</small>';
      if (h1t) h1t.textContent = '正式工补签率（考勤为基）';
      if (bd) bd.style.display = 'none';
      if (bw) bw.style.display = 'none';
    }} else {{
      if (cTotalL) cTotalL.textContent = '考勤记录总数（人日）';
      if (cDoneL) cDoneL.textContent = '已补签数';
      if (cIngL) cIngL.textContent = '补签率';
      if (secTopCap) secTopCap.innerHTML = '五、各区补签 Top10 员工（按区域内员工已补签考勤天数排序，>3 天）　<small style="font-weight:400;color:#64748b">点击大区/区域可展开或收起 Top 员工</small>';
      if (h1t) h1t.textContent = '劳务工补签率（考勤为基）';
      if (bd) bd.style.display = 'none';
      if (bw) bw.style.display = 'none';
    }}
    if (payload.months && payload.months.length) selected = payload.months[payload.months.length - 1];
    setMode('month'); applyNote(); render(); setupStickyHeaders();
  }} else if (showAtt) {{
    // 考勤确认及时率（劳务工）：恢复 按天/按周 按钮（仅补签率视图隐藏）
    var bd3 = document.getElementById('btnDay'), bw3 = document.getElementById('btnWeek');
    if (bd3) bd3.style.display = '';
    if (bw3) bw3.style.display = '';
    renderAttend();
  }} else if (showGen) {{
    genPayload = (wt === 'formal' && sec === 'att') ? formalAttPayload : null;
    if (!genPayload) return;
    // 考勤确认及时率（正式工）：恢复 按天/按周 按钮（仅补签率视图隐藏）
    var bd2 = document.getElementById('btnDay'), bw2 = document.getElementById('btnWeek');
    if (bd2) bd2.style.display = '';
    if (bw2) bw2.style.display = '';
    if (!genPayload.days || !genPayload.days.length) {{ if (bd2) bd2.style.display = 'none'; if (bw2) bw2.style.display = 'none'; genMode = 'month'; }}
    var rbtn2 = document.getElementById('btnRegion'); if (rbtn2) rbtn2.textContent = 'FBU交付前台';
    renderGen(genPayload);
  }}
}}
showCell('formal', 'att');
function setupStickyHeaders() {{
  destroyStickyHeaders();
  ['tableMajor','tableDetail','tableWh','tableGrp','tableTop'].forEach(id => {{
    const table = document.getElementById(id);
    if (!table) return;
    const thead = table.querySelector('thead');
    if (!thead) return;
    const wrap = document.createElement('div');
    wrap.className = 'sticky-header-clone';
    const cloneTable = document.createElement('table');
    cloneTable.className = 'clone-table';
    cloneTable.innerHTML = '<thead>' + thead.innerHTML + '</thead>';
    wrap.appendChild(cloneTable);
    (document.documentElement || document.body).appendChild(wrap);
    stickyHeaderClones.push({{ table, wrap, cloneTable }});
  }});
  updateStickyHeaders();
}}
let stickyTicking = false;
function updateStickyHeaders() {{
  if (stickyTicking) return;
  stickyTicking = true;
  requestAnimationFrame(() => {{
    stickyTicking = false;
    stickyHeaderClones.forEach(({ table, wrap, cloneTable }) => {{
      const rect = table.getBoundingClientRect();
      const thead = table.querySelector('thead');
      const theadHeight = thead ? thead.offsetHeight : 0;
      if (rect.top < 0 && rect.bottom > theadHeight) {{
        syncCloneWidths(table, cloneTable);
        wrap.style.display = 'block';
        wrap.style.left = rect.left + 'px';
        wrap.style.width = rect.width + 'px';
      }} else {{
        wrap.style.display = 'none';
      }}
    }});
  }});
}}
window.addEventListener('scroll', updateStickyHeaders, {{ passive: true }});
document.addEventListener('scroll', updateStickyHeaders, {{ passive: true }});
window.addEventListener('resize', updateStickyHeaders);
setInterval(updateStickyHeaders, 80);

formalNoteHtml = (document.querySelector('.note-body') || {{}}).innerHTML || '';
setMode('month');
setupStickyHeaders();
</script>
</body></html>"""

html_template = html_template.replace('{{', '{').replace('}}', '}')
html = html_template.replace('{json_data}', json_data).replace('{labor_json}', labor_json).replace('{weekdays}', json.dumps(WEEKDAYS)).replace('{formal_att_json}', formal_att_json)

# ===== 考勤确认及时性（劳务工）看板：独立 view-panel（普通花括号，不走模板 {{ }} 转换）=====
attend_block = """
<div class="view-panel" id="viewAttend" style="display:none">
<div class="header">
<h1>考勤确认及时率（劳务工）</h1>
<div class="sub" id="attendSub"></div>
</div>
<div class="section-tabs" id="attendSectionTabs">
  <button data-target="attSecMajor" class="active">大区汇总</button>
  <button data-target="attSecDetail">区域明细</button>
  <button data-target="attSecWh">仓明细</button>
  <button data-target="attSecGrp">组明细</button>
  <button data-target="attSecTop">Top10 员工</button>
</div>
<div class="cards" id="attendCards"></div>
<div class="section" id="attSecMajor">
  <div class="section-caption">一、大区（三级部门）汇总</div>
  <div class="table-wrapper"><table id="tableAttMajor"><thead><tr><th>大区</th><th>考勤总数</th><th>已确认数</th><th>未确认数</th><th>及时确认率</th><th>及时确认率图例</th></tr></thead><tbody id="attMajorBody"></tbody></table></div>
</div>
<div class="section" id="attSecDetail">
  <div class="section-caption">二、大区 × 区域（三级部门 × 四级部门）明细</div>
  <div class="table-wrapper"><table id="tableAttDetail"><thead><tr><th>区域（四级部门）</th><th>考勤总数</th><th>已确认数</th><th>未确认数</th><th>及时确认率</th><th>及时确认率图例</th></tr></thead><tbody id="attDetailBody"></tbody></table></div>
</div>
<div class="section" id="attSecWh">
  <div class="section-caption">三、大区 × 区域 × 仓（三级部门 × 四级部门 × 五级部门）明细</div>
  <div class="table-wrapper"><table id="tableAttWh"><thead><tr><th>仓（五级部门）</th><th>考勤总数</th><th>已确认数</th><th>未确认数</th><th>及时确认率</th><th>及时确认率图例</th></tr></thead><tbody id="attWhBody"></tbody></table></div>
</div>
<div class="section" id="attSecGrp">
  <div class="section-caption">四、大区 × 区域 × 仓 × 组（三级部门 × 四级部门 × 五级部门 × 六级部门）明细　<small style="font-weight:400;color:#64748b">点击组可展开员工明细</small></div>
  <div class="table-wrapper"><table id="tableAttGrp"><thead><tr><th>大区 / 区域 / 仓 / 组</th><th>考勤总数</th><th>已确认数</th><th>未确认数</th><th>及时确认率</th><th>及时确认率图例</th></tr></thead><tbody id="attGrpBody"></tbody></table></div>
</div>
<div class="section" id="attSecTop">
  <div class="section-caption">五、各区未确认 Top10 员工（按区域，未确认数排序，按所选月份统计随日期筛选联动）</div>
  <div class="table-wrapper"><table id="tableAttTop"><thead><tr><th>排名</th><th>姓名</th><th>工号</th><th>工种</th><th>主属仓</th><th>主属组</th><th>未确认数</th></tr></thead><tbody id="attTopBody"></tbody></table></div>
</div>
<div class="note"><div class="note-header" data-notebody="attendNoteBody" onclick="toggleNoteById(this)"><div class="note-icon">i</div><div class="note-title">数据说明</div><div class="note-fold">▾</div></div><div class="note-body" id="attendNoteBody"></div></div>
</div>

<style>
#viewAttend .att-major{background:#f1f5f9;font-weight:700}
#viewAttend .att-region{cursor:default;background:#fafcff}
#viewAttend .att-region td:first-child{padding-left:30px}
#viewAttend .att-wh{cursor:default;background:#f6f9ff}
#viewAttend .att-grp{cursor:pointer;background:#fff}
#viewAttend .att-grp:hover{background:#f3f7ff}
#viewAttend .emp-subrow td:first-child{padding-left:0}
#viewAttend .labor-rate .bar-fill{background:#3b82f6}
</style>

<script>
const attendPayload = {attend_json};
const ATTEND_METRICS = attendPayload.metrics;
let attendMode = 'month';
let attendSel = attendPayload.months[attendPayload.months.length - 1];
let attendDayStart = '', attendDayEnd = '';
let attendWeekSel = '';
let attendRegionFilter = '';

function attRate(v){ return v == null ? '—' : v.toFixed(2) + '%'; }
function attRange(){
  var AD = attendPayload.days;
  if (attendMode === 'month'){
    var md = AD.filter(function(d){ return d.indexOf(attendSel + '-') === 0; });
    if (md.length) return [md[0], md[md.length - 1]];
    return [attendSel + '-01', attendSel + '-31'];
  } else if (attendMode === 'week'){
    return [attendWeekSel, addDaysStr(attendWeekSel, 6)];
  }
  return [attendDayStart || AD[0], attendDayEnd || AD[AD.length - 1]];
}
function aggRangeAttend(start, end){
  var AD = attendPayload.days, ADATA = attendPayload.data;
  var rangeDays = AD.filter(function(d){ return d >= start && d <= end; });
  if (!rangeDays.length) rangeDays = [start];
  var maj = {}, det = {}, wh = {}, grp = {};
  var tot = {}; ATTEND_METRICS.forEach(function(f){ tot[f] = 0; });
  rangeDays.forEach(function(d){
    var day = ADATA[d]; if (!day) return;
    ATTEND_METRICS.forEach(function(f){ tot[f] += (day.total[f] || 0); });
    day.major.forEach(function(r){ var k = r.name; if (!maj[k]) maj[k] = {name: k}; ATTEND_METRICS.forEach(function(f){ maj[k][f] = (maj[k][f] || 0) + (r[f] || 0); }); });
    day.detail.forEach(function(r){ var k = r.major + '|' + r.region; if (!det[k]) det[k] = {major: r.major, region: r.region}; ATTEND_METRICS.forEach(function(f){ det[k][f] = (det[k][f] || 0) + (r[f] || 0); }); });
    day.warehouse.forEach(function(r){ var k = r.major + '|' + r.region + '|' + r.wh; if (!wh[k]) wh[k] = {major: r.major, region: r.region, wh: r.wh}; ATTEND_METRICS.forEach(function(f){ wh[k][f] = (wh[k][f] || 0) + (r[f] || 0); }); });
    day.group.forEach(function(r){ var k = r.major + '|' + r.region + '|' + r.wh + '|' + r.group; if (!grp[k]) grp[k] = {major: r.major, region: r.region, wh: r.wh, group: r.group}; ATTEND_METRICS.forEach(function(f){ grp[k][f] = (grp[k][f] || 0) + (r[f] || 0); }); });
  });
  return {total: tot, major: Object.values(maj), detail: Object.values(det), warehouse: Object.values(wh), group: Object.values(grp)};
}
function addAttUnconfirmed(A){
  A.total.unconfirmed = (A.total.yqr || 0) - (A.total.sjqr || 0);
  ['major','detail','warehouse','group'].forEach(function(lvl){
    A[lvl].forEach(function(r){ r.unconfirmed = (r.yqr || 0) - (r.sjqr || 0); });
  });
  return A;
}
// 组行角标：未及时确认明细索引（随日期/月份筛选联动，行尾附 ym/ymd）
var attEmpIdx = {};
function buildAttEmpIndex() {
  attEmpIdx = {};
  var idx = attendPayload.empIndex || {};
  Object.keys(idx).forEach(function(k) {
    idx[k].forEach(function(e) {
      var ym = e[e.length - 2], ymd = e[e.length - 1];
      var inRange;
      if (attendMode === 'month') inRange = (ym === attendSel);
      else if (attendMode === 'week') inRange = (ymd >= attendWeekSel && ymd <= addDaysStr(attendWeekSel, 6));
      else inRange = (ymd >= (attendDayStart || '') && ymd <= (attendDayEnd || ''));
      if (!inRange) return;
      if (!attEmpIdx[k]) attEmpIdx[k] = [];
      attEmpIdx[k].push(e);
    });
  });
}
function attCells(r, parentTotal){
  if (!r) return '<td class="num">—</td><td class="num">—</td><td class="num">—</td><td class="num">—</td><td>—</td>';
  var total = r.yqr || 0, confirmed = r.sjqr || 0, unconfirmed = r.unconfirmed || 0;
  var rate = total ? (confirmed / total * 100) : null;
  var rateNum = rate == null ? 0 : rate;
  var bar = '<div class="bar"><div class="bar-fill" style="width:' + rateNum.toFixed(2) + '%"></div></div><span class="bar-num">' + rateNum.toFixed(2) + '%</span>';
  return '<td class="num">' + fmt(total) + '</td><td class="num">' + fmt(confirmed) + '</td><td class="num">' + fmt(unconfirmed) + '</td><td class="num">' + attRate(rate) + '</td><td>' + bar + '</td>';
}
function attCard(v, rate, label){
  var s = rate ? attRate(v) : fmt(v);
  return '<div class="card"><div class="v">' + s + '</div><div class="l">' + label + '</div></div>';
}
function renderAttend(){
  var P = attendPayload;
  if (typeof syncModeBtns === 'function') syncModeBtns(attendMode);
  var sub = document.getElementById('attendSub'); if (sub) sub.textContent = P.subtitle || '';
  var nb = document.getElementById('attendNoteBody'); if (nb) nb.innerHTML = P.noteHtml || '';
  if (typeof updateAttendRegionBtn === 'function') updateAttendRegionBtn();
  var rng = attRange();
  var A = addAttUnconfirmed(aggRangeAttend(rng[0], rng[1]));
  var t = A.total;
  // KPI cards
  document.getElementById('attendCards').innerHTML =
    attCard(t.yqr, false, '考勤总数') + attCard(t.sjqr, false, '已确认数') +
    attCard(t.unconfirmed, false, '未确认数') + attCard(t.yqr ? (t.sjqr / t.yqr * 100) : null, true, '及时确认率');
  // 区域过滤（支持仅按大区筛选：filter 不含 | 时视为大区级）
  var majOrder = P.majorOrder;
  var attFP = attendRegionFilter ? attendRegionFilter.split('|') : null;
  function filtMaj(m){ return !attFP || m === attFP[0]; }
  function filtReg(r){ return !attFP || (r.major === attFP[0] && (!attFP[1] || r.region === attFP[1])); }
  // 排序：大区按 majorOrder，区域按架构固定顺序（与补签率视图 REGION_ORDER 一致），同序按考勤总数降序
  var roA = P.regionOrder || {};
  function rOrdA(r){ var lst = roA[r.major]||[]; var i = lst.indexOf(r.region); return i<0?9999:i; }
  function cmpAttReg(a, b){ var d = rOrdA(a) - rOrdA(b); if (d !== 0) return d; return a.region < b.region ? -1 : a.region > b.region ? 1 : 0; }
  var majors = A.major.slice().sort(function(a, b){ var ia = majOrder.indexOf(a.name), ib = majOrder.indexOf(b.name); if (ia !== ib) return (ia < 0 ? 99 : ia) - (ib < 0 ? 99 : ib); return b.yqr - a.yqr; });
  var details = A.detail.filter(filtReg).sort(function(a, b){ var ia = majOrder.indexOf(a.major), ib = majOrder.indexOf(b.major); if (ia !== ib) return (ia < 0 ? 99 : ia) - (ib < 0 ? 99 : ib); var d = cmpAttReg(a, b); if (d !== 0) return d; return b.yqr - a.yqr; });
  var whs = A.warehouse.filter(filtReg).sort(function(a, b){ var d = cmpAttReg(a, b); if (d !== 0) return d; if (a.wh !== b.wh) return a.wh < b.wh ? -1 : 1; return b.yqr - a.yqr; });
  var grps = A.group.filter(filtReg).sort(function(a, b){ var d = cmpAttReg(a, b); if (d !== 0) return d; if (a.wh !== b.wh) return a.wh < b.wh ? -1 : 1; if (a.group !== b.group) return a.group < b.group ? -1 : 1; return b.yqr - a.yqr; });

  // 板块一：大区（平铺，与补签率一致）
  var h1 = '';
  majors.forEach(function(m){
    h1 += '<tr class="att-major" data-major="' + attrEsc(m.name) + '"><td>' + esc(m.name) + '</td>' + attCells(m, t) + '</tr>';
  });
  document.getElementById('attMajorBody').innerHTML = h1;

  // 板块二：区域（大区组头 + 区域子行，占大区比）
  var NCOL = 6;
  var h2 = '';
  var curM2 = null, curMObj2 = null;
  details.forEach(function(r){
    if (r.major !== curM2){
      curM2 = r.major;
      curMObj2 = majors.find(function(x){ return x.name === curM2; }) || {};
      h2 += '<tr class="grp ahd-m expanded" data-major="' + attrEsc(curM2) + '"><td colspan="' + NCOL + '"><span class="fold-icon">▾</span> ' + esc(curM2) + '（大区合计 ' + fmt(curMObj2.yqr || 0) + '）</td></tr>';
    }
    h2 += '<tr class="att-region" data-major="' + attrEsc(r.major) + '" data-region="' + attrEsc(r.region) + '"><td>' + esc(r.region) + '</td>' + attCells(r, curMObj2) + '</tr>';
  });
  document.getElementById('attDetailBody').innerHTML = h2;

  // 板块三：仓（大区组头 + 区域子组头 + 仓行，占区域比）
  var h3 = '';
  var curM3 = null, curR3 = null, curRObj3 = null;
  whs.forEach(function(w){
    if (w.major !== curM3){
      curM3 = w.major; curR3 = null; curRObj3 = null;
      var mm3 = majors.find(function(x){ return x.name === curM3; }) || {};
      h3 += '<tr class="grp ahd-m expanded" data-major="' + attrEsc(curM3) + '"><td colspan="' + NCOL + '"><span class="fold-icon">▾</span> ' + esc(curM3) + '（大区合计 ' + fmt(mm3.yqr || 0) + '）</td></tr>';
    }
    if (w.region !== curR3){
      curR3 = w.region;
      curRObj3 = details.find(function(x){ return x.major === w.major && x.region === w.region; }) || {};
      h3 += '<tr class="subgrp ahd-r expanded" data-major="' + attrEsc(w.major) + '" data-region="' + attrEsc(w.region) + '"><td colspan="' + NCOL + '"><span class="fold-icon">▾</span> ' + esc(w.region) + '（区域合计 ' + fmt(curRObj3.yqr || 0) + '）</td></tr>';
    }
    h3 += '<tr class="att-wh" data-major="' + attrEsc(w.major) + '" data-region="' + attrEsc(w.region) + '" data-wh="' + attrEsc(w.wh) + '"><td>' + esc(w.wh) + '</td>' + attCells(w, curRObj3) + '</tr>';
  });
  document.getElementById('attWhBody').innerHTML = h3;

  // 板块四：组（大区 + 区域 + 仓 组头 + 组行，占仓比；组行带未及时确认角标，可展开明细）
  var h4 = '';
  var curM4 = null, curR4 = null, curW4 = null, curWObj4 = null;
  buildAttEmpIndex();
  grps.forEach(function(g){
    if (g.major !== curM4){
      curM4 = g.major; curR4 = null; curW4 = null; curWObj4 = null;
      var mm4 = majors.find(function(x){ return x.name === curM4; }) || {};
      h4 += '<tr class="grp ahd-m expanded" data-major="' + attrEsc(curM4) + '"><td colspan="' + NCOL + '"><span class="fold-icon">▾</span> ' + esc(curM4) + '（大区合计 ' + fmt(mm4.yqr || 0) + '）</td></tr>';
    }
    if (g.region !== curR4){
      curR4 = g.region; curW4 = null; curWObj4 = null;
      var rr4 = details.find(function(x){ return x.major === g.major && x.region === g.region; }) || {};
      h4 += '<tr class="subgrp ahd-r expanded" data-major="' + attrEsc(g.major) + '" data-region="' + attrEsc(g.region) + '"><td colspan="' + NCOL + '"><span class="fold-icon">▾</span> ' + esc(g.region) + '（区域合计 ' + fmt(rr4.yqr || 0) + '）</td></tr>';
    }
    if (g.wh !== curW4){
      curW4 = g.wh;
      curWObj4 = whs.find(function(x){ return x.major === g.major && x.region === g.region && x.wh === g.wh; }) || {};
      h4 += '<tr class="subgrp3 ahd-w expanded" data-major="' + attrEsc(g.major) + '" data-region="' + attrEsc(g.region) + '" data-wh="' + attrEsc(g.wh) + '"><td colspan="' + NCOL + '"><span class="fold-icon">▾</span> ' + esc(g.wh) + '（仓合计 ' + fmt(curWObj4.yqr || 0) + '）</td></tr>';
    }
    var gk = g.major + '|' + g.region + '|' + g.wh + '|' + g.group;
    var eCnt = (attEmpIdx[gk] || []).length;
    var gBadge = eCnt ? ' <span class="emp-count">（未及时确认 ' + eCnt + ' 条，点击展开）</span>' : '';
    h4 += '<tr class="att-grp" data-major="' + attrEsc(g.major) + '" data-region="' + attrEsc(g.region) + '" data-wh="' + attrEsc(g.wh) + '" data-group="' + attrEsc(g.group) + '" data-expanded="false"><td>' + esc(g.group) + gBadge + '</td>' + attCells(g, curWObj4) + '</tr>';
  });
  document.getElementById('attGrpBody').innerHTML = h4;

  // 板块五：Top 员工（按所选月份统计，随日期筛选联动）
  var attYm = (attendMode === 'month') ? (attendSel || '') : ((attendMode === 'week') ? (attendWeekSel || '').slice(0, 7) : ((attendDayStart || attendSel || '').slice(0, 7)));
  var attTopIdx = (P.topEmpIndexM && attYm && P.topEmpIndexM[attYm]) ? P.topEmpIndexM[attYm] : (P.topEmpIndex || {});
  var h5 = '';
  majOrder.forEach(function(mj){
    var regs = details.filter(function(r){ return r.major === mj; }).map(function(r){ return r.region; });
    regs.forEach(function(rg){
      var arr = attTopIdx[mj + '|' + rg] || [];
      if (!arr.length) return;
      h5 += '<tr class="att-major"><td colspan="7">' + esc(mj) + ' / ' + esc(rg) + '（未确认 Top10' + (attYm ? ' · ' + monthLabel(attYm) : '') + '）</td></tr>';
      arr.forEach(function(e, i){
        h5 += '<tr class="top-emp-row"><td class="num">' + (i + 1) + '</td><td>' + esc(e.name) + '</td><td>' + esc(e.gong) + '</td><td>' + esc(e.zg || '—') + '</td><td>' + esc(e.wh) + '</td><td>' + esc(e.group) + '</td><td class="num">' + fmt(e.unc) + '</td></tr>';
      });
    });
  });
  document.getElementById('attTopBody').innerHTML = h5;
  updateAttendDateLabel();
}
// 组头折叠辅助（与补签率视图折叠交互一致）
function attHid(sel, hide){ document.querySelectorAll(sel).forEach(function(r){ r.classList.toggle('hidden', hide); }); }
function attAnyHid(sel){ var a=document.querySelectorAll(sel); for(var i=0;i<a.length;i++){ if(a[i].classList.contains('hidden')) return true; } return false; }
function attHIcon(h, expand){ h.classList.toggle('expanded', expand); var ic=h.querySelector('.fold-icon'); if(ic) ic.textContent = expand ? '▾' : '▸'; }
document.getElementById('attDetailBody').addEventListener('click', function(e){
  var h = e.target.closest('tr.ahd-m'); if (!h) return;
  var sel = 'tr.att-region[data-major="' + cssEsc(h.getAttribute('data-major')) + '"]';
  var expand = attAnyHid(sel); attHid(sel, !expand); attHIcon(h, expand);
});
document.getElementById('attWhBody').addEventListener('click', function(e){
  var hm = e.target.closest('tr.ahd-m');
  if (hm) {
    var maj = cssEsc(hm.getAttribute('data-major'));
    var sR = 'tr.ahd-r[data-major="' + maj + '"]';
    var sW = 'tr.att-wh[data-major="' + maj + '"]';
    var expand = attAnyHid(sR) || attAnyHid(sW);
    attHid(sR, !expand); attHid(sW, !expand);
    if (expand) {
      document.querySelectorAll(sR).forEach(function(rh) {
        if (rh.dataset.expanded === 'false') attHid('tr.att-wh[data-major="' + maj + '"][data-region="' + cssEsc(rh.getAttribute('data-region')) + '"]', true);
      });
    }
    attHIcon(hm, expand);
    return;
  }
  var hr = e.target.closest('tr.ahd-r');
  if (hr) {
    var s = 'tr.att-wh[data-major="' + cssEsc(hr.getAttribute('data-major')) + '"][data-region="' + cssEsc(hr.getAttribute('data-region')) + '"]';
    var expand2 = attAnyHid(s); attHid(s, !expand2); attHIcon(hr, expand2);
  }
});
document.getElementById('attGrpBody').addEventListener('click', function(e){
  var hm = e.target.closest('tr.ahd-m');
  if (hm) {
    var maj = cssEsc(hm.getAttribute('data-major'));
    var sR = 'tr.ahd-r[data-major="' + maj + '"]';
    var sW = 'tr.ahd-w[data-major="' + maj + '"]';
    var sG = 'tr.att-grp[data-major="' + maj + '"]';
    var expand = attAnyHid(sR) || attAnyHid(sW) || attAnyHid(sG);
    attHid(sR, !expand); attHid(sW, !expand); attHid(sG, !expand);
    if (expand) {
      document.querySelectorAll(sR).forEach(function(rh) {
        if (rh.dataset.expanded === 'false') {
          var rg = cssEsc(rh.getAttribute('data-region'));
          attHid('tr.ahd-w[data-major="' + maj + '"][data-region="' + rg + '"]', true);
          attHid('tr.att-grp[data-major="' + maj + '"][data-region="' + rg + '"]', true);
        }
      });
      document.querySelectorAll(sW).forEach(function(wh2) {
        if (wh2.dataset.expanded === 'false') {
          attHid('tr.att-grp[data-major="' + maj + '"][data-region="' + cssEsc(wh2.getAttribute('data-region')) + '"][data-wh="' + cssEsc(wh2.getAttribute('data-wh')) + '"]', true);
        }
      });
    }
    attHIcon(hm, expand);
    return;
  }
  var hr = e.target.closest('tr.ahd-r');
  if (hr) {
    var maj2 = cssEsc(hr.getAttribute('data-major')), rg2 = cssEsc(hr.getAttribute('data-region'));
    var sW2 = 'tr.ahd-w[data-major="' + maj2 + '"][data-region="' + rg2 + '"]';
    var sG2 = 'tr.att-grp[data-major="' + maj2 + '"][data-region="' + rg2 + '"]';
    var expand2 = attAnyHid(sW2) || attAnyHid(sG2);
    attHid(sW2, !expand2); attHid(sG2, !expand2);
    if (expand2) {
      document.querySelectorAll(sW2).forEach(function(wh3) {
        if (wh3.dataset.expanded === 'false') {
          attHid('tr.att-grp[data-major="' + maj2 + '"][data-region="' + rg2 + '"][data-wh="' + cssEsc(wh3.getAttribute('data-wh')) + '"]', true);
        }
      });
    }
    attHIcon(hr, expand2);
    return;
  }
  var hw = e.target.closest('tr.ahd-w');
  if (hw) {
    var s = 'tr.att-grp[data-major="' + cssEsc(hw.getAttribute('data-major')) + '"][data-region="' + cssEsc(hw.getAttribute('data-region')) + '"][data-wh="' + cssEsc(hw.getAttribute('data-wh')) + '"]';
    var expand3 = attAnyHid(s); attHid(s, !expand3); attHIcon(hw, expand3);
    return;
  }
  var tr = e.target.closest('tr.att-grp'); if (!tr) return;
  toggleAttendEmp(tr);
});
function cssEsc(s){ return (s || '').replace(/"/g, '\\"'); }
function toggleAttendEmp(row){
  var P = attendPayload;
  var maj = row.getAttribute('data-major'), reg = row.getAttribute('data-region'), w = row.getAttribute('data-wh'), g = row.getAttribute('data-group');
  var k = maj + '|' + reg + '|' + w + '|' + g;
  if (row.dataset.expanded === 'true'){ collapseAttendEmp(row); return; }
  var emps = attEmpIdx[k] || [];
  var heads = P.empHeaders || [];
  var html;
  if (emps.length) {
    var thead = '<tr>' + heads.map(function(h){ return '<th>' + esc(h) + '</th>'; }).join('') + '</tr>';
    var body = emps.map(function(e){ return '<tr>' + e.slice(0, heads.length).map(function(v){ return '<td>' + esc(v == null ? '' : v) + '</td>'; }).join('') + '</tr>'; }).join('');
    html = '<tr class="emp-subrow"><td colspan="7"><table class="emp-table"><thead>' + thead + '</thead><tbody>' + body + '</tbody></table></td></tr>';
  } else {
    html = '<tr class="emp-subrow"><td colspan="7" class="empty">该时间范围内该组无未及时确认记录</td></tr>';
  }
  row.insertAdjacentHTML('afterend', html);
  row.dataset.expanded = 'true';
  var ec = row.querySelector('.emp-count');
  if (ec) ec.textContent = emps.length ? '（点击收起，当前范围 ' + emps.length + ' 条）' : '（未及时确认 0 条，点击展开）';
}
function collapseAttendEmp(row){
  var nxt = row.nextElementSibling;
  while (nxt && nxt.classList.contains('emp-subrow')){ var t = nxt; nxt = nxt.nextElementSibling; t.remove(); }
  row.dataset.expanded = 'false';
  var gk = row.getAttribute('data-major') + '|' + row.getAttribute('data-region') + '|' + row.getAttribute('data-wh') + '|' + row.getAttribute('data-group');
  var cnt = (attEmpIdx[gk] || []).length;
  var ec = row.querySelector('.emp-count'); if (ec) ec.textContent = cnt ? '（未及时确认 ' + cnt + ' 条，点击展开）' : '';
}
// 日期控制
function setModeAttend(m){
  attendMode = m;
  if (typeof syncModeBtns === 'function') syncModeBtns(m);
  if (m === 'week' && !attendWeekSel){ var wk = weeksOf(attendPayload.days); attendWeekSel = wk.length ? wk[wk.length - 1][0] : ''; }
  if (m === 'day' && !attendDayStart){ attendDayStart = attendDayEnd = attendPayload.days[attendPayload.days.length - 1] || ''; }
  renderAttend();
}
function stepAttend(dir){
  var AD = attendPayload.days;
  if (attendMode === 'month'){
    var i = attendPayload.months.indexOf(attendSel);
    i = Math.min(attendPayload.months.length - 1, Math.max(0, i + dir));
    attendSel = attendPayload.months[i];
  } else if (attendMode === 'week'){
    var wk = weeksOf(AD);
    var j = wk.findIndex(function(w){ return w[0] === attendWeekSel; });
    if (j < 0) attendWeekSel = wk.length ? wk[wk.length - 1][0] : '';
    else { j = Math.min(wk.length - 1, Math.max(0, j + dir)); attendWeekSel = wk[j][0]; }
  } else {
    var j = AD.indexOf(attendDayStart || AD[0]);
    j = Math.min(AD.length - 1, Math.max(0, j + dir));
    attendDayStart = attendDayEnd = AD[j];
  }
  renderAttend();
}
function updateAttendDateLabel(){
  var el = document.getElementById('attDateLabel'); if (el) el.textContent = '';
  var pk = document.getElementById('btnPicker'); if (!pk) return;
  var AD = attendPayload.days;
  var lbl;
  if (attendMode === 'month'){ lbl = monthLabel(attendSel); }
  else if (attendMode === 'week'){ lbl = weekLabel(attendWeekSel, addDaysStr(attendWeekSel, 6)); }
  else { lbl = dayLabel(attendDayStart || AD[0], true) + (attendDayStart !== attendDayEnd ? ' ~ ' + dayLabel(attendDayEnd, true) : ''); }
  pk.textContent = lbl;
}
function ddHide(id){ var e = document.getElementById(id); if (e) e.classList.add('hidden'); }
// 用 DOM 构建下拉项并绑定事件，避免内联 onclick 的引号转义问题
function ddItem(label, fn, opts){
  opts = opts || {};
  var el = document.createElement('div');
  el.className = 'item' + (opts.active ? ' active' : '') + (opts.weekend ? ' weekend' : '');
  el.textContent = label;
  if (opts.scroll) el.dataset.scroll = '1';
  el.addEventListener('click', fn);
  return el;
}
function isWeekendD(d){ try { var w = parseDate(d).getDay(); return w === 0 || w === 6; } catch(e){ return false; } }
function toggleAttendDropdownShared(e){
  if (e) e.stopPropagation();
  var dd = document.getElementById('dropdown');
  if (!dd) return;
  if (!dd.classList.contains('hidden')){ dd.classList.add('hidden'); return; }
  var AD = attendPayload.days;
  dd.innerHTML = '';
  if (attendMode === 'month'){
    var amg = document.createElement('div'); amg.className = 'group'; amg.textContent = '按月'; dd.appendChild(amg);
    attendPayload.months.slice().reverse().forEach(function(m){ dd.appendChild(ddItem(monthLabel(m), function(){ attendSel = m; setModeAttend('month'); ddHide('dropdown'); }, {active:(m === attendSel)})); });
  } else if (attendMode === 'week'){
    var wk = weeksOf(AD);
    var awg = document.createElement('div'); awg.className = 'group'; awg.textContent = '按周'; dd.appendChild(awg);
    if (!wk.length) dd.appendChild(ddItem('（无数据）', function(){ ddHide('dropdown'); }));
    wk.slice().reverse().forEach(function(w){ dd.appendChild(ddItem(weekLabel(w[0], w[1]), function(){ attendWeekSel = w[0]; setModeAttend('week'); ddHide('dropdown'); }, {active:(w[0] === attendWeekSel)})); });
  } else {
    var agen = {};
    AD.forEach(function(d){ var m = d.slice(0,7); (agen[m] = agen[m] || []).push(d); });
    attendPayload.months.slice().reverse().forEach(function(m){
      if (!agen[m]) return;
      var adg = document.createElement('div'); adg.className = 'group'; adg.textContent = monthLabel(m); dd.appendChild(adg);
      agen[m].slice().reverse().forEach(function(d){ dd.appendChild(ddItem(dayLabel(d, true), function(){ attendDayStart = attendDayEnd = d; setModeAttend('day'); ddHide('dropdown'); }, {active:(d === attendDayStart), weekend:isWeekendD(d)})); });
    });
  }
  dd.classList.remove('hidden');
  scrollDropdownToActive();
}
function toggleAttendRegionDropdown(e){
  if (e) e.stopPropagation();
  var dd = document.getElementById('regionDropdown');
  if (!dd) return;
  if (!dd.classList.contains('hidden')){ dd.classList.add('hidden'); return; }
  var grid = document.getElementById('rpGrid'); if (!grid) return;
  // 与补签率视图同款网格式区域面板：大区列 + 区域项（点击后筛选劳务工表格）
  var regMap = {};
  attendPayload.days.forEach(function(d){
    var day = attendPayload.data[d]; if (!day) return;
    (day.detail || []).forEach(function(r){
      if (!regMap[r.major]) regMap[r.major] = {};
      regMap[r.major][r.region] = true;
    });
  });
  var order = ['美洲区','欧洲区','亚太区'];
  var roD = attendPayload.regionOrder || {};
  var html = '<div class="rd-header">FBU 交付前台 <small>全球大区总览</small></div><div class="rd-body">';
  order.forEach(function(major){
    var regs = Object.keys(regMap[major] || {}).sort(function(a, b){ var d = roIdx(roD, major, a) - roIdx(roD, major, b); return d !== 0 ? d : (a < b ? -1 : a > b ? 1 : 0); });
    html += '<div class="rd-col">';
    html += '<div class="rd-col-header"><div class="rd-col-title" data-major="'+attrEsc(major)+'" onclick="pickAttMajor(this)">'+esc(major)+'</div><div class="rd-col-tag">大区</div></div>';
    html += '<div class="rd-list">';
    if (regs.length){
      regs.forEach(function(r){
        html += '<div class="rd-region"><div class="rd-region-title" data-major="'+attrEsc(major)+'" data-region="'+attrEsc(r)+'" onclick="pickAttRegion(this)">'+esc(r)+'</div></div>';
      });
    } else {
      html += '<div class="rd-empty">无区域数据</div>';
    }
    html += '</div></div>';
  });
  html += '</div>';
  grid.innerHTML = html;
  dd.classList.remove('hidden');
}
function pickAttMajor(el){
  attendRegionFilter = el.dataset.major;
  renderAttend();
  ddHide('regionDropdown'); ddHide('dropdown');
}
function pickAttRegion(el){
  attendRegionFilter = el.dataset.major + '|' + el.dataset.region;
  renderAttend();
  ddHide('regionDropdown'); ddHide('dropdown');
}
function updateAttendRegionBtn(){
  var btn = document.getElementById('btnRegion'); if (!btn) return;
  if (!attendRegionFilter){ btn.textContent = 'FBU交付前台'; return; }
  var p = attendRegionFilter.split('|');
  btn.textContent = p[1] ? p[1] : p[0];
}
// 下拉容器内点击不冒泡（由主脚本的共享控件绑定负责，这里无需重复绑定）
// 板块导航
var attendSectionTabs = document.getElementById('attendSectionTabs');
var attendTabBtns = attendSectionTabs ? Array.from(attendSectionTabs.querySelectorAll('button')) : [];
var attendSectionIds = ['attSecMajor','attSecDetail','attSecWh','attSecGrp','attSecTop'];
attendSectionTabs.addEventListener('click', function(e){
  var b = e.target.closest('button'); if (!b) return;
  var id = b.dataset.target;
  var el = document.getElementById(id); if (el) el.scrollIntoView({behavior:'smooth', block:'start'});
  attendTabBtns.forEach(function(x){ x.classList.toggle('active', x === b); });
});
renderAttend();
</script>
</div>
"""
attend_block = attend_block.replace('{attend_json}', attend_json)
html = html.replace('</body>', attend_block + '\n</body>')

with open(OUT_HTML, 'w', encoding='utf-8') as fh:
    fh.write(html)
print("HTML 已生成:", OUT_HTML)
print("月份:", months)
print("日期数:", len(days))
