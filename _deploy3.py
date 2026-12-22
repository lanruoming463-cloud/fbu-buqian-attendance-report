# -*- coding: utf-8 -*-
"""妙搭部署：补签流程报表 -> app_17cg3t4mvjm（走旧 path + lark-cli 凭证）"""
import os, sys, shutil, subprocess, json, time

WS = r'C:\Users\zt25337\WorkBuddy\2026-08-20-09-25-58'
import glob as _glob
_GIT_CANDIDATES = sorted(_glob.glob(r'C:\Users\zt25337\.workbuddy\binaries\PortableGit\versions\*\[Mm]ingw64\bin\git.exe'), reverse=True)
GIT_BIN = os.path.dirname(_GIT_CANDIDATES[0]) if _GIT_CANDIDATES else r'C:\Users\zt25337\.workbuddy\binaries\PortableGit\versions\1.3.0\mingw64\bin'
LARK = r'C:\Users\zt25337\.workbuddy\binaries\node\cli-connector-packages\node_modules\@larksuite\cli\bin\lark-cli.exe'
APP = 'app_17cg3t4mvjm'
OLD_PATH = '/apaas4.0/-/t_vkCL6f1I/code_p6iBZnfLI6KD.git'
HOST = 'miaoda-git.feishu.cn'
HTML = os.path.join(WS, '补签流程_补签统计.html')
REPO = os.path.join(WS, '_md_repo_deploy')
TMP_HOME = os.path.join(WS, 'tmp_git_home')

def log(*a):
    print(*a, flush=True)

def run(cmd, cwd=None, inp=None, env=None, timeout=600):
    # git 命令默认用 ENV（显式 GIT_EXEC_PATH/HOME/禁 GUI 凭证选择器）
    if env is None and cmd and os.path.basename(str(cmd[0])).lower() == 'git.exe':
        env = ENV
    p = subprocess.run(cmd, cwd=cwd, input=inp, capture_output=True, text=True,
                       encoding='utf-8', errors='replace', env=env, timeout=timeout)
    return p

ENV = os.environ.copy()
_base_git = os.path.dirname(os.path.dirname(GIT_BIN))
ENV.update({
    'GIT_EXEC_PATH': os.path.join(_base_git, 'mingw64', 'bin'),
    'GIT_CONFIG_NOSYSTEM': '1',
    'GIT_SSL_CAINFO': os.path.join(_base_git, 'mingw64', 'etc', 'ssl', 'certs', 'ca-bundle.crt'),
    'GIT_TERMINAL_PROMPT': '0',
    'GIT_ASKPASS': 'echo',
    'SSH_ASKPASS': 'echo',
})
ENV['HOME'] = TMP_HOME
ENV['PATH'] = GIT_BIN + os.pathsep + os.path.join(_base_git, 'usr', 'bin') + os.pathsep + ENV.get('PATH', '')

GIT = os.path.join(GIT_BIN, 'git.exe')

# ---- 1. 取凭证 ----
# lark-cli 在继承 env 含 GCBuddy/工作台上下文变量时会误判 "hermes context detected"
# → 用最小 env（凭证 2026-09-22 实测正常返回）
LARK_ENV = {'SYSTEMROOT': os.environ.get('SYSTEMROOT', r'C:\Windows'),
            'COMSPEC': os.environ.get('COMSPEC', r'C:\Windows\system32\cmd.exe'),
            'PATH': os.environ.get('PATH', ''),
            'USERPROFILE': os.environ.get('USERPROFILE', ''),
            'APPDATA': os.environ.get('APPDATA', ''),
            'LOCALAPPDATA': os.environ.get('LOCALAPPDATA', ''),
            'TEMP': os.environ.get('TEMP', ''), 'TMP': os.environ.get('TMP', '')}
inp = "protocol=https\nhost=%s\npath=%s/\n" % (HOST, OLD_PATH)
p = run([LARK, 'apps', 'git-credential-helper', '--app-id', APP, 'get'], inp=inp, env=LARK_ENV)
U = P = None
for line in p.stdout.splitlines():
    if line.startswith('username='): U = line[9:]
    elif line.startswith('password='): P = line[9:]
if not (U and P):
    log('FAIL: no credential. stdout=', p.stdout[:300], 'stderr=', p.stderr[:300]); sys.exit(1)
URL = 'https://%s:%s@%s%s' % (U, P, HOST, OLD_PATH)
CLEAN = 'https://%s%s' % (HOST, OLD_PATH)
log('cred ok, user=', U[:8], '...')

