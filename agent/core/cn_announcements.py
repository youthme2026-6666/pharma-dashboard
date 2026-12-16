"""中国公司（港股、A 股）的公告 → 关键事件。

来源：有 A 股的公司取巨潮（A+H 公司在港股发的多是 A 股公告的转发），只有港股的取披露易中文版（繁体转简体，
对照表 agent/core/hant.json 由 macOS 的 ICU 转换 Hant-Hans 逐字生成）。从 2023 年起，每天更新一次，
结果存在 state/<公司>/announcements.json（随 state/ 由工作流提交），生成页面时读。
"""
import datetime as dt
import hashlib
import json
import os
import re

_HANT = None


def to_hans(text):
    global _HANT
    if _HANT is None:
        with open(os.path.join(os.path.dirname(__file__), "hant.json"), encoding="utf-8") as f:
            _HANT = json.load(f)
    return "".join(_HANT.get(c, c) for c in text or "")


# 标题前后的套话：去掉后就是页面上的事件标题（其余照原文）
_HEAD = re.compile(r"^(?:内幕消息公告及海外监管公告|海外监管公告|内幕消息公告|内幕消息|自愿性?公告|自愿披露|澄清公告|公告)\s*[-–—－:：]?\s*")
_FIRM = re.compile(r"^[一-龥（）()]{2,30}?(?:股份有限公司|有限公司)(?=关于|自愿|[:：\s\-－—]|$)")     # 只去开头的发布人全称，不去标题中间提到的公司
_TAIL = re.compile(r"(?:的)?(?:自愿性?信息披露|自愿性?披露|自愿性?|提示性|进展|进一步)?公告$")

