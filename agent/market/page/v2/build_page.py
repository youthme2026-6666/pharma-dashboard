import re, html
import os
os.chdir(os.path.dirname(os.path.abspath(__file__)))
# 第一版页面（减重）去掉内联脚本后的标记
m = re.sub(r'<script>\n.*?</script>\n?', '', open('../obesity.html', encoding='utf-8').read(), flags=re.S)
style_end = m.index('</style>')
css_add = '''.ob-tabs{display:flex;flex-wrap:wrap;gap:var(--cds-gap-xs);border-bottom:1px solid var(--color-border-line);margin-top:var(--cds-gap-sm)}
.ob-tabs button{font:inherit;font-size:var(--cds-font-size-body);background:none;border:0;border-bottom:2px solid transparent;color:var(--color-fg-muted);padding:var(--cds-pad-sm) var(--cds-pad-md);cursor:pointer;margin-bottom:-1px}
.ob-tabs button.on{color:var(--color-fg);border-bottom-color:var(--color-fg);font-weight:var(--cds-font-weight-medium)}
.ob-tab{display:flex;flex-direction:column;gap:var(--cds-gap-xl)}
.ob-tab[hidden]{display:none}
.ob .ob-th{font-family:var(--font-anthropic-serif);font-weight:400;font-size:var(--cds-font-size-title);margin:0 0 var(--cds-gap-sm)}
.ob-chart.ob-short{min-height:160px}
.ob-donut{display:flex;flex-wrap:wrap;align-items:center;gap:var(--cds-gap-lg)}
.ob-chart .ob-donut svg{width:auto;flex:none}
.ob .ob-dleg{list-style:none;padding:0;margin:0;font-size:var(--cds-font-size-caption);line-height:1.9;color:var(--color-fg)}
.ob .ob-steps{line-height:1.8}
.ob-section>.ob-card,.ob-section>.ob-two{margin-bottom:var(--cds-gap-lg)}
@media print{.ob-tab{break-before:page}.ob-tabs{display:none}}
'''
css = m[:style_end] + css_add + m[style_end:m.index('<div class="ob"')]
body = m[m.index('<div class="ob"'):]
# obesity part: from <header id="top"> to the closing </div> of .ob
ob = body[body.index('<header id="top">'):body.rindex('</div>')]
ob = ob.replace('<header id="top">\n<h1>减重赛道：市场有多大、怎么算、和主流口径差多少</h1>', '<header id="ob-top">\n<h2 class="ob-th">减重：市场有多大、怎么算、和主流口径差多少</h2>')
ob = ob.replace('<p class="ob-muted">数据截至诺和诺德、礼来 2026 年三季报。金额是美元，厂家净收入（公司财报口径），除非写明“目录价”。</p>\n', '<p class="ob-muted">数据截至诺和诺德、礼来 2026 年三季报。</p>\n')
ins1_anchor = '<div class="ob-two">\n<div>\n<h3 id="regtab-h">'
assert ob.count(ins1_anchor) == 1
ins1 = '''<div class="ob-two">
<div class="ob-card" id="mix-reg">
<h3>2025 年按地区</h3>
<div class="ob-chart" data-draw="c-donut-reg" data-source="scopes"></div>
<p class="ob-muted">减重用途，十亿美元。美国净价高、覆盖最早，所以占了大头。</p>
</div>
<div class="ob-card" id="mix-part">
<h3>2025 年按产品和用途</h3>
<div class="ob-chart" data-draw="c-donut-mix" data-source="mix2025"></div>
<p class="ob-muted">两块“减重用途”是按假设比例从降糖品牌 Mounjaro、Ozempic 里分出来的，见第 7 部分的假设表。</p>
</div>
</div>
<div class="ob-card" id="heat-card">
<h3>按地区和年份</h3>
<div class="ob-chart ob-short" data-draw="c-heat" data-source="regyear"></div>
<p class="ob-muted">减重用途，十亿美元，颜色越深越大；2026 年是前三季度年化。</p>
</div>
<div class="ob-two">
<div class="ob-card" id="share-card">
<h3>两家公司的份额</h3>
<div class="ob-leg" aria-hidden="true"><span><span class="ob-sw" data-c="0"></span>诺和诺德</span><span><span class="ob-sw" data-c="1"></span>礼来</span></div>
<div class="ob-chart ob-short" data-draw="c-coshare" data-source="coshare"></div>
<p class="ob-muted">减重用途口径，按年；2026 年是前三季度。</p>
</div>
<div class="ob-card" id="tree-card">
<h3>2025 年全部肠促胰素（B）按公司和产品</h3>
<div class="ob-chart" data-draw="c-tree" data-source="prod2025"></div>
<p class="ob-muted">面积是 2025 年收入（十亿美元），含降糖品牌。</p>
</div>
</div>
'''
ob = ob.replace(ins1_anchor, ins1 + ins1_anchor)
ins2_anchor = '对不上的主要是远期预测：2030 年各家从 800 亿到 1,500 亿，差的是价格降多快、多少人用、停药多少。</p>\n'
assert ob.count(ins2_anchor) == 1
ins2 = '''<div class="ob-card" id="rev-card">
<h3>各家怎么改预测</h3>
<div class="ob-chart" data-draw="c-rev" data-source="revisions"></div>
<p class="ob-muted">横轴是发布时间，纵轴是对 2030 年前后全球减重药市场的预测（十亿美元），同一家连成线。2024 年前后多数在上调，2025 年起多数下调：美国医保协议价、口服药、仿制药让价格降得比预想快。</p>
</div>
'''
ob = ob.replace(ins2_anchor, ins2_anchor + ins2)

