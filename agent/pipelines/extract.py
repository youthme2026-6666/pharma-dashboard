"""从文字里挑出管线相关的段落，交给模型（排队给 Claude 会话；GPT 开着时问 GPT）整理成行，再逐行核对原文。

核对规则（verify）：
- quote（GPT 抄下的原文行或句子）必须一字不差地出现在这段文字里（大小写、空白、表格分隔符不计）；
- 适应证必须出现在 quote 里；
- 阶段原文必须出现在 quote 里，或出现在它前面最近的表头 / 页眉里（管线图常把阶段写在列头或页眉）；
- 药名（asset / code / inn / brand 之一）必须出现在 quote 里，或出现在它前面不远处（表格里同一药物的后续行常省略药名）。
任何一条不满足就丢弃这一行，并记下原因。
"""
import hashlib
import re
from concurrent.futures import ThreadPoolExecutor

RULES_VERSION = 3          # 挑段落、提示词、核对规则改了就加一：之前整理过的文件下次会重新整理

PHASE_HINT = re.compile(
    r"\bphase\s*(?:[0-4]|i{1,3}v?|iv)\b|\bph\s?[1-3]\b|\bP[1-3]\b|registration|pre-?registration|submitted|submission|"
    r"filed|under review|regulatory review|approved|approval|launched|pre-?clinical|IND-enabling|"
    r"[ⅠⅡⅢⅣ]\s*期|(?:I|II|III|IV|1|2|3|4|一|二|三)\s*期|临床前|申报上市|上市申请|已上市|获批", re.I)
PHASE_WORD = re.compile(
    r"phase\s*(?:[0-4]|i{1,3}v?|iv)|\bph\s?[1-3]\b|\bP[1-3]\b|registration|submi|filed|filing|review|approv|launch|"
    r"pre-?clinical|IND-enabling|期|临床前|申报|上市|获批|NDA|BLA|MAA", re.I)
EVENT_HINT = re.compile(r"approv|submi|filing|filed|accept|readout|met (?:the|its|all|both)|did not meet|discontinu|"
                        r"terminat|initiat|start|positive|negative|futility|获批|递交|受理|读出|终止|启动", re.I)
MS_HINT = re.compile(r"expect|anticipat|on track|plan(?:s|ned)? to|will (?:share|report|present|submit|file)|guid|"
                     r"(?:first|second) half|\b[12]H\b|\bH[12]\b|mid-?20|year[- ]end|\bQ[1-4]\b|PDUFA|预计|计划", re.I)
PIPE_HINT = re.compile(                         # 挑段落用：比 PHASE_HINT 严，年报里“filed with the SEC”“approved by the Board”这类不算
    r"\bphase\s*(?:[0-4]|i{1,3}v?|iv)(?:[ab])?\b|\bph\s?[1-3]\b|pre-?clinical|IND-enabling|\b(?:pre-?)?registration\b(?! statement)|"
    r"regulatory (?:review|submission|filing)|submitted (?:for|in|to the)|(?:FDA|EMA|EC|PMDA|NMPA|CHMP)\b.{0,40}(?:approv|accept|submi)|"
    r"[ⅠⅡⅢⅣ]\s*期|(?:I|II|III|IV|1|2|3|4|一|二|三)\s*期|临床前|申报上市|上市申请", re.I)
HEAD_RE = re.compile(r"^\W{0,3}(?:phase\s*(?:[0-4]|i{1,3}v?|iv)\b|pre-?clinical|(?:pre-?)?registration|late[- ]stage|early[- ]stage|"
                     r"[ⅠⅡⅢⅣ]+\s*期|临床前|(?:I|II|III|IV)\s*期)", re.I)          # 以阶段开头的短行：管线表的小标题
MAX_CHUNK = 12000      # 一段太长，GPT 列出的行会超过输出上限


def _n(s):
    """比对用的规范化：小写、去掉表格分隔符和多余空白、统一引号和破折号。"""
    s = (s or "").lower().replace("|", " ")
    s = re.sub(r"[‘’‛′]", "'", s)
    s = re.sub(r"[“”″]", '"', s)
    s = re.sub(r"[‐-―−]", "-", s)
    s = s.replace("®", "").replace("™", "").replace("​", "")
    return re.sub(r"\s+", " ", s).strip()