# 先认药物监管、临床和业绩预告快报（标题里写得最具体），再排除例行公告，最后认交易、融资等（这些词在例行公告里也常见）
_DRUG = [
    ("定价与可及", r"医保目录|国家医保|基本药物目录|基本药品目录|集中采购|集采|中标|商保"),
    ("临床", r"达到.{0,12}终点|主要终点|研究结果|研究数据|临床数据|公布.{0,30}(?:结果|数据)|(?:结果|数据).{0,6}(?:公布|发布|发表|亮相)|"
             r"研究成果|积极进展|临床试验的最新情况|临床(?:试验|研究)进展|临床试验总结报告|口头报告|"
             r"(?<![A-Za-z])(?:ASCO|ESMO|ASH|WCLC|AACR|EHA|EASL|ADA|AASLD|SABCS|ESC|ERS|ATS|ECO|CSCO|NEJM|Lancet|JAMA)(?![A-Za-z])|"
             r"柳叶刀|新英格兰|顶线|读出|期中分析|阳性结果|完成.{0,6}期临床(?:研究|试验)"),
    ("管线", r"临床试验(?:申请)?.{0,10}(?:批准|受理|获批|默示许可)|临床申请|开展.{0,6}临床|临床试验批|药物临床试验|进入.{0,10}临床|首例|完成.{0,8}入组|"
             r"临床(?:试验|研究).{0,16}(?:启动|开展|开始)|启动.{0,16}临床|(?<![A-Za-z])IND(?![A-Za-z])|临床试验通知书|批准开展.{0,10}临床|首[个家].{0,4}(?:研究)?中心|"
             r"提名.{0,40}(?:临床前候选|候选化合物|候选药物|候选分子|激动剂|拮抗剂|降解剂|抑制剂)"),
    ("获批", r"药品注册证书|注册批件|注册批准|一致性评价|医疗器械注册证|注册证|获批上市|批准上市|(?:上市|生产|补充)申请.{0,8}(?:批准|获批)|上市许可.{0,8}(?:批准|获批)|"
             r"(?:常规|附条件|完全)批准|获(?:得)?.{0,20}(?:FDA|EMA|欧盟|欧洲|美国|日本|国家药品监督管理局|国家药监局|NMPA|药监局).{0,12}(?:批准|获批)|获批|(?<!授出)上市批准|^批准|批准.{0,40}上市申请|"
             r"(?:FDA|欧盟委员会|欧洲委员会|PMDA|药品监督管理局|药监局|NMPA)(?:已|相继|正式)*(?:批准|授予.{0,6}上市)|紧急使用"),
    ("申报", r"上市申请|上市许可申请|生产注册|补充申请|新适应症.{0,10}申请|\b(?:s?NDA|s?BLA|MAA)\b|优先审评|突破性治疗|孤儿药|快速通道|审评|"
             r"许可申请|上市许可|积极意见|CHMP|突破性疗法|优先药物|PRIME|新药申请|注册申请(?!.{0,30}(?:证券监督|证监会|债券))"),
    ("财报披露", r"业绩预告|业绩快报|盈利警告|盈利预告|盈利预警|盈利预喜|正面盈利|负面盈利|经营数据|主要经营情况|业绩简报|预计.{0,4}(?:亏损|盈利|利润)|产品收入|收入.{0,4}最新消息"),
]
_ROUTINE = re.compile(
    r"董事|监事|股东(?:大)?会|会议|章程|制度|规则|细则|年度报告|季度报告|半年度报告|中期报告|年报|中报|摘要|募集资金|担保|回购|购回|激励|"
    r"归属|限售|上市流通|核查意见|保荐|持股|减持|增持|质押|理财|日常关联|持续关连|关联交易|关连交易|选举|聘|辞职|离任|ESG|社会责任|可持续|"
    r"投资者关系|英文|权益分派|利润分配|分红|股息|派息|月报表|翌日披露|委任|通函|代表表格|股份计划|奖励|说明会|会计师|授信|套期保值|外汇|衍生品|"
    r"证券变动|股份变动|注销|库存股|债权人|核心技术人员|内部控制|内控|审计|法律意见|财务顾问|问询|回复|更正|取消|延期|修订|备查|承诺|"
    r"薪酬|资金占用|自查|网上|路演|投票|表决|登记|转股|稳定股价|估值提升|质量回报|提质增效|行动方案|捐赠|注册资本|营业执照|地址|电话|"
    r"证券简称|更名|名称|致非登记|通知信函|申请表格|翌日|展示文件|组织章程|公司资料|海外监管公告$|^自愿公告$|^公告$|"
    r"购股权|受限制股份|股份单位|购买股份|中期业绩|年度业绩|末期业绩|止六个月|止年度|股价及成交量|不寻常波动|职权范围|公司秘书|授权代表|"
    r"股东周年|股东特别|环境、社会及管治|业绩公告|暂停办理|过户|结果公告|章程|"
    r"指数|成份股|港股通|稳定价格|全流通|复牌|停牌|暂停买卖|首席财务官|首席执行官|更换|现金管理|营业收入扣除|募投|物业租赁|生产经营情况|"
    r"^H股|H股公告|境内同步披露|异常波动|权益变动|一致行动|持续督导|跟踪报告|检查报告|评估报告|决算|财务报告|政策》|管理办法|草案|"
    r"职工代表|员工|借款|专利|聆讯|资料集|私募|高级管理人员|辞任|规范》|举报|反腐败|"
    r"询价转让|股东.{0,6}(?:转让|配售|减持)|主要股东|核查报告|之补充$|补充公告|财务资助|最近五年|"
    r"会计政策|会计估计|公司标志|公司通讯|投资者热线|股东回报|占用资金|设立全资子公司|财务负责人|总经理|高管|资金池|生产经营正常|相关事项的说明|"
    r"股份标记|股份购买计划|沪港通|深港通|投资基金|合伙企业|股权划转|专项说明|专项报告|大会简报|^联合(?:公告)?$|讣告|哀悼|开放日|"
    r"存款|结构性|^须予披露(?:的)?交易$|^(?:业务发展最新情况|业务最新进展|业务更新|本集团创新发展的最新进展|最新进展|内幕信息)$")