def mk(src, field, row, fmt=None, tag='b'):
    f = ' data-fmt="%s"' % fmt if fmt else ''
    return '<%s data-draw="mk" data-source="%s" data-field="%s" data-row="%d"%s>—</%s>' % (tag, src, field, row, f, tag)

TRK = [('ai', '自免', 0), ('lc', '非小细胞肺癌', 1), ('bc', '乳腺癌', 2), ('pc', '胰腺癌', 3)]
T = 'trk_tiles'
ledes = {
 'ai': '2025 年 %s 个主要自免产品合计 %s 十亿美元，同一批产品比 2024 年 %s%%。这个赛道在新老交替：Humira、Stelara 遇到生物类似药大幅下滑，Skyrizi、Rinvoq、Dupixent 接上来。最大的是 %s，占 %s%%。' % (mk(T,'n',0), mk(T,'main_bn',0,'1'), mk(T,'growth_pct',0,'sgn'), mk(T,'top',0), mk(T,'top_pct',0)),
 'lc': '2025 年非小细胞肺癌的主要品牌药约 %s 十亿美元（区间 %s–%s），同一批产品比 2024 年 %s%%。区间宽，是因为最大的两个药 Keytruda、Opdivo 是多适应证 PD-1，公司不拆分肺癌占多少，这一个假设就决定了大半个数。' % (mk(T,'main_bn',1,'1'), mk(T,'low_bn',1,'1','span'), mk(T,'high_bn',1,'1','span'), mk(T,'growth_pct',1,'sgn')),
 'bc': '2025 年乳腺癌主要品牌药约 %s 十亿美元（区间 %s–%s），同一批产品比 2024 年 %s%%。三个 CDK4/6 抑制剂和罗氏的 HER2 家族是主体；Herceptin、Perjeta 被生物类似药和皮下剂型 Phesgo 替代，ADC（Enhertu、Trodelvy）在长。' % (mk(T,'main_bn',2,'1'), mk(T,'low_bn',2,'1','span'), mk(T,'high_bn',2,'1','span'), mk(T,'growth_pct',2,'sgn')),
}
def tile(tid, k, v, s):
    return '<div class="ob-tile" id="%s"><div class="ob-k">%s</div><div class="ob-v">%s</div><div class="ob-s">%s</div></div>\n' % (tid, k, v, s)
