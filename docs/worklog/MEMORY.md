# 补签/考勤报表项目长期记忆（精简版 2026-11-19）

## 基础
- 主产物：单体 HTML `补签流程_补签统计.html`（约 11.7MB）。payload：`formalAttPayload`（正式工，有日块+月块）、`attendPayload`（劳务工，仅日块，前端聚合成月）、`formalPayload`/`laborPayload`（补签率）。
- 部署：`_deploy3.py`（妙搭 app_17cg3t4mvjm；自动触发 `_github_sync.py` 同步公开仓库 lanruoming463-cloud/fbu-buqian-attendance-report）。每次改动须更新 `COMMIT_MSG`（当前 **V25.38** 已部署，release 7717126429435104529，GitHub 039c598）。
- 主体报表数据范围 2026-06/07/10；8-9月仅在独立 T+1 看板。**T+1 日块已注入至 2026-12-07**（V25.38，正式/劳务末尾均 12-07；LA19 专用并入至 12-04）。12月按天/按月累计：正式 14344/515/96.41%、劳务 34529/1154/96.66%。V25.31 后正式工月块 untimely 2097/timely 58524（休假豁免 82 条 + zt0023278 三天白名单）。
- T+1 增量通用脚本模式：`_inject_1209.py`（多日循环 + LA19 并入 + 12月月榜增量 + 全量零改动校验，`--write` 才写 `_injected_*.html`）；验证脚本 `_verify_1209.py`（playwright 按天/按月卡片 + 下拉分组）。⚠️下拉分组验证必须在 day 模式下调用 `toggleGenDropdownShared`/`toggleAttendDropdownShared`，month 模式只有「按月」一组。LA19 当日 unc=0 时仓库/组节点按压缩规则移除（输出 `LA19 node: []` 属正常）。
- **补签率看板 months 已扩至 06~11**（V25.32）：正式 11 月 60868/2737=4.5%、劳务 11 月 234478/44907=19.2%（考勤为基口径）。注入脚本 `_inject_buqian11.py`（复用 `_inject_buqian10` 函数但 exec 截断主流程；⚠️LA19 专用 T+1 文件须 pandas 读取，openpyxl read_only 会漏读 13385 行；11 月列名「姓名」非「员工名称」）。看板补签率与推送卡片补签率**已统一为考勤为基**（V25.33：`_push_rate_card.buqian_region` 改从 formalPayload/laborPayload 11月 detail 按区域聚合，字段 `已完成`/`total`，正式 HRBP 部并入对应区域，显示 1 位小数）；卡片 Top10 榜单仍是补签单数（另一指标）。旧口径（补签流程为基=已完成单数÷应补签单数，澳洲 84.38%/46.61%）已废弃。
- 体积红线：`att_excel` 不得进 HTML payload（曾致 54MB），gen 脚本已在追加 Excel 后 pop。

## 口径机制（ surgically 修改已发布 HTML，勿全量重跑 gen）
### 正式工剔除/白名单（语义严格区分）
1. `FORMAL_ATT_DATE_WHITELIST`：异常改正常/计及时，**保留 total**，abnormal−1/untimely−1/normal+1，empIndex 删行。当前含原1+法国19+西班牙3+意大利3+11月手动若干+zt0022754/11-13、zt0023345/11-16（gen 8 条/_inject_1025 33 条口径，持续累加）；2026-12-02 新增 zt0018866/11-21、zt0023140/11-21、zt0019128/11-20（已入库修正）、zt0022434/11-30（数据未入库，仅规则待生效）。
2. `FORMAL_ATT_EXCLUDE_DATES`：整条从分母剔除（total/normal/abnormal/untimely 全减）。含 zt0021853/11-13、11-16、11-20、11-23；Jie REN zt0022107 11-04/05/06/09/10。
3. `FORMAL_ATT_LEAVE_FROM`：离职生效日起整条剔除，日期 `>=` 生效日。含 zt0023023→2026-11-16。
4. `FORMAL_ATT_EXCLUDE_EMPS`（全期，zt0022056）/ `FORMAL_ATT_EXCLUDE_OCT`（zt0021903）/ `FORMAL_ATT_WH_EXCL`（加拿大区3仓 11-01~11-08 按仓白名单）。
5. `FORMAL_ATT_WH_DATE_EXCLUDE`（按(五级部门=仓,日期)整条剔除，分子分母全减）：含 ('巴黎2号仓','2026-11-24')。用户 2026-11-26 指定，仅当天。注入 11-24 时自动生效。
6. `FORMAL_ATT_WH_RANGE_WHITELIST`（按(仓,日期区间)白名单，异常改正常/及时保留total）：含 ('温哥华2号仓',11-23~25)、('温哥华3号仓',11-23~25)。用户 2026-11-30 指定，真源 `_inject_1025`/`gen`（含 `_github_repo` 副本）均已固化。修正已发布 HTML 时：delta 由源文件 raw vs 白名单逐行比较推导（实际 8 abnormal、1 untimely；仅 11-25 命中），warehouse/group 节点 untimely 归零后按压缩规则移除、detail/major 保留置零；empIndex/Top 只按 **untimely 实际减少** 的人扣（abnormal 但 timely 的人不能误扣 Top）。
- 捷克自动豁免仅限 `region in ('捷克区','捷克区HRBP部')` 且异常备注=`缺少首打卡和末打卡`；**用户明确：其他区域不适用**。
- 7. `FORMAL_LEAVE_EXEMPT`（**直接上级休假豁免**，用户 2026-12-03 确认口径）：上级休假**≤24h 且员工考勤日期在休假区间内**→按**白名单**（异常也改正常：abnormal−1/untimely−1/normal+1/total 不变，empIndex 删行）。命中清单固化在 `_leave_exempt_rules.json`（82 条/51 人，来自 `休假流程-11月.xlsx` 已完成 + `花名册 - 11月.xlsx` 的 `直接上级工号` 映射 ∩ 正式工不及时明细）。真源 `_inject_1025`/`gen`/`_github_repo` 均已加载。修正脚本 `_fix_leave_exempt.py`。⚠️Top 全期榜按各工号命中天数扣（4 人共 15 条）；**历史月榜 topEmpIndexM 只扣命中所属月**，06/07/10 榜不受 11 月豁免影响。
- （旧口径「上级当天休假豁免」仅10月、扣 untimely 不改 total，已被上面 V25.29 白名单口径取代。）

