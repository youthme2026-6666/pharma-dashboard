"""收入构成的每一项是什么（kind），属于哪一套拆分（scheme）。写进 segments.csv 的 kind、scheme 两列。

为什么要分：segments.csv 的“产品”方向里什么都有——真产品、治疗领域、收入类型（产品销售、许可、合作）、余额（其他、差额）。
页面以前把它们全当产品画、全当药去认；公司换了拆分口径，同比也照算。分开以后：

- 「产品」板块、检索、全景、master/dist/sales.json 只把 kind=product 的当产品；
- 「公司营收」板块按公司自己的口径（分部、业务线或治疗领域、地区、收入类型）拆；
- 同比只在同一个 scheme 里算，余额和多品牌合计不算同比（它们的范围每年在变）。

类型（KINDS）怎么定：
1. 规则直接定：余额（其他、差额、未单列……）、地区方向、主数据已核对的产品（master/dist/sales.json 的 verified）；
2. 其余的按 AGENTS.md 规则 5 走 llmq 排队（task=revenue-items），由 Claude 会话回答；答案写入前核对（每项都答了、类型在词表里、
   地区只能在地区或分部方向、补的中文名只能从 TYPE_ZH 里选），通过的存进 state/<公司>/revenue_items.json，以后不再问；
   补的中文名只在公开名称时用（segment_names.public_zh），不写进 data/ 的 name_zh；
3. 还没答的项 kind 留空：不进「产品」板块，也不当药。

口径（scheme）怎么定（全是确定性规则）：同一期、同一方向的各项属于同一套拆分，加起来等于营收（余额由适配器补齐）。
编号 = 方向.方法.版本，例如 product.product.1、segment.line.2：
- 方法看这一期里金额最大的类型（余额不算）：产品或多品牌合计 → product，业务线 → line，收入类型 → type，地区 → region；
- 同一方法下，和以前的版本比有名有姓的项（不含余额、多品牌合计）重合不到一半，就换一个版本；重合过半的沿用最近的那个版本
  （半年报和年报列项不同的公司各自接上）；
- SEC 申报把以前某期某一项的数重述了（改了 3% 以上；换口径后第一年每份季报都重述去年同期，只算一次），
  这一项从那份申报自己的期末起在口径后面加 rN（例如 product.product.2r1），只有它不和以前比，同表别的项照常。

命令：
    python -m agent.core.revenue_items status [公司 ...]     # 每家已定、待答、没定的项数
    python -m agent.core.revenue_items ask [公司 ...]        # 先收已有的答案，再给没定的项排队提问
    python -m agent.core.revenue_items apply [公司 ...]      # 收答案，把 kind、scheme 写进 data/<公司>/segments.csv
"""
import argparse
import csv
import datetime as dt
import hashlib
import json
import os
import re
from collections import OrderedDict, defaultdict
from functools import lru_cache

from . import llmq

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from .schema import SEGMENT_KINDS

KINDS = OrderedDict([
    ("product", "产品：单一品牌或产品线（器械、工具公司的产品线也算）"),
    ("brand_group", "多品牌合计：某个领域或某类的“其他产品”“成熟产品”等，范围会随单列的产品变"),
    ("line", "业务线或治疗领域：公司按业务、领域、技术平台、产品类别分的大类"),
    ("revenue_type", "收入类型：产品销售、许可、合作、分成、服务、补助等按收入性质分的"),
    ("residual", "余额：其他、差额、未单列、抵销等凑齐营收的项"),
    ("region", "地区：国家、地区、境内境外"),
])
assert tuple(KINDS) == SEGMENT_KINDS
NAMED = {"product", "line", "revenue_type", "region"}          # 有自己固定含义、可以算同比的
METHOD = {"product": "product", "brand_group": "product", "line": "line", "revenue_type": "type", "region": "region"}
# 收入类型没有中文原名时，页面用这里的叫法（只能从这里选，不另外翻译）
TYPE_ZH = ("产品销售", "许可收入", "合作收入", "分成收入", "服务收入", "补助收入", "经常性收入", "非经常性收入", "其他收入")
# 地区没有中文原名时（港股年报英文版），页面用这里的固定叫法；只认这几个写法，括号里的缩写说明去掉再比
REGION_ZH = {"china": "中国", "chinese mainland": "中国内地", "mainland china": "中国内地", "europe": "欧洲", "japan": "日本",
             "u.s.": "美国", "us": "美国", "usa": "美国", "united states": "美国", "united states of america": "美国",
             "other regions": "其他地区", "others": "其他地区", "row": "其他地区", "rest of world": "其他地区"}