def refs_tables(p, t):
    return '''<div class="ob-card" id="%(p)s-ref">
<h3>主流口径对照</h3>
<div class="ob-leg" aria-hidden="true"><span><span class="ob-sw" data-c="0"></span>机构的数（空心：年份或范围对不上，只看量级）</span><span><span class="ob-sw" data-c="1"></span>我们同口径</span><span>虚线：我们 2025 年</span></div>
<div class="ob-chart ob-short" data-draw="%(p)s-refs" data-source="trk_refs trk_tiles"></div>
</div>
<h3 id="%(p)s-ref-h">参照数（十亿美元）</h3>
<div class="ob-tw"><table data-source="trk_refs" data-row-key="id" aria-labelledby="%(p)s-ref-h"><thead><tr><th data-field="who">机构</th><th data-field="pub">发布</th><th class="n" data-field="year">年份</th><th class="n" data-field="usd_bn">机构的数</th><th class="n" data-field="ref_aligned">换到可比年份</th><th data-field="scope">范围</th><th class="n" data-field="ours">我们</th><th class="n" data-field="diff_pct">差 %%</th><th data-field="ours_how">我们怎么算</th></tr></thead><tbody data-draw="%(p)s-rtb"></tbody></table></div>
''' % {'p': p}
def defgaps(p, i):
    return '''<div class="ob-two">
<div class="ob-card" id="%s-def"><h3>口径</h3><p>%s</p></div>
<div class="ob-card" id="%s-gap"><h3>没计入的</h3><p>%s</p></div>
</div>
''' % (p, mk('trk_summary', 'def', i, tag='span'), p, mk('trk_summary', 'gaps', i, tag='span'))

secs = []
for p, t, i in TRK:
    if p == 'pc':
        continue
    title = {'ai': '自免：自身免疫和炎症', 'lc': '非小细胞肺癌', 'bc': '乳腺癌'}[p]
    s = '<section class="ob-tab" id="%s" hidden aria-label="%s">\n<header>\n<h2 class="ob-th">%s</h2>\n<p class="ob-muted">2025 年全年，各公司全球净收入（美元）；多适应证药只算用于本赛道的部分，占比是假设。</p>\n<p class="ob-lede">%s</p>\n</header>\n' % (p, t, title, ledes[p])
    s += '<div class="ob-tiles">\n'
    s += tile(p + '-t1', '2025 年 · 本赛道收入', mk(T, 'main_bn', i, '1', 'span'), '十亿美元；全部是单一赛道产品，按 100% 计入' if p == 'ai' else '十亿美元；按占比假设的区间 %s–%s' % (mk(T,'low_bn',i,'1','span'), mk(T,'high_bn',i,'1','span')))
    s += tile(p + '-t2', '同比', mk(T, 'growth_pct', i, 'sgn', 'span') + '%', '同一批产品 2024 年合计 %s 十亿美元' % mk(T,'sum24_bn',i,'1','span'))
    s += tile(p + '-t3', '最大产品', mk(T, 'top', i, None, 'span'), '占本赛道 %s%%' % mk(T,'top_pct',i,None,'span'))
    s += tile(p + '-t4', '计入的产品', mk(T, 'n', i, None, 'span') + ' 个', '没计入的见页尾；它们会让市场更大')
    s += '</div>\n'
    s += '''<div class="ob-two">
<div class="ob-card" id="%(p)s-mix">
<h3>2025 年构成（按产品）</h3>
<div class="ob-chart" data-draw="%(p)s-donut" data-source="trk_products"></div>
<p class="ob-muted">本赛道部分，十亿美元；前六个产品，其余合成“其他”。</p>
</div>
<div class="ob-card" id="%(p)s-co">
<h3>按公司</h3>
<div class="ob-chart" data-draw="%(p)s-tree" data-source="trk_products"></div>
<p class="ob-muted">面积是本赛道 2025 年收入；同一颜色是同一家公司的产品。</p>
</div>
</div>
<div class="ob-card" id="%(p)s-chg">
<h3>2024 → 2025，每个产品的变化</h3>
<div class="ob-leg" aria-hidden="true"><span>空心点：2024 年</span><span><span class="ob-sw" data-c="0"></span>实心点：2025 年</span><span>浅色条：占比假设的区间（低–高）</span></div>
<div class="ob-chart" data-draw="%(p)s-dumb" data-source="trk_products"></div>
<p class="ob-muted">十亿美元，本赛道部分；右边是同比变化。</p>
</div>
''' % {'p': p}
    s += refs_tables(p, t)
    s += '''<h3 id="%(p)s-prod-h">产品明细（百万美元）</h3>
<div class="ob-tw"><table data-source="trk_products" data-row-key="product" aria-labelledby="%(p)s-prod-h"><thead><tr><th data-field="product">产品</th><th data-field="company">公司</th><th class="n" data-field="y2025">2025 全部</th><th class="n" data-field="y2024">2024 全部</th><th class="n" data-field="share">本赛道占比</th><th class="n" data-field="trk2025">本赛道 2025</th><th class="n" data-field="trk2025_low">低</th><th class="n" data-field="trk2025_high">高</th><th data-field="why">占比依据和换算</th></tr></thead><tbody data-draw="%(p)s-tb"></tbody></table></div>
''' % {'p': p}
    s += defgaps(p, i)
    s += '</section>\n'
    secs.append(s)

