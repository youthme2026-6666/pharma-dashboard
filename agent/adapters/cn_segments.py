"""港股、A 股公司的收入构成（产品 / 分部 / 地区）。

做法（AGENTS.md：GPT 只做判断，数字由程序核对）：
1. 在已经通过核对的年报、中报（港股没有报告时用业绩公告）里，按关键词找收入拆分表所在的几页；
2. GPT 只“抄表”：每个方向（product / segment / geography）一张表，名称原文、数字原文、金额单位原文、
   表是全部营业收入还是只有主营业务（A 股“主营业务分产品情况”）；不换算、不相加、不补“其他”；
3. 程序逐项核对：名称后紧跟本期金额，不能把别行的数配过来或重复用同一格；单位认得；各项之和 = 这份报告利润表的营业收入
   （容差：每一项和营收各半个印刷单位）。只列了一部分时：之和小于营收且至少占九成，差额列为“其他（未单列）”；
   A 股主营业务表的差额是其他业务收入（至少占八成），列为“其他业务收入”。之和大于营收（把小计也抄进来了）不收。
4. 成员的 member 键：同一公司同一方向下，原文名称（去空白）→ 第一次见到时由英文译名生成的 ASCII 键，记在 state 里，
   以后各期沿用，跨期稳定。
没通过核对的报告记下原因，下次不再重复问 GPT（规则版本 SEG_VERSION 变了才重做）。
"""
import hashlib
import json
import re
import time
import unicodedata

from . import sec_xbrl as X

SEG_VERSION = 5            # 2：名称跨行、表头 + 子项的名称，同一方向几张表取能核对上的；英文名必须是英文
                           # 3：页面文字先做 NFKC（有的中报抽出来是康熙部首“⾏”，关键词找不到页）；上次没拆出的重拆
                           # 4：逐项配对名称和金额，保留印刷值与页码，无法定位时标待核
                           # 5：选页同分取近的；已拆过、但缺了别的期都有的产品方向的报告再拆一次
MIN_OK_VERSION = 2         # 这个版本以后拆出、核对通过的继续用（成员键稳定），不重拆
MAX_QUEUE = 12             # GPT 不能用时每家公司每次最多排队几份
MAX_PER_RUN = 8            # 每家公司每次最多新问 GPT 几份报告（首次补齐分几天完成）
TIME_BUDGET = 240          # 每家公司每次的时间上限（秒）
PAGE_CHARS = 4500          # 每页最多给 GPT 多少字
MAX_PAGES = 6
MIN_COVER = 0.9            # 只列了一部分时至少占营收九成（与 SEC 的拆法一致）
MAIN_COVER = 0.8           # A 股主营业务表：其他业务收入最多两成
AXES = ("product", "segment", "geography")
OTHER_BUSINESS = "OtherBusiness"

KEYS = [   # (正则, 权重)
    (r"主营业务分产品|分产品情况|营业收入构成|占(?:公司)?营业收入\s*10%\s*以上|占比\s*10%\s*以上的产品", 4),
    (r"主营业务分行业|分行业情况|分地区情况|主营业务分地区|分产品或服务|分产品", 2),
    (r"segment revenues?|revenue and segment information|disaggregation of revenue|revenue by (?:product|therapeutic|type|segment|geograph)|"
     r"types? of goods or services|geographical (?:information|market)|by (?:major )?product lines?|by therapeutic area", 4),
    (r"sales of (?:pharmaceutical )?products|licen[cs]e fee income|revenue from contracts with customers|finished drugs?|"
     r"segment information|reportable segments?|收入分类|按产品|按地区|按治疗领域", 1),
]
_KEYS = [(re.compile(p, re.I), w) for p, w in KEYS]
_NUM = re.compile(r"\(?-?\d{1,3}(?:,\d{3})+(?:\.\d+)?\)?|\(?-?\d+\.\d+\)?|\(?-?\d{4,}\)?")