TASK = "revenue-items"
PREFIX = "revenue-items-"
RESTATE = 0.03                                                  # 同一项同一期改了 3% 以上算重述
RENAME_TOL = 0.005                                              # 新成员列的以前各期和旧成员差 0.5% 以内算同一项
SAME = 0.5                                                      # 上下两期有名有姓的项重合不到一半，换版本

_RESIDUAL_EN = re.compile(
    r"^(all\s+)?others?(\s*\(not itemized\)|\s+revenues?|\s+income|\s+products?|\s+sales|\s+business|\s+countries"
    r"|\s+regions?|\s+foreign countries|\s+items)?(\s*\([a-z0-9 ]*\))?:?$"
    r"|not itemized|unallocated|reconcil|eliminat|less reported", re.I)
_RESIDUAL_ZH = re.compile(r"未单列|差额|^其[他它](收入|业务收入|业务|产品|地区|国家|类别)?$|抵销|分部间")
_RESIDUAL_MEMBERS = {"OtherNotItemized", "OtherRevenue", "OtherBusiness", "ExcludingInnovativeSales"}


def _key(axis, member):
    return "%s|%s" % (axis, member)


def _num(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def _cjk(s):
    return bool(re.search(r"[一-鿿]", s or ""))


@lru_cache(None)
def _sales(root):
    p = os.path.join(root, "master", "dist", "sales.json")
    if not os.path.exists(p):
        return {}
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def auto_kind(cid, row, root=ROOT):
    """规则能直接定的类型；定不了返回 None。"""
    en, zh, member = row.get("name_en") or "", row.get("name_zh") or "", row.get("member") or ""
    if member in _RESIDUAL_MEMBERS or _RESIDUAL_EN.search(en.strip()) or _RESIDUAL_ZH.search(zh.strip()):
        return "residual"
    if row.get("axis") == "geography":
        return "region"
    if (_sales(root).get("%s/%s" % (cid, member)) or {}).get("status") in ("verified", "ingredient_only"):
        return "product"
    return None


# ---------- 已核对的类型：state/<公司>/revenue_items.json ----------

def _store_path(state_root, cid):
    return os.path.join(state_root, cid, "revenue_items.json")


def load(state_root, cid):
    p = _store_path(state_root, cid)
    if not os.path.exists(p):
        return {"items": {}}
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def _save(state_root, cid, store):
    p = _store_path(state_root, cid)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    store["items"] = OrderedDict(sorted(store["items"].items()))
    with open(p, "w", encoding="utf-8") as f:
        json.dump(store, f, ensure_ascii=False, indent=1)
        f.write("\n")


def kinds_of(cid, rows, state_root, root=ROOT):
    """每一项的类型：已核对的答案优先，其次规则；都没有的不在结果里。"""
    known = {k: v["kind"] for k, v in load(state_root, cid)["items"].items()}
    out = {}
    for r in rows:
        if not r.get("axis") or not r.get("member"):
            continue
        k = _key(r["axis"], r["member"])
        if k in out:
            continue
        kind = known.get(k) or auto_kind(cid, r, root)
        if kind:
            out[k] = kind
    return out


# ---------- 提问和收答案 ----------

INSTRUCTIONS = """下面是一家公司收入构成里的各项（来自公司财报的收入拆分表）。给“待定”的每一项定一个类型，只按材料里的名字、分组、所在方向和金额占比判断，不补、不猜：
- product：单一品牌或产品线（药品品牌、疫苗、器械或工具公司的产品线，例如 Keytruda、Knees、Diabetes Care）；
- brand_group：多品牌合计（某领域的“其他产品”“成熟产品”“仿制药”等，范围会随单列的产品变）；
- line：业务线或治疗领域（公司按业务、领域、技术平台、产品类别分的大类，例如 Oncology、MedSurg、小分子CDMO、中成药）；
- revenue_type：收入类型（按收入性质分：产品销售、许可、合作、分成、服务、补助、经常性 / 非经常性收入等）；
- residual：余额（其他、差额、未单列、抵销等凑齐营收的项）；
- region：地区（国家、地区、境内境外；只用于地区方向或按地区设的分部）。
同一个名字的分部和分组是一回事时，类型要一致。只有 revenue_type 且中文名为空或不是中文的项，可以在 zh 里从这几个叫法里选一个：%s；其余不填 zh。
“已定”的项只供参考，不用答。""" % "、".join(TYPE_ZH)

SCHEMA = {"type": "object", "required": ["items"], "properties": {"items": {"type": "array", "items": {
    "type": "object", "required": ["axis", "member", "kind"], "properties": {
        "axis": {"type": "string"}, "member": {"type": "string"}, "kind": {"type": "string", "enum": list(KINDS)},
        "zh": {"type": "string"}}}}}}


def _summary(cid, rows, income):
    """每一项一行：方向、成员、英文名、中文名、分组、出现的期间、最近一期占营收的比例。"""
    rev = {(r["fiscal_year"], r["fiscal_period"]): _num(r.get("revenue")) for r in income}
    items = OrderedDict()
    for r in sorted(rows, key=lambda r: (r.get("period_end") or "", str(r.get("months")))):
        v = _num(r.get("value"))
        if v is None:
            continue
        k = _key(r["axis"], r["member"])
        e = items.setdefault(k, {"axis": r["axis"], "member": r["member"], "periods": []})
        e.update(name_en=r.get("name_en") or "", name_zh=r.get("name_zh") or "", group=r.get("group") or "")
        e["periods"].append(r["fiscal_year"] + r["fiscal_period"])
        t = rev.get((r["fiscal_year"], r["fiscal_period"]))
        e["share"] = round(v / t, 4) if t else None
    return items


def _material(co, items, known, pending):
    lines = ["公司：%s（%s）" % (co.get("name_zh") or co.get("id"), co.get("name_en") or ""),
             "方向说明：product=公司“按产品或服务”拆的表，segment=分部，geography=地区。", ""]
    for title, keys in (("待定（每项都要答）", pending), ("已定（参考）", [k for k in items if k not in pending])):
        lines.append(title + "：")
        for k in keys:
            e = items[k]
            ps = e["periods"]
            lines.append("- %s | %s | 英文名 %s | 中文名 %s | 分组 %s | %s 期（%s–%s） | 最近一期占营收 %s%s" % (
                e["axis"], e["member"], e["name_en"] or "—", e["name_zh"] or "—", e["group"] or "—", len(ps), ps[0], ps[-1],
                "—" if e.get("share") is None else "%.1f%%" % (100 * e["share"]),
                "" if k in pending else " | 类型 %s" % known[k]))
        lines.append("")
    return "\n".join(lines)


def verify(answer, items, pending):
    """答案的确定性核对：返回 (通过的 {key: {kind[, zh]}}, 问题列表)。"""
    probs, out = [], {}
    got = (answer or {}).get("items")
    if not isinstance(got, list):
        return {}, ["答案里没有 items 列表"]
    for a in got:
        k = _key(a.get("axis"), a.get("member"))
        kind, zh = a.get("kind"), (a.get("zh") or "").strip()
        if k not in pending:
            probs.append("%s 不是待定的项" % k)
            continue
        if k in out:
            probs.append("%s 答了两次" % k)
            continue
        if kind not in KINDS:
            probs.append("%s 的类型 %r 不在词表里" % (k, kind))
            continue
        e = items[k]
        if kind == "region" and e["axis"] == "product":
            probs.append("%s 在产品方向，不能定为地区" % k)
            continue
        if kind == "product" and e["axis"] == "geography":
            probs.append("%s 在地区方向，不能定为产品" % k)
            continue
        rec = {"kind": kind}
        if zh:
            if kind != "revenue_type" or _cjk(e["name_zh"]) or zh not in TYPE_ZH:
                probs.append("%s 补的中文名 %r 不合规则（只有没有中文名的收入类型可以从 %s 里选）" % (k, zh, "、".join(TYPE_ZH)))
                continue
            rec["zh"] = zh
        out[k] = rec
    missing = [k for k in pending if k not in out and not any(p.startswith(k + " ") for p in probs)]
    probs += ["%s 没有答" % k for k in missing]
    return out, probs


def _fingerprint(items, pending):
    text = json.dumps([[k, items[k]["name_en"], items[k]["name_zh"], items[k]["group"]] for k in sorted(pending)], ensure_ascii=False)
    return hashlib.sha1(text.encode("utf-8")).hexdigest()[:10]


def collect(cid, state_root, rows=None, income=(), today=None, root=ROOT):
    """收这家公司已经答了的问题：核对通过的并进 state/<公司>/revenue_items.json，删掉问题和答案。返回 (收了几项, 问题列表)。"""
    d = os.path.join(state_root, cid, "llm")
    if not os.path.isdir(d):
        return 0, []
    store = load(state_root, cid)
    got, probs = 0, []
    for p in sorted(os.listdir(d)):
        if not (p.startswith(PREFIX) and p.endswith(".answer.json")):
            continue
        key = p[:-len(".answer.json")]
        ask_p = os.path.join(d, key + ".ask.json")
        with open(os.path.join(d, p), encoding="utf-8") as f:
            ans = json.load(f)
        if not os.path.exists(ask_p):
            continue
        with open(ask_p, encoding="utf-8") as f:
            ask = json.load(f)
        meta = ask.get("meta") or {}
        pending, items = meta.get("pending") or [], meta.get("items") or {}
        ok, bad = verify(ans.get("data"), items, pending)
        if bad:
            probs += ["%s %s：%s" % (cid, key, b) for b in bad]
            continue
        for k, rec in ok.items():
            store["items"][k] = dict(rec, by=ans.get("answered_by") or "Claude", at=ans.get("at") or "")
        got += len(ok)
        os.remove(os.path.join(d, p))
        os.remove(ask_p)
    if got:
        _save(state_root, cid, store)
    return got, probs


def ask(co, rows, income, state_root, today=None, root=ROOT):
    """没定类型的项排队提问（一家一个问题）。返回待定项数。"""
    cid = co["id"]
    items = _summary(cid, rows, income)
    known = kinds_of(cid, rows, state_root, root)
    pending = [k for k in items if k not in known]
    d = os.path.join(state_root, cid, "llm")
    if not pending:
        for p in (os.listdir(d) if os.path.isdir(d) else []):
            if p.startswith(PREFIX) and p.endswith(".ask.json"):
                os.remove(os.path.join(d, p))
        return 0
    key = PREFIX + _fingerprint(items, pending)
    r = llmq.Responder(state_root, cid, today or dt.date.today(), gpt=None, use_gpt=False, queue=True,
                       key=key, task=TASK, supersede=PREFIX)
    try:
        r.respond(INSTRUCTIONS, _material(co, items, known, pending), schema=SCHEMA)
    except llmq.Pending:
        pass
    # 核对答案要用的材料存进问题文件（不给回答者看，只给 collect 用）
    p = os.path.join(d, key + ".ask.json")
    if os.path.exists(p):
        with open(p, encoding="utf-8") as f:
            rec = json.load(f)
        meta = {"pending": pending, "items": {k: {x: items[k][x] for x in ("axis", "member", "name_en", "name_zh", "group")}
                                              for k in pending}}
        if rec.get("meta") != meta:
            rec["meta"] = meta
            with open(p, "w", encoding="utf-8") as f:
                json.dump(rec, f, ensure_ascii=False, indent=1)
                f.write("\n")
    return len(pending)


# ---------- 口径 ----------

@lru_cache(None)
def _comparatives(path, mtime):
    """SEC 申报里每份申报的期末，和它列的以前各期的数：[(本期期末, 以前的期末, 月数, 方向, 成员, 数)]。"""
    with open(path, encoding="utf-8") as f:
        filings = (json.load(f) or {}).get("filings") or {}
    out = []
    for ext in filings.values():
        own = ext.get("period_end")
        for pk, axes in (ext.get("periods") or {}).items():
            start, end = pk.split("|")
            if not own or end >= own:
                continue
            months = round(((dt.date.fromisoformat(end) - dt.date.fromisoformat(start)).days + 1) / 30.44)
            for axis, spec in (axes or {}).items():
                if isinstance(spec, list) and len(spec) >= 4:
                    out += [(own, end, months, axis, m[0], m[4]) for m in spec[3] if _num(m[4]) is not None]
    return tuple(out)


def restatements(cid, rows, state_root):
    """SEC 申报把以前某期有名有姓的项改了 3% 以上：返回 {方向: [(这份申报自己的期末, [(被改的以前那期期末, 成员), ...]), ...]}，按申报期末排。"""
    p = os.path.join(state_root, cid, "sec_segments.json")
    if not os.path.exists(p):
        return {}
    stored = {}
    for r in rows:
        v = _num(r.get("value"))
        if v is not None and r.get("kind") in NAMED and r.get("period_end") and _num(r.get("months")) is not None:
            stored[(r["period_end"], int(_num(r["months"])), r["axis"], r["member"])] = v
    out = defaultdict(lambda: defaultdict(set))
    for own, end, months, axis, member, value in _comparatives(p, os.path.getmtime(p)):
        old = stored.get((end, months, axis, member))
        if old is not None and abs(value - old) > max(0.5, RESTATE * abs(old)):
            out[axis][own].add((end, member))
    return {a: [(own, sorted(got)) for own, got in sorted(d.items())] for a, d in out.items()}


def renames(cid, rows, state_root, axes=("product",)):
    """成员改了名（换了成员键）：{(方向, 新成员): 最早的旧成员}。
    认定要同时满足：SEC 申报用新成员列了以前至少两期的数，每一期都和旧成员那期存下来的数一样（差 0.5% 以内）、没有一期
    对不上；旧成员最后一期在新成员第一期之前；两个类型相同；新旧一一对应。只看数，不看名字（Veeva 2026 财年第 4 季度起
    R&D Solutions 叫 R&D and Quality Solutions，Tempus 的 Genomics 改叫 Diagnostics，名字差很多）。金额碰巧相等的
    （某一期只有一个产品的“其他”）类型不同或只对上一期，不算。"""
    p = os.path.join(state_root, cid, "sec_segments.json")
    if not os.path.exists(p):
        return {}
    val, ends, kind = {}, defaultdict(set), {}
    for r in rows:
        v = _num(r.get("value"))
        if v is None or r.get("axis") not in axes or not r.get("period_end") or _num(r.get("months")) is None:
            continue
        val[(r["period_end"], int(_num(r["months"])), r["axis"], r["member"])] = v
        ends[(r["axis"], r["member"])].add(r["period_end"])
        kind.setdefault((r["axis"], r["member"]), r.get("kind") or "")
    hit, miss = defaultdict(int), defaultdict(int)
    for own, end, months, axis, member, value in _comparatives(p, os.path.getmtime(p)):
        new = (axis, member)
        if new not in ends or (end, months, axis, member) in val:
            continue
        v = _num(value)
        for old, es in ends.items():
            if old[0] != axis or old == new or kind[old] != kind[new] or kind[new] not in NAMED or max(es) >= min(ends[new]):
                continue
            x = val.get((end, months, axis, old[1]))
            if x is None:
                continue
            if abs(x - v) <= max(0.5, RENAME_TOL * abs(x)):
                hit[(new, old)] += 1
            else:
                miss[(new, old)] += 1
    ok = [k for k, n in hit.items() if n >= 2 and not miss.get(k)]
    olds_of, news_of = defaultdict(list), defaultdict(list)
    for new, old in ok:
        olds_of[new].append(old)
        news_of[old].append(new)
    out = {new: old for new, old in ok if len(olds_of[new]) == 1 and len(news_of[old]) == 1}
    for new in list(out):                       # 改过不止一次时接到最早的那个
        seen = {new}
        while out[new] in out and out[new] not in seen:
            seen.add(out[new])
            out[new] = out[out[new]]
    return {(a, m): o[1] for (a, m), o in out.items()}


def member_cuts(restated):
    """每个成员的重述分界 {(方向, 成员): [期末, ...]}：一份申报改了这个成员以前某期的数，而那一期和这份申报自己的期末之间
    这个成员还没有分界，就从这份申报自己的期末起分开。换口径后第一年每份季报都重述去年同期，这些只算一次。
    只有被改的成员分开，同一张表里没改的项照样能算同比。"""
    cuts = defaultdict(list)
    for axis, filings in (restated or {}).items():
        for own, got in filings:
            for end, member in got:
                c = cuts[(axis, member)]
                if not any(end < b <= own for b in c) and own not in c:
                    c.append(own)
    return {k: sorted(v) for k, v in cuts.items()}


# 收入类型在公司营收板块成组时用的叫法：同一类收入各期写法不同（翰森“产品销售-在某一时点”“货物销售-在某一时点”，
# 康方“净产品销售收入”“Commercial sales”），并成一组；拆分明细表里仍是原名。只并下面列出的同义写法，不另外翻译
_TIMING = re.compile(r"^在某一时间?点确认的|\s*[-－–]\s*在某一时[间点]点?$")
_TYPE_SAME = {
    "产品销售": {"产品销售", "商品销售", "货物销售", "销售商品", "售卖产品", "药品销售", "药品相关销售", "净产品销售", "医药产品销售",
             "product sales", "net product sales", "commercial sales", "sales of goods", "sale of goods"},
    "许可收入": {"许可", "许可费", "授权", "对外许可", "对外授权", "license", "license revenue", "licensing revenue", "license income"},
    "合作收入": {"合作", "collaboration revenue", "collaboration"},
    "服务收入": {"服务", "services", "service revenue"},
    "合作及许可收入": {"合作及许可", "许可及合作", "许可及合作协议", "特许权及合作协议", "collaboration and license revenue",
                "collaboration and license", "collaboration and licensing revenue", "license and collaboration revenue"},
}


def type_label(name):
    base = _TIMING.sub("", (name or "").strip()).strip()
    key = re.sub(r"(收入|合计)+$", "", re.sub(r"\s*[（(][^）)]*[）)]\s*$", "", base)).strip().casefold()
    for label, same in _TYPE_SAME.items():
        if key in same:
            return label
    return base or name


def assign_schemes(rows, restated=None, renamed=None):
    """给每行写 scheme（就地改）。rows 要先有 kind。restated 是 restatements() 的结果。
    同一方法下，这一期和以前哪个版本有名有姓的项重合过半，就沿用那个版本（最近的优先）；半年报和年报列项不同的公司
    （同一地区的成员名不一样）这样会各自接上，不会每期一个版本。被重述过的成员从分界那期起在口径后面加 rN。"""
    cuts = member_cuts(restated)
    # 同一个成员各行的名字来源不同（BioNTech 季度是补充表的“对外许可收入”，年度是 SEC 的英文名），身份按成员定一次：
    # 任何一行认得出同类叫法就都用它
    ident = {}
    for r in rows:
        if r.get("axis") and r.get("member") and _ident(r) != r["member"]:
            ident.setdefault((r["axis"], r["member"]), _ident(r))
    # 改了名的成员（renames()）按旧成员算
    for (axis, new), old in (renamed or {}).items():
        ident.setdefault((axis, new), ident.get((axis, old), old))
    by = defaultdict(list)
    for r in rows:
        if _num(r.get("value")) is not None and r.get("axis") and r.get("member"):
            by[(r["axis"], r.get("period_end") or "", str(r.get("months") or "0"), r.get("fiscal_year") or "", r.get("fiscal_period") or "")].append(r)
    for axis in sorted({k[0] for k in by}):
        periods = sorted((k for k in by if k[0] == axis), key=lambda k: (k[1], -(_num(k[2]) or 0)))
        versions = defaultdict(list)            # 方法 → [[版本, 有名有姓的项, 最后一期期末, 出现过的全部有名有姓的项], ...]
        for k in periods:
            rs = by[k]
            weight = defaultdict(float)
            for r in rs:
                if r.get("kind") in METHOD:
                    weight[METHOD[r["kind"]]] += abs(_num(r["value"]))
            method = max(sorted(weight), key=lambda m: weight[m]) if weight else "other"
            # 收入类型按同类叫法比（翰森“产品销售”“药品相关销售”、荣昌“商品销售”“药品销售”是同一类，各期成员键不同）
            named = {ident.get((axis, r["member"]), r["member"]) for r in rs if r.get("kind") in NAMED}
            hit = next((v for v in sorted(versions[method], key=lambda v: v[2], reverse=True)
                        if _overlap(v[1], named) >= SAME), None)
            # 列项都在别的方法的某个版本里出现过、只是哪类金额更大变了（BioNTech 新冠疫苗和对外许可收入轮流居多），仍是同一套拆分
            if hit is None and named:
                hit = next((v for m in sorted(versions) if m != method
                            for v in sorted(versions[m], key=lambda v: v[2], reverse=True)
                            if named <= v[3] and _overlap(v[1], named) >= SAME), None)
                if hit is not None:
                    method = next(m for m in versions if hit in versions[m])
            if hit is None:
                hit = [len(versions[method]) + 1, set(), "", set()]
                versions[method].append(hit)
            hit[3] = hit[3] | named if hit[3] else set(named)
            hit[1], hit[2] = named, k[1]
            for r in rs:
                n = sum(1 for b in cuts.get((axis, r["member"]), ()) if b <= k[1])
                r["scheme"] = "%s.%s.%d%s" % (axis, method, hit[0], "r%d" % n if n else "")
    for r in rows:
        r.setdefault("scheme", "")
    return rows


def _ident(r):
    """比较两期列项是否相同时用的身份：收入类型的名字在 _TYPE_SAME 的同义写法里时用那个叫法（翰森各期成员键不同），
    其余用成员键（SEC 的成员键稳定，英文名偶尔取错，查尔斯河 2023Q3 的 Product 叫成了产品成本）。"""
    if r.get("kind") == "revenue_type":
        for name in (r.get("type_zh"), r.get("name_zh"), r.get("name_en")):
            label = type_label(name) if name else ""
            if label in _TYPE_SAME:
                return "type:" + label
    # A 股报告里同一项的两段写法前后颠倒（智飞中报 2023–2024 年“代理产品-生物制品”、2025 年起“生物制品-代理产品”），
    # 适配器给了两个成员键；两段一样就是同一项
    parts = re.split(r"\s*[-－—]\s*", r.get("name_zh") or "")
    if len(parts) > 1 and all(_cjk(p) for p in parts):
        return "zh:" + "-".join(sorted(parts))
    return r["member"]


def _overlap(a, b):
    if not a and not b:
        return 1.0
    if not a or not b:
        return 0.0
    return len(a & b) / min(len(a), len(b))


def annotate(cid, rows, state_root, root=ROOT, labels=False):
    """给一家公司的收入构成行写 kind、scheme（就地改，返回 rows）。
    labels=True（页面、下载、检索用的合并行）：没有中文原名的收入类型另带 type_zh（从 TYPE_ZH 里选的叫法），
    segment_names.public_zh 公开名称时用它；不写进 name_zh，data/ 里的原名不动。"""
    store = load(state_root, cid)["items"]
    kinds = kinds_of(cid, rows, state_root, root)
    for r in rows:
        k = _key(r.get("axis"), r.get("member"))
        r["kind"] = kinds.get(k, "")
        zh = (store.get(k) or {}).get("zh")
        if labels and zh and r["kind"] == "revenue_type" and not _cjk(r.get("name_zh")):
            r["type_zh"] = zh
        if labels and r.get("axis") == "geography" and not _cjk(r.get("name_zh")):
            en = re.sub(r"\s*\(.*?\)\s*", " ", r.get("name_en") or "").strip().lower()
            if en in REGION_ZH:
                r["type_zh"] = REGION_ZH[en]
    renamed = renames(cid, rows, state_root)
    if labels:
        # 页面把改了名的成员和旧成员接成一条（pagedata.product_rows 读 series）；不写进 data/
        for r in rows:
            old = renamed.get((r.get("axis"), r.get("member")))
            if old:
                r["series"] = old
    return assign_schemes(rows, restatements(cid, rows, state_root), renamed)


# ---------- 命令 ----------

def _companies(root, ids):
    with open(os.path.join(root, "companies", "registry.json"), encoding="utf-8") as f:
        cos = [c for c in json.load(f)["companies"] if c["status"] == "active"]
    return [c for c in cos if not ids or c["id"] in ids]


def _rows(root, cid):
    from .product_sources import merge_segments
    d = os.path.join(root, "data", cid)
    p = os.path.join(d, "segments.csv")
    if not os.path.exists(p):
        return None, None, []
    with open(p, encoding="utf-8", newline="") as f:
        native = list(csv.DictReader(f))
    with open(os.path.join(d, "income.csv"), encoding="utf-8", newline="") as f:
        income = list(csv.DictReader(f))
    return native, merge_segments(d, [dict(r) for r in native], annotate_rows=False), income


def main(argv=None):
    ap = argparse.ArgumentParser(description="收入构成各项的类型和口径")
    ap.add_argument("cmd", choices=["status", "ask", "apply"])
    ap.add_argument("companies", nargs="*")
    a = ap.parse_args(argv)
    state_root = os.path.join(ROOT, "state")
    total = defaultdict(int)
    probs = []
    for co in _companies(ROOT, a.companies):
        cid = co["id"]
        native, merged, income = _rows(ROOT, cid)
        if native is None:
            continue
        if a.cmd in ("ask", "apply"):
            n, bad = collect(cid, state_root)
            probs += bad
            total["收到"] += n
        if a.cmd == "ask":
            total["待答"] += ask(co, merged, income, state_root)
        kinds = kinds_of(cid, merged, state_root)
        keys = {_key(r["axis"], r["member"]) for r in merged if _num(r.get("value")) is not None}
        left = sorted(k for k in keys if k not in kinds)
        total["已定"] += len(keys) - len(left)
        total["没定"] += len(left)
        if a.cmd == "status" and left:
            print("%s：%d 项没定（%s）" % (cid, len(left), "、".join(left[:5])))
        if a.cmd == "apply":
            from .store import UnifiedStore
            st = UnifiedStore(os.path.join(ROOT, "data", cid))
            annotate(cid, st.rows["segments"], state_root)
            if st.save():
                total["改写"] += 1
    for p in probs:
        print("答案没通过：" + p)
    print("；".join("%s %d" % kv for kv in total.items()))
    return 1 if probs else 0


if __name__ == "__main__":
    raise SystemExit(main())