# 披露易的分类：只有这些分类下的公告可能是事件（规则先认药物监管和临床，不受分类限制）
_KEEP_CAT = re.compile(r"业务发展|内幕消息|须予披露|主要交易|非常重大|关连交易|配售|发行|分拆|收购|诉讼|杂项|海外监管公告|自愿|盈利|其他")
_OTHER = [
    ("并购", r"收购|出售|转让|分拆|吸收合并|合并|控制权|重组|须予披露|主要交易|非常重大|剥离|处置|交割"),
    ("合作", r"许可协议|授权许可|独家许可|许可|授权.{0,8}(?:协议|合作|引进)|对外授权|独家授权|合作|里程碑|商业化|共同开发|联合开发|引进|产品相关权益|合资|联盟|选择权|经销|推广协议|销售协议|代理协议"),
    ("融资", r"配售|认购.{0,6}股份|认购新股|一般(?:性)?授权.{0,6}发行|发行.{0,20}(?:股|债|票据|证券)|债券|可转换|可换股|募资|融资|REITs|资产支持|H股.{0,6}上市|"
             r"配股|定增|非公开发行|向特定对象发行|股份发行|发行价格|境外上市外资股|H股.{0,10}(?:发行|上市)|A股.{0,6}上市|科创板.{0,4}上市|招股"),
    ("产能", r"生产基地|工厂|产能|投产|GMP|厂房|建设项目|生产线|(?:FDA|EMA|PMDA).{0,6}(?:现场)?检查"),
    ("重大事项", r"诉讼|和解|仲裁|立案|处罚|调查|警示函|1260H|实体清单|减值|停产|召回|事故"),
]
_DRUG = [(t, re.compile(p)) for t, p in _DRUG]
_OTHER = [(t, re.compile(p)) for t, p in _OTHER]


def subject(title, company_names=()):
    """去掉“自愿公告 -”“关于…的公告”和公司全称，剩下的原文作页面上的事件标题。"""
    t = (title or "").strip()
    for _ in range(3):
        t = _HEAD.sub("", t).strip()
    t = _FIRM.sub("", t).strip()
    for name in company_names:
        if name and t.startswith(name):
            t = t[len(name):].strip()
    t = t.lstrip(" ：:-–—")
    t = re.sub(r"^(?:自愿披露)?(?:关于)?", "", t)
    t = _TAIL.sub("", t).strip(" -–—：:")
    return t


def classify(text, cat=""):
    """事件标题 → 细类；例行公告返回 None；认不出返回 ""（排队让模型判断）。cat 是披露易的分类（巨潮没有）。"""
    if not text or re.search(r"全流通|联交所授出", text):
        return None                            # 标题只有“内幕消息”这类套话、H 股全流通获批：不列
    for kind, rx in _DRUG:
        if rx.search(text):
            return kind
    if _ROUTINE.search(text) or (cat and not _KEEP_CAT.search(cat)):
        return None
    for kind, rx in _OTHER:
        if rx.search(text):
            return kind
    return ""


_CODE = re.compile(r"(?<![A-Za-z0-9\-‑])[A-Z][A-Za-z]{1,7}(?:[-‑][A-Z]{1,2}(?=\d))?(?:[-‑]|\s(?!(?:19|20)\d\d\b))?\d{2,6}[A-Za-z]{0,2}(?:[-‑]\d{1,3})?(?![A-Za-z0-9])")
_INN = re.compile(r"(?<![A-Za-z])[A-Za-z][a-z]{3,}(?:mab|ib|tide|cept|stat|tug)(?![A-Za-z])")          # 英文通用名：senaparib、toripalimab
_NOT_CODE = re.compile(r"(?i)^(?:CHO|HER|PD|IL|CD|EGFR|HPV|RSV|GLP|GIP|ESMO|ASCO|WCLC|AACR|NMPA|FDA|EMA|CSCO|COVID|KRAS|CLDN|TROP|ADC|"
                       r"ADA|EHA|ESC|ASH|ERS|ATS|ECO|AASLD|SABCS|EASL|FY|ICH)[-‑\s]?\d")
_FORM = r"(?:单抗|抗体|偶联物|注射液|缓释片|肠溶片|片|胶囊|疫苗|颗粒|吸入用粉末|粉末|干混悬剂|混悬剂|混悬液|贴片|乳膏|凝胶|滴眼液|吸入剂|喷雾剂|口服液|溶液)"
_STEM = r"(?:替尼|西普|肽|格列净|格列汀|他汀|沙坦|昔布|霉素|沙星|韦)"          # 没写剂型的通用名常见词尾（泰它西普、宗艾替尼）
_NAME = re.compile(r"(?:注射用)?[\u4e00-\u9fa5A-Za-z0-9·\-]{1,30}?(?:" + _FORM + r"+(?!类)(?:（[^（）]{1,20}）)?|" + _STEM + r"(?![\u4e00-\u9fa5]{0,3}(?:钠|钾|钙|镁|盐|酸)|" + _FORM + r"))"
                   r"|注射用(?:[A-Za-z0-9\-]{2,20}|[\u4e00-\u9fa5]{2,12}?)(?=（|\(|获|的|用于|在|开展|联合|治疗|$)")