INSTRUCTIONS = (
    "你会收到一家中国医药公司定期报告（年报、中报或业绩公告）里的几页文字（每页前面标了页码），以及这份报告本期的营业收入（百万元）。"
    "请找出本期（本报告期，不是上年同期，也不是累计到别的期间）营业收入的拆分表，每个方向最多一张："
    "product = 按产品、产品类别、治疗领域或收入类型（例如药品销售、授权收入、研发服务）；segment = 按经营分部；geography = 按地区。"
    "只抄表，不要计算：name 照抄表里的名称（中文表抄中文，英文表抄英文）；value 照抄本期那一列的数字原文（保留千分位逗号、小数点和括号）；"
    "unit 照抄表头或表旁边写的金额单位原文（例如“单位：元”“人民币千元”“RMB'000”“RMB million”）；"
    "合计行、小计行不要放进 items（合计数照抄到 total，没有合计行就留空）；不要自己补“其他”；"
    "scope：表只包括主营业务时写 main_business（A 股“主营业务分产品情况”之类），包括全部营业收入时写 total；"
    "page 写表所在的页码。每个 item 另给 name_en（英文译名，只用英文字母，不要照抄中文）和 name_zh（中文名）。"
    "同一方向有几张表时选最细、又覆盖全部收入的那张；只有成本、毛利、产量、销量的表不要。找不到就返回空的 breakdowns。")

SCHEMA = {
    "type": "object", "additionalProperties": False, "required": ["breakdowns"],
    "properties": {"breakdowns": {"type": "array", "items": {
        "type": "object", "additionalProperties": False,
        "required": ["axis", "unit", "scope", "total", "page", "items"],
        "properties": {
            "axis": {"type": "string", "enum": list(AXES)},
            "unit": {"type": "string"},
            "scope": {"type": "string", "enum": ["total", "main_business"]},
            "total": {"type": "string"},
            "page": {"type": "integer"},
            "items": {"type": "array", "items": {
                "type": "object", "additionalProperties": False, "required": ["name", "name_en", "name_zh", "value"],
                "properties": {"name": {"type": "string"}, "name_en": {"type": "string"}, "name_zh": {"type": "string"},
                               "value": {"type": "string"}}}}}}}}}


# ---------------------------------------------------------------- 找页
def candidate_pages(pages):
    """按关键词给每页打分，取最高的几页，再加上最高两页各自的下一页（表常常跨页）。返回 [(页码, 文字)]，按页码排。"""
    scored = []
    for i, t in enumerate(pages):
        if not t or len(_NUM.findall(t)) < 4:
            continue
        flat = re.sub(r"\s+", "", t)          # 有的 PDF 抽出来的中文字之间带空格（“主 营 业 务”）
        s = sum(w * max(len(p.findall(t)), len(p.findall(flat))) for p, w in _KEYS)
        if s:
            scored.append((s, i))
    # 同分时取离得分最高那页近的（表在附注里挨着；石药 2025 年报收入类型表那页和前面董事会报告的一页同分，原来按页码取了前面那页）
    best = max(scored, key=lambda x: (x[0], -x[1]))[1] if scored else 0
    scored.sort(key=lambda x: (-x[0], abs(x[1] - best), x[1]))
    pick = [i for _, i in scored[:MAX_PAGES - 2]]
    for _, i in scored[:2]:
        if i + 1 < len(pages) and i + 1 not in pick:
            pick.append(i + 1)
    return [(i + 1, pages[i][:PAGE_CHARS]) for i in sorted(pick)[:MAX_PAGES]]


# ---------------------------------------------------------------- 核对
def _squash(s):
    """比对用：NFKC（全角冒号、括号、逗号→半角）后去掉空白；原文和答案两边都这样处理。"""
    s = unicodedata.normalize("NFKC", s or "")
    for a, b in (("’", "'"), ("‘", "'"), ("“", '"'), ("”", '"')):     # 弯引号和直引号当成同一个（同一份报告不同年份写法不一）
        s = s.replace(a, b)
    return re.sub(r"\s+", "", s)


def unit_scale(unit):
    """金额单位原文 → 换算成百万的倍数；认不出返回 None。"""
    u = _squash(unit).lower()
    if not u:
        return None
    if re.search(r"百万|million|mn\b|m\)?$", u):
        return 1.0
    if re.search(r"千元|'000|thousand", u):
        return 1e-3
    if re.search(r"万元", u):
        return 1e-2
    if re.search(r"亿元", u):
        return 100.0
    if re.search(r"元|yuan|rmb$|人民币$", u):
        return 1e-6
    return None


def parse_num(s):
    """数字原文 → (数值, 小数位数)；“-”“–”“—”当 0；认不出返回 None。"""
    t = (s or "").strip().replace(" ", "")
    if t in ("-", "–", "—", "－"):
        return 0.0, 0
    neg = t.startswith("(") and t.endswith(")") or t.startswith("-") or t.startswith("−")
    t = t.strip("()").lstrip("-−")
    if not re.fullmatch(r"\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?", t):
        return None
    dec = len(t.split(".", 1)[1]) if "." in t else 0
    v = float(t.replace(",", ""))
    return (-v if neg else v), dec


