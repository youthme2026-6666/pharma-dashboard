"""公司管线的公共词表：阶段写法、药物形态、治疗领域、事件类型。归并逻辑在 pipebuild.py（v2：原始记录 → 名录 → 条目 → 变化 → 评估）。"""
import datetime
import re

from .indications import Resolver, low, norm, slug
from .deals_trials import companies, find_company, sources_of

PIPE_COLS = ['company', 'asset', 'code', 'inn', 'brand', 'drug', 'indication', 'disease', 'phase', 'region', 'mechanism', 'modality',
             'area', 'partner', 'since', 'status', 'source', 'source_title', 'source_kind', 'conf', 'note', 'event']
PHASE_ORDER = ['preclin', 'p1', 'p2', 'p3', 'filed', 'approved']
PIPE_PHASE = [
    ('approved', r'^(?:approved|launched|marketed|上市|已上市|获批|已获批)$|^(?:p4|phase\s*(?:4|iv)(?![0-9iv])|(?:iv|4|四)\s*期)'),
    ('filed', r'^(?:filed|submitted|submission|registration|under review|regulatory review|nda|bla|maa|申报|申报中|已申报|上市申请|nda/bla)'),
    ('p3', r'^(?:p3|phase\s*(?:3|iii)(?![0-9i])|(?:iii|3|三)\s*期)'),
    ('p2', r'^(?:p2|phase\s*(?:2|ii)(?![0-9i])|(?:ii|2|二)\s*(?:/\s*(?:iii|3)\s*)?期)'),
    ('p1', r'^(?:p1|phase\s*(?:1|i)(?![0-9i])|(?:i|1|一)\s*(?:/\s*(?:ii|2)\s*)?期|phase\s*0)'),
    ('preclin', r'^(?:preclin|preclinical|ind-enabling|discovery|临床前)'),
]
# 期间里写的 “Phase 2/3”“I/II 期” 取较低的阶段（保守），原文写在 note 里方便核对
MOD_SYN = {'sm': ['small molecule', 'sm', '小分子'], 'pep': ['peptide', 'pep', '多肽'], 'ab': ['antibody', 'mab', 'monoclonal antibody', 'bispecific', 'protein', 'biologic', 'ab', '抗体', '双抗', '蛋白'],
           'adc': ['adc', 'antibody-drug conjugate', 'antibody drug conjugate', '偶联'], 'na': ['sirna', 'rnai', 'antisense', 'oligonucleotide', 'aso', 'na', '寡核苷酸'],
           'mrna': ['mrna'], 'gene': ['gene therapy', 'gene editing', 'aav', 'gene', '基因治疗', '基因编辑'], 'cell': ['cell therapy', 'car-t', 'car t', 'cell', '细胞治疗'],
           'rad': ['radioligand', 'radiopharmaceutical', 'rlt', 'rad', '放射性']}
AREA_RULES = [  # (领域, 适应证或公司写的领域里出现的词)；先看适应证（更具体），再看公司的领域；血液肿瘤归肿瘤
    ('onc', r'oncolog|cancer|tumou?r|carcinoma|lymphoma|leuka?emia|myeloma|melanoma|sarcoma|glioma|nsclc|sclc|neoplas|myelodysplastic|肿瘤|癌|瘤|白血病|淋巴'),
    ('meta', r'metabol|diabet|obes|weight|mash|nash|steatohep|lipodystroph|hypoglyc|代谢|糖尿病|肥胖|减重|脂肪肝'),
    ('cv', r'cardi|heart|hypertens|lipid|cholesterol|atheroscl|thromb|stroke|amyloid cardiomyopathy|lp\(a\)|心血管|心衰|高血压|血脂|血栓'),
    ('neuro', r'neuro|alzheimer|parkinson|schizophren|depress|psychiat|epilep|migraine|pain|sclerosis lateral|als\b|huntington|神经|精神|阿尔茨海默|帕金森|抑郁|癫痫|偏头痛|疼痛'),
    ('inf', r'infect|vaccin|virus|viral|hiv|hepatitis b|hbv|rsv|influenza|covid|bacteria|antibiot|fung|感染|疫苗|病毒|乙肝|流感'),
    ('imm', r'immun|inflamm|respirat|asthma|copd|dermatitis|psoria|lupus|arthritis|colitis|crohn|ibd|urticaria|sjögren|sjogren|myasthenia|免疫|炎|呼吸|哮喘|银屑病|狼疮|关节炎'),
    ('rare', r'rare|hemat|haemat|hemophil|haemophil|sickle|thalass|anemia|anaemia|pnh|duchenne|fabry|gaucher|罕见|血友病|贫血|血液'),
]
STATUS_SYN = {'active': ['', 'active', 'ongoing', '在研', '进行中'], 'removed': ['removed', 'discontinued', 'stopped', 'terminated', '移出', '终止', '停止', '撤出']}
KIND_ZH = {'new': '新进入管线', 'up': '阶段推进', 'down': '阶段退回', 'removed': '移出管线', 'back': '重新出现', 'event': '研发事件'}
EVENTS = {'approval': '获批', 'filing': '递交上市申请', 'readout+': '读出达标', 'readout-': '读出未达标', 'start': '启动试验',
          'stop': '终止', 'other': '其他'}
SRC_KINDS = ('company', 'sec', 'ctgov', 'report', 'manual')


ROMAN = str.maketrans({'Ⅰ': 'I', 'Ⅱ': 'II', 'Ⅲ': 'III', 'Ⅳ': 'IV'})


def phase_of(s):
    t = low((s or '').translate(ROMAN))
    for pid, rx in PIPE_PHASE:
        if re.search(rx, t, re.I):
            return pid
    return None


def mod_of(s):
    t = low(s)
    if not t:
        return None
    for mid, arr in MOD_SYN.items():
        if t in [low(a) for a in arr]:
            return mid
    for mid in ('adc', 'mrna', 'rad', 'cell', 'gene', 'na', 'pep', 'sm', 'ab'):        # 顺序：先认更具体的
        if any(low(a) in t for a in MOD_SYN[mid]):
            return mid
    return None


def area_of(*texts):
    for t in texts:
        t = low(t)
        if not t:
            continue
        for aid, rx in AREA_RULES:
            if re.search(rx, t, re.I):
                return aid
    return 'other'


def asset_names(row):
    """资产的候选名：通用名、代码、商品名，以及 asset 列里括号、斜杠分开的各部分。"""
    out = []
    for k in ('inn', 'code', 'brand', 'asset'):
        v = norm(row.get(k))
        if v:
            out.append(v)
            out += [norm(x) for x in re.split(r'[()（）/,，;；+]', v) if norm(x) and norm(x) != v]
    return list(dict.fromkeys(out))


def _rank(p):
    return PHASE_ORDER.index(p) if p in PHASE_ORDER else -1
