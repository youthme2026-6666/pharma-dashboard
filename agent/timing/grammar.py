"""从申报文件的正文里读“什么时候”：一句话 → 说的是哪个药、哪一类事（审批 / 读出 / 递交 / 专家会 / 入组完成）、哪个时间窗、原话。

全部是固定规则，不用模型。只认三样都在原文里的说法：时间说法、动作、药名（药名可以在前面几句或小标题里）。
时间窗写法沿用催化剂的写法（2027-01-21、2027-01、2027-Q1、2027-H1、mid-2027、2027、A~B）。
相对说法（“未来几周”“年底前”“明年第一季度”）按文件的申报日换算，并标 rel。
"""
import datetime as dt
import re

MON = ("january", "february", "march", "april", "may", "june", "july", "august", "september", "october", "november", "december")
_M = r"(Jan(?:uary|\.)?|Feb(?:ruary|\.)?|Mar(?:ch|\.)?|Apr(?:il|\.)?|May|June?|July?|Aug(?:ust|\.)?|Sept?(?:ember|\.)?|Oct(?:ober|\.)?|Nov(?:ember|\.)?|Dec(?:ember|\.)?)"
_Y = r"(20[23]\d)"
_Q = r"(first|second|third|fourth|1st|2nd|3rd|4th)"
_D = r"(\d{1,2})(?:st|nd|rd|th)?"
QN = {"first": 1, "1st": 1, "second": 2, "2nd": 2, "third": 3, "3rd": 3, "fourth": 4, "4th": 4}


def _mon(s):
    s = s.lower().rstrip(".")[:3]
    return next(i + 1 for i, m in enumerate(MON) if m.startswith(s))


def _end(y, m):
    return (dt.date(y + (m == 12), m % 12 + 1, 1) - dt.timedelta(days=1))


def _span(a, b):
    return "%s~%s" % (a.isoformat(), b.isoformat())


def _add(d, months):
    y, m = divmod(d.year * 12 + d.month - 1 + months, 12)
    return dt.date(y, m + 1, min(d.day, _end(y, m + 1).day))


def _date(y, m, day):
    try:
        return dt.date(int(y), m, int(day)).isoformat()
    except ValueError:
        return None


def _qspan(y, a, b):
    return ("%d-Q%d" % (y, a)) if a == b else _span(dt.date(y, 3 * a - 2, 1), _end(y, 3 * b))


def _third(which, y, m):
    lo, hi = {"early": (1, 10), "mid": (11, 20), "late": (21, 31)}[which]
    return _span(dt.date(y, m, lo), min(dt.date(y, m, min(hi, _end(y, m).day)), _end(y, m)))


def _fiscal(y, fye, q=None, h=None):
    """财年（结束月 fye；日本公司按开始那年叫，写成负数，例如武田 -3）→ 日历时间窗。"""
    if fye < 0:
        y, fye = y + 1, -fye
    s = dt.date(y - (fye != 12), fye % 12 + 1, 1)
    if q:
        a = _add(s, 3 * (q - 1))
        e = _add(a, 2)
    elif h:
        a = _add(s, 6 * (h - 1))
        e = _add(a, 5)
    else:
        a, e = s, _add(s, 11)
    return _span(a, _end(e.year, e.month))


def _rel_quarter(f, n):
    q = (f.month - 1) // 3 + n
    y, q = f.year + q // 4, q % 4 + 1
    return "%d-Q%d" % (y, q)