def _key(name):
    return _squash(name).lower()


def clean_name(name):
    """名称原文：中文名去掉中间的空白（跨行“生命信息与支持\n类产品”），英文名空白合成一个空格。"""
    name = (name or "").strip()
    return re.sub(r"\s+", "" if re.search(r"[\u3400-\u9fff]", name) else " ", name)


_PARTS = re.compile(r"\s+[-–—:：]\s+|\s*[–—]\s*")


def name_in(name, blob):
    """名称在原文里：整个名称在；或者是“表头 – 子项”拼起来的（石药：Bulk products – Vitamin C），各部分都在。"""
    if _key(name) in blob:
        return True
    parts = [p for p in _PARTS.split(name) if p.strip()]
    return len(parts) > 1 and all(len(_key(p)) >= 2 and _key(p) in blob for p in parts)


def _row_evidence(items, pages):
    """把每个名称绑到其后第一格金额。跨行名称可含空格，复合名可用最后一级子项定位。

    返回实际页码和印刷值。仅在整表合计核对之后调用，防止金额互换、数字子串、
    凭空补横线、同一格重复抄写。页面未保留足够的排版信息时转为待核。
    """
    seen, evidence = set(), []
    for item in items:
        name, value = clean_name(item["name"]), _squash(item["value"])
        suffix = _PARTS.split(name)[-1].strip()
        # 子项可能跨行或一个字一格。金额保留数字边界，不将相邻列拼在一起。
        label = r"\s*".join(re.escape(c) for c in _key(suffix))
        regex = re.compile(r"(?<![a-z])" + label + r"\s*[:：]?\s*(" + re.escape(value) + r")(?![\d,.%])", re.I)
        pos = next(((p, m.start(1)) for p, text in pages.items() for m in regex.finditer(text) if (p, m.start(1)) not in seen), None)
        if not suffix or pos is None:
            return [], "待核，无法在同一行确认“%s”的本期金额“%s”" % (name, value)
        seen.add(pos)
        evidence.append({"page": pos[0], "name": name, "value": value})
    return evidence, None