### 劳务工
- `LABOR_ATT_EXCLUDE_DATES`：整条剔除分母（6 对法国区，2026-10）。
- `LABOR_ATT_DATE_WHITELIST`：保留 yqr、sjqr=yqr、unconfirmed=0、移出未确认名单。含 SAV056776/11-10、FR091592/11-09（KANTE Aboubakari 法国区巴黎7号仓交运组）。
- `LABOR_ATT_REGION_DATE_WHITELIST`（按(区域,日期)批量白名单，读源时 qr 强制=已确认）：含 ('法国区','2026-11-10')。用户 2026-11-24 要整区全天豁免，逐工号写不现实故用区域级。修正已发布 HTML 时须改**日块汇总 sjqr=yqr**（δ=该区 group 节点 unconfirmed 之和），detail(区域级)保留置零、warehouse/group 移除（真源只保留 unconfirmed>0）。
- ⚠️empIndex 各组 cap=50、**empCount 是全期真计数**：样本明细行数≠真实未确认数（如法国区11-10 样本176 vs 汇总198）。白名单改 sjqr 按汇总 δ，empIndex 只删存在的样本行，**empCount 不动**。
- `LABOR_ATT_WH_GROUP_EXCLUDE`（按(仓,组,月)整条剔除，分子分母+全部指标都减）：含 ('杜塞尔多夫20号仓','GOFO组','2026-11')。⚠️此口径与白名单相反：用户 2026-11-19 最终明确 GOFO 组 11 月全月"分子分母都剔除"，故 11-16 原5人白名单已作废改为整条剔除。Top 全局榜须按各人当月贡献扣减（DE079490 全局ldk 7→6，10月月榜6不动）。
- ⚠️致命坑：`attendPayload` 含 6/7/8/9 月共 61 个历史日块，**任何全量重建都会误删**。只能外科手术式修正：保历史日块/empIndex 不动，仅替换受影响日块、增量注入新日、按 delta 调 Top。
- LA19（洛杉矶19号仓）夜班：专用文件 `exclude_la19=False`，其他文件 `True`；并非全确认，按实际 yqr−sjqr 处理。专用文件须 `read_only=False`。典型：11-28/29 专用文件全确认，11-30 专用文件有 3 条未确认 / ldk 2（2026-12-03 并入）。

## ⚠️T+1 注入必须同时维护 months（V25.34 教训）
- **跨新月份注入日块时必须往 `formalAttPayload.months`/`attendPayload.months` 追加该月**，否则按天/按月下拉无该月分组（前端 renderPicker/toggleGenDropdownShared/toggleAttendDropdownShared 三处均遍历 months 渲染）。同时补建 `topEmpIndexM['该月']`（正式工 untimely min_val=3；劳务工 unc/ldk）。12 月已补：`_fix_dec_months.py`（脚本含对账+全 key 零改动校验，可作后续月份模板）。按月模式聚合安全：renderGen 有 `ADATA[genSel] ? [genSel] : AD.filter(...)` 兜底、attRange 按 days 前缀过滤，考勤 payload 无 12 月月块也正确。补签率 payload months 不含 12 月（补签流程源未提供）。
- playwright 验证：python playwright 1.65.2 + 本机 Chrome `executable_path`（ms-playwright 无 chromium headless）；`.card` 选择器会抓到隐藏视图卡片，须限定容器。