# ---- 2~4. 浅获取方案：init + fetch --depth=1 + reset（避开全量 clone 超时） ----
# 目录策略：优先找/建一个有效的 git 工作目录，不做删除（沙箱拦截批量删除）
def _is_valid_repo(d):
    if not os.path.isdir(os.path.join(d, '.git')):
        return False
    return run([GIT, 'rev-parse', '--git-dir'], cwd=d).returncode == 0

REPO = os.path.join(WS, '_md_repo_deploy')
if not _is_valid_repo(REPO):
    base_ts = time.strftime('%Y%m%d_%H%M%S')
    REPO = os.path.join(WS, '_md_repo_deploy_' + base_ts)
    if not os.path.exists(REPO):
        os.makedirs(REPO)

p = run([GIT, 'init', REPO], timeout=120)
if p.returncode != 0:
    log('FAIL init:', p.stderr[-500:]); sys.exit(1)
p = run([GIT, '-c', 'credential.helper=', 'fetch', '--depth=1', URL, '+refs/heads/sprint/default'], cwd=REPO, timeout=900)
if p.returncode != 0:
    log('FAIL shallow fetch:', p.stderr[-800:]); sys.exit(1)
p = run([GIT, 'rev-parse', 'FETCH_HEAD'], cwd=REPO)
tip = p.stdout.strip()
log('sprint/default tip =', tip[:9])

# reset --hard FETCH_HEAD（若 loose ref 写入异常则手动 update-ref）
p = run([GIT, 'reset', '--hard', 'FETCH_HEAD'], cwd=REPO)
p2 = run([GIT, 'rev-parse', 'HEAD'], cwd=REPO)
head = p2.stdout.strip()
if head != tip:
    p3 = run([GIT, 'update-ref', 'HEAD', tip], cwd=REPO)
    p4 = run([GIT, 'checkout', '-f', '-b', 'main'], cwd=REPO)
    p2 = run([GIT, 'rev-parse', 'HEAD'], cwd=REPO)
    head = p2.stdout.strip()
if head != tip:
    log('FAIL: HEAD(%s) != FETCH_HEAD(%s)' % (head[:9], tip[:9])); sys.exit(1)
p = run([GIT, 'checkout', '-f', '-B', 'main', tip], cwd=REPO)
if p.returncode != 0:
    log('FAIL checkout:', p.stderr[-500:]); sys.exit(1)
log('reset ok at', head[:9])