def verify(ans, texts, revenue, revenue_half):
    """GPT 的回答 → ({方向: {"scope", "unit", "page", "items": [[名称原文, 英文, 中文, 百万值, 半个单位]], "other": 差额或 None,
    "other_kind"}}, 问题列表)。texts：给 GPT 的那几页（页码 → 文字）；revenue：本期营业收入（百万）。"""
    blob = _squash("\n".join(texts.values())).lower()
    pages = {p: norm_text(t) for p, t in texts.items()}
    out, probs = {}, []
    for b in (ans or {}).get("breakdowns") or []:
        axis = b.get("axis")
        tag = "%s 表" % {"product": "产品", "segment": "分部", "geography": "地区"}.get(axis, axis)
        if axis not in AXES:
            probs.append("%s：方向不认识" % tag)
            continue
        scale = unit_scale(b.get("unit"))
        if scale is None or _squash(b.get("unit")).lower() not in blob:
            probs.append("%s：金额单位“%s”认不出或原文里没有" % (tag, b.get("unit")))
            continue
        items, bad, seen = [], [], set()
        for it in b.get("items") or []:
            nm, val = clean_name(it.get("name")), it.get("value") or ""
            p = parse_num(val)
            if not nm or not name_in(nm, blob):
                bad.append("名称“%s”原文里没有" % nm)
            elif p is None or (_squash(val).lower() not in blob and val.strip() not in ("-", "–", "—", "－")):
                bad.append("“%s”的数字“%s”原文里没有" % (nm, val))
            elif _key(nm) in seen:            # 同名两行（信达：授权收入分“某一时点 / 一段时间”两行）：合起来；抄重了的由下面的合计核对挡住
                x = next(x for x in items if _key(x[0]) == _key(nm))
                x[3] += p[0] * scale
                x[4] += 0.5 * 10 ** (-p[1]) * scale
            else:
                seen.add(_key(nm))
                en = " ".join((it.get("name_en") or "").split())
                if not re.fullmatch(r"[\x20-\x7e]*[A-Za-z][\x20-\x7e]*", en):
                    en = nm if re.fullmatch(r"[\x20-\x7e]+", nm) else ""          # 英文名照抄了中文：不要
                items.append([nm, en, clean_name(it.get("name_zh")), p[0] * scale, 0.5 * 10 ** (-p[1]) * scale])
        if bad:
            probs.append("%s：%s" % (tag, "；".join(bad[:4])))
            continue
        if len(items) < 2:
            probs.append("%s：少于两项" % tag)
            continue
        s = sum(x[3] for x in items)
        tol = sum(x[4] for x in items) + revenue_half + 1e-6
        if b.get("total"):
            pt = parse_num(b["total"])
            if pt is None or _squash(b["total"]).lower() not in blob:
                probs.append("%s：合计“%s”原文里没有" % (tag, b["total"]))
                continue
            if abs(pt[0] * scale - s) > tol + 0.5 * 10 ** (-pt[1]) * scale:
                probs.append("%s：各项之和 %.1f 与表里的合计 %.1f 对不上" % (tag, s, pt[0] * scale))
                continue
        rec = {"scope": b.get("scope"), "unit": b.get("unit"), "page": b.get("page"), "items": items, "other": None, "other_kind": None}
        main = b.get("scope") == "main_business" and "主营业务" in blob
        if abs(s - revenue) <= tol:
            pass
        elif s < revenue and s >= MIN_COVER * revenue:
            rec.update(other=revenue - s, other_kind=X.OTHER_MEMBER)
        elif s < revenue and main and s >= MAIN_COVER * revenue:
            rec.update(other=revenue - s, other_kind=OTHER_BUSINESS)
        else:
            probs.append("%s：各项之和 %.1f 与营业收入 %.1f 对不上（占 %.0f%%）" % (tag, s, revenue, 100.0 * s / revenue if revenue else 0))
            continue
        if any(x[3] < -1e-6 for x in items):
            probs.append("%s：有负数" % tag)
            continue
        # 表头的金额单位须在本页或紧邻的上一页，不能借用另一份表的单位。
        unit = _squash(b["unit"]).lower()
        candidates = {p: t for p, t in pages.items()
                      if unit in _squash(t).lower() or unit in _squash(pages.get(p - 1, "")).lower()}
        evidence, problem = _row_evidence(b["items"], candidates)
        if problem:
            probs.append("%s：%s" % (tag, problem))
            continue
        rec.update(page=evidence[0]["page"], evidence=evidence)
        rank = (rec["other"] is None, len(items))           # 同一方向几张表都核对上：要覆盖全部营收的、再要细的
        if axis not in out or rank > out[axis][0]:
            out[axis] = (rank, rec)
    return {a: r for a, (_, r) in out.items()}, probs


# ---------------------------------------------------------------- 成员键
def _ascii_key(en):
    words = re.findall(r"[A-Za-z0-9]+", en or "")
    return "".join(w[:1].upper() + w[1:] for w in words)[:60]


def _canonical(ids):
    """同一名称（只差引号写法）以前生成过几个键时取最短的那个（后生成的都是在它后面加序号）。"""
    return min(ids, key=lambda i: (len(i), i))


def member_aliases(members):
    """(方向, 成员键) → 规范键：同一名称只差引号写法、以前生成了两个键的，合成一个（报告记录里存的旧键照样能用）。"""
    out = {}
    for axis, tab in (members or {}).items():
        groups = {}
        for k, v in tab.items():
            groups.setdefault(_key(k), []).append(v["id"])
        for ids in groups.values():
            for i in ids:
                out[(axis, i)] = _canonical(ids)
    return out


def member_of(members, axis, name, name_en):
    """原文名称 → 跨期稳定的 member 键（第一次见到时用英文译名生成，同方向内不重复）。members 是 state 里的表，会被更新。"""
    tab = members.setdefault(axis, {})
    k = _key(name)
    same = [v["id"] for kk, v in tab.items() if kk == k or _key(kk) == k]    # 旧键可能是统一引号之前存的
    if same:
        return _canonical(same)
    base = _ascii_key(name if re.fullmatch(r"[\x00-\x7f]+", name) else name_en) or \
        "M" + hashlib.sha1(k.encode("utf-8")).hexdigest()[:8]          # 没有英文名：用原文名称的指纹（同样跨期稳定）
    used = {v["id"] for v in tab.values()}
    mid, n = base, 2
    while mid in used or mid in (X.OTHER_MEMBER, OTHER_BUSINESS):
        mid, n = "%s%d" % (base, n), n + 1
    tab[k] = {"id": mid, "en": name_en or name, "zh": name if re.search(r"[㐀-鿿]", name) else ""}
    return mid


