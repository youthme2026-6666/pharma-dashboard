"""本会话（Claude，联网核对）整理的种子数据 → research/seed_claude_web.csv。每行都有打开过的来源链接。"""
import csv, os
KL='https://drugs.com/pro/keytruda.html'
EH='https://www.drugs.com/history/Enhertu.html'
WG='https://drugs.com/history/wegovy.html'
ZB='https://drugs.com/history/zepbound.html'
BJ='https://www.bjbms.org/ojs/index.php/bjbms/article/view/13832'
AA='https://www.aacr.org/blog/2026/04/01/fda-approvals-in-oncology-january-march-2026/'
TO='https://www.targetedonc.com/view/fda-oncology-approvals-designations-decisions-september-2026-recap'
ZD='https://ground.news/article/jideytro-zidesamtinib-approved-in-the-us-for-previously-treated-ros1-positive-non-small-cell-lung-cancer'
AD='https://finance.eastmoney.com/a/202606253783214541.html'
L163='https://m.163.com/dy/article/K3DAEE7N05534PN4.html'
ECN1='https://www.news.cn/digital/20261008/1c6c053a2b6c4f82a68fe0443bd963ed/c.html'
ECN2='https://www.shifair.com/informationDetails/397744.html'
KCN='https://www.news.cn/digital/20260207/04c21c0bcc25437dae1ec8d2e429a5f2/c.html'
RX='https://therxindex.com/obesity-drug-pipeline-2026-2027/'
MZ='https://www.news.cn/health/20251031/857604c3cc384459a0a6d00b9df3d58b/c.html'
LN='说明书 2026-07 版只列适应证不列日期；日期待补'
rows=[]
def r(drug,dis,setting,sub='',pop='',ptext='',us='',usd='',cn='',cnd='',trial='',src='',conf='B',note='',**kw):
    d=dict(drug=drug,disease=dis,subtype=sub,setting=setting,population=pop,partners_text=ptext,us_status=us,us_date=usd,cn_status=cn,cn_date=cnd,trial=trial,sources=src,conf=conf,note=note)
    d.update(kw); rows.append(d)
P='pembrolizumab'
def K(dis,st,**k):
    k.setdefault('us','approved'); k.setdefault('note',LN)
    r(P,dis,st,src=KL,conf='A',**k)