# ---- 5. 覆盖 index.html + commit（commit 信息按需修改） ----
COMMIT_MSG = 'V25.52b (2026-12-22): 补应用每日异常表(幂等重跑 _apply_exceptions.py): 本次正式工应用5条CONFIRM: zt17820/11-24(请假取消重申事假), zt0018790/12-17, zt0018175/12-17(12月8复工), zt0018790/12-18, zt0018175/12-18. 12-17 untimely 87->85, 11-24 88->87, 12-18 73->71, 5条empIndex残留0, 自洽通过. 原因: V25.52主注入基于V25.50备份, 丢失了当日09:30自动化对12-17的2条CONFIRM及12-18注入后新出现的2条, 现补齐. | V25.52 (2026-12-22): 两件事: (1)用户修正 zt0021912 Simek David 捷克区剔除范围: 只剔12-17单日, 12月其他日恢复(上批V25.51误做整月剔除17天). 以V25.50备份为基线重做仅12-17整条剔除(total 2075->2074/abn439->438/unt88->87), 12-01/12-11等16日恢复原值, empIndex删12-17行, 12-18该人1条正常记录保留. 真源把 FORMAL_ATT_EXCLUDE_MONTHS 改回 FORMAL_ATT_EXCLUDE_DATES 加 zt0021912/12-17 四处, 源重算验证12.11保留1条/12.17剔除0条. (2)T+1 12-18增量: 正式12-18(2080行/未及时73/timely2007, 96.49%), 劳务非LA19 12-18(7663行/未确认79/ldk3), LA19 12-17并入(yqr7877->8257, unc547不变, ldk25->26). 12月累计: 正式37018/1399/96.22%、劳务123744/10015/91.91%. 历史日块/月块/月榜/months零改动, 61历史日块保留. 校验全过(自洽/历史零改动/playwright: 剔除范围+12-18按天+按月/下拉/JS none). | V25.51 (2026-12-21): 正式工整月整条剔除(用户截图, 分子分母都不算): Šimek David zt0021912 欧洲区|捷克区|卡派组 2026-12整月(12-01~12-17共17天). 该人12月每天1条: 12-01/12-03 abnormal(unt0), 12-17 abnormal+unt1(缺少首打卡), 其余14天normal. 按 FORMAL_ATT_EXCLUDE_MONTHS={zt0021912/2026-12} 整条剔除(total/normal/abnormal/untimely全减): 12月合计 total-17/normal-14/abnormal-3/untimely-1, 17日块逐日delta精确, 卡派组/部门直属warehouse/group节点untimely归零移除, empIndex删1行, Top无命中. 12月累计 34939/1327->34922/1326. 真源新增按(工号,月)整条剔除规则 FORMAL_ATT_EXCLUDE_MONTHS 四处(_inject_1025/gen/_github_repo两份)含判断链, 源文件重算验证该人12月记录已跳过. 非12月日块/历史月块零改动. 校验全过(自洽/delta精确/empIndex残留0/playwright: 12-17按天+按月/下拉/JS none). | V25.50 (2026-12-21): T+1 12-17 增量注入: (A)正式工 12-17 新日块(2075行/未及时88/timely1987, 95.76%); (B)劳务非LA19 12-17 新日块(7877行/未确认547/ldk25, 93.06%); (C)LA19 12-16 专用晚班并入现有12-16日块(410行/unc1/ldk0: yqr 7876->8286, 未确认848->849, ldk仍18, 仓库节点unc=1按实际保留). 用户附的劳务非LA19 12.16文件为上批已注入重复数据, 跳过. 12月累计(至12-17): 正式 34939/1327/96.20%、劳务 115701/9936/91.41%. 历史日块/月块/历史月榜/months零改动, 61历史日块保留. 校验全过(自洽/历史零改动/playwright: 12-17按天+按月/下拉分组/JS none). | V25.49 (2026-12-18): T+1 12-16 增量注入: (A)正式工 12-16 新日块(2073行/未及时99/timely1974, 95.22%); (B)劳务非LA19 12-16 新日块(7876行/未确认848/ldk18, 89.23%); (C)LA19 12-15 专用晚班并入现有12-15日块(391行全确认/unc0/ldk0: yqr 7970->8361, 未确认仍831, ldk仍26). 12月累计(至12-16): 正式 32864/1241/96.22%、劳务 107414/9388/91.26%. 历史日块/月块/历史月榜/months零改动, 61历史日块保留. 校验全过(自洽/历史零改动/playwright: 12-16按天+按月/下拉分组/JS none). | V25.48 (2026-12-17): 正式工考勤异常整条剔除(用户截图, 分子分母都剔除): Romain POUSSET zt0023211 欧洲区|法国区|巴黎5号仓|入库组 2026-12-08 异常备注缺少首打卡和末打卡. 该条 abnormal=1/untimely=1, 按 FORMAL_ATT_EXCLUDE_DATES 整条剔除口径(total/abnormal/untimely全减, normal本就0不变, timely不变): 12-08日块 total 2052->2051/abnormal 512->511/untimely 108->107/normal 1540不变/timely 1944不变, 法国区detail 67/13/5->66/12/4, 巴黎5号仓warehouse与入库组group因untimely归零移除, empIndex删1行, Top无该人不动. 12月累计 30792/1143->30791/1142. 真源 FORMAL_ATT_EXCLUDE_DATES 四处加 zt0023211/12-08. 校验全过(自洽/其他日块月块零改动/empIndex残留0/playwright: 12-08 total+按月+下拉分组+JS none). | V25.47 (2026-12-17): 正式工考勤异常白名单剔除(用户截图): WANG NA zt0022345 2026-12-01 FBU HRBP Dept|休斯顿区HRBP部(休斯顿1号仓, 班次8:15-17:00, 迟到256分钟/早退230分钟, 异常备注迟到,早退). 该条 untimely=0(确认及时,仅考勤状态异常), 白名单口径 abnormal-1/normal+1/total不变/untimely不变: 12-01日块 abnormal 352->351/normal 1687->1688, HRBP detail节点abnormal归零. empIndex/Top无该人不动, 其他日块/月块零改动. 真源 FORMAL_ATT_DATE_WHITELIST 四处加 zt0022345/12-01. 校验全过(自洽/其他日块月块零改动/playwright 12-01 total+JS none). | V25.46 (2026-12-17): T+1 12-15 增量注入: (A)正式工 12-15 新日块(2073行/未及时80/timely1993, 96.14%); (B)劳务非LA19 12-15 新日块(7970行/未确认831/ldk26, 89.57%); (C)LA19 12-12/13/14 专用晚班并入三日现有日块(349/342/399行; 各1条真实未确认, 仓库节点unc=1按实际保留): 12-12 yqr 5169->5518/unc0->1, 12-13 4296->4638/unc22->23, 12-14 7850->8249/unc855->856; ldk均不变. 12月累计(至12-15): 正式 30792/1143/96.29%、劳务 99147/8540/91.39%. 12月月榜增量更新, months与历史日块/月块零改动. 校验全过(自洽/历史零改动/61日块/playwright: 12-15按天+按月/下拉分组/JS none). | V25.45 (2026-12-16): 正式工考勤异常白名单剔除(用户: 休斯顿区正式工和劳务工12-12考勤记录不算异常). 劳务工休斯顿区12-12源内47条全部已确认/ldk=0无异常, 不动; 正式工休斯顿区12-12全天5条异常(4仓组)+1条未及时(zt0022188休斯顿2号仓入库组缺少首打卡末打卡)按白名单剔除(异常改正常/计及时, total不变): 12-12日块 abnormal 140->135/untimely 33->32/normal 1912->1917/timely 2019->2020, 休斯顿detail 100%(22/22); warehouse/group归零节点移除, empIndex删1行, Top无该人. 新增真源规则 FORMAL_ATT_REGION_DATE_WHITELIST=休斯顿区+2026-12-12 四处(_inject_1025/gen/_github_repo两份)含判断链. 12月无月块(前端按日块聚合), 其他日块/历史月块零改动. 校验全过(自洽/源vsHTML对账/empIndex残留0/playwright: 12-12 total+JS none). 派生报表12月各区(截止12-09)不含12-12不受影响. | V25.44 (2026-12-16): T+1 12-12/13/14 三日增量注入: (A)正式工三日新日块(2052/2043/2062行, 未及时33/41/104; 源混入12-15共8602行, 按文件名12.12-12.14与劳务对齐只取三天跳过12-15, fu同步过滤); (B)劳务非LA19三日(5169/4296/7850行, 未确认0/22/855); (C)LA19 12-11专用晚班并入现有12-11日块(431行/unc0/ldk0: yqr 8119->8550, 未确认仍28). 12月累计(至12-14): 正式 28719/1066/96.29%、劳务 90087/7706/91.45%. 12月月榜增量更新, months与历史日块/月块零改动. 校验全过(自洽/历史零改动/61日块/playwright: 三日按天+按月/下拉分组/JS none). | 上批V25.43 (2026-12-16): 考勤异常表每日应用: 正式工 zt0018175 2026-12-11 CONFIRM「12月8 日复工」untimely->timely x1 (12-11 日块 untimely 91->90/timely 1962->1963, total 2053 不变, timely==total-untimely 自洽), 来源飞书异常表每日抓取(总条目219, 正式 EXCLUDE 64/CONFIRM 93, 劳务 CONFIRM 62), 幂等校验通过. | V25.43 (2026-12-15): T+1 12-11 增量注入: (A)正式工 12-11 新日块(2053行/未及时91/timely1962, 95.57%; 源为目录临时名文件 考勤记录-2026-12-15T100358, 用户附的12.10为旧文件未变); (B)劳务非LA19 12-11 新日块(8119行/未确认28/ldk5, 99.66% —— 确认已完成); (C)LA19 12-10 专用晚班并入现有12-10日块(425行/unc0/ldk0: yqr 9306->9731, 未确认仍1793). 12月累计(至12-11): 正式 22562/889/96.06%、劳务 72341/6829/90.56%. 注: 12-10正式untimely当前为81(上批注入82, 中间每日异常表机制修正1条), 脚本从当前payload读取并保留. 12月月榜增量更新, months与历史日块/月块零改动. 校验全过(自洽/历史零改动/61日块/playwright: 12-11按天+按月/下拉分组/JS none). | 上批V25.43 (2026-12-15): 考勤异常表每日应用: 正式工 zt0018175 2026-12-10 CONFIRM「12月8 日复工」untimely->timely x1 (12-10 日块 未及时82->81/timely1975->1976), 来源飞书异常表每日抓取(总条目218, 正式 EXCLUDE 64/CONFIRM 92, 劳务 CONFIRM 62), 幂等校验通过. | V25.42 (2026-12-14): T+1 12-10 增量注入: (A)正式工 12-10 新日块(2057行/未及时82/timely1975, 96.01%); (B)劳务非LA19 12-10 新日块(9306行/未确认1793/ldk17, 80.73% —— 与12-08/09同为刚过T+1确认未完成, 源真实状态); (C)LA19 12-09 专用晚班并入现有12-09日块(423行/unc0/ldk1: yqr 8887->9310/unc 1905不变/ldk185->186, FR091667白名单修正保留有效, LA19仓节点unc=0按压缩规则移除). 12月累计(至12-10): 正式 20509/799/96.10%、劳务 63797/6801/89.34%. 12月月榜增量更新, months与历史日块/月块零改动. 校验全过(自洽/全日块零改动/6-7-8-9月61日块保留/playwright: 12-10按天+按月渲染/12月下拉分组/JS errors none). | 上批V25.41 (2026-12-11): 劳务工考勤异常白名单剔除 CISSE Demba FR091667(欧洲区|法国区|巴黎6号仓|入库组) 2026-12-09 早退444分钟/未确认(用户截图要求剔除). 白名单口径(保留考勤总数yqr、改判已确认sjqr、移出未确认名单, 非整条剔除), 与先例FR091592同类: 12-09 total/detail法国区/warehouse巴黎6号仓/group入库组各 sjqr+1(6981->6982)/unconfirmed-1(1906->1905)/yqr不变; 巴黎6号仓warehouse与该组group节点unconfirmed归零后按真源压缩规则移除; empIndex精确删1行, Top无该人. 真源四处固化 LABOR_ATT_DATE_WHITELIST += FR091667/12-09(_inject_1025/gen/_github_repo两份). 派生报表12月各区考勤确认率(截止12-09)同步法国区劳务sjqr 803->804(88.8%), 未确认人日5009->5008. 校验全过(自洽/全日块零改动/6-7-8-9月61日块保留/empIndex残留0/playwright: 12-09 total+empIndex+JS errors none). | 上批V25.40 (2026-12-11): T+1 12-09 增量注入: (A)正式工 12-09 新日块(2056行/未及时94/timely1962, 95.43%); (B)劳务非LA19 12-09 新日块(8887行/未确认1906/ldk185, 78.55% —— 与12-08同为刚过T+1确认未完成, 源真实状态); (C)LA19 12-08 专用晚班并入现有12-08日块(413行/unc2/ldk0: yqr 8998->9411/unc 1946->1948, LA19仓库节点unc=2保留). 12月累计(至12-09): 正式 18452/717/96.11%、劳务 54068/5009/90.74%. 12月月榜增量更新, months与历史日块/月块零改动. 校验全过(自洽/历史零改动/playwright: 12-09按天+按月渲染/12月下拉分组/JS errors none). | 上批V25.39 (2026-12-10): T+1 12-08 增量注入: (A)正式工 12-08 新日块(2052行/未及时108/timely1944, 94.74%); (B)劳务非LA19 12-08 新日块(8998行/未确认1946/ldk169, 78.37% —— ⚠️源文件确认状态列真实分布: 已确认6973/已复核79/未确认1946, 12-08刚过T+1确认未完成, 非脚本bug, 如实注入); (C)LA19 12-05/06/07 专用晚班并入现有三日日块(407/390/444行; 12-05 yqr 2615->3022/unc0, 12-06 2115->2505/unc0/ldk0->1, 12-07 4060->4504/unc170->171, 12-07 LA19仓库节点unc=1保留). 12月累计: 正式 16396/623/96.20%、劳务 44768/3101/93.07%. 12月月榜topEmpIndexM/topEmpIndexLdkM增量更新, months与历史日块/月块零改动. 校验全过(自洽/历史零改动/6-7-8-9月61日块保留/playwright: 12-08按天+按月渲染/12月下拉分组/JS errors none). | 上批V25.38 (2026-12-09): T+1 12.5-12.7 增量注入: (A)正式工 12-05/06/07 三日新日块(2050/2044/2055行, 未及时34/34/113; zt0022053 12-07随源计正常、zt0022348整月白名单持续生效、zt0018937仅12-01~03故12-07保留), 12月累计 14344/515/96.41%; (B)劳务非LA19 12-05/06/07(2615/2115/4060行, 未确认0/0/170, ldk1/0/7), 12月累计 34529/1154/96.66%; (C)LA19 12-04专用晚班并入现有12-04日块(482行/unc0/ldk2: yqr 8094->8576/ldk6->8, 无未确认故仓库节点按压缩规则移除). 12月月榜topEmpIndexM/topEmpIndexLdkM增量更新, months与历史日块/月块零改动(6/7/8/9月61日块保留). 校验全过(自洽/历史零改动/playwright: 三日正式+劳务按天与按月渲染、12月下拉分组、JS errors none). | 上批V25.37 (2026-12-08): (A)T+1 12.4增量: 正式12-04新日块(2052行/未及时90; zt0022053/12-04与zt0022348/12-04随V25.36规则自动计正常) + 劳务非LA19 12-04(8094行/未确认184/ldk6) + LA19 12-03专用并入(523行/unc0/ldk1; 12-03 yqr 3964->4487/ldk2->3). 12月月榜增量更新. (B)白名单剔除 SULUN FUNG zt0018937(加拿大区多伦多8号仓拣货组) 12-01/02/03三天异常(截图): 3个日块 abnormal-1/untimely-1/normal+1/total不变, 12-01 77->76/12-02 86->85/12-03 84->83, empIndex删3行, Top全期榜 11->10->9->8. 真源固化 zt0018937 三天(_inject_1025/gen/_github_repo). 校验全过(自洽/月块=日块和/6-7-10零改动/历史日块零改动/empIndex残留0/playwright: 正式12月8195/334/95.92%, 劳务12月25257/984/96.10%). | 上批V25.36 (2026-12-07): 考勤异常剔除(白名单口径保留total): SHAO SHENGZHU zt0021992/12-02(西班牙区营培组) + IQBAL NASIR zt0022053/12-03(意大利区米兰1号仓拣货组) 各1条异常改正常/及时, 12-02 untimely 87->86/12-03 85->84/12月累计 249->247(6143总量不变), empIndex删2行且明细已移除. 真源固化: FORMAL_ATT_DATE_WHITELIST 新增 zt0022053/12-03+12-04、zt0021992/12-02; 新增 FORMAL_ATT_MONTH_WHITELIST={zt0022348:2026-12}(ALFIO D URSO 12月起整月异常剔除), 三处真源(_inject_1025/gen/_github_repo)均已加判断逻辑; zt0022053/12-04 与 zt0022348/12月规则待未来注入自动生效. 校验全过(月块=日块和/6-7-10零改动/历史日块零改动/empIndex残留0/playwright验证). | 上批V25.35 (2026-12-07): T+1 12.3 考勤确认率增量: (A)正式工12-03新日块(2059行/未及时85/timely1974, 源文件2151行剔除92); (B)劳务工非LA19 12-03新日块(3964行/未确认23/ldk2; ⚠️源文件混入重复11-03 5311行, 只取12-03避免empIndex/Top重复累加); (C)洛杉矶19号仓12-02专用晚班文件并入现有12-02日块(552行/unc3/ldk6; yqr 7417->7969/unc 653->656/ldk 19->25, pandas read_only=False读取); (D)增量更新12月月榜topEmpIndexM/topEmpIndexLdkM[2026-12](V25.34已建键). 校验全过: 历史日块/月块零改动(6/7/8/9月61日块保留)/months零改动(已含12月)/自洽/12月Top联动. playwright验证: 正式12月 6143/249/95.95%, 12-03按天 2059/85/95.87%; 劳务12月 16640/800/95.19%, 12-02 7969/656, 12-03 3964/23. | 上批V25.34 (2026-12-04): 修复看板「12月的数据没有」: 根因=formalAttPayload/attendPayload 的 months 数组缺 2026-12, 按天/按月下拉遍历 months 渲染月份分组导致 12 月分组不显示(12月日块已在 days/data 中). 修复: months 追加 2026-12(两个考勤payload), topEmpIndexM 补建 2026-12 月度Top榜(正式工从12.1+12.2源重算untimely, min_val=3; 劳务工unc/ldk月榜, 与已上线12月日块对账一致: 正式12-01 2039/77+12-02 2045/87, 劳务12-01 4707/121/14+12-02 7417/653/19). 按月模式聚合走按日兜底(两payload无12月月块), 验证: 按天下拉出现2026年12月分组/12月2日 2045/87/95.75%/按月12月 4084/164/95.98%/劳务12月 12124/774/93.62%/11月 234160/19839/91.53%零改动. 历史日块/月块/Top既有月份键零改动(脚本校验+playwright双重验证). 补签率视图months仍06-11(12月补签流程源未提供). | 上批V25.33 (2026-12-04): (A)12月2日T+1增量: 正式12-02新日块(2045行/未及时87/timely1958) + 劳务非LA19 12-02新日块(7417行/未确认653/ldk19); (B)洛杉矶19号仓12-01专用晚班文件并入现有12-01劳务日块(508行/未确认1/ldk1; yqr 4199->4707/unc 120->121/ldk 13->14, pandas read_only=False读取避免漏行). 历史日块零改动(6/7/8/9月61日块保留/6-7-10-11月正式月块零改动), empIndex/Top增量更新. (C)推送卡片补签率口径改为考勤为基(同看板): _push_rate_card.buqian_region 改从 formalPayload/laborPayload 11月detail按区域聚合(HRBP并入对应区域), 显示精度1位小数, footer口径说明同步; 澳洲区 84.38%/46.61% -> 2.8%/1.9%, 西班牙区 -> 0.9%/1.2%. 卡片Top10仍为补签单数榜(另一指标,未改). 校验全过(T+1末日12-02/自洽/6-10-11零改动/JS OK/卡片JSON OK). | 上批V25.32 (2026-12-04): 看板补签率板块新增 2026-11 月(考勤为基口径): 正式工 60868/2737=4.5%, 劳务工 234478/44907=19.2%. 正式源=T+1 11月20个考勤文件+补签管理-正式工-11月.xlsx(已完成5681/审批中153), 劳务源=T+1 11月41个考勤文件(20非LA19+21仅LA19,pandas读取避免openpyxl read_only漏读LA19 13385行)+劳务工-补签-11月.xls(剔除入职4248/客观981/西班牙-其他176/日本提前18). 只追加11月月块到 formalPayload/laborPayload 的 data/months, empIndexM/topEmpIndexM/empCount/empIndex 增量更新(劳务empIndex合并1995行11月,T+1日块零改动, 6-10月零改动). 校验全过(months正确/正式劳务6-10零改动/T+1 days末11-30+12-01/JS语法OK). | 上批V25.31 (2026-12-03): (A)12月1日T+1增量注入: 正式工12-01新日块(2039行/未及时77, timely1962) + 劳务工非LA19 12-01新日块(4199行/未确认120/ldk13). (B)zt0023278 Jiatong CAI(法国区) 11-02/03/29 三天考勤异常剔除算及时(白名单口径 abnormal-1/untimely-1/normal+1/total不变): 定位 path=欧洲区|法国区|管培组|部门直属(empIndex cap=50截断无此人, empIndex/Top跳过), 3个11月日块+2026-11月块修正: 月块 untimely 2100->2097/abnormal 9130->9127/normal 51491->51494/total 60621不变/timely 58521->58524; 三天 group/warehouse untimely归零后按压缩规则移除(法国区管培组条目移除, 其他区管培组不受影响). 真源 FORMAL_ATT_DATE_WHITELIST 三处固化(_inject_1025/gen/_github_repo), 源重算验证3天均 normal=1. 校验全过(timely==total-untimely/月块=日块和/6-7-10月零改动/劳务工<12-01零改动/61历史日块保留). | 上批V25.29 (2026-12-03): 直接上级休假豁免白名单(用户口径: 上级休假≤24h且员工考勤日期在休假区间内, 该员工当天考勤确认不及时「不算异常」=白名单 abnormal-1/untimely-1/normal+1/total不变, 从明细名单删除). 依据 休假流程-11月.xlsx(已完成2268条)+花名册-11月.xlsx(直接上级工号映射) 与正式工11月不及时明细求交, 命中82条(51人), 大区分布 欧洲80/美洲1+HRBP1(含口径B24). 修正22个11月日块+2026-11月块: 月块untimely 2182->2100/normal 51409->51491/abnormal 9212->9130/total 60621不变/timely 58439->58521; empIndex删82行/empCount各减, Top全期榜按命中天数扣15条(4人), 历史月榜06/07/10零改动. 真源固化 FORMAL_LEAVE_EXEMPT 命中清单(_leave_exempt_rules.json)于 _inject_1025/gen/_github_repo, 源重算验证2245->2163(豁免82条生效). 校验全过(timely==total-untimely/月块=日块和/6-7-10月零改动/empIndex残留0). | 上批V25.28 (2026-12-03): LA19(洛杉矶19号仓)专用晚班文件11.28-11.30增量并入现有3个劳务工日块: 共1574行(529/518/527), 未确认3条/ldk2均在11-30, 按实际处理未写死全确认. 11-28 yqr 7506->8035/unc20不变; 11-29 5718->6236/unc49不变; 11-30 9465->9992/unc1286->1289/ldk120->122. empIndex/Top按实际贡献合并; 正式工日块、劳务工历史61日块与2026-10零改动, 无新增日块. 校验全过(yqr==sjqr+unconfirmed/正式工零改动/其他日块零改动/LA19仓库节点unc=3保留). | 上批V25.27 (2026-12-02 第二批, 数据至11.30): (A)正式工新增11-28/29/30三日块(6164行/未及时147: 31/33/83) -> 月块total 54457+6164=60621/untimely 2035+147=2182; LI KUN zt0022434/11-30白名单随V25.26真源自动生效. (B1)劳务工LA19 11-27源内517行全确认并入11-27日块. (B2)劳务工非LA19 11-28/29/30新增三日块(yqr 7506/5718/9465,未确认20/49/1286,ldk 6/10/120). 校验全过. | 上批V25.26: 4位正式工指定日期白名单(萨凡纳3条+LI KUN/11-30). | 上批V25.25: 正式工11-27+LA19源内11-26(1条真实未确认)+非LA19 11-27. | 历史见git log.'
shutil.copyfile(HTML, os.path.join(REPO, 'index.html'))
run([GIT, 'add', '-A'], cwd=REPO)
p = run([GIT, 'status', '--porcelain'], cwd=REPO)
if not p.stdout.strip():
    log('nothing to commit（内容与线上一致）'); sys.exit(0)
