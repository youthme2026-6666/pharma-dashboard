"""按规则检查 probe 结果，输出每家公司的问题清单与各类问题的公司数。"""
import json, os, re, sys
from collections import defaultdict
OUT = sys.argv[1]
REG = json.load(open(sys.argv[2], encoding='utf-8'))
REG = REG['companies'] if isinstance(REG, dict) else REG
co = {c['id']: c for c in REG}
def n(s):
    m = re.search(r'-?[\d,]+(?:\.\d+)?', s or '')
    return float(m.group(0).replace(',', '')) if m else None
RULES = {
 'R00': '页面脚本报错（页面顶部出现错误提示）',
 'R01': '页头摘要里是空值（营收 — / 同比 —）',
 'R02': '页头的资金一行与“现金与资金”卡片重复',
 'R03': '核心指标卡片一半以上是“—”',
 'R04': '整块空模块（只有“暂未收录”之类的话）',
 'R05': '没有产品数据时，产品热力图 / 版图 / 详情里塞的是利润表片段（与利润表重复）',
 'R06': '模块导航列出缺失的模块',
 'R07': '会计口径写错（美国本土公司写成国际财务报告准则）',
 'R08': '有息负债前后不一致（资产负债表与资金卡片）',
 'R09': '净负债与净现金对不上（两张卡片口径不同）',
 'R10': '经营现金流为正的公司仍显示“月消耗 0”',
 'R11': '融资额前后矛盾（现金流量写 0，资金卡片显示有增发或未识别的融资流入）',
 'R12': '非流动资产明细的数字格式错误（小数位过多、单位与全页不一致）',
 'R13': '页头“主要收入项”是倒算余额或合计项，不是产品',
 'R14': '关键事件里一半以上是例行财报申报',
 'R15': '“营收同比变化”模块与收入趋势的“同比变化”重复',
 'R16': '“财报导航”模块与页面顶部模块导航重复',
 'R17': '产品版图下的全表与收入构成的“产品”列表重复',
 'R18': '非流动资产明细与资产负债表的资产列表重复',
}
hits = defaultdict(list); per = {}
for f in sorted(os.listdir(OUT)):
    cid = f[:-5]; d = json.load(open(os.path.join(OUT, f), encoding='utf-8')); c = co.get(cid, {})
    iss = []
    if d.get('err'): iss.append('R00')
    take = d.get('take') or []
    t0 = take[0] if take else ''
    if re.search(r'营收 — |同比 —|营业利润率 —', t0): iss.append('R01')
    if len(take) > 1 and '资金' in take[1]: iss.append('R02')
    k = d.get('kpis') or []
    if k and sum(1 for x in k if x[1] in ('—', '')) * 2 >= len(k): iss.append('R03')
    absent = [x['id'] for x in d.get('cards', []) if x['absent']]
    if absent: iss.append('R04')
    if any(x['stmtFrag'] for x in d.get('cards', [])): iss.append('R05')
    if any('ly-module-missing' in (b[2] or '') for b in d.get('nav', [])): iss.append('R06')
    st = os.path.join(os.path.dirname(sys.argv[2]), '..', 'state', cid, 'state.json')
    tax = json.load(open(st)).get('taxonomy') if os.path.exists(st) else None
    us = c.get('source') in ('sec', 'lilly_deep') and tax != 'ifrs-full'
    if us and '国际财务报告准则' in (d.get('stmtNote') or ''): iss.append('R07')
    bal, fun, cf = d.get('balance') or '', d.get('funds') or '', d.get('cashflow') or ''
    bd = re.search(r'有息负债 Total debt (\S+) ', bal); fd = re.search(r'有息负债 ([\d,.]+)', fun)
    if fd and bd and ((bd.group(1) == '—' and (n(fd.group(1)) or 0) > 0) or (n(bd.group(1)) is not None and abs(n(bd.group(1)) - n(fd.group(1))) > 0.051)): iss.append('R08')
    nd = re.search(r'净负债 (-?[\d,.]+) 亿', bal); nc = re.search(r'净现金 Net cash (-?[\d,.]+)', fun)
    if nd and nc and abs(n(nd.group(1)) + n(nc.group(1))) > 0.6: iss.append('R09')
    if re.search(r'月消耗 Monthly cash burn 0 ', fun): iss.append('R10')
    eq0 = re.search(r'股权融资 \+ 借款所得 Equity and debt raised 0\.00', cf)
    dil = re.search(r'一年稀释 Share dilution \(1 year\) \+([\d.]+)%', fun)
    if eq0 and '没认出' in fun: iss.append('R11')
    if d.get('nca') and re.search(r'\d\.\d{3,}', d['nca']): iss.append('R12')
    m = re.search(r'当期主要收入项 (.+?) 占总营收', t0)
    if m and re.search(r'less|其他|Other|合计|Total|余额|未细分|residual', m.group(1), re.I): iss.append('R13')
    ev = d.get('events') or []
    if ev and sum(1 for r in ev if re.search(r'提交季度报告|提交年度报告|财报披露|定期报告|中期报告|年度报告', r)) * 2 > len(ev): iss.append('R14')
    titles = {x['id']: x['title'] for x in d.get('cards', [])}
    if titles.get('growth', '').startswith('营收同比变化') and 'growth' not in absent: iss.append('R15')
    if 'filings' in titles: iss.append('R16')
    if 'tree' in titles and 'tree' not in absent and '逐项金额见' not in (d.get('treeNote') or ''): iss.append('R17')
    if d.get('nca'): iss.append('R18')
    per[cid] = dict(issues=iss, absent=absent)
    for r in iss: hits[r].append(cid)
print('| 编号 | 问题 | 公司数 | 例子 |'); print('|---|---|---|---|')
for r, txt in RULES.items():
    print('| %s | %s | %d | %s |' % (r, txt, len(hits[r]), '、'.join(hits[r][:6])))
json.dump(dict(rules=RULES, hits=hits, per=per), open(os.path.join(os.path.dirname(OUT), os.path.basename(OUT) + '_summary.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