# (正则, 换算函数(m, 申报日, 财年结束月) → 时间窗写法 或 None, 是否相对说法)。从最具体的写起，先认到的占住那一段文字
WINDOWS = [
    (re.compile(r"\b%s\s*(?:-|–|to|through)\s*%s,?\s+%s" % (_M + r"\s+" + _D, _D, _Y), re.I),
     lambda m, f, k: (lambda a, b: "%s~%s" % (a, b) if a and b and a <= b else None)(_date(m[4], _mon(m[1]), m[2]), _date(m[4], _mon(m[1]), m[3])), 0),
    (re.compile(r"\b%s\s+%s,?\s+%s" % (_M, _D, _Y), re.I), lambda m, f, k: _date(m[3], _mon(m[1]), m[2]), 0),
    (re.compile(r"\b%s\s+%s,?\s+%s" % (_D, _M, _Y), re.I), lambda m, f, k: _date(m[3], _mon(m[2]), m[1]), 0),
    (re.compile(r"\b(early|mid|late)[-\s]+%s,?\s+(?:of\s+)?%s" % (_M, _Y), re.I), lambda m, f, k: _third(m[1].lower(), int(m[3]), _mon(m[2])), 0),
    (re.compile(r"\b(?:the\s+)?end\s+of\s+%s,?\s+%s" % (_M, _Y), re.I), lambda m, f, k: _third("late", int(m[2]), _mon(m[1])), 0),
    (re.compile(r"\b%s\s*(?:or|to|and|/|-|–|through)\s*(?:early\s+)?%s,?\s+%s" % (_M, _M, _Y), re.I),
     lambda m, f, k: _span(dt.date(int(m[3]), _mon(m[1]), 1), _end(int(m[3]), _mon(m[2]))) if _mon(m[1]) <= _mon(m[2]) else None, 0),
    (re.compile(r"\b%s\s+(?:quarter\s+)?(?:or|to|and)\s+(?:the\s+)?%s\s+quarters?\s+(?:of\s+)?(?!fiscal)%s" % (_Q, _Q, _Y), re.I),
     lambda m, f, k: _qspan(int(m[3]), QN[m[1].lower()], QN[m[2].lower()]) if QN[m[1].lower()] <= QN[m[2].lower()] else None, 0),
    (re.compile(r"\b%s\s+quarter\s+(?:of\s+)?(?:our\s+)?(?:the\s+)?fiscal\s+(?:year\s+)?%s" % (_Q, _Y), re.I), lambda m, f, k: _fiscal(int(m[2]), k, q=QN[m[1].lower()]), 0),
    (re.compile(r"\b%s\s+half\s+(?:of\s+)?(?:our\s+)?(?:the\s+)?fiscal\s+(?:year\s+)?%s" % (r"(first|second|1st|2nd)", _Y), re.I), lambda m, f, k: _fiscal(int(m[2]), k, h=QN[m[1].lower()]), 0),
    (re.compile(r"\bFY\s?'?(20[23]\d|[23]\d)\s*[-,]?\s*Q([1-4])\b", re.I), lambda m, f, k: _fiscal(2000 + int(m[1][-2:]), k, q=int(m[2])), 0),
    (re.compile(r"\bQ([1-4])\s*(?:of\s+)?FY\s?'?(20[23]\d|[23]\d)\b", re.I), lambda m, f, k: _fiscal(2000 + int(m[2][-2:]), k, q=int(m[1])), 0),
    (re.compile(r"\b(?:fiscal\s+(?:year\s+)?|FY\s?)%s" % _Y, re.I), lambda m, f, k: _fiscal(int(m[1]), k), 0),
    (re.compile(r"\b%s\s+(?:calendar\s+)?quarter\s+(?:of\s+)?(?:calendar\s+(?:year\s+)?)?%s" % (_Q, _Y), re.I), lambda m, f, k: "%s-Q%d" % (m[2], QN[m[1].lower()]), 0),
    (re.compile(r"\b(?:Q([1-4])|([1-4])Q)\s*[-/,]?\s*'?(20[23]\d|[23]\d)\b", re.I), lambda m, f, k: "%d-Q%s" % (2000 + int(m[3][-2:]), m[1] or m[2]), 0),
    (re.compile(r"\b(first|second|1st|2nd)\s+half\s+(?:of\s+)?(?:calendar\s+(?:year\s+)?)?%s" % _Y, re.I), lambda m, f, k: "%s-H%d" % (m[2], QN[m[1].lower()]), 0),
    (re.compile(r"\b(?:H([12])|([12])H)\s*[-/,]?\s*'?(20[23]\d|[23]\d)\b", re.I), lambda m, f, k: "%d-H%s" % (2000 + int(m[3][-2:]), m[1] or m[2]), 0),
    (re.compile(r"\b(?:mid[-\s]?(?:year\s+)?|middle\s+of\s+)%s" % _Y, re.I), lambda m, f, k: "mid-%s" % m[1], 0),
    (re.compile(r"\b(?:late\s+%s\s+(?:or|to|/|and)\s+early\s+%s)" % (_Y, _Y), re.I), lambda m, f, k: _span(dt.date(int(m[1]), 10, 1), dt.date(int(m[2]), 3, 31)), 0),
    (re.compile(r"\b(?:year[-\s]end|(?:the\s+)?(?:end|close)\s+of)\s+(?:the\s+year\s+)?(?:of\s+)?%s" % _Y, re.I),
     lambda m, f, k: "%s-Q4" % m[1] if f < dt.date(int(m[1]), 10, 1) else (_span(f, dt.date(int(m[1]), 12, 31)) if f.year <= int(m[1]) else None), 0),
    (re.compile(r"\bearly\s+(?:in\s+)?%s" % _Y, re.I), lambda m, f, k: _span(dt.date(int(m[1]), 1, 1), dt.date(int(m[1]), 4, 30)), 0),
    (re.compile(r"\blate(?:r\s+in)?\s+%s" % _Y, re.I), lambda m, f, k: _span(dt.date(int(m[1]), 9, 1), dt.date(int(m[1]), 12, 31)), 0),
    (re.compile(r"\b%s,?\s+(?:of\s+)?%s" % (_M, _Y), re.I), lambda m, f, k: "%s-%02d" % (m[2], _mon(m[1])), 0),
    # 相对说法：按申报日换算
    (re.compile(r"\b%s\s+quarter\s+of\s+next\s+year\b" % _Q, re.I), lambda m, f, k: "%d-Q%d" % (f.year + 1, QN[m[1].lower()]), 1),
    (re.compile(r"\b(first|second)\s+half\s+of\s+next\s+year\b", re.I), lambda m, f, k: "%d-H%d" % (f.year + 1, QN[m[1].lower()]), 1),
    (re.compile(r"\bearly\s+next\s+year\b", re.I), lambda m, f, k: _span(dt.date(f.year + 1, 1, 1), dt.date(f.year + 1, 4, 30)), 1),
    (re.compile(r"\b(?:later\s+)?(?:by\s+(?:the\s+)?end\s+of\s+)?(?:this|the\s+current)\s+month\b", re.I), lambda m, f, k: _span(f, _end(f.year, f.month)), 1),
    (re.compile(r"\bnext\s+month\b", re.I), lambda m, f, k: (lambda x: "%d-%02d" % (x.year, x.month))(_add(f.replace(day=1), 1)), 1),
    (re.compile(r"\b(?:later\s+)?(?:by\s+(?:the\s+)?end\s+of\s+)?(?:this|the\s+current)\s+quarter\b", re.I),
     lambda m, f, k: _span(f, _end(f.year, ((f.month - 1) // 3) * 3 + 3)), 1),
    (re.compile(r"\bnext\s+quarter\b", re.I), lambda m, f, k: _rel_quarter(f, 1), 1),
    (re.compile(r"\b(?:later\s+this\s+year|(?:by|before|at)\s+(?:the\s+)?(?:year[-\s]end|end\s+of\s+(?:the|this)\s+(?:calendar\s+)?year))\b", re.I),
     lambda m, f, k: _span(f, dt.date(f.year, 12, 31)), 1),
    (re.compile(r"\bin\s+the\s+(?:coming|next\s+few|next\s+several)\s+weeks\b", re.I), lambda m, f, k: _span(f, f + dt.timedelta(days=56)), 1),
    (re.compile(r"\bin\s+the\s+(?:coming|next\s+few|next\s+several)\s+months\b", re.I), lambda m, f, k: _span(f, _add(f, 5)), 1),
    (re.compile(r"\bwithin\s+(?:the\s+)?(?:next\s+)?(\d{1,3}|two|three|four|six|twelve)\s+(days|weeks|months)\b", re.I),
     lambda m, f, k: _span(f, (lambda n: f + dt.timedelta(days=n) if m[2].lower() == "days" else f + dt.timedelta(days=7 * n) if m[2].lower() == "weeks" else _add(f, n))(
         int(m[1]) if m[1].isdigit() else {"two": 2, "three": 3, "four": 4, "six": 6, "twelve": 12}[m[1].lower()])), 1),
    (re.compile(r"\b(?:in|during|by|throughout|for)\s+(?:calendar\s+(?:year\s+)?)?%s\b(?!\s*(?:-|–|/)\s*\d)" % _Y, re.I), lambda m, f, k: m[1], 0),
]


def windows(text, filed, fye=12):
    """一段文字里的时间说法：[(起, 止, 时间窗写法, 原文说法, 是否相对)]，按出现顺序，互不重叠。"""
    taken, out = [], []
    for rx, fn, rel in WINDOWS:
        for m in rx.finditer(text):
            if any(m.start() < b and m.end() > a for a, b in taken):
                continue
            try:
                w = fn(m, filed, fye)
            except (ValueError, KeyError, StopIteration):
                w = None
            taken.append((m.start(), m.end()))
            if w:
                out.append((m.start(), m.end(), w, re.sub(r"\s+", " ", m.group(0)).strip(), bool(rel)))
    return sorted(out)


def bounds(win):
    """时间窗写法 → (起, 止)。"""
    if "~" in win:
        a, b = win.split("~")
        return bounds(a)[0], bounds(b)[1]
    m = re.fullmatch(r"(\d{4})-(\d\d)-(\d\d)", win)
    if m:
        x = dt.date(*map(int, m.groups()))
        return x, x
    m = re.fullmatch(r"(\d{4})-(\d\d)", win)
    if m:
        return dt.date(int(m[1]), int(m[2]), 1), _end(int(m[1]), int(m[2]))
    m = re.fullmatch(r"(\d{4})-Q(\d)", win)
    if m:
        return dt.date(int(m[1]), 3 * int(m[2]) - 2, 1), _end(int(m[1]), 3 * int(m[2]))
    m = re.fullmatch(r"(\d{4})-H(\d)", win)
    if m:
        return dt.date(int(m[1]), 6 * int(m[2]) - 5, 1), _end(int(m[1]), 6 * int(m[2]))
    m = re.fullmatch(r"mid-(\d{4})", win)
    if m:
        return dt.date(int(m[1]), 5, 1), dt.date(int(m[1]), 8, 31)
    return dt.date(int(win), 1, 1), dt.date(int(win), 12, 31)


APP = r"(?:s?NDA|s?BLA|s?MAA|new drug application|biologics license application|marketing authori[sz]ation(?: application)?|regulatory (?:submission|filing|application)s?|J?NDA)"
KINDS = [
    ("adcom", re.compile(r"(?<!no )(?<!not )(?<!without )(?<!an )\badvisory committee\b(?!s? (?:is |are |was )?(?:not|no longer))(?!.{0,40}\b(?:audit|scientific advisory board)\b)|\badcomm?\b", re.I)),
    ("decision", re.compile(r"\bPDUFA\b|\btarget action date\b|\baction date\b|\bgoal date\b|\b(?:regulatory|approval|FDA|EMA|EC|European Commission|NMPA|MHLW|PMDA|agency|CHMP)(?:'s)?\s+(?:final\s+)?(?:decisions?|actions?|opinion)\b"
                            r"|\bdecisions?\b.{0,60}?\b(?:from|by)\s+(?:the\s+)?(?:FDA|EMA|EC|European Commission|NMPA|MHLW|regulator\w*)\b"
                            r"|\b(?:potential|anticipated|expected|possible)\s+(?:U\.?S\.?\s+|EU\s+|FDA\s+|regulatory\s+|accelerated\s+|marketing\s+)*approvals?\b"
                            r"|\b(?:expected|anticipated)\s+decisions?\b|\bdecisions?\s+(?:is\s+|are\s+)?(?:expected|anticipated)\b"
                            r"|\bto\s+(?:make|render|issue|reach|provide)\s+(?:a|its)\s+(?:\w+\s+)?decision\b", re.I)),
    ("filing", re.compile(r"\b(?:submit|submission|submitting|file|filing|complete\s+(?:the\s+|its\s+|our\s+)?(?:rolling\s+)?submission|resubmi\w+)\b.{0,90}?\b" + APP + r"\b"
                          r"|\b" + APP + r"\s+(?:re)?(?:submissions?|filings?)\b|\b(?:regulatory|FDA|EMA|PMDA|NMPA|global|U\.?S\.?|EU)\s+(?:re)?(?:submissions?|filings?)\b", re.I)),
    ("enroll", re.compile(r"\b(?:complet\w+|finish\w*|conclud\w+)\s+(?:of\s+)?(?:patient\s+|target\s+|full\s+)?(?:enrol\w+|recruitment|dosing)\b|\b(?:enrol\w+|recruitment)\b.{0,40}?\bcomplet\w+", re.I)),
    ("readout", re.compile(r"\btop-?\s?line\b|\bread-?\s?outs?\b|\b(?:share|report|announce|present|disclose|release|provide|deliver|unveil)\w*\b.{0,80}?\b(?:results|data|findings|analysis)\b"
                           r"|\b(?:results|data|analysis|analyses)\b.{0,60}?\b(?:expected|anticipated|planned|available|due|on track)\b|\b(?:expect|anticipat)\w*\b.{0,60}?\b(?:results|data|analysis)\b"
                           r"|\b(?:initial|additional|updated|pivotal|preliminary|first)\s+(?:\w+\s+){0,2}(?:results|data)\b"
                           r"|\b(?:interim|primary|final|pre-?specified)\s+(?:efficacy\s+|overall survival\s+|OS\s+|PFS\s+)*(?:analysis|analyses|completion)\b", re.I)),
]
FUTURE = re.compile(r"\b(?:expect\w*|anticipat\w*|plans?|planned|planning|on track|on schedule|will|intends?|guid\w*|project(?:ed|s)|target(?:s|ed|ing)?|goal|assigned|scheduled|estimat\w+|upcoming|"
                    r"remain\w*|aim\w*|due|potential|possible|could|may|look(?:ing)? forward|slated|later|extended?|set|by)\b", re.I)
LEAD = re.compile(r"\b(?:we|company|and)\s+(?:\w+\s+)?(?:plans?|expects?|anticipates?|intends?|will|remains? on track)\b", re.I)      # 一句里前半说“计划……”，后半并列的第二件事也算
PAST = re.compile(r"\b(?:was|were|has been|have been|had|received|achieved|completed|announced|submitted|granted|approved|presented|reported|initiated|dosed|accepted)\b", re.I)
HARD = re.compile(r"\b(?:PDUFA|target action date|goal date|action date)\b", re.I)
HEDGE = re.compile(r"\b(?:could|may|might|as early as|potential(?:ly)?|possible|if|assuming|subject to|no earlier than)\b", re.I)
LEGAL = re.compile(r"forward-looking|could differ materially|undue reliance|risk factors|no obligation to update|Private Securities|Safe Harbor|expire|maturity|matures|lease|patent|indenture|"
                   r"exclusivity|fiscal year ended|three months ended|nine months ended|repurchase|dividend|credit facility|interest rate|cash runway|sufficient to fund|fund (?:its|our|the company's) (?:operati|planned)|tax ", re.I)
# 被拒、延期、撤回这类已经发生的结果，不当时间说法，但单独记下（帮助发现“日子没到就已经有结果”）
OUTCOME = [
    ("crl", re.compile(r"\bcomplete response letter\b|\bCRL\b", re.I)),
    ("extended", re.compile(r"\b(?:extend\w*|extension)\b.{0,80}?\b(?:PDUFA|target action date|goal date|review (?:period|timeline))\b|\b(?:PDUFA|target action date|goal date|review period)\b.{0,80}?\b(?:extend\w*|extension)\b", re.I)),
    ("readout", re.compile(r"\b(?:met|meets|achieved|did not (?:meet|achieve|reach)|failed to (?:meet|achieve)|missed)\b.{0,80}?\b(?:primary (?:\w+ )?endpoints?|statistical significance)\b"
                           r"|\b(?:announc|report|disclos)\w*\b.{0,90}?\b(?:positive|negative|topline|top-line)\b.{0,60}?\b(?:results|data)\b", re.I)),
    ("approved", re.compile(r"\b(?:FDA|U\.S\. Food and Drug Administration|European Commission|EMA|MHLW|NMPA)\b(?!-).{0,40}?\b(?:has\s+|have\s+)?(?:approved|granted\s+(?:\w+\s+){0,3}approval|authori[sz]ed)\b"
                             r"|\breceived\s+(?:\w+\s+){0,3}approval\s+(?:from|by)\s+(?:the\s+)?(?:FDA|U\.S\. Food|European Commission|EC|NMPA|MHLW)", re.I)),
]
# 说的是“不再预计”“没有定下时间”，不是预告
NOT_EXPECTED = re.compile(r"\b(?:no longer (?:expect|anticipat|plan)\w*|(?:do|does|did) not (?:currently )?(?:expect|anticipate|plan)|not (?:currently )?(?:expected|anticipated|planned)|discontinu\w+|terminat\w+ (?:the )?(?:study|trial|development))\b", re.I)
# 没登记过的药：带商标号的名字、研发代号、通用名词尾。句子里有这种名字时，不能把话安到前面几句提到的药头上
FOREIGN_TM = re.compile(r"\b([A-Z][A-Za-z]{3,}(?:\s[A-Z]{2,})?)\s?[®™]")
FOREIGN_CODE = re.compile(r"(?<![A-Za-z0-9-])((?!NCT|NDA|BLA|IND|ASU|FY|CY|ISO|Form|CFR|COVID|SARS|ICD|SEC)[A-Z]{1,5}[-‑– ]?\d{3,6}[A-Z]?)(?![A-Za-z0-9%])")
FOREIGN_INN = re.compile(r"\b([a-z]{3,}(?:mab|tinib|ciclib|rasib|gepant|glutide|siran|rsen|parib|degib|lisib|leucel|tecan|vedotin|deruxtecan|orexant|caftor|prant|mig|cabtagene|parvovec|zomib|drostat|fusp))\b")
WITH = re.compile(r"(?:versus|vs\.?|compared (?:to|with)|combination with|combined with|plus|added to|and|\+|over|prior|after|to|with)\s*(?:standard[- ]of[- ]care\s+)?$", re.I)
REG = [("eu", re.compile(r"\b(?:EMA|European|EU|EC|CHMP|MAA|Europe)\b")), ("jp", re.compile(r"\b(?:Japan\w*|PMDA|MHLW|J-?NDA)\b")),
       ("cn", re.compile(r"\b(?:China|Chinese|NMPA|CDE)\b")), ("us", re.compile(r"\b(?:FDA|PDUFA|U\.S\.|US|BLA|NDA|sNDA|sBLA|United States)\b"))]

_ABB = re.compile(r"\b(U\.S|U\.K|Dr|Mr|Ms|Inc|Ltd|Corp|Co|vs|e\.g|i\.e|No|St|Jan|Feb|Mar|Apr|Jun|Jul|Aug|Sept?|Oct|Nov|Dec|approx|Ph|Fig|al)\.(?=\s)")


def units(text):
    """正文 → 句子（换行也算断句，表格行、小标题、项目符号各自成句）。"""
    out = []
    for line in text.split("\n"):
        line = line.strip(" \t•·▪●–-*").strip()
        if not line:
            continue
        line = _ABB.sub(lambda m: m.group(1) + "\x00", line)
        for s in re.split(r"(?<=[.;!?])\s+(?=[A-Z0-9“\"(•])", line):
            s = s.replace("\x00", ".").strip()
            if s:
                out.append(s)
    return out


def _alias_rx(aliases):
    """{药 id: [叫法]} → (一个大正则, 叫法 → 药 id)。整词匹配；短的全大写代号区分大小写。"""
    amap = {}
    for did, names in aliases.items():
        for n in names:
            n = re.sub(r"[®™©]", "", n or "").strip()
            if len(n) < 4 or re.fullmatch(r"[\d\s.\-]+", n) or not re.search(r"[A-Za-z]", n):
                continue
            amap.setdefault(n.lower(), did)
    if not amap:
        return None, {}
    alt = "|".join(sorted((re.escape(a).replace(r"\ ", r"[\s-]").replace(r"\-", r"[-‑–\s]?") for a in amap), key=len, reverse=True))
    return re.compile(r"(?<![A-Za-z0-9])(?:%s)(?![A-Za-z0-9])" % alt, re.I), amap


def _lookup(amap, s):
    k = s.lower()
    if k in amap:
        return amap[k]
    n = re.sub(r"[^a-z0-9]", "", k)
    return next((v for a, v in amap.items() if re.sub(r"[^a-z0-9]", "", a) == n), None)


# 原话里“某某 study / trial”，名字全大写、又不在已知试验名里的
# “比目标日提前四个月获批”：目标日已经用不上了
EARLY = re.compile(r"\b(?:approv\w+|granted|cleared)\b.{0,220}?\b(?:ahead of|earlier than|in advance of|prior to|before)\b.{0,60}?\b(?:PDUFA|target action|goal|action date|\w+ \d{1,2}, 20\d\d)", re.I)
TRIAL_WORD = re.compile(r"(?<![A-Za-z0-9-])([A-Z][A-Z0-9]{3,}(?:-[A-Z0-9]+)?(?:\s\d{1,2})?)\s+(?:(?:Phase\s+\S+|clinical|pivotal|registrational|extension|cardiovascular outcomes?|outcomes?)\s+){0,2}(?:study|trial)\b")
NOT_TRIAL = {"NSCLC", "SCLC", "COVID", "COVID-19", "MASH", "COPD", "PDUFA", "TNBC", "ATTR", "ATTR-CM", "HFPEF", "HER2", "EGFR", "KRAS", "GLP-1", "PSMA", "TROP2", "BCMA", "CD19", "MDD", "ADHD", "HNSCC", "ASCVD", "STUDY", "PIVOTAL", "PHASE", "GLOBAL", "MRNA", "RNAI", "DLBCL", "MCRPC", "CIDP", "IGAN", "LGMD2I", "ADPKD", "NMIBC", "HCC", "UK", "US"}
VAGUE = re.compile(r"\b(?:coming|next few|next several)\b", re.I)          # “未来几周 / 几个月”：不够准，不能用来改掉已有的时间窗


def prose(u, n_win):
    """是一句完整的话，还是幻灯片、表格里挤在一起的一堆字。后者里“哪个药配哪个日期”靠不住。"""
    u = u.lstrip(" •▪●◦–-*")
    if re.search(r"[•|▪●◦]", u) or n_win > 3 or len(re.findall(r"\bPhase\b", u)) > 2 and len(u) > 260:
        return False
    if not re.search(r"\b(?:expect|anticipat|plan|will|intend|remain|target|project|schedul|has|have|is|are|was|were|be|set|assigned|now)\w*\b", u, re.I):
        return False
    return bool(re.search(r"[.;!?][”\"')\]\d]*\s*$", u)) and len(u) <= 700 or n_win == 1 and len(u) < 240


def recent(u, filed):
    """这句说的结果是不是刚发生的：写着“今天宣布”，或者写了申报日前 130 天内的日期。年报季报里反复提的老批准不算新结果。"""
    if re.search(r"\btoday\b|\brecently\b|\bthis (?:week|month)\b", u, re.I):
        return True
    for *_, w, said, rel in windows(u, filed):
        a, b = bounds(w)
        if not rel and (b - a).days <= 95 and a <= filed and (filed - b).days <= 130:
            return True
    return False


CARRY = 4          # 句子里没写药名时，往前最多看几句（小标题、上一句）


def foreign(u, known, trials=()):
    """句子里没登记过的药名：[(位置, 写法, 是不是代号或商标)]。和已登记的药写在同一个括号里的是同一个药的别名，不算。"""
    out = []
    for rx, strong in ((FOREIGN_TM, True), (FOREIGN_CODE, True), (FOREIGN_INN, False)):
        for m in rx.finditer(u):
            a, b = m.start(1), m.end(1)
            if any(a < k[0] + len(k[2]) and b > k[0] for k in known) or m.group(1) in trials:
                continue
            alias = False
            for k in known:
                gap = u[k[0] + len(k[2]):a] if k[0] < a else u[b:k[0]]
                alias = alias or len(gap) <= 30 and bool(re.fullmatch(r"[®™\s]*[(（\[/,]?\s*(?:formerly|previously|also known as|known as|or|marketed as|INN)?[\s(:®™]*", gap, re.I))
            if not alias:
                out.append((a, m.group(1), strong))
    return sorted(out)


def statements(text, filed, aliases, trials=(), fye=12):
    """正文 → 时间说法列表。filed 是申报日（date）。trials 是已知试验名。"""
    rx, amap = _alias_rx(aliases)
    if rx is None:
        return []
    trx = re.compile(r"(?<![A-Za-z0-9])(?:%s)(?![A-Za-z0-9]|[-‑–]\d)" % "|".join(sorted((re.escape(t).replace(r"\-", r"[-‑–\s]?") for t in trials if len(t) >= 4), key=len, reverse=True))) if any(len(t) >= 4 for t in trials) else None
    us, out, seen = units(text), [], set()
    names = [[(m.start(), _lookup(amap, m.group(0)), m.group(0)) for m in rx.finditer(u)] for u in us]
    tset = set(trials)
    for i, u in enumerate(us):
        if len(u) > 1400 or LEGAL.search(u) and not HARD.search(u):
            continue
        ks = [(m.start(), m.end(), k) for k, r in KINDS for m in r.finditer(u)]
        if not ks:
            continue
        ws = windows(u, filed, fye)
        if not ws:
            continue
        for a, b, win, said, rel in ws:
            lo, hi = bounds(win)
            if hi < filed or lo.year > filed.year + 6:
                continue
            # 离这个时间说法最近的动作；动作在前面、中间没有别的时间说法的优先
            best = None
            for x, y, k in ks:
                between = [w for w in ws if min(y, b) <= w[0] < max(x, a) and w[0] != a]
                dist = (a - y if y <= a else 60 + x - b) + 150 * len(between)
                if dist < -40:
                    dist = 0
                # 动作在时间说法后面、而且它自己后面另有时间说法（“2026 年底完成入组，并在 2027 年中公布结果”）→ 不归这一个
                if x >= b and any(w[0] >= y and w[0] - y < 110 for w in ws):
                    dist += 200
                # 同样近时，审批 / 专家会比泛泛的“数据”更具体
                dist += {"decision": 0, "adcom": 0, "filing": 5, "enroll": 5, "readout": 12}[k]
                if dist <= 260 and (best is None or dist < best[0]):
                    best = (dist, k, x, y)
            if not best:
                continue
            _, kind, x, y = best
            near = u[max(0, min(a, x) - 90):max(b, y) + 60]
            if not (FUTURE.search(near) or LEAD.search(u[:min(a, x)]) or (kind == "decision" and HARD.search(near))):
                continue
            if kind == "decision" and EARLY.search(u):
                continue
            if NOT_EXPECTED.search(u[max(0, min(a, x) - 70):max(b, y) + 10]):
                continue
            if PAST.search(u[max(0, a - 60):b + 10]) and not re.search(r"\b(?:expect|anticipat|plan|on track|will|PDUFA|target action|goal date|action date|assigned|remain|scheduled|intend)", near, re.I):
                continue
            # 药名：同一句里、时间说法之前最后一个；没有就取之后第一个；再没有往前几句找
            here, did, nm, carry = names[i], None, None, 0
            before = [n for n in here if n[0] <= max(a, x) and n[1]]
            alien = foreign(u, [n for n in here if n[1]], tset)
            # 真正的目标日：离申报日不超过 14 个月（FDA 审评最长 12 个月上下），也不会只写到年
            hard = bool(kind == "decision" and HARD.search(near) and (lo - filed).days <= 430 and (hi - lo).days <= 190)
            if before:
                # 已登记的药后面、时间说法前面，另有一个没登记的药（不是对照药、联用药）→ 说的多半是那个药
                late = [f for f in alien if f[2] and before[-1][0] < f[0] <= max(a, x) and not WITH.search(u[max(0, f[0] - 40):f[0]])]
                if not late:
                    did, nm = before[-1][1], before[-1][2]
            elif here and here[0][1]:
                did, nm = here[0][1], here[0][2]
            elif not alien:
                for j in range(i - 1, max(-1, i - 1 - CARRY), -1):
                    got = [n for n in names[j] if n[1]]
                    if got:
                        did, nm, carry = got[0][1], got[0][2], i - j
                        break
            if not did:
                if not hard:
                    continue
                did, nm = "?", next((f[1] for f in alien if f[0] <= max(a, x)), alien[0][1] if alien else "")      # 写死的目标日、但药没登记：留着给人看
            ctx = " ".join(us[max(0, i - (carry or (3 if did == "?" else 0))):i])[-360:]
            tr = [re.sub(r"[‑–]", "-", m.group(0)) for m in trx.finditer(u)] if trx else []
            if not tr and trx and carry:
                tr = [re.sub(r"[‑–]", "-", m.group(0)) for m in trx.finditer(ctx)][-1:]
            if not tr:
                tr = [w for w in TRIAL_WORD.findall(u[:b + 80]) if w.upper() not in NOT_TRIAL and _lookup(amap, w) is None][-1:]
            reg = next((r for r, q in REG if q.search(near)), None) if kind in ("decision", "filing", "adcom") else None
            if hard:
                reg = "us"
            key = (did if did != "?" else (did, nm), kind, win, reg, tuple(tr[:1]))
            if key in seen:
                continue
            seen.add(key)
            out.append({"drug": did, "name": nm, "kind": kind, "reg": reg, "win": win, "said": said, "rel": rel, "carry": carry, "trial": tr[0] if tr else None,
                        "hard": hard, "prose": prose(u, len(ws)), "vague": bool(VAGUE.search(said)), "hedge": bool(HEDGE.search(near)) and not hard,
                        "quote": u if len(u) <= 420 else u[max(0, min(a, x) - 200):max(b, y) + 160].strip(), "ctx": ctx})
    # 已经发生的结果
    for i, u in enumerate(us):
        if len(u) > 900 or LEGAL.search(u):
            continue
        for k, r in OUTCOME:
            m = r.search(u)
            if not m or re.search(r"\b(?:if|may|could|would|might|unless|whether|risk|potential|until|not (?:yet )?been|not (?:yet )?approved|in the event)\b", u, re.I):
                continue
            nm = [n for n in names[i] if n[1]]
            if not nm or not recent(u, filed):
                continue
            did = min(nm, key=lambda n: abs(n[0] - m.start()))[1]
            tr = next((re.sub(r"[‑–]", "-", x.group(0)) for x in trx.finditer(u)), None) if trx else None
            if not tr:
                tr = next((w for w in TRIAL_WORD.findall(u) if w.upper() not in NOT_TRIAL and _lookup(amap, w) is None), None)
            key = (did, "o", k, tr if k == "readout" else None)
            if key in seen:
                continue
            seen.add(key)
            out.append({"drug": did, "name": nm[0][2], "kind": "outcome", "what": k, "trial": tr if k == "readout" else None, "reg": next((r for r, q in REG if q.search(u[max(0, m.start() - 20):m.end() + 60])), None), "quote": u[:420]})
            break
    return out