_LEAD = re.compile(r"^(?:\d类|关于|有关|提名|公司|本公司|子公司|控股子公司|全资子公司|下属子公司|控股孙公司|自主产品|核心产品|产品|创新药|新药|在研药物|自主研发的?|"
                   r"一类新药|取得|获得|ADC|TROP2|HER2)+")
_BEFORE = re.compile(r".*(?:的|批准|受理|获得|获|研发|签发|提交|疗法|药物|首个|首款)")   # 药名前面常见的词：取它后面的部分
_AFTER = re.compile(r"联合|对比|对照|用于|治疗|与|和|及|在|于|靶向|单克隆抗体|双特异性|抗体药物|国家|监督管理局|药监局|申请")   # 还连着这些词就不是药名
_BRAND = re.compile(r"^([\u4e00-\u9fa5]{2,6})®?\s*[（(]([^（）(),，/、]{2,24})(?:[，,][^（）()]*)?[）)]")      # 达伯舒（信迪利单抗注射液）、捷帕力（匹妥布替尼）
_TAG = re.compile(r"「([^」]*)」")
_BRAND_IN = re.compile(r"[\u4e00-\u9fa5]{2,6}®?\s*[（(]([\u4e00-\u9fa5]{2,10})[，,][^（）()]*[）)]")   # 批准开坦尼 (卡度尼利，PD-1/CTLA-4)
_LEADING = re.compile(r"^([\u4e00-\u9fa5]{2,6}?)(?:联合|对比|单药|用于|治疗)")                         # 依沃西联合化疗对比…
_NOT_LEADING = re.compile(r"公司|集团|本|我们|国家|中国|全球|首个|新型|创新|一线|二线|晚期")


def _clean_name(raw):
    paren = re.search(r"（([^（）]*)）$", raw)
    if paren and re.search(r"[\u4e00-\u9fa5]", paren.group(1)):      # 括号里是说明（双链小干扰RNA药物、CHO细胞）时去掉，规格（6M）留下
        raw = raw[:paren.start()]
    name = _LEAD.sub("", _BEFORE.sub("", raw))
    if _AFTER.search(name) or len(name) < 3 or name.startswith("抗") or re.fullmatch(_FORM + "+", name) \
            or re.fullmatch(r"[-A-Za-z0-9\s]{1,5}" + _FORM + "+", name) or re.search(r"特异性|偶联|单克隆|小分子|融合蛋白|核酸", name) or not re.match(r"[\u4e00-\u9fa5A-Z]|\d+价", name):
        return ""                           # “依沃西联合化疗对比替雷利珠单抗”“抗PCSK9单抗”“-H3抗体”这类不当药名
    return name


def drug_of(text):
    """标题里的药名或研发代号（尽量取，取不到返回空）：带剂型的中文药名优先，其次研发代号。"""
    b = _BRAND.match(text)
    if b and re.search(_FORM + "$", b.group(1)):             # 氘索昔替尼片(HS-10374)：括号外就是药名
        return b.group(1)
    if b and re.search(r"[\u4e00-\u9fa5]", b.group(2)):     # 捷帕力（匹妥布替尼）：括号里是通用名
        return b.group(2)
    # 「」里是靶点或类别（「PAN-KRAS抑制剂」）时去掉，是药名（「罗伐昔替尼片」）时留下
    plain = re.sub(r"[《》“”]", "", _TAG.sub("", text))
    name = next((n for n in (_clean_name(m.group(0)) for m in _NAME.finditer(plain)) if n), "")
    if name:
        return name
    b = _BRAND_IN.search(text)
    if b and not re.search(r"药物|抗体|疫苗|抑制剂|激动剂", b.group(1)):
        return b.group(1)
    tags = [t for t in _TAG.findall(text) if not re.search(r"剂|ADC|ASO|siRNA|mRNA|抗体|靶向|偶联|蛋白|疫苗|/", t)
            and re.fullmatch(r"[\u4e00-\u9fa5A-Za-z0-9\-（）()·\s]{2,24}", t)]
    if tags:                                   # 「宗艾替尼」「注射用重组人凝血因子VIIA N01」
        return tags[0].strip()
    inn = _INN.search(text)
    if inn:
        return inn.group(0)
    code = next((re.sub(r"\s", "", c.group(0)) for c in _CODE.finditer(text) if not _NOT_CODE.match(c.group(0))), "")
    if re.match(r"^[A-Za-z]+\d+[-‑]\d{3}$", code):       # AK112-306 这类是试验编号：取药的代号 AK112
        code = re.split(r"[-‑]", code)[0]
    lead = _LEADING.match(text)
    return code or (lead.group(1) if lead and not _NOT_LEADING.search(lead.group(1)) else "")