pc = '''<section class="ob-tab" id="pc" hidden aria-label="胰腺癌">
<header>
<h2 class="ob-th">胰腺癌</h2>
<p class="ob-muted">2025 年，美元。主口径是病人流，不是产品收入加总。</p>
<p class="ob-lede">胰腺癌用药以仿制化疗为主，能在财报里看到的品牌药只有 %s 十亿美元。所以换个方法：新发病例 × 接受药物治疗的比例 × 每人一年的药费，2025 年约 %s 十亿美元（区间 %s–%s）。和 Global Market Insights、Research Nester 的数在同一量级。</p>
</header>
<div class="ob-tiles">
%s%s%s%s</div>
<div class="ob-two">
<div class="ob-card" id="pc-fl">
<h3>病人流：新发病例里有多少人用药</h3>
<div class="ob-leg" aria-hidden="true"><span>浅色：新发病例</span><span><span class="ob-sw" data-c="0"></span>接受药物治疗（中值）</span><span>右边：药费合计</span></div>
<div class="ob-chart" data-draw="pc-flow" data-source="trk_flow"></div>
</div>
<div class="ob-card" id="pc-mix">
<h3>药费按地区</h3>
<div class="ob-chart" data-draw="pc-donut" data-source="trk_flow"></div>
<p class="ob-muted">中值，十亿美元。美国病例只占一成多，药费却占一半以上。</p>
</div>
</div>
<div class="ob-card" id="pc-ref">
<h3>主流口径对照</h3>
<div class="ob-leg" aria-hidden="true"><span><span class="ob-sw" data-c="0"></span>机构的数</span><span><span class="ob-sw" data-c="1"></span>我们病人流（横条是区间）</span><span>虚线：我们 2025 年、品牌药加总</span></div>
<div class="ob-chart ob-short" data-draw="pc-refs" data-source="trk_refs trk_tiles"></div>
<p class="ob-muted">机构的年份和我们不同（2023、2026 年），只比量级。</p>
</div>
<h3 id="pc-flow-h">病人流明细</h3>
<div class="ob-tw"><table data-source="trk_flow" data-row-key="region" aria-labelledby="pc-flow-h"><thead><tr><th data-field="region">地区</th><th class="n" data-field="cases">新发病例</th><th class="n" data-field="rate_mid">用药比例</th><th class="n" data-field="treated_mid">用药人数</th><th class="n" data-field="cost_mid">每人药费（美元）</th><th class="n" data-field="usd_m_low">低</th><th class="n" data-field="usd_m_mid">中（百万美元）</th><th class="n" data-field="usd_m_high">高</th><th data-field="why">依据</th></tr></thead><tbody data-draw="pc-ftb"></tbody></table></div>
<h3 id="pc-ref-h">参照数（十亿美元）</h3>
<div class="ob-tw"><table data-source="trk_refs" data-row-key="id" aria-labelledby="pc-ref-h"><thead><tr><th data-field="who">机构</th><th data-field="pub">发布</th><th class="n" data-field="year">年份</th><th class="n" data-field="usd_bn">机构的数</th><th class="n" data-field="ref_aligned">换到可比年份</th><th data-field="scope">范围</th><th class="n" data-field="ours">我们</th><th class="n" data-field="diff_pct">差 %%</th><th data-field="ours_how">我们怎么算</th></tr></thead><tbody data-draw="pc-rtb"></tbody></table></div>
<div class="ob-card" id="pc-news"><h3>接下来最大的变量</h3><ul data-draw="l-notes" data-track="胰腺癌" data-source="trk_notes"></ul></div>
%s</section>
''' % (mk(T,'prod_bn',3,'2','span'), mk(T,'main_bn',3,'1'), mk(T,'low_bn',3,'1','span'), mk(T,'high_bn',3,'1','span'),
       tile('pc-t1', '2025 年 · 病人流估算', mk(T,'main_bn',3,'1','span'), '十亿美元；区间 %s–%s' % (mk(T,'low_bn',3,'1','span'), mk(T,'high_bn',3,'1','span'))),
       tile('pc-t2', '全球新发病例', mk(T,'cases',3,'int','span'), 'GLOBOCAN 2022 估计，每年'),
       tile('pc-t3', '财报里能看到的品牌药', mk(T,'prod_bn',3,'2','span'), '十亿美元，只有 Abraxane 的胰腺癌部分'),
       tile('pc-t4', '计入的产品', mk(T,'n',3,None,'span') + ' 个', '其余是仿制药，没有单品收入'),
       defgaps('pc', 3))