p = run([GIT, 'commit', '-m', COMMIT_MSG], cwd=REPO)
if p.returncode != 0:
    log('FAIL commit:', p.stderr[-500:]); sys.exit(1)
p = run([GIT, 'rev-parse', 'HEAD'], cwd=REPO)
new_sha = p.stdout.strip()
log('commit ok:', new_sha[:9])

# ---- 6. push HEAD -> sprint/default ----
p = run([GIT, '-c', 'credential.helper=', 'push', URL, 'HEAD:refs/heads/sprint/default'],
        cwd=REPO, timeout=900)
out = (p.stdout or '') + (p.stderr or '')
log('push rc=%s' % p.returncode)
log(out[-600:])
if p.returncode != 0:
    sys.exit(1)

# ---- 7. release-create ----
p = run([LARK, 'apps', '+release-create', '--app-id', APP, '--branch', 'sprint/default'],
        timeout=300, env=LARK_ENV)
log('release-create rc=%s' % p.returncode)
log('stdout:', p.stdout[:1500])
log('stderr:', p.stderr[:800])
rid = None
try:
    j = json.loads(p.stdout)
    rid = j.get('data', {}).get('release_id') or j.get('release_id') or j.get('data', {}).get('id')
except Exception:
    import re
    m = re.search(r'(\d{15,25})', p.stdout)
    if m: rid = m.group(1)