def _is_table(ln):
    return " | " in ln or ln.startswith("| ") or ln.endswith(" |")


def sections(text, hint=PIPE_HINT, before=6, after=3, min_hits=2, budget=160000, ctx_lines=8):
    """挑出管线相关的文字，切成若干段（每段不超过 MAX_CHUNK）：
    - 表格：表格本身或它前面 ctx_lines 行里提到阶段，就整张表都要（管线表常把阶段写在小标题里，数据行本身没有阶段字样）；
    - 段落：提到阶段的行和前后几行，合并后至少 min_hits 行命中才要。
    每段开头补上它前面最近的“阶段小标题”（如“Phase II”），切在表格中间时 GPT 也知道这一段是哪个阶段。
    超出 budget 时按命中密度保留。"""
    lines = text.split("\n")
    hit = [bool(hint.search(ln)) for ln in lines]
    blocks = []
    i = 0
    while i < len(lines):                                     # 表格（中间夹几行页码、标题也算同一张表）
        if not _is_table(lines[i]):
            i += 1
            continue
        a = last = i
        j, gap = i + 1, 0
        while j < len(lines):
            if _is_table(lines[j]):
                last, gap = j, 0
            elif len(lines[j]) < 100 and gap < 4:
                gap += 1
            else:
                break
            j += 1
        b = last + 1
        c = max(0, a - ctx_lines)
        n = sum(hit[c:b])
        if n:
            blocks.append([c, b, n])
        i = b
    for k, h in enumerate(hit):                               # 段落
        if not h or _is_table(lines[k]):
            continue
        a, b = max(0, k - before), min(len(lines), k + after + 1)
        blocks.append([a, b, 1, "p"])
    blocks.sort(key=lambda x: (x[0], x[1]))
    merged = []
    for bl in blocks:
        if merged and bl[0] <= merged[-1][1]:
            m = merged[-1]
            m[1] = max(m[1], bl[1])
            m[2] += bl[2]
            if len(bl) < 4 and len(m) == 4:
                m.pop()                                       # 含有表格的块不再按段落门槛筛
        else:
            merged.append(list(bl))
    blocks = [bl[:3] for bl in merged if len(bl) < 4 or bl[2] >= min_hits]
    size = lambda b: sum(len(lines[i]) + 1 for i in range(b[0], b[1]))
    if sum(size(b) for b in blocks) > budget:
        keep, used = [], 0
        for b in sorted(blocks, key=lambda b: -b[2] / max(1, size(b))):
            if used + size(b) <= budget:
                keep.append(b)
                used += size(b)
        blocks = sorted(keep)
    heads = [k for k, ln in enumerate(lines) if not _is_table(ln) and len(ln) <= 120 and HEAD_RE.match(ln)]

    def head_before(k):
        h = [x for x in heads if x < k]
        return "（上文标题）" + lines[h[-1]] + "\n" if h else ""

    pieces = []                                                # (起始行号, 文字)
    for a, b, _ in blocks:
        k = a
        while k < b:                                          # 特别长的块按行切开
            n, e = 0, k
            while e < b and n + len(lines[e]) + 1 <= MAX_CHUNK:
                n += len(lines[e]) + 1
                e += 1
            e = max(e, k + 1)
            pieces.append((k, "\n".join(lines[k:e])))
            k = e
    chunks, cur, start = [], [], 0
    for k, part in pieces:
        if cur and sum(len(x) for x in cur) + len(part) > MAX_CHUNK:
            chunks.append(head_before(start) + "\n…\n".join(cur))
            cur = []
        if not cur:
            start = k
        cur.append(part)
    if cur:
        chunks.append(head_before(start) + "\n…\n".join(cur))
    return chunks


