"""从文字里挑出管线相关的段落，交给 GPT 整理成行，再逐行核对原文。

核对规则（verify）：
- quote（GPT 抄下的原文行或句子）必须一字不差地出现在这段文字里（大小写、空白、表格分隔符不计）；
- 适应证必须出现在 quote 里；
- 阶段原文必须出现在 quote 里，或出现在它前面最近的表头 / 页眉里（管线图常把阶段写在列头或页眉）；
- 药名（asset / code / inn / brand 之一）必须出现在 quote 里，或出现在它前面不远处（表格里同一药物的后续行常省略药名）。
任何一条不满足就丢弃这一行，并记下原因。
"""
import re

PHASE_HINT = re.compile(
    r"\bphase\s*(?:[0-4]|i{1,3}v?|iv)\b|\bph\s?[1-3]\b|\bP[1-3]\b|registration|pre-?registration|submitted|submission|"
    r"filed|under review|regulatory review|approved|approval|launched|pre-?clinical|IND-enabling|"
    r"[ⅠⅡⅢⅣ]\s*期|(?:I|II|III|IV|1|2|3|4|一|二|三)\s*期|临床前|申报上市|上市申请|已上市|获批", re.I)
PHASE_WORD = re.compile(
    r"phase\s*(?:[0-4]|i{1,3}v?|iv)|\bph\s?[1-3]\b|\bP[1-3]\b|registration|submi|filed|filing|review|approv|launch|"
    r"pre-?clinical|IND-enabling|期|临床前|申报|上市|获批|NDA|BLA|MAA", re.I)
EVENT_HINT = re.compile(r"approv|submi|filing|filed|accept|readout|met (?:the|its|all|both)|did not meet|discontinu|"
                        r"terminat|initiat|start|positive|negative|futility|获批|递交|受理|读出|终止|启动", re.I)
MAX_CHUNK = 12000      # 一段太长，GPT 列出的行会超过输出上限


def _n(s):
    """比对用的规范化：小写、去掉表格分隔符和多余空白、统一引号和破折号。"""
    s = (s or "").lower().replace("|", " ")
    s = re.sub(r"[‘’‛′]", "'", s)
    s = re.sub(r"[“”″]", '"', s)
    s = re.sub(r"[‐-―−]", "-", s)
    s = s.replace("®", "").replace("™", "").replace("​", "")
    return re.sub(r"\s+", " ", s).strip()


def sections(text, hint=PHASE_HINT, before=6, after=3, min_hits=2, budget=160000):
    """挑出提到阶段的行和它们前后几行，合并成块；只留至少有 min_hits 行命中的块。
    超出 budget 时按命中密度保留。返回若干段文字（每段不超过 MAX_CHUNK）。"""
    lines = text.split("\n")
    hot = [i for i, ln in enumerate(lines) if hint.search(ln)]
    blocks = []
    for i in hot:
        a, b = max(0, i - before), min(len(lines), i + after + 1)
        if blocks and a <= blocks[-1][1]:
            blocks[-1][1] = max(blocks[-1][1], b)
            blocks[-1][2] += 1
        else:
            blocks.append([a, b, 1])
    blocks = [b for b in blocks if b[2] >= min_hits]
    size = lambda b: sum(len(lines[i]) + 1 for i in range(b[0], b[1]))
    if sum(size(b) for b in blocks) > budget:
        keep, used = [], 0
        for b in sorted(blocks, key=lambda b: -b[2] / max(1, size(b))):
            if used + size(b) <= budget:
                keep.append(b)
                used += size(b)
        blocks = sorted(keep)
    chunks, cur = [], []
    for a, b, _ in blocks:
        part = "\n".join(lines[a:b])
        while len(part) > MAX_CHUNK:          # 特别长的块按行切开
            cut = part.rfind("\n", 0, MAX_CHUNK)
            cut = cut if cut > 0 else MAX_CHUNK
            chunks.append(part[:cut])
            part = part[cut:]
        if cur and sum(len(x) for x in cur) + len(part) > MAX_CHUNK:
            chunks.append("\n…\n".join(cur))
            cur = []
        cur.append(part)
    if cur:
        chunks.append("\n…\n".join(cur))
    return chunks