secs.append(pc)

O = 'overview'
ov = '''<section class="ob-tab" id="overview" aria-label="总览">
<p class="ob-lede">按每个赛道的主口径，2025 年减重 %s、自免 %s、非小细胞肺癌 %s、乳腺癌 %s、胰腺癌 %s 十亿美元。减重和自免是“产品就是赛道”，数最硬；肺癌、乳腺癌的大药横跨多个癌种，要靠占比假设拆，区间宽；胰腺癌几乎全是仿制药，只能按病人数和药费估。</p>
<div class="ob-card" id="ov-size">
<h3>2025 年规模（十亿美元）</h3>
<div class="ob-chart ob-short" data-draw="ov-bars" data-source="overview"></div>
<p class="ob-muted">条是主口径，横线是假设区间（低–高）。</p>
</div>
<div class="ob-two">
<div class="ob-card" id="ov-radar-card">
<h3>四个维度：规模、增速、集中度、确定性</h3>
<div class="ob-chart" data-draw="ov-radar" data-source="overview"></div>
<p class="ob-muted">每个轴按五个赛道里的最大值折算。增速是同一批产品 2024 → 2025（胰腺癌没有，画在零）；集中度是最大单品的占比；确定性 = 1 − 区间宽度 ÷ 主口径，只看占比假设的区间，没计入的产品不在里面。</p>
</div>
<div class="ob-card" id="ov-co">
<h3>谁在哪个赛道</h3>
<div class="ob-chart" data-draw="ov-heat" data-source="cotrack"></div>
<p class="ob-muted">2025 年，十亿美元，前十家公司。礼来四个赛道都有。</p>
</div>
</div>
<h3 id="ov-h">五个赛道对照</h3>
<div class="ob-tw"><table data-source="overview" data-row-key="track" aria-labelledby="ov-h"><thead><tr><th data-field="track">赛道</th><th data-field="how">主口径</th><th class="n" data-field="main_bn">2025</th><th class="n" data-field="low_bn">低</th><th class="n" data-field="high_bn">高</th><th class="n" data-field="growth_pct">同比 %%</th><th data-field="top">最大产品</th><th class="n" data-field="top_pct">占比 %%</th><th data-field="ref_who">可比参照</th><th class="n" data-field="ref_diff_pct">参照 − 我们 %%</th></tr></thead><tbody data-draw="ov-tb"></tbody></table></div>
<div class="ob-card" id="ov-how">
<h3>怎么得到一个有参考意义的口径</h3>
<ol class="ob-steps">
<li><b>从审计过的数出发。</b>公司财报里的产品净收入是唯一能逐个核对的数；第三方报告大多不公开方法，只当参照，不和主口径相加。</li>
<li><b>先说清三件事：范围、价格、年份。</b>同一个市场，目录价和净价在美国差两到三倍；“GLP-1 市场”含不含糖尿病、“自免”含不含哮喘，能差一倍。对照之前先把机构的数换到同口径。</li>
<li><b>不拆分的地方给区间。</b>多适应证药（Keytruda、Opdivo、Imfinzi）公司不拆癌种，就把占比当假设，写出低 / 中 / 高和理由，让区间而不是一个点代表不确定。</li>
<li><b>用第二种方法交叉验证。</b>产品加总和病人流（病例 × 用药比例 × 药费）是两条独立的路；两者差得多，说明漏了产品（仿制药、国产药）或价格假设不对。</li>
<li><b>拿第三方的数去对财报。</b>对不上的数只能看量级。例如 Global Market Insights 说 2024 年全球非小细胞肺癌市场 %s 十亿美元，默沙东份额 %s%% 以上，也就是约 %s 十亿；但 Keytruda 2024 年收入 %s 十亿，肺癌部分哪怕按我们的低假设也有 %s 十亿。</li>
</ol>
<ul class="ob-dleg ob-muted" data-draw="l-notes" data-track="全部" data-source="trk_notes"></ul>
</div>
</section>
''' % (mk(O,'main_bn',0,'1'), mk(O,'main_bn',1,'1'), mk(O,'main_bn',2,'1'), mk(O,'main_bn',3,'1'), mk(O,'main_bn',4,'1'),
       mk('ovnums','gmi_bn',0,'1','span'), mk('ovnums','gmi_share_pct',0,None,'span'), mk('ovnums','gmi_merck_bn',0,'1','span'), mk('ovnums','ktr24_bn',0,'1','span'), mk('ovnums','ktr24_lung_low_bn',0,'1','span'))