def whole(text):
    """整份文件切成若干段（PDF 按页、其余按行，每段不超过 MAX_CHUNK）；每段开头补上前面最近的阶段小标题。"""
    pages = [p for p in re.split(r"(?m)^(?==== page \d+)", text) if p.strip()] if "=== page " in text else [text]
    pieces = []
    for p in pages:
        while len(p) > MAX_CHUNK:
            cut = p.rfind("\n", 0, MAX_CHUNK)
            cut = cut if cut > 0 else MAX_CHUNK
            pieces.append(p[:cut])
            p = p[cut:]
        pieces.append(p)
    chunks, cur, last_head = [], "", ""
    for p in pieces:
        if cur and len(cur) + len(p) > MAX_CHUNK:
            chunks.append(cur)
            cur = ""
        if not cur and last_head and not HEAD_RE.match(p.strip().split("\n", 1)[0]):
            cur = "（上文标题）" + last_head + "\n"
        cur += p + "\n"
        heads = [ln for ln in p.split("\n") if not _is_table(ln) and len(ln) <= 120 and HEAD_RE.match(ln)]
        if heads:
            last_head = heads[-1]
    if cur.strip():
        chunks.append(cur)
    return chunks


# ---------------------------------------------------------------- GPT
ROW_FIELDS = ["asset", "code", "inn", "brand", "indication", "phase", "region", "mechanism", "partner", "trial", "status", "quote"]
ROWS_SCHEMA = {
    "type": "object", "additionalProperties": False, "required": ["rows"],
    "properties": {"rows": {"type": "array", "items": {
        "type": "object", "additionalProperties": False, "required": ROW_FIELDS,
        "properties": {k: ({"type": "string", "enum": ["active", "discontinued"]} if k == "status" else {"type": "string"})
                       for k in ROW_FIELDS}}}}}

ROWS_PROMPT = """You read excerpts of a pharmaceutical company's own disclosure ({company}; document: {title}) and list its development pipeline.
Return one row per compound x indication whose CURRENT development status the text states.
Rules:
- When the excerpt has a pipeline table, take the rows from the table. Do not add extra rows from narrative sentences
  that restate a table row in other words (e.g. "submitted in the U.S., the EU and Japan for the treatment of obesity" when the table already has the row).
- One row per compound x indication even if several regions are mentioned; put the regions in region (e.g. "U.S., EU, Japan").
- Copy strings exactly as written in the excerpt; never translate, expand abbreviations or invent.
- Chart-style pipeline PDFs list, for each compound, the therapeutic area and one or more indications, then the compound name and code;
  the phase is in the page or column header (e.g. "Phase 2 Phase 2 Phase 2"). Make one row per listed indication; the quote can span those lines.
- asset: the compound or regimen name only, as written (e.g. "Retatrutide", "MK-1022", "Imfinzi + Imjudo", "BPL-003"): no trial name,
  no description such as "an oral GLP-1 agonist" (put descriptions of the mechanism in mechanism).
  code / inn / brand: fill only if written; otherwise "". trial: the trial or study name if written in the row (e.g. "SERENA-6"); else "".
- indication: as written (abbreviations allowed, e.g. "1L HER2+ mBC").
- phase: the status text exactly as written for this row: e.g. "Phase 3", "Phase II", "Submitted", "Registration", "Approved", "Ⅲ期".
  If the table puts the phase in a column header or page header instead of the row, copy that header text.
- mechanism / partner: only if written for this row; else "".
- status: "discontinued" only if the text says this compound x indication was discontinued, terminated or removed; else "active".
- quote: the exact line or sentence that shows this row (one table row or one sentence, max 400 characters), copied verbatim.
- Skip marketed products that only appear in sales tables, competitors' products, and generic statements without a specific compound and indication.
- Phase 1 and preclinical rows count too if listed.
Return JSON: {{"rows": [...]}}; an empty list if the excerpt has no pipeline entries."""

EVENT_FIELDS = ["asset", "indication", "event", "region", "phase", "trial", "note", "quote"]
EVENT_TYPES = ["approval", "filing", "readout+", "readout-", "start", "stop", "other"]
EVENTS_SCHEMA = {
    "type": "object", "additionalProperties": False, "required": ["events"],
    "properties": {"events": {"type": "array", "items": {
        "type": "object", "additionalProperties": False, "required": EVENT_FIELDS,
        "properties": {k: ({"type": "string", "enum": EVENT_TYPES} if k == "event" else {"type": "string"}) for k in EVENT_FIELDS}}}}}