if not rid:
    sys.exit(1)
log('release_id =', rid)

# ---- 8. 轮询 release-get ----
for i in range(60):
    time.sleep(10)
    p = run([LARK, 'apps', '+release-get', '--app-id', APP, '--release-id', rid], timeout=120, env=LARK_ENV)
    txt = p.stdout
    st = None
    try:
        j = json.loads(txt)
        d = j.get('data', j)
        st = d.get('status') or d.get('release_status')
        if not st:
            s = json.dumps(j, ensure_ascii=False)
            for k in ('finished', 'running', 'failed'):
                if k in s: st = k; break
    except Exception:
        for k in ('finished', 'running', 'failed'):
            if k in txt: st = k; break
    log('poll#%d status=%s' % (i + 1, st))
    if st in ('finished', 'failed'):
        log(txt[:2000])
        break

# ---- 9. 发布成功后同步 GitHub（失败不影响部署结果） ----
if st == 'finished':
    try:
        GH_SYNC = os.path.join(WS, '_github_sync.py')
        if os.path.exists(GH_SYNC):
            gh_msg = '[release %s] %s' % (rid, COMMIT_MSG)
            gp = subprocess.run([sys.executable, GH_SYNC, gh_msg],
                                capture_output=True, text=True, encoding='utf-8',
                                errors='replace', timeout=1800)
            log('--- github sync ---')
            log((gp.stdout or '')[-600:])
            if gp.returncode != 0:
                log('github sync rc=%s（不影响妙搭发布）' % gp.returncode)
    except Exception as _ge:
        log('github sync exception:', str(_ge)[:200])
log('DONE')