_FIELD = re.compile(r"(?:药品|药物|产品)(?:通用)?名称\s*[:：]\s*(.{1,40}?)\s*(?:剂\s*型|申请事项|规\s*格|注册分类|受\s*理\s*号|英文名|商品名|"
                    r"[，。；]|$)")
# 复星：“研发的斯鲁利单抗注射液（欧盟商品名：…，以下简称“该药品”）”“汉利康®（即利妥昔单抗注射液，以下简称“该药品”）”
_ALIAS = re.compile(r"(?:关于|就|同意|研发的)\s*([^，。；、（）“”\s][^，。；、（）“”]{1,38}?)\s*（([^（）]{0,80}?)以\s*下\s*简\s*称")
_INNER = re.compile(r"^\s*(?:即|通\s*用\s*名\s*[:：])\s*([^，,；;]{2,30}?)\s*[，,；;]")
_ISSUED = re.compile(r"核准签发(?:的|关于)?\s*([^《》。；：]{2,160}?)\s*的?\s*《")     # 核准签发关于 A、B 的《药物临床试验批准通知书》
_SECTION = re.compile(r"二、\s*([^，。；、（）]{2,40}?)\s*的\s*(?:基本信息|注册信息|基本情况)")    # 复星：“二、HLX49 的基本信息及研究情况”
_CJK_GAP = re.compile(r"(?<=[\u4e00-\u9fa5])\s+|\s+(?=[\u4e00-\u9fa5])")


def drugs_in_text(text):
    """公告正文里的药名：“药物名称：RSS0343 胶囊”（恒瑞）、“就注射用那库巴坦（…以下简称“该药品”）”（复星）。
    名字由程序从原文里读出，不经过模型；读不出返回空列表。"""
    text = re.sub(r"\s+", " ", text or "")
    out = []
    for rx in (_FIELD, _ISSUED, _SECTION, _ALIAS):
        for m in rx.finditer(text):
            if rx is _ALIAS:
                inner = _INNER.match(m.group(2))
                names = [inner.group(1) if inner else m.group(1)]
            else:
                names = re.split(r"[、，,]|和|及", m.group(1)) if rx is _ISSUED else [m.group(1)]
            for name in names:
                _add(out, name)
        if out:
            break
    return out[:4]


def _add(out, raw):
    name = re.sub(r"\s*-\s*", "-", re.sub(r"^(?:同意|关于)", "", _CJK_GAP.sub("", raw).strip(" ：:")).replace("®", ""))
    if 2 <= len(name) <= 30 and re.search(r"[\u4e00-\u9fa5A-Za-z0-9]", name) and not re.search(r"公司|集团|本公告|简称|国家|药监局|^该|^本|^所|^相关|^药品|^药物|^靶向|^抗|药物$", name) \
            and name not in out:
        out.append(name)


# ---- 更新（每天的维护流程里，联网）和读取（生成页面时，不联网） ----

SINCE = dt.date(2023, 1, 1)
OVERLAP = 45            # 每天只重查最近 45 天（公告偶尔晚几天出现在检索结果里）；规则改了就从头重查
TYPES = ["获批", "申报", "临床", "管线", "并购", "合作", "融资", "重大事项", "产能", "定价与可及", "财报披露"]
SOURCE = {"cninfo": "巨潮公告", "hkex": "披露易公告"}
_NAMED = ("获批", "申报", "临床", "管线")