head = '''<div class="ob" lang="zh-CN">
<header id="top">
<h1>赛道市场规模：怎么算、和主流口径差多少</h1>
<p class="ob-muted">五个样板赛道。金额是美元、厂家净收入（公司财报口径），除非写明“目录价”。</p>
<nav class="ob-tabs" role="tablist" aria-label="赛道">
<button type="button" role="tab" class="on" aria-selected="true" data-tab="overview">总览</button>
<button type="button" role="tab" aria-selected="false" data-tab="obesity">减重</button>
<button type="button" role="tab" aria-selected="false" data-tab="ai">自免</button>
<button type="button" role="tab" aria-selected="false" data-tab="lc">非小细胞肺癌</button>
<button type="button" role="tab" aria-selected="false" data-tab="bc">乳腺癌</button>
<button type="button" role="tab" aria-selected="false" data-tab="pc">胰腺癌</button>
</nav>
</header>
'''

# ---- 生成与草稿一致的最终文件：在原页面（含三段内联脚本）上做 6 处替换 ----
orig = open('../obesity.html', encoding='utf-8').read()
E = []
E.append(('@media print{.ob-section{break-before:page}}\n</style>', '@media print{.ob-section{break-before:page}}\n' + css_add + '</style>'))
old2 = '<div class="ob" lang="zh-CN">\n<header id="top">\n<h1>减重赛道：市场有多大、怎么算、和主流口径差多少</h1>\n<p class="ob-muted">数据截至诺和诺德、礼来 2026 年三季报。金额是美元，厂家净收入（公司财报口径），除非写明“目录价”。</p>\n'
new2 = head + ov + '<section class="ob-tab" id="obesity" hidden aria-label="减重">\n<header id="ob-top">\n<h2 class="ob-th">减重：市场有多大、怎么算、和主流口径差多少</h2>\n<p class="ob-muted">数据截至诺和诺德、礼来 2026 年三季报。</p>\n'
E.append((old2, new2))
E.append((ins1_anchor, ins1 + ins1_anchor))
E.append((ins2_anchor, ins2_anchor + ins2))
E.append(('</section>\n</div>\n\n<script>', '</section>\n</section>\n' + ''.join(secs) + '</div>\n\n<script>'))
tail = "    O.rows(el, dash.data('prices').data, [{ k: 'what', link: 'src' }, { k: 'usd_month', cls: 'n' }, { k: 'ratio', cls: 'n' }, { k: 'how', cls: 'w' }]);\n  });\n})();\n</script>\n"
E.append((tail, tail + '\n<script src="ob2.js"></script>\n<script src="trk.js"></script>\n'))
fin = orig
for i, (a, b) in enumerate(E):
    assert fin.count(a) == 1, i
    fin = fin.replace(a, b)
open('index.html', 'w', encoding='utf-8').write(fin)
import json
print('final', len(fin.encode()), [len(b.encode()) for a, b in E])