EVENTS_PROMPT = """You read excerpts of a pharmaceutical company's quarterly results announcement ({company}; document: {title}) and list the R&D events of the period.
One event per compound x indication x event type (x region when regions are listed separately):
- event: approval (regulatory approval), filing (submission or acceptance of a marketing application), readout+ (trial met its primary endpoint),
  readout- (trial did not meet its primary endpoint), start (trial or phase initiated), stop (trial or program discontinued/terminated), other.
- asset: the compound or regimen as written. indication: the shortest phrase in the quote naming the disease or setting, copied exactly.
- phase: the phase of the trial or the new status if written (e.g. "Phase III", "Approved"), else "". trial: the trial name if written, else "".
- The same event is often reported twice (a summary table and a detailed paragraph): list it once.
- region: e.g. "US", "EU", "JP", "CN" if written for this event; else "".
- note: one short Chinese sentence (max 60 characters) stating what happened, using only facts in the quote.
- quote: the exact table row or sentence (max 400 characters), copied verbatim.
Skip financial results, sales, guidance, business development, and events of other companies' products.
Return JSON: {{"events": [...]}}; an empty list if there are none."""


MS_FIELDS = ["asset", "indication", "milestone", "when", "region", "trial", "quote"]
MS_TYPES = ["readout", "filing", "decision", "launch", "start", "other"]
MS_SCHEMA = {
    "type": "object", "additionalProperties": False, "required": ["milestones"],
    "properties": {"milestones": {"type": "array", "items": {
        "type": "object", "additionalProperties": False, "required": MS_FIELDS,
        "properties": {k: ({"type": "string", "enum": MS_TYPES} if k == "milestone" else {"type": "string"}) for k in MS_FIELDS}}}}}

MS_PROMPT = """You read excerpts of a pharmaceutical company's quarterly results announcement ({company}; document: {title}) and list the UPCOMING
milestones the company says it expects (things that have NOT happened yet when the document was published).
One item per compound x indication x milestone:
- milestone: readout (data, results, topline or interim analysis expected / to be shared or presented), filing (regulatory submission planned
  or expected), decision (regulatory decision, PDUFA or approval expected), launch (commercial launch expected), start (trial start expected), other.
- when: the timing phrase exactly as written in the quote (e.g. "mid-2027", "H1 2027", "first half of 2027", "Q1 2027", "by year-end 2026",
  "in 2027", "November 2026"). Skip the item if the text gives no timing for it.
- asset: the compound or regimen as written. indication: the shortest phrase in the quote naming the disease or setting, copied exactly;
  "" if none. trial: the trial name if written, else "". region: e.g. "US", "EU", "JP", "CN" if written for this milestone; else "".
- quote: the exact sentence or table row (max 400 characters), copied verbatim; it must contain the timing phrase.
Skip financial guidance, sales, business development, and other companies' products. Copy strings exactly; never translate or invent.
Return JSON: {{"milestones": [...]}}; an empty list if there are none."""


PHASE_TOKEN = re.compile(
    r"phase\s*(?:[0-4]|i{1,3}v?|iv)[ab]?(?:\s*[/-]\s*(?:[0-4]|i{1,3}v?|iv)[ab]?)?(?![a-z0-9])|\bph\s?[1-3]\b|"
    r"(?P<filed>(?:pre-?)?registration|submitted|submission|filed|filing|under (?:regulatory )?review|regulatory review)|"
    r"(?P<appr>approved|approval|launched|marketed)|(?P<pre>pre-?clinical|IND-enabling)|"
    r"[ⅠⅡⅢⅣ]+\s*(?:/\s*[ⅠⅡⅢⅣ]+\s*)?期|(?:I|II|III|IV|1|2|3|4)\s*(?:/\s*(?:I|II|III|IV|1|2|3|4)\s*)?期|临床前|申报上市|上市申请|已上市|获批", re.I)