# ---------------------------------------------------------------- 取数
def _targets(records):
    """要拆的报告：通过核对的全年、半年报告；同一期间有完整报告就不用业绩公告（报告没拆出来时再用公告）。"""
    by = {}
    for r in records.values():
        if r.get("status") != "ok" or str(r.get("months")) not in ("6", "12"):
            continue
        rev = ((r.get("values") or {}).get("income") or {}).get("cur", {}).get("revenue")
        if rev is None or rev <= 0 or str(r.get("url", "")).lower().endswith((".htm", ".html")):
            continue
        by.setdefault((r["fiscal_year"], str(r["months"])), []).append(r)
    out = []
    for k, rs in by.items():
        rs.sort(key=lambda r: (r.get("kind") != "report", r["published"]))
        out.append(rs)
    out.sort(key=lambda rs: rs[0]["period_end"], reverse=True)      # 新的先做
    return out


def _redo(r, have):
    """核对通过、但缺了这家公司别的期都拆出过的产品（收入类型）方向，又是旧规则拆的报告：按现在的规则再拆一次（只一次）。"""
    sg = r.get("segments") or {}
    return "product" in have and "product" not in (sg.get("axes") or {}) and (sg.get("v") or 0) < 5


def _ok(r):
    """这份报告的收入构成可用：通过核对、且是 MIN_OK_VERSION 以后的规则拆的（更早的成员键不稳定，要重拆）。"""
    sg = r.get("segments") or {}
    return sg.get("status") == "ok" and (sg.get("v") or 0) >= MIN_OK_VERSION


def norm_text(t):
    """PDF 抽出的文字统一写法：NFKC（康熙部首“⾏”→“行”、全角数字和逗号→半角）、弯引号→直引号。"""
    t = unicodedata.normalize("NFKC", t or "")
    for a, b in (("\u2019", "'"), ("\u2018", "'"), ("\u201c", '"'), ("\u201d", '"'), ("\u00a0", " "), ("\u3000", " ")):
        t = t.replace(a, b)
    return t


def update(company, ctx, http, records, state, res, save_record, pdf_pages):
    """给还没拆过（或规则版本变了、上次没拆出）的报告拆收入构成，结果存进报告记录 rec["segments"]。
    GPT 能用就问 GPT；不能用就排队（agent/core/llmq.py），由 Claude 会话回答，下次运行时同样核对后写入。"""
    from ..core import llmq
    cid = company["id"]
    if (state.get("cn_seg_version") or 0) < MIN_OK_VERSION:     # 早期规则的成员键不稳定：重新生成（那些报告也会重拆）
        state["cn_seg_members"] = {}
    state["cn_seg_version"] = SEG_VERSION
    members = state.setdefault("cn_seg_members", {})
    asked, queued, t0, fails = 0, 0, time.time(), []
    have = {a for r in records.values() if _ok(r) for a in (r["segments"].get("axes") or {})}
    for rs in _targets(records):
        done = next((r for r in rs if _ok(r)), None)
        if done and not _redo(done, have):
            continue
        for r in ([done] if done else rs):
            sg = r.get("segments") or {}
            if sg.get("v") == SEG_VERSION:
                continue                     # 这份按现在的规则拆过（没通过）：不再问，换同期另一份
            if asked >= MAX_PER_RUN or queued >= MAX_QUEUE or time.time() - t0 > TIME_BUDGET:
                res.warnings.append("收入构成：还有报告等下次拆")
                break
            key = "segments-%s" % r["doc"]
            try:
                pages = [norm_text(p) for p in pdf_pages(http, r["url"])]
            except Exception as e:  # noqa: BLE001 —— 下载失败下次再试
                fails.append("%s：%s" % (r["title"], e))
                continue
            cands = candidate_pages(pages)
            rev = r["values"]["income"]["cur"]["revenue"]
            half = 0.5 * ((r.get("unit") or {}).get("scale") or 1e-6)
            rec = {"v": SEG_VERSION, "processed": ctx.today.isoformat(), "pages": [p for p, _ in cands]}
            if not cands:
                rec.update(status="none", problems=["没找到收入拆分表所在的页"])
            else:
                payload = {"company": "%s %s" % (company.get("name_zh", ""), company.get("name_en", "")), "document": r["title"],
                           "period_end": r["period_end"], "months": r["months"], "revenue_million": round(rev, 3),
                           "pages": [{"page": p, "text": t} for p, t in cands]}
                try:
                    ans = llmq.ask(ctx, cid, key, "cn_segments", INSTRUCTIONS, json.dumps(payload, ensure_ascii=False), SCHEMA, max_tokens=5000)
                except llmq.Pending:
                    queued += 1
                    break                    # 这一期等回答，不换同期另一份
                except Exception as e:  # noqa: BLE001 —— GPT 偶发失败下次再试
                    fails.append("%s：GPT 失败 %s" % (r["title"], str(e)[:160]))
                    continue
                asked += 1
                who = (llmq.answered_by(ctx, cid, key) or "GPT ").strip()
                got, probs = verify(ans, dict(cands), rev, half)
                for axis, b in got.items():
                    for it in b["items"]:
                        it.insert(0, member_of(members, axis, it[0], it[1]))
                rec.update(status="ok" if got else "none", axes=got, problems=probs[:8], by=who)
                if any("待核" in p for p in probs):
                    res.warnings.append("%s 收入构成：%s" % (r["title"], "；".join(p for p in probs if "待核" in p)))
                llmq.clear(ctx, cid, key)
            if done:                         # 再拆一次：以前核对过的方向这次没拆出就留着
                rec.update(status="ok", axes=dict(done["segments"].get("axes") or {}, **(rec.get("axes") or {})))
            r["segments"] = rec
            save_record(r)
            if rec["status"] == "ok":
                break
    if queued:
        res.warnings.append("收入构成：%d 份报告排队等 GPT 或 Claude 抄表（python -m agent.core.llmq list）" % queued)
    if fails:
        res.warnings.append("收入构成：%d 份报告这次没拆成（下次再试）：%s" % (len(fails), "；".join(fails[:3])))