# ---------------------------------------------------------------- GPT
ROW_FIELDS = ["asset", "code", "inn", "brand", "indication", "phase", "region", "mechanism", "partner", "status", "quote"]
ROWS_SCHEMA = {
    "type": "object", "additionalProperties": False, "required": ["rows"],
    "properties": {"rows": {"type": "array", "items": {
        "type": "object", "additionalProperties": False, "required": ROW_FIELDS,
        "properties": {k: ({"type": "string", "enum": ["active", "discontinued"]} if k == "status" else {"type": "string"})
                       for k in ROW_FIELDS}}}}}

ROWS_PROMPT = """You read excerpts of a pharmaceutical company's own disclosure ({company}; document: {title}) and list its development pipeline.
Return one row per compound x indication (x region, only when the text gives a different status per region) whose CURRENT development status the text states.
Rules:
- Copy strings exactly as written in the excerpt; never translate, expand abbreviations or invent.
- asset: the compound as written (e.g. "Retatrutide", "MK-1022", "Enhertu"). code / inn / brand: fill only if written; otherwise "".
- indication: as written (abbreviations allowed, e.g. "1L HER2+ mBC").
- phase: the status text exactly as written for this row: e.g. "Phase 3", "Phase II", "Submitted", "Registration", "Approved", "Ⅲ期".
  If the table puts the phase in a column header or page header instead of the row, copy that header text.
- region / mechanism / partner: only if written for this row; else "".
- status: "discontinued" only if the text says this compound x indication was discontinued, terminated or removed; else "active".
- quote: the exact line or sentence that shows this row (one table row or one sentence, max 400 characters), copied verbatim.
- Skip marketed products that only appear in sales tables, competitors' products, and generic statements without a specific compound and indication.
- Phase 1 and preclinical rows count too if listed.
Return JSON: {{"rows": [...]}}; an empty list if the excerpt has no pipeline entries."""

EVENT_FIELDS = ["asset", "indication", "event", "region", "phase", "note", "quote"]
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
- asset and indication: copied exactly as written. phase: the phase of the trial or the new status if written (e.g. "Phase III", "Approved"), else "".
- region: e.g. "US", "EU", "JP", "CN" if written for this event; else "".
- note: one short Chinese sentence (max 60 characters) stating what happened, using only facts in the quote.
- quote: the exact table row or sentence (max 400 characters), copied verbatim.
Skip financial results, sales, guidance, business development, and events of other companies' products.
Return JSON: {{"events": [...]}}; an empty list if there are none."""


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
    if kind == "rows" or ph:
        if not ph or not PHASE_WORD.search(ph):
            return False, "阶段原文看不出阶段"
        if ph not in q and ph not in chunk_n[max(0, pos - 4000):pos]:
            return False, "阶段原文不在引用和前面的表头里"
    return True, ""


def run_gpt(gpt, chunks, company, title, kind="rows", log=None):
    """逐段调用 GPT；返回 (通过核对的行, 丢弃统计)。"""
    prompt, schema, key = (ROWS_PROMPT, ROWS_SCHEMA, "rows") if kind == "rows" else (EVENTS_PROMPT, EVENTS_SCHEMA, "events")
    out, dropped, seen = [], {}, set()
    for i, ch in enumerate(chunks):
        r = gpt.respond(prompt.format(company=company, title=title), ch, schema=schema, max_tokens=16000)
        items = ((r.get("data") or {}).get(key)) or []
        if log is not None:
            log.append("第 %d/%d 段：GPT 给出 %d 行%s" % (i + 1, len(chunks), len(items), "（回答不完整）" if r.get("status") == "incomplete" else ""))
        cn = _n(ch)
        for it in items:
            ok, why = verify(it, cn, kind)
            if not ok:
                dropped[why] = dropped.get(why, 0) + 1
                continue
            k = tuple(_n(it.get(f)) for f in (("asset", "indication", "region") if kind == "rows" else ("asset", "indication", "event", "region")))
            if k in seen:
                continue
            seen.add(k)
            out.append(it)
    return out, dropped