def rules_hash():
    """分类和读正文药名的规则一变，下次就从头重查（正文读出过药名的不再读，没读出的再读一次）。"""
    text = json.dumps([[t, r.pattern] for t, r in _DRUG + _OTHER] + [r.pattern for r in (_ROUTINE, _HEAD, _FIRM, _TAIL)] + [r.pattern for r in (_FIELD, _ISSUED, _SECTION, _ALIAS)],
                      ensure_ascii=False)
    return hashlib.sha1(text.encode("utf-8")).hexdigest()[:12]


def _id(url):
    return "ann-" + hashlib.sha1(url.encode("utf-8")).hexdigest()[:12]


def _names(co):
    return tuple(n for n in (co.get("name_zh"), co.get("short_zh"), co.get("name_cn")) if n)


def _path(state_dir):
    return os.path.join(state_dir, "announcements.json")


def load(state_dir):
    try:
        with open(_path(state_dir), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


ASK = ("下面是一家中国药企的公告标题（已去掉“自愿公告”“关于…的公告”这类套话），程序的规则认不出是什么事件。逐条判断类型："
       "获批（药品或器械获批上市、获得注册证）、申报（递交或受理上市申请、获得突破性治疗等审评资格）、临床（公布临床试验结果）、"
       "管线（临床试验获批、开始、入组）、并购（收购、出售、分拆）、合作（许可、授权、合作、里程碑）、融资（发行股票或债券、配售）、"
       "重大事项（诉讼、处罚、减值、被列入或移出制裁名单等）、产能（生产基地、产线）、定价与可及（医保、集采）、财报披露（业绩预告、快报）；"
       "公司治理、股东和股份变动、例行披露等不算事件的，填“例行”。product 填标题里原样出现的药名或研发代号，没有就填空字符串。"
       "只按标题判断，不猜标题里没有的内容。")
SCHEMA = {"type": "object", "required": ["items"], "properties": {"items": {"type": "array", "items": {
    "type": "object", "required": ["id", "type", "product"],
    "properties": {"id": {"type": "string"}, "type": {"type": "string", "enum": TYPES + ["例行"]}, "product": {"type": "string"}}}}}}


def judge(items, answer):
    """排队答案 → {id: {type, product}}：编号要是问过的、类型在范围里、药名要原样出现在标题里，否则这一条不用。"""
    asked = {x["id"]: x["title"] for x in items}
    out = {}
    for a in (answer or {}).get("items") or []:
        i, kind, prod = a.get("id"), a.get("type"), (a.get("product") or "").strip()
        if i not in asked or kind not in TYPES + ["例行"] or (prod and prod.casefold() not in asked[i].casefold()):
            continue
        out[i] = {"type": None if kind == "例行" else kind, "product": prod}
    return out


def update(co, ctx, res, ad):
    """用这家公司自己的适配器（A 股和 A+H 公司是巨潮，只有港股的是披露易）取公告标题，留下不是例行公告的，
    存进 state/<公司>/announcements.json；规则认不出的排队给模型。网络失败只记提醒（下次再试），已存的结果照用。"""
    from . import llmq
    state_dir = ctx.state_dir(co["id"])
    old = load(state_dir)
    full = old.get("rules") != rules_hash() or old.get("source") != ad.__name__.rsplit(".", 1)[-1] or not old.get("fetched")
    since = SINCE if full else max(SINCE, dt.date.fromisoformat(old["fetched"]) - dt.timedelta(days=OVERLAP))
    try:
        got = ad.announcements(co, ctx, ad.make_http(ctx), {}, res, since)
    except Exception as e:  # noqa: BLE001 —— 网络问题只提醒
        res.warnings.append("公告标题没取到（%s），关键事件沿用上次的结果" % e)
        return
    # 只读巨潮公告的正文：A 股的药品公告有固定格式（“药物名称：…”）；披露易的 PDF 不少字体编码读出来是乱码，不读
    bodies = ad.__name__.rsplit(".", 1)[-1] == "cninfo"
    keep = {} if full else {x["id"]: x if bodies else {k: v for k, v in x.items() if k != "drug"} for x in old.get("items", [])}
    read = {x["id"]: x["drug"] for x in old.get("items", []) if x.get("drug") and bodies}   # 从头重查时，读出过药名的不再读
    for x in got:
        text = subject(x["title"], _names(co))
        if classify(text, x.get("cat", "")) is None:
            continue
        i = _id(x["url"])
        keep[i] = {"id": i, "date": x["date"], "title": x["title"], "cat": x.get("cat", ""), "url": x["url"]}
        if i in read:
            keep[i]["drug"] = read[i]
    # 获批、申报、临床、管线的公告标题没写药名时（恒瑞、复星的标题都是“获得药物临床试验批准通知书”这类），从正文读药名
    from ..adapters import cn_pdf
    http, misses = ad.make_http(ctx), 0
    for x in keep.values() if bodies else ():
        text = subject(x["title"], _names(co))
        if "drug" in x or classify(text, x.get("cat", "")) not in _NAMED or drug_of(text):
            continue
        try:
            x["drug"] = "、".join(drugs_in_text(cn_pdf.announcement_text(http, x["url"])))
        except Exception:  # noqa: BLE001 —— 下载或读 PDF 失败：下次再试
            misses += 1
    if misses:
        res.warnings.append("%d 份公告正文没读到（下次再试），这些事件的产品一栏暂时写“见原文”" % misses)
    items = sorted(keep.values(), key=lambda x: (x["date"], x["id"]), reverse=True)
    judged = {k: v for k, v in (old.get("judged") or {}).items() if k in keep}
    unknown = [{"id": x["id"], "date": x["date"], "title": subject(x["title"], _names(co))} for x in items
               if classify(subject(x["title"], _names(co)), x.get("cat", "")) == "" and x["id"] not in judged]
    if unknown:
        key = "ann-" + hashlib.sha1(" ".join(sorted(u["id"] for u in unknown)).encode()).hexdigest()[:10]
        r = ctx.llm(co["id"]).with_key(key, "公告分类", supersede="ann-")
        try:
            data = r.respond(ASK, json.dumps(unknown, ensure_ascii=False, indent=1), schema=SCHEMA).get("data")
            got_judged = judge(unknown, data)
            for k, v in got_judged.items():
                judged[k] = dict(v, by=r.who())
            r.clear(key)
            if len(got_judged) < len(unknown):
                res.warnings.append("公告分类：%d 条答案没过核对，下次再问" % (len(unknown) - len(got_judged)))
        except llmq.Pending:
            res.notes.append(("公告分类", ["%d 条公告标题规则认不出，已排队等模型判断" % len(unknown)]))
    else:
        llmq.clear(ctx, co["id"], "ann-")          # 规则都认得了：之前排队的问题已过时
    rec = {"source": ad.__name__.rsplit(".", 1)[-1], "rules": rules_hash(), "since": SINCE.isoformat(),
           "fetched": ctx.today.isoformat(), "items": items, "judged": judged}
    if {k: v for k, v in rec.items() if k != "fetched"} != {k: v for k, v in old.items() if k != "fetched"} or full:
        os.makedirs(state_dir, exist_ok=True)
        with open(_path(state_dir), "w", encoding="utf-8") as f:
            json.dump(rec, f, ensure_ascii=False, indent=1)
            f.write("\n")


def events(state_dir, co):
    """生成页面时读：已存的公告 → 关键事件记录（类型按现在的规则或核对过的模型答案）。"""
    rec = load(state_dir)
    judged, basis = rec.get("judged") or {}, SOURCE.get(rec.get("source"), "公司公告")
    out = []
    for x in rec.get("items", []):
        text = subject(x["title"], _names(co))
        kind = classify(text, x.get("cat", ""))
        product = drug_of(text) or re.sub(r"\s*-\s*", "-", x.get("drug", ""))
        if kind == "":
            j = judged.get(x["id"])
            if not j:
                continue
            kind, product = j["type"], j.get("product") or product
        if not kind:
            continue
        out.append({"id": x["id"], "date": x["date"], "type": kind, "title": text, "url": x["url"], "product": product,
                    "basis": basis})
    return out