def canon_phase(text):
    """从阶段原文里取出阶段：“(PP) Phase II LCM”→“Phase II”，“Projects in Phase III unless otherwise noted.”→“Phase III”，
    “Pre-registration”→“Filed”。取不出返回空。"""
    m = PHASE_TOKEN.search(text or "")
    if not m:
        y = YEAR_PHASE.match(text or "")         # 诺华 20-F：“2028/III”= 计划递交年份 / 现在的阶段
        return "Phase " + y.group(1).upper() if y else ""
    if m.group("filed"):
        return "Filed"
    if m.group("appr"):
        return "Approved"
    if m.group("pre"):
        return "Preclinical"
    t = m.group(0)
    return re.sub(r"(?i)^ph\s?", "Phase ", t) if re.match(r"(?i)ph\s?\d", t) else t


YEAR_PHASE = re.compile(r"^\s*[≥>]?\s*20\d\d\s*/\s*(i{1,3}|iv|[1-4])\s*$", re.I)
FOOTNOTE = re.compile(r"(?:\s*\((?:\d{1,2}|[a-z])\)|[*†‡§]+)+$")     # 不去掉不带括号的数字（COVID-19、Bax24）


def clean_indication(s):
    """去掉适应证末尾的脚注记号：“Obesity(1)”→“Obesity”，“CRSwNP*”→“CRSwNP”。"""
    s = (s or "").strip()
    t = FOOTNOTE.sub("", s).strip()
    if re.search(r"[A-Za-z)]\s[1-9]$", t) and not re.search(r"(?i)\b(?:type|stage|grade|class|phase|part|cohort|group|tier|level|line|cycle|subtype|week|days?)\s[1-9]$", t):
        t = t[:-2].strip()
    return t if len(t) >= 2 else s


_CODE = re.compile(r"^[A-Z]{1,6}-?\d{2,}[A-Z]?$")                      # 化合物代码（AZD5004、MK-1022）不是试验名
_TRIAL = re.compile(r"^(?:[A-Z]{5,}|e?[A-Z][A-Za-z]*-[A-Za-z0-9-]+|[A-Z]{3,}[a-z]+|[A-Z][a-z]+[A-Z0-9][A-Za-z0-9-]*)$")


def strip_trial(asset, trial=""):
    """把混在药名里的试验名拿出来：“camizestrant CAMBRIA-1”→（“camizestrant”，“CAMBRIA-1”），
    “baxdrostat BaxHTN Bax24”→（“baxdrostat”，“BaxHTN Bax24”）。组合用药（“+ NHA”“+ IPH5201”）不动。"""
    a = (asset or "").strip()
    if trial and trial in a and a.replace(trial, "").strip():
        return re.sub(r"\s+", " ", a.replace(trial, "")).strip(), trial
    toks, got = a.split(" "), []
    while len(toks) > 1 and toks[-2] not in ("+", "/", "and", "with") and _TRIAL.match(toks[-1]) and not _CODE.match(toks[-1]):
        got.insert(0, toks.pop())
    return " ".join(toks), " ".join(got) or trial


def clean_asset(asset, mechanism):
    """“AJ1-11095, oral, Type II JAK2 inhibitor”→ 资产“AJ1-11095”，逗号后的描述进机制（机制原来空着时）。"""
    asset = clean_indication(asset)                                     # “Lebrikizumab(2)”→“Lebrikizumab”
    m = re.match(r"^([^,]{2,60}?),\s+(.{6,})$", asset or "")
    if m and m.group(1).count("(") == m.group(1).count(")") and re.search(r"[a-z]{4,}", m.group(2)) and len(m.group(1).split()) <= 4:
        return m.group(1).strip(), mechanism or m.group(2).strip()
    return asset, mechanism


def _find(hay, needle):
    return hay.find(needle) if needle else -1