K('melanoma','any',pop='不可切除或转移')
K('melanoma','adj',pop='IIB、IIC 或 III 期完全切除后；成人及 ≥12 岁')
K('nsclc','l1',sub='nsclc:io',pop='非鳞、无 EGFR/ALK 变异',ptext='培美曲塞 + 铂类',trial='KEYNOTE-189')
K('nsclc','l1',sub='nsclc:io',pop='鳞状',ptext='卡铂 + 紫杉醇或白蛋白紫杉醇',trial='KEYNOTE-407')
K('nsclc','l1',sub='nsclc:io',pop='PD-L1 TPS≥1%，无 EGFR/ALK 变异；III 期不适合手术或放化疗，或转移',trial='KEYNOTE-042')
K('nsclc','l2',sub='nsclc:io',pop='PD-L1 TPS≥1%，含铂化疗后进展',trial='KEYNOTE-010')
K('nsclc','periop',sub='nsclc:io',pop='可切除（≥4 cm 或淋巴结阳性）',ptext='含铂化疗（新辅助）',trial='KEYNOTE-671')
K('nsclc','adj',sub='nsclc:io',pop='IB（≥4 cm）–IIIA 期切除并含铂化疗后',trial='KEYNOTE-091')
K('mesothelioma','l1',pop='不可切除晚期或转移',ptext='培美曲塞 + 铂类')
K('hnscc','periop',pop='可切除局部晚期，PD-L1 CPS≥1',ptext='新辅助单药→辅助联合放疗±顺铂→单药')
K('hnscc','l1',pop='转移或不可切除复发',ptext='铂类 + 氟尿嘧啶')
K('hnscc','l1',pop='转移或不可切除复发，PD-L1 CPS≥1（单药）')
K('hnscc','l2',pop='复发或转移，含铂化疗后进展')
K('chl','l2',pop='成人复发或难治')
K('chl','l3',pop='儿童，≥2 线后复发或难治')
K('bcell','l3',pop='原发纵隔大 B 细胞淋巴瘤（PMBCL），≥2 线后复发或难治')
K('bladder','l1',pop='局部晚期或转移性尿路上皮癌',ptext='恩诺单抗（enfortumab vedotin）')
K('bladder','any',pop='局部晚期或转移；不适合含铂化疗，或含铂化疗（含围术期 12 个月内）后进展')
K('bladder','periop',pop='肌层浸润性膀胱癌',ptext='恩诺单抗（新辅助 + 膀胱切除后辅助）')
K('bladder','any',pop='BCG 无应答高危非肌层浸润性膀胱癌（原位癌±乳头状），不适合或拒绝膀胱切除')
K('pan_tumor','l2',pop='MSI-H 或 dMMR 实体瘤，成人及儿童，既往治疗后进展且无满意替代')
K('crc','l1',pop='MSI-H 或 dMMR，不可切除或转移',trial='KEYNOTE-177',note=LN+'；说明书未写线数，KEYNOTE-177 为一线')
K('gastric','l1',pop='HER2 阳性，PD-L1 CPS≥1',ptext='曲妥珠单抗 + 氟尿嘧啶类 + 铂类',trial='KEYNOTE-811')
K('gastric','l1',pop='HER2 阴性，PD-L1 CPS≥1',ptext='氟尿嘧啶类 + 铂类',trial='KEYNOTE-859')
K('esophageal','l1',pop='局部晚期或转移，不适合切除或放化疗，PD-L1 CPS≥1',ptext='铂类 + 氟尿嘧啶类',trial='KEYNOTE-590')
K('esophageal','l2',pop='鳞癌，PD-L1 CPS≥10，≥1 线治疗后')
K('cervical','l1',pop='局部晚期 FIGO 2014 III–IVA，联合同步放化疗',ptext='同步放化疗',trial='KEYNOTE-A18')
K('cervical','l1',pop='持续、复发或转移，PD-L1 CPS≥1',ptext='化疗±贝伐珠单抗',trial='KEYNOTE-826')
K('cervical','l2',pop='复发或转移，PD-L1 CPS≥1，化疗中或后进展')
K('hcc','l2',pop='乙肝相关，既往接受过非 PD-1/PD-L1 系统治疗',trial='KEYNOTE-394')
K('btc','l1',pop='局部晚期不可切除或转移',ptext='吉西他滨 + 顺铂',trial='KEYNOTE-966')
K('merkel','any',pop='复发、局部晚期或转移；成人及儿童')
K('rcc','l1',pop='晚期',ptext='阿昔替尼',trial='KEYNOTE-426')
K('rcc','l1',pop='晚期',ptext='仑伐替尼',trial='CLEAR')
K('rcc','adj',pop='肾切除后中高危或高危复发风险',trial='KEYNOTE-564')
K('rcc','adj',pop='透明细胞成分，肾切除后中高危或高危复发风险',ptext='belzutifan')
K('endometrial','l1',pop='原发晚期或复发',ptext='卡铂 + 紫杉醇，之后单药维持')
K('endometrial','l2',pop='pMMR 或非 MSI-H，系统治疗后进展，不适合根治性手术或放疗',ptext='仑伐替尼',trial='KEYNOTE-775')
K('endometrial','l2',pop='MSI-H 或 dMMR，系统治疗后进展，不适合根治性手术或放疗')
K('pan_tumor','l2',pop='TMB-H（≥10 mut/Mb）实体瘤，既往治疗后进展且无满意替代',us='accel')
K('cscc','any',pop='复发或转移，或手术 / 放疗不能治愈的局部晚期')
K('breast','periop',sub='breast:tnbc',pop='高危早期',ptext='新辅助联合化疗，术后单药辅助',trial='KEYNOTE-522')
K('breast','l1',sub='breast:tnbc',pop='不可切除局部晚期或转移，PD-L1 CPS≥10',ptext='戈沙妥珠单抗（sacituzumab govitecan）')
K('breast','l1',sub='breast:tnbc',pop='局部复发不可切除或转移，PD-L1 CPS≥10',ptext='化疗',trial='KEYNOTE-355')
K('ovarian','l2',pop='铂耐药上皮性卵巢癌 / 输卵管癌 / 原发腹膜癌，PD-L1 CPS≥1，1–2 线系统治疗后',ptext='紫杉醇±贝伐珠单抗',trial='KEYNOTE-B96')
r(P,'endometrial','l1',pop='dMMR 原发晚期或复发',ptext='卡铂 + 紫杉醇，之后单药维持',cn='approved',cnd='2026-02',src=KCN,note='中国第 20 项适应证；新华网 2026-02-07 报道，批准日期为“近日”')
T='trastuzumab_deruxtecan'
r(T,'breast','l2',sub='breast:her2',pop='HER2 阳性转移性，既往抗 HER2 治疗后',us='approved',usd='2022-05',trial='DESTINY-Breast03',src=EH,conf='A',note='2019-12 曾加速批准用于 ≥2 种抗 HER2 方案后（DESTINY-Breast01）')
r(T,'gastric','l2',pop='HER2 阳性局部晚期或转移性胃 / 胃食管结合部腺癌，曲妥珠单抗方案后',us='approved',usd='2021-01-15',src=EH,conf='A')
r(T,'breast','l2',sub='breast:her2low',pop='HER2 低表达转移性，转移阶段化疗后或辅助化疗后 6 个月内复发',us='approved',usd='2022-08',trial='DESTINY-Breast04',src=EH,conf='A')
r(T,'nsclc','l2',sub='nsclc:her2',pop='HER2 突变，不可切除或转移，既往系统治疗后',us='accel',usd='2022-08',trial='DESTINY-Lung02',src=EH,conf='A')
r(T,'pan_tumor','l2',pop='HER2 阳性（IHC 3+）实体瘤，既往治疗后且无满意替代',us='accel',usd='2024-04',cn='approved',cnd='2026-10-20',src=f'{EH} | {ECN2}',conf='A',note='中国：2026-10-20 批准、10-22 公布，为在华第 10 项适应证（中国部分来自新闻）')
r(T,'breast','l2',sub='breast:her2low',pop='HR 阳性，HER2 低表达或超低表达，转移阶段 ≥1 种内分泌治疗后进展',us='approved',usd='2025-01',trial='DESTINY-Breast06',src=EH,conf='A')
r(T,'breast','l1',sub='breast:her2',pop='HER2 阳性转移性',partners='pertuzumab',ptext='帕妥珠单抗',us='approved',usd='2025-12',trial='DESTINY-Breast09',src=EH,conf='A')
r(T,'breast','neoadj',sub='breast:her2',pop='HER2 阳性 II（高危）–III 期',ptext='序贯 THP（紫杉醇、曲妥珠单抗、帕妥珠单抗）',us='approved',usd='2026-05',cn='approved',cnd='2026',trial='DESTINY-Breast11',src=f'{EH} | {ECN1}',conf='A',note='中国：先附条件批准，2026-10 转为常规批准（来自新闻）')
r(T,'breast','adj',sub='breast:her2',pop='HER2 阳性早期，紫杉烷 + 曲妥珠单抗新辅助后仍有残留浸润病灶',us='approved',usd='2026-05',cn='approved',cnd='2026-10',trial='DESTINY-Breast05',src=f'{EH} | {ECN1}',conf='A',note='中国：新华网 2026-10-08 报道获批')
r('semaglutide','obesity','tx',pop='成人肥胖或超重伴合并症（Wegovy 注射）',us='approved',usd='2021-06-04',trial='STEP',src=WG,conf='A',note='2026-03-19 批准更高剂量 Wegovy HD（7.2 mg，STEP UP）')
r('semaglutide','obesity','tx',pop='≥12 岁青少年肥胖（Wegovy 注射）',us='approved',usd='2022-12-23',src=WG,conf='A')
r('semaglutide','ascvd','risk',pop='已确诊心血管病且伴肥胖或超重，降低主要心血管不良事件（Wegovy）',us='approved',usd='2024-03-08',trial='SELECT',src=WG,conf='A')
r('semaglutide','mash','tx',pop='非肝硬化 MASH，中重度纤维化（F2–F3）（Wegovy）',us='accel',usd='2025-08-15',trial='ESSENCE',src=WG,conf='A')
r('oral_semaglutide','obesity','tx',pop='成人肥胖或超重（Wegovy 口服片）',us='approved',usd='2025-12-22',trial='OASIS 4',src=f'{WG} | {RX}',conf='A')
r('tirzepatide','t2d','tx',pop='成人 2 型糖尿病（Mounjaro）',us='approved',usd='2022-05-13',trial='SURPASS',src=ZB,conf='A')
r('tirzepatide','obesity','tx',pop='成人肥胖或超重伴合并症（Zepbound）',us='approved',usd='2023-11-08',trial='SURMOUNT',src=ZB,conf='A')
r('tirzepatide','osa','tx',pop='伴肥胖的成人中重度阻塞性睡眠呼吸暂停（Zepbound）',us='approved',usd='2024-12-20',trial='SURMOUNT-OSA',src=ZB,conf='A')
r('a_lilly_foundayo_orforglipron','obesity','tx',pop='成人肥胖或超重（口服小分子 GLP-1）',us='approved',usd='2026-04-01',trial='ATTAIN-1',src=RX)
r('cagrisema','obesity','tx',drug_name='CagriSema',drug_en='cagrilintide/semaglutide',drug_mod='pep',us='filed',usd='2025-12',trial='REDEFINE 1',src=RX,note='公司预计美国 2026 年四季度决定；REDEFINE 4 对替尔泊肽未达非劣效')
r('a_lilly_ly3437943','obesity','tx',us='p3',trial='TRIUMPH-1',src=RX,note='礼来计划 2027 年一季度递交；FDA 与礼来对申请路径（505）有分歧')
r('a_amgen_maridebart_cafraglutide_amg_','obesity','tx',pop='每月一次',us='p3',trial='MARITIME',src=RX)
r('a_bi_bi_456906','obesity','tx',us='p3',trial='SYNCHRONIZE-1',src=RX,note='III 期阳性，公司称可能 2026 年递交')
r('a_novo_amycretin','obesity','tx',us='p3',trial='AMAZE',src=RX,note='2026 年启动 III 期（口服与注射）')
r('mazdutide','obesity','tx',drug_name='玛仕度肽',drug_en='mazdutide',drug_mod='pep',cn='approved',cnd='2025',src=MZ,note='信达生物；新华网 2025-10-31 报道已获批体重管理与 2 型糖尿病，具体日期待补')
r('mazdutide','t2d','tx',cn='approved',cnd='2025',src=MZ,note='同上')
r('telisotuzumab_vedotin','nsclc','l2',drug_name='Emrelis（telisotuzumab vedotin）',drug_en='telisotuzumab vedotin',drug_mod='adc',sub='nsclc:met_oe',pop='c-Met 蛋白高表达、非鳞、EGFR 野生型，既往治疗后',us='accel',usd='2025-05',trial='LUMINOSITY',src=BJ)
r('datopotamab_deruxtecan','nsclc','l2',sub='nsclc:egfr',pop='EGFR 突变，既往 EGFR 靶向治疗和含铂化疗后',us='accel',usd='2025',trial='TROPION-Lung05',src=BJ)
r('sunvozertinib','nsclc','l2',sub='nsclc:egfr_ex20',pop='EGFR 20 外显子插入，含铂化疗后',us='approved',usd='2026-10-23',trial='WU-KONG1B',src=f'{BJ} | {TO}',note='2025 年加速批准；2026-10-23 的 FDA 决定按新闻记为批准，是否为转常规待核实')
r('taletrectinib','nsclc','any',sub='nsclc:ros1',pop='ROS1 阳性',us='approved',usd='2025',trial='TRUST-I / TRUST-II',src=BJ,note='线数待核实')
r('zongertinib','nsclc','l2',sub='nsclc:her2',pop='HER2 酪氨酸激酶区激活突变、非鳞，既往系统治疗后',us='accel',usd='2025',trial='Beamion LUNG-1',src=BJ)
r('zongertinib','nsclc','l1',sub='nsclc:her2',pop='HER2 酪氨酸激酶区激活突变、非鳞，初治',us='accel',usd='2026',src=AA,note='2026 年一季度')
r('a_bayer_sevabertinib_bay_2927088','nsclc','l2',sub='nsclc:her2',pop='HER2 突变、非鳞，既往治疗后',us='accel',usd='2025',src=BJ)
r('a_bayer_sevabertinib_bay_2927088','nsclc','l1',sub='nsclc:her2',pop='HER2 突变，初治',us='accel',usd='2026-09',src=TO)
r('zidesamtinib','nsclc','l2',drug_name='Jideytro（zidesamtinib）',drug_en='zidesamtinib',drug_mod='sm',sub='nsclc:ros1',pop='ROS1 阳性局部晚期或转移，既往治疗后',us='approved',usd='2026-07-22',trial='ARROS-1',src=ZD,note='加速或常规未注明')
r('adebrelimab','nsclc','periop',drug_name='阿得贝利单抗',drug_en='adebrelimab',drug_mod='ab',sub='nsclc:io',pop='可切除 II、IIIA、IIIB 期',ptext='含铂化疗',cn='approved',cnd='2026-06',src=AD,note='恒瑞；2026-06-25 公告，批准日期为公告前不久')
r('a_merck_mk_2870','nsclc','l2',sub='nsclc:egfr',pop='EGFR 突变，EGFR-TKI 及含铂化疗后',cn='approved',src=L163,note='芦康沙妥珠单抗（科伦博泰）；据 2025-07-01 盘点，日期待补')
r('amivantamab','nsclc','l1',sub='nsclc:egfr_ex20',ptext='卡铂 + 培美曲塞',cn='approved',trial='PAPILLON',src=L163,note='据 2025-07-01 盘点，日期待补')
r('amivantamab','nsclc','l2',sub='nsclc:egfr',pop='非鳞，EGFR-TKI 治疗中或后进展',ptext='卡铂 + 培美曲塞',cn='approved',trial='MARIPOSA-2',src=L163,note='据 2025-07-01 盘点，日期待补')
r('serplulimab','nsclc','l1',drug_name='斯鲁利单抗',drug_en='serplulimab',drug_mod='ab',sub='nsclc:io',pop='鳞状，不可切除局部晚期或转移',ptext='卡铂 + 白蛋白紫杉醇',cn='approved',src=L163,note='据 2025-07-01 盘点，日期待补')
r('fulzerasib','nsclc','l2',drug_name='氟泽雷塞',drug_en='fulzerasib',drug_mod='sm',sub='nsclc:kras',cn='approved',src=L163,note='据 2025-07-01 盘点，日期待补')
r('garsorasib','nsclc','l2',drug_name='格索雷塞',drug_en='garsorasib',drug_mod='sm',sub='nsclc:kras',cn='approved',src=L163,note='据 2025-07-01 盘点，日期待补')
r('a_allist_glecirasib','nsclc','l2',sub='nsclc:kras',cn='approved',src=L163,note='据 2025-07-01 盘点，日期待补')
cols=['drug','drug_name','drug_en','drug_mod','disease','disease_name','disease_area','subtype','setting','population','partners','partners_text','us_status','us_date','cn_status','cn_date','trial','nct','sources','conf','note']
out=os.path.join(os.path.dirname(os.path.abspath(__file__)),'seed_claude_web.csv')
with open(out,'w',encoding='utf-8',newline='') as f:
    w=csv.DictWriter(f,fieldnames=cols); w.writeheader()
    for x in rows: w.writerow({c:x.get(c,'') for c in cols})
print(len(rows),'rows →',out)