## 补签率（考勤为基）
- 分母=考勤记录数，分子=补签完成且非客观原因。仅按月（days=[]，隐藏日/周）；图例宽度=补签率。
- 劳务工剔除：入职当天/初次报道、西班牙区+其他、日本区+提前打卡、备注客观因素。6/7/8 月旧口径（仅按修改原因）。
- ⚠️补签率板块严禁 gen 全量重跑（会抹掉 T+1 日块）；用 `_inject_buqian10.py` 并 `_norm_block` 比对保护 6-9 月块，右→左 reverse 替换两个 const。

## 11月各区考勤确认率达成情况报表（独立 HTML）
- 生成链：`_gen_att_rate_report.py`（读主报表 payload）→ `_append_extra_sections.py`（串岗/加班模块）→ `_append_buqian_section.py`（补签模块）。⚠️重跑第1个会覆盖后两个模块，须依次重跑追加脚本。
- **V25.30（2026-12-03 用户确认）：整体确认及时率=方案B 模块率算术平均**（正式考勤+劳务考勤+劳务串岗+正式串岗+加班，各区域实际参与模块平均）。全球 **91.04%**；大区：美洲 95.57%、欧洲 89.07%、亚太 97.14%。KPI 卡「整体确认及时率（含串岗/加班）」。
- 正式工 96.54%、劳务 91.53%（这两项 KPI 不变）。
- 串岗/加班口径：劳务按派遣区域、正式按四级部门（「欧洲区交付管理部」21条归**欧洲区**杂项行，用户指定）、加班按划分区域（欧洲/亚太/HRBP Dept.，HRBP 按划分区域并入欧洲各区）。**⚠️美洲区不计加班（用户 2026-12-03 重申）：三级=美洲区 2190 条排除，HRBP 划分区域=美洲的 17 条（新泽西15/休斯顿2）一并剔除，美洲各区域加班模块为空、卡片/表单不展示加班行。加班修正后 7855/6065=77.21%**。数据 `_att_rate_extra_data.py` 的 `REGION_ROWS`；判定逻辑 deadline=业务日+2、LA19+1、周末顺延、admin 强制及时。
- ⚠️`major_of()` 须先判同名杂项行 `if r in ('欧洲区','美洲区','亚太区'): return r`，否则275条欧洲杂项错归美洲。
- ⚠️按模块名聚合时 mods_for 必须返回 (名,及时,总量) 三元组，zip index 对位在缺模块区域会错位。
- 补签模块：正式工 54.32%（3158/5814）、劳务工 96.05%（149462/155610）；数据 `_att_rate_buqian_data.py`。劳务区域按工号前缀推断。
- 口径对比稿 `_gen_att_rate_compare.py`（A加权 92.19%/B平均 91.03%/C现口径 94.03%），已选 B 落地（美洲加班剔除后）。
- 🔧 `c3` 图表 JS 曾多一个 `}` 致全图表不渲染；改动后须 `node --check` 内联脚本验证。

## 异常表每日机制
- `_scrape_exception_table.py` + `_apply_exceptions.py`（幂等，退出码 0=需部署/2=跳过），每日 09:30 自动化 id ca859c49。仓库级条目（无工号仅仓库+日期）=整仓当天所有人计及时，从日块 warehouse 取 `we`。

## 11月确认及时率表单 + 未及时明细名单（2026-12-03 新增）
- 表单 `11月各区确认及时率表单.xlsx`（`_gen_rate_form.py`）：区域27行+大区小计+全球；⚠️用户列「正式工加班」须映射 mods_for 的「加班」模块，漏映射会全「-」且整体平均少一模块。
- 明细名单 `11月未及时确认明细名单.xlsx`（`_gen_late_detail.py`）：5 sheet 从原始源重算，**全部对账一致**（正式2100✓/劳务19839✓/劳务串岗142✓/正式串岗45✓/加班1790✓美洲剔除后）。
- ⚠️**名单不能从 payload empIndex 取**（cap=50 截断：正式1961<2100、劳务5689<19839），必须源重算+叠加 `att_exceptions.json`（EXCLUDE 40+CONFIRM 21+整仓级2 → 2163-63=2100 精确对账）。后续月度名单复用此脚本改月份即可。
- 加班重算只统计三级∈{欧洲区,亚太区,FBU HRBP Dept.}（7855 行，美洲划分区域剔除），deadline_of 不带 LA19 参数。
- 推送卡片示例 `_push_rate_card.py`（月度确认及时率版）：--region "欧洲区|英国区" --dry-run 预览；正式推送待用户确认样式后接入 _push_generator 群发。

## 关键教训
- 全量重跑 gen 会丢 T+1 日块，重跑后必须补齐其后所有注入文件；全量重跑后须手动 cp `_injected_*.html` 覆盖主 HTML。
- 修正脚本须校验：月块=日块和、`timely==total−untimely`、6/7/8/9/10 月零改动、empIndex 无残留。
- 历史详细日志见 `docs/devlog/` 与各日 `*.md`。