def rows(records, company, members):
    """报告记录里拆好的收入构成 → segments.csv 的行（全年 FY、上半年 H1；两者成员一致时推算下半年 H2 = 全年 − 上半年）。"""
    names = {}
    for axis, tab in (members or {}).items():
        for v in tab.values():
            names[(axis, v["id"])] = v
    alias = member_aliases(members)
    pick = {}
    for rs in _targets(records):
        r = next((x for x in rs if _ok(x)), None)
        if r:
            pick[(r["fiscal_year"], str(r["months"]))] = r
    out = []
    by = {}
    for (fy, months), r in sorted(pick.items()):
        fp = "FY" if months == "12" else "H1"
        cur = (r.get("unit") or {}).get("currency") or company.get("currency")
        for axis, b in r["segments"]["axes"].items():
            vals = {}
            for mid, nm, en, zh, v, _half in b["items"]:
                mid = alias.get((axis, mid), mid)
                vals[mid] = (v, "reported", en or nm, zh or (nm if re.search(r"[㐀-鿿]", nm) else ""))
            if b.get("other"):
                k = b["other_kind"]
                vals[k] = (b["other"], "derived", "Other business" if k == OTHER_BUSINESS else "Other (not itemized)",
                           "其他业务收入" if k == OTHER_BUSINESS else "其他（未单列）")
            by[(fy, fp, axis)] = (r, vals, cur)
            for mid, (v, basis, en, zh) in vals.items():
                n = names.get((axis, mid)) or {}
                out.append(_row(fy, fp, r["period_end"], 12 if fp == "FY" else 6, axis, mid, n.get("en") or en, n.get("zh") or zh,
                                v, cur, basis, r["url"]))
    for (fy, fp, axis), (r, vals, cur) in list(by.items()):
        if fp != "FY" or (fy, "H1", axis) not in by:
            continue
        h1 = by[(fy, "H1", axis)][1]
        if set(h1) != set(vals):
            continue
        for mid, (v, basis, en, zh) in vals.items():
            n = names.get((axis, mid)) or {}
            out.append(_row(fy, "H2", r["period_end"], 6, axis, mid, n.get("en") or en, n.get("zh") or zh, v - h1[mid][0], cur,
                            "derived", "%s − %s" % (r["url"], by[(fy, "H1", axis)][0]["url"])))
    out.sort(key=lambda x: (x["period_end"], x["months"], x["axis"], -x["value"]))
    return out


def _row(fy, fp, end, months, axis, member, en, zh, value, cur, basis, source):
    return {"fiscal_year": str(fy), "fiscal_period": fp, "period_end": end, "months": months, "axis": axis, "member": member,
            "name_en": en, "name_zh": zh, "group": "", "value": round(value, 6), "currency": cur, "unit": "millions",
            "basis": basis, "source": source}