def verify(row, chunk_n, kind="rows"):
    """返回 (是否通过, 原因)。chunk_n 是 _n() 过的整段文字。"""
    q = _n(row.get("quote"))
    if len(q) < 8:
        return False, "没有原文引用"
    pos = _find(chunk_n, q)
    if pos < 0:
        return False, "引用不在原文里"
    if kind == "milestones":
        w = _n(row.get("when"))
        if len(w) < 4 or w not in q:
            return False, "时间说法不在引用里"
        if not re.search(r"20[2-3]\d", w):
            return False, "时间说法里没有年份"
    ind = _n(row.get("indication"))
    if kind == "rows" and not ind:
        return False, "没有适应证"
    if ind and ind not in q:
        return False, "适应证不在引用里"
    names = [_n(row.get(k)) for k in ("asset", "code", "inn", "brand") if row.get(k)]
    if not names:
        return False, "没有药名"
    window = chunk_n[max(0, pos - 6000):pos + len(q)]
    if not any(nm in window for nm in names if len(nm) >= 2):
        return False, "药名不在引用和前文里"
    ph = _n(row.get("phase"))
    if kind != "milestones" and (kind == "rows" or ph):
        if not ph or not PHASE_WORD.search(ph):
            return False, "阶段原文看不出阶段"
        if ph not in q and ph not in chunk_n[:pos]:      # 表头、页眉、段首补的阶段小标题都在引用前面
            return False, "阶段原文不在引用和前面的表头里"
    return True, ""


def run_gpt(gpt, chunks, company, title, kind="rows", log=None, workers=1, key_base=None, pending=None):
    """各段并行交给模型（结果按段的顺序处理，输出是确定的）；返回 (通过核对的行, 丢弃统计)。
    gpt 是排队的回答者（llmq.Responder）时要给 key_base：每段一个问题，key = key_base + 段号 + 这段文字的指纹；
    还在排队的段号放进 pending（调用方这次不写原始记录，等答案齐了再整理）。"""
    from ..core import llmq
    prompt, schema, key = {"rows": (ROWS_PROMPT, ROWS_SCHEMA, "rows"), "events": (EVENTS_PROMPT, EVENTS_SCHEMA, "events"),
                           "milestones": (MS_PROMPT, MS_SCHEMA, "milestones")}[kind]
    out, dropped, seen, samples = [], {}, set(), []

    def ask(job):
        i, ch = job
        g = gpt
        if key_base is not None and hasattr(gpt, "with_key"):
            sha = hashlib.sha1(ch.encode("utf-8")).hexdigest()[:8]
            g = gpt.with_key("%s%02d-%s" % (key_base, i, sha), "pipeline-" + kind, supersede="%s%02d-" % (key_base, i))
        try:
            return g.respond(prompt.format(company=company, title=title), ch, schema=schema, max_tokens=16000)
        except llmq.Pending:
            if pending is not None:
                pending.append(i)
            return {}
    jobs = list(enumerate(chunks))
    if workers > 1 and len(chunks) > 1:
        with ThreadPoolExecutor(max_workers=workers) as pool:
            answers = list(pool.map(ask, jobs))
    else:
        answers = [ask(j) for j in jobs]
    for i, (ch, r) in enumerate(zip(chunks, answers)):
        items = ((r.get("data") or {}).get(key)) or []
        if log is not None:
            log.append("第 %d/%d 段：GPT 给出 %d 行%s" % (i + 1, len(chunks), len(items), "（回答不完整）" if r.get("status") == "incomplete" else ""))
        cn = _n(ch)
        for it in items:
            ok, why = verify(it, cn, kind)
            if not ok:
                dropped[why] = dropped.get(why, 0) + 1
                if len(samples) < 40:
                    samples.append(dict(it, why=why))
                continue
            if kind == "rows":
                k = tuple(_n(it.get(f)) for f in ("asset", "indication", "region"))
            elif kind == "milestones":
                k = tuple(_n(it.get(f)) for f in ("asset", "indication", "milestone", "when", "region"))
            elif it.get("trial"):                 # 同一试验的同一事件在摘要表和正文里各出现一次
                k = (_n(it["asset"]).split(" ")[0], _n(it["trial"]), it.get("event"), _n(it.get("region")))
            else:
                k = (_n(it.get("asset")), _n(it.get("indication")), it.get("event"), _n(it.get("region")))
            if k in seen:
                continue
            seen.add(k)
            out.append(it)
    if log is not None:
        log.append(samples)
    return out, dropped
