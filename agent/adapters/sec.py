"""美股适配器（公司清单里 source 为 sec 的公司）：SEC 10-K/10-Q 的 XBRL 数据 → 统一格式。

每天（update）
1. 身份：用 SEC 的代码清单（company_tickers.json）由美股代码查 CIK；看申报清单是 10-K/10-Q 还是 20-F
   （20-F 外国发行人走 sec_foreign.py：IFRS 科目、20-F 全年 + 6-K 中期 XBRL）。CIK、公司名、财年截止日记在 state/<公司>/state.json。
2. 有没有新的 10-K/10-Q：没有、而且程序没改过，就不动数据。
3. 有：三张表取自 companyfacts（sec_facts.py）；每份 10-K/10-Q 的 XBRL 实例拆出收入构成（sec_xbrl.py），结果存在
   state/<公司>/sec_segments.json（以后不用重新下载）；companyfacts 漏掉的申报，用实例里的数补上。
4. 核对（“必过”项，任何一项不过这家公司本次不写）：统一格式勾稽（框架）、季度与年初至今一致、净利润差额能用税后项目解释、
   资产 = 负债 + 权益、收入构成每个方向之和 = 同期利润表营收（收入构成和利润表取自同一份申报）。
   程序改动后第一次运行时先跑一遍礼来回测（用礼来已核对的数据检验解析器，见 backtest），不通过就不写。

GPT（ctx.gpt）只做判断，结果都要经过数值核对才采用，并记在 state.json 里以后直接用：
- 收入构成拆不开时（同一维度上叠着几种拆法），判断哪些成员是合计；去掉后其余成员之和必须等于总收入。
- 产品归到治疗领域（组）：只能从给定的领域里选，每个产品恰好一个。
"""
import datetime as dt
import hashlib
import json
import os
import re
from decimal import Decimal, ROUND_HALF_UP

from ..pipeline.sec import SEC, SecError
from ..core.segment_names import FIXED_ZH, public_zh
from . import sec_facts as F
from . import sec_xbrl as X
from .base import Result

FIRST_YEAR = 2021                 # 从 2021 财年开始补数据
EXTRACT_VERSION = 6               # 收入构成提取规则的版本；改了提取规则就加 1，旧申报会重新下载、重新拆
TICKERS_URL = "https://www.sec.gov/files/company_tickers.json"
SEG_FILE = "sec_segments.json"
LLY = {"id": "lly", "cik": "0000059478", "ticker": "LLY"}
FOREIGN_FORMS = ("20-F", "40-F", "6-K")      # 6-K 只有外国发行人申报
AREAS = ["Oncology", "Immunology", "Neuroscience", "Cardiometabolic Health", "Cardiovascular", "Infectious Disease", "Vaccines",
         "Hematology", "Rare Disease", "Ophthalmology", "Respiratory", "Women's Health", "Animal Health", "Aesthetics",
         "Established Products", "Other"]
_REFERENCE = {}                   # 礼来回测结果（每次运行只做一次）


# ---------------- 工具 ----------------
def _key(text):
    """排队问题 key 里用的短指纹（维度名太长、含冒号）。"""
    return hashlib.sha1(text.encode("utf-8")).hexdigest()[:10]


def code_hash():
    """SEC 解析、6-K 公告共用的解析规则、产品名发布和统一格式规则改变时，重新回测并生成数据。"""
    h = hashlib.sha1()
    d = os.path.dirname(os.path.abspath(__file__))
    for name in ("sec.py", "sec_facts.py", "sec_xbrl.py", "sec_foreign.py", "sec_release.py",
                 "cn_pdf.py", "base.py", "../core/llmq.py", "../core/segment_names.py", "../core/schema.py"):
        with open(os.path.join(d, name), "rb") as f:
            h.update(f.read())
    return h.hexdigest()[:12]


def make_client(ctx):
    scfg = (ctx.cfg or {}).get("sec", {})
    return SEC(cache_dir=os.path.join(ctx.root, "agent", ".cache", "sec"), min_interval=scfg.get("min_interval_seconds", 0.25),
               retries=scfg.get("retries", 4))


def us_ticker(company):
    for l in company.get("listings") or []:
        if l.get("exchange") in ("NYSE", "NASDAQ"):
            return l["code"]
    return None


def _cik10(cik):
    return "%010d" % int(cik)


def _read_json(path, default):
    if not os.path.exists(path):
        return default
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def _write_json(path, obj, compact=False):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    if compact:
        text = json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n"
    else:
        text = json.dumps(obj, ensure_ascii=False, sort_keys=True, indent=2) + "\n"
    old = None
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            old = f.read()
    if old != text:
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)


def nominal_month(end):
    """财年截止日对应的月份：离哪个月的月底最近（强生 2025-12-28、2023-01-01 都算 12 月）。"""
    d = dt.date.fromisoformat(end)
    best = None
    for delta in (-1, 0, 1):
        y, mth = d.year, d.month + delta
        if mth == 0:
            y, mth = y - 1, 12
        if mth == 13:
            y, mth = y + 1, 1
        last = (dt.date(y + (mth == 12), mth % 12 + 1, 1) - dt.timedelta(days=1))
        dist = abs((last - d).days)
        if best is None or dist < best[0]:
            best = (dist, mth)
    return best[1]


# ---------------- 身份 ----------------
def identify(company, ctx, sec, state):
    """返回 (身份信息, 申报清单 JSON)。身份信息：cik、name、ticker、kind（10-K / 20-F）、fiscal_year_end。"""
    ticker = us_ticker(company)
    if not ticker:
        raise SecError("公司清单里没有美股代码")
    cik = company.get("sec_cik") or (state.get("cik") if state.get("ticker") == ticker else None)
    if not cik or state.get("identity_checked", "") < (ctx.today - dt.timedelta(days=30)).isoformat():
        data = sec.json(TICKERS_URL, ttl=7 * 86400)
        found = [v for v in data.values() if str(v.get("ticker", "")).upper() == ticker.upper()]
        if not found:
            raise SecError("SEC 代码清单（company_tickers.json）里查不到 %s" % ticker)
        listed = _cik10(found[0]["cik_str"])
        if company.get("sec_cik") and company["sec_cik"] != listed:
            raise SecError("公司清单的 CIK %s 与 SEC 代码清单（%s -> %s）不一致" % (company["sec_cik"], ticker, listed))
        cik = listed
        state["identity_checked"] = ctx.today.isoformat()
    subs = sec.json("https://data.sec.gov/submissions/CIK%s.json" % _cik10(cik), ttl=0)
    recent = subs.get("filings", {}).get("recent", {})
    forms = recent.get("form") or []
    dates = recent.get("filingDate") or []
    since = (ctx.today - dt.timedelta(days=3 * 366)).isoformat()
    recent_forms = {f for f, d in zip(forms, dates) if d >= since}
    if recent_forms & {"10-K", "10-Q"}:
        kind = "10-K"
    elif recent_forms & set(FOREIGN_FORMS):
        kind = "20-F"
    else:
        kind = None
    info = {"cik": _cik10(cik), "name": subs.get("name"), "ticker": ticker, "kind": kind,
            "fiscal_year_end": subs.get("fiscalYearEnd"), "sic": subs.get("sicDescription")}
    return info, subs


def periodic_filings(subs, facts, first_start):
    """2021 财年以来的 10-K/10-Q（不含修订）：申报清单（最近一页）和 companyfacts 里出现过的申报编号合在一起。
    返回 [{accn, form, filed, report_date}]，按申报日期排序。"""
    out = {}
    r = subs.get("filings", {}).get("recent", {})
    for i, form in enumerate(r.get("form") or []):
        if form in ("10-K", "10-Q"):
            acc = r["accessionNumber"][i]
            out[acc] = {"accn": acc, "form": form, "filed": r["filingDate"][i], "report_date": r["reportDate"][i]}
    if facts is not None:
        ends = facts.accn_period_end()
        for acc, f in facts.filings.items():
            if f["form"] in ("10-K", "10-Q") and acc not in out:
                out[acc] = {"accn": acc, "form": f["form"], "filed": f["filed"], "report_date": ends.get(acc, "")}
    keep = [f for f in out.values() if (f["report_date"] or f["filed"]) >= first_start]
    return sorted(keep, key=lambda f: (f["filed"], f["accn"]))


# ---------------- 每份申报的收入构成 ----------------
def filing_files(sec, cik, accn):
    """申报目录里的 XBRL 实例、标签链接库、定义链接库、计算链接库（没有单独的链接库文件时用内嵌链接库的 .xsd）。"""
    folder = "https://www.sec.gov/Archives/edgar/data/%d/%s/" % (int(cik), accn.replace("-", ""))
    idx = sec.json(folder + "index.json")
    names = [it.get("name", "") for it in (idx.get("directory") or {}).get("item") or []]
    inst = [n for n in names if n.endswith("_htm.xml")]
    xsd = [n for n in names if n.endswith(".xsd")]
    lab = [n for n in names if n.endswith("_lab.xml")] or xsd
    deff = [n for n in names if n.endswith("_def.xml")] or xsd
    cal = [n for n in names if n.endswith("_cal.xml")] or xsd
    return folder, (inst or [None])[0], (lab or [None])[0], (deff or [None])[0], (cal or [None])[0]


OP_TAG = "calc:OperatingIncomeLoss"      # 从计算链接库推算的营业利润（sec_facts 的 operating_calc）


def operating_extra(calc, inst, labels):
    """原文没单列营业利润时用的推算数。返回 ({(start, end): 值（元）}, 营业外科目)。"""
    if not calc:
        return {}, []
    return X.operating_from_calc(inst, calc, labels)


def extract_operating(sec, cik, accn):
    """已经拆过收入构成的旧申报：只补算营业利润（下载实例、标签和计算链接库）。"""
    folder, inst_name, lab_name, _, cal_name = filing_files(sec, cik, accn)
    if not inst_name or not cal_name:
        return {}, []
    inst = X.Instance(sec.get(folder + inst_name))
    labels = X.parse_labels(sec.get(folder + lab_name)) if lab_name else {}
    return operating_extra(X.parse_calculations(sec.get(folder + cal_name)), inst, labels)


def extract_gross_profit_line(sec, cik, accn):
    """已经拆过的旧申报：只看计算链接库里利润表上有没有毛利这一行（True / False / None 认不出）。"""
    folder, _, _, _, cal_name = filing_files(sec, cik, accn)
    if not cal_name:
        return None
    return X.gross_profit_on_statement(X.parse_calculations(sec.get(folder + cal_name)))


def _period_end(inst, filing):
    d = (inst.dei.get("DocumentPeriodEndDate") or "").strip()
    return d if re.match(r"^\d{4}-\d{2}-\d{2}$", d) else filing.get("report_date")


def extract_filing(sec, cik, filing, statement_revenue, exclude, statement_total=False):
    """下载并拆一份申报。返回 (提取结果, 实例里的不带维度数 {科目: {(start, end): (值, 种类)}})。
    提取结果：{v, form, filed, period_end, periods: {"start|end": {方向: [方法, 科目, 总数, [[member, qname, name, group, value, half, basis]]]}},
              warns: [...], pending: [...]}"""
    folder, inst_name, lab_name, def_name, cal_name = filing_files(sec, cik, filing["accn"])
    out = {"v": EXTRACT_VERSION, "form": filing["form"], "filed": filing["filed"], "periods": {}, "warns": [], "pending": []}
    if not inst_name:
        out["warns"].append("申报里没有 XBRL 实例")
        return out, {}
    inst = X.Instance(sec.get(folder + inst_name))
    labels = X.parse_labels(sec.get(folder + lab_name)) if lab_name else {}
    children = X.parse_definitions(sec.get(folder + def_name)) if def_name else {}
    out["period_end"] = _period_end(inst, filing)
    got, warns, pending = X.filing_breakdown(inst, labels, children, None, statement_revenue, exclude, statement_total)
    for (start, end), axes in got.items():
        out["periods"]["%s|%s" % (start, end)] = {
            fam: [b["method"], b["concept"], round(b["total"], 6),
                  [[m["member"], m["qname"], m["name"], m["group"], round(m["value"], 6), round(m["half"], 6), m["basis"]]
                   for m in b["members"]]]
            for fam, b in axes.items()}
    plain = X.plain_facts(inst)
    calc = X.parse_calculations(sec.get(folder + cal_name)) if cal_name else {}
    op, out["op"] = operating_extra(calc, inst, labels)
    out["gp_is"] = X.gross_profit_on_statement(calc) if calc else None
    if op:
        plain[OP_TAG] = {k: (v, "money") for k, v in op.items()}
    out["ext_labels"] = {tag: X.best_label(labels, tag[4:]) for tag in plain if tag.startswith("ext:")}
    out["warns"] = warns[:20]
    out["pending"] = [{"period": "%s|%s" % p["period"], "family": p["family"], "total": p["total"], "total_half": p["total_half"],
                       "members": p["members"]} for p in pending][:6]
    return out, plain


# ---------------- 收入构成 -> 统一格式 ----------------
def build_segments(built, seg_state, currency, groups=None):
    """收入构成按利润表对齐：每个期间、每个方向，在各份申报（含以后申报里的上年同期数）拆出的版本里，取总数等于该期营收的；
    有几个时取最细的（没有“其他（未单列）”、成员多的），再看是不是和利润表同一份申报、申报晚的。
    第四季度 = 全年 − 9 个月：全年和 9 个月的版本成对挑选，共同成员最多的一对；两边成员不完全相同时，
    共同成员逐个相减，其余成员的差额合并为“其他（未单列）”（不能为负、不能超过全年营收两成，否则不推算）。
    返回 (rows, notes, problems)。"""
    groups = groups or {}
    versions = {}
    for accn, ext in (seg_state.get("filings") or {}).items():
        for pk, axes in (ext.get("periods") or {}).items():
            versions.setdefault(pk, []).append((ext.get("filed", ""), accn, ext.get("form", ""), axes))
    forms = {accn: ext.get("form", "") for accn, ext in (seg_state.get("filings") or {}).items()}
    names = {"product": "产品", "segment": "分部", "geography": "地区"}
    rows, notes, problems = [], [], []

    def cands(lab, p, fam):
        u = built.used.get((lab, p))
        if not u or u.get("revenue") is None:
            return []
        have = [(filed, accn, form, axes[fam]) for filed, accn, form, axes in versions.get("%s|%s" % (u["start"], u["end"]), [])
                if fam in axes]
        ok = [h for h in have if abs(h[3][2] - u["revenue"]) <= u["tol"] + sum(m[5] for m in h[3][3]) + 0.5 + 1e-6]
        if have and not ok:
            problems.append("%s %s %s：收入构成的总数与利润表营收 %.1f 对不上（%s）" % (
                lab, p, fam, u["revenue"], "、".join("%.1f" % h[3][2] for h in have[:3])))
        return [(_fineness(h[3][3]), h[1] == u["accn"], h[0], h) for h in ok]

    def best(cs):
        return max(cs)[3] if cs else None

    labs = sorted({lab for lab, p in built.used})
    for lab in labs:
        for fam in ("product", "segment", "geography"):
            for p in ("Q1", "Q2", "Q3"):
                h = best(cands(lab, p, fam))
                if h:
                    u = built.used[(lab, p)]
                    rows += _segment_rows(lab, p, u["end"], 3, fam, h[3][3], currency, "SEC %s %s" % (h[2], h[1]), groups)
            fy_c, nine_c = cands(lab, "FY", fam), cands(lab, "9M", fam)
            if not fy_c:
                continue
            u = built.used[(lab, "FY")]
            if not nine_c:
                h = best(fy_c)
                rows += _segment_rows(lab, "FY", u["end"], 12, fam, h[3][3], currency, "SEC %s %s" % (h[2], h[1]), groups)
                continue
            pairs = []
            for f in fy_c:
                for n in nine_c:
                    a, b = {m[0] for m in f[3][3][3]}, {m[0] for m in n[3][3][3]}
                    pairs.append(((len(a & b) - len(a ^ b), f[:3], n[:3]), f[3], n[3]))
            score, fh, nh = max(pairs, key=lambda x: x[0])
            rows += _segment_rows(lab, "FY", u["end"], 12, fam, fh[3][3], currency, "SEC %s %s" % (fh[2], fh[1]), groups)
            q4, why = _q4_members(fh[3], nh[3])
            if q4 is None:
                notes.append("%s 第四季度%s：%s，不推算" % (lab, names[fam], why))
                continue
            rows += _segment_rows(lab, "Q4", u["end"], 3, fam, q4, currency,
                                  "SEC %s %s − %s %s" % (fh[2], fh[1], forms.get(nh[1], ""), nh[1]), groups, basis="derived")
            if why:
                notes.append("%s 第四季度%s：%s" % (lab, names[fam], why))
    return rows, notes, problems


def _fineness(members):
    """版本的细度：没有“其他（未单列）”的优先，其次成员多的。"""
    return (not any(m[0] in (X.OTHER_MEMBER,) for m in members), len(members))


def _q4_members(fy, nine):
    """全年 − 9 个月（成员逐个相减）。两边成员不同时，各自独有成员的差额合并为“其他（未单列）”。返回 (成员列表, 说明) 或 (None, 原因)。"""
    a, b = {m[0]: m for m in fy[3]}, {m[0]: m for m in nine[3]}
    common = [k for k in a if k in b]
    only = [k for k in a if k not in b] + [k for k in b if k not in a]
    out = [[k, a[k][1], a[k][2], a[k][3], round(a[k][4] - b[k][4], 6), a[k][5] + b[k][5], "derived"] for k in common]
    if not only:
        return out, ""
    rest = sum(a[k][4] for k in a if k not in b) - sum(b[k][4] for k in b if k not in a)
    tol = sum(a[k][5] for k in a if k not in b) + sum(b[k][5] for k in b if k not in a) + 1e-6
    if rest < -tol:
        return None, "全年和前三季度的成员不同，差额为负（%.1f）" % rest
    if sum(abs(a[k][4]) for k in a if k not in b) > 0.2 * abs(fy[2]):
        return None, "全年和前三季度的成员差别太大"
    other = [r for r in out if r[0] == X.OTHER_MEMBER]
    if other:
        other[0][4] = round(other[0][4] + rest, 6)
        other[0][5] += tol
    else:
        out.append([X.OTHER_MEMBER, "", "Other (not itemized)", "", round(rest, 6), tol, "derived"])
    return out, "全年和前三季度的成员不同（%s），差额合并为“其他（未单列）”" % "、".join(only[:6])


def _segment_rows(lab, fp, end, months, fam, members, currency, source, groups, basis=None):
    out, seen = [], set()
    for member, qname, name, group, value, half, b in members:
        key = member
        n = 2
        while key in seen:
            key = "%s~%d" % (member, n)
            n += 1
        seen.add(key)
        g = group if fam == "product" else ""
        if fam == "product" and not g:
            g = groups.get(key, "")
        out.append({"fiscal_year": str(lab), "fiscal_period": fp, "period_end": end, "months": months, "axis": fam, "member": key,
                    "name_en": name, "name_zh": "", "group": g, "value": value, "currency": currency, "unit": "millions",
                    "basis": basis or b, "source": source})
    return out


def check_segments(seg_rows, income_rows):
    """每个期间、每个方向的收入构成之和 = 同期利润表营收（容差：每个成员 1 个百万单位的一半，加上营收本身的半个单位；
    推算的期间按两期各算一次）。返回问题列表。"""
    inc = {(r["fiscal_year"], r["fiscal_period"]): r for r in income_rows}
    sums = {}
    for r in seg_rows:
        k = (r["fiscal_year"], r["fiscal_period"], r["axis"])
        s, n = sums.get(k, (0.0, 0))
        sums[k] = (s + float(r["value"]), n + 1)
    probs = []
    for (fy, fp, axis), (s, n) in sorted(sums.items()):
        r = inc.get((fy, fp))
        if not r or r.get("revenue") is None:
            continue
        terms = n + 1
        tol = 0.5 * terms * (2 if fp == "Q4" else 1) + 1e-6
        if abs(s - float(r["revenue"])) > tol:
            probs.append("%s %s %s：收入构成之和 %.1f ≠ 营收 %.1f" % (fy, fp, axis, s, float(r["revenue"])))
    return probs


# ---------------- GPT：判断合计成员、产品归类 ----------------
def gpt_aggregates(gpt, company, item, feedback=None):
    """收入构成拆不开时：让 GPT 判断哪些成员是合计或另一种拆法。返回要去掉的成员科目列表（未核对）。
    feedback：上一次提议没通过核对的原因（让 GPT 再判断一次）。"""
    members = [{"id": q, "name": n, "value_millions": round(v, 3)} for q, n, v in item["members"]]
    instructions = (
        "你在核对美国上市公司 XBRL 里的收入构成。同一个维度上常常同时列了几组成员：具体项目（单个产品、地区）、"
        "它们的合计（例如“Net product sales”“Gross product sales”“某某 Portfolio”“International”）、"
        "以及按另一种口径的拆分（例如按收入类型：Alliance revenues、Other revenues）。请选出应该去掉的成员，"
        "使剩下的成员互不重叠、合起来等于总收入，并且尽量细：有具体产品时保留产品，去掉产品的合计和其他口径的拆分；"
        "像“Other Growth products”“Other revenue”这类明细里的“其他”项要保留。毛收入（gross）不是收入的组成部分，要去掉。"
        "只能从给定成员里选，用它们的 id。如果这些成员不全（去掉哪些都凑不出总收入，例如只列了产品收入、没有合作收入），"
        "exclude 返回空数组，reason 写明缺了什么。只输出 JSON。")
    user = {"company": company.get("name_en"), "total_revenue_millions": round(item["total"], 3), "members": members,
            "output_format": {"exclude": ["<member id>"], "reason": "一句话"}}
    if feedback:
        user["previous_attempt_failed"] = feedback
    schema = {"type": "object", "additionalProperties": False, "required": ["exclude", "reason"],
              "properties": {"exclude": {"type": "array", "items": {"type": "string"}}, "reason": {"type": "string"}}}
    r = gpt.respond(instructions, json.dumps(user, ensure_ascii=False), schema=schema, max_tokens=3000)
    return [x for x in ((r.get("data") or {}).get("exclude") or []) if isinstance(x, str)]


def _pending_fp(item):
    """拆不开的一组成员的指纹（成员、数值、总收入）：同一组成员判定过拆不开就不再问。"""
    blob = json.dumps([sorted([q, round(v, 3)] for q, n, v in item["members"]), round(item["total"], 3)])
    return hashlib.sha1(blob.encode("utf-8")).hexdigest()[:12]


def verify_aggregates(item, exclude):
    """去掉这些成员后，其余成员之和必须在四舍五入范围内等于总收入（不能是“只列了一部分”）。"""
    names = {q for q, n, v in item["members"]}
    if not exclude:
        return False, "答案判断成员不全，拆不开"
    if not set(exclude) <= names:
        return False, "提议的成员不在清单里"
    keep = [(q, v) for q, n, v in item["members"] if q not in exclude]
    s = sum(v for q, v in keep)
    tol = 0.5 * (len(keep) + 1) + 1e-6
    if abs(s - item["total"]) > tol:
        return False, "去掉后其余成员之和 %.1f ≠ 总收入 %.1f" % (s, item["total"])
    return True, ""


PHARMA = {"big_pharma_us", "big_pharma_eu", "rna", "cell_therapy", "gene_rare", "china_innovative"}
CJK = re.compile(r"[\u3400-\u9fff]")
MIXED = re.compile(r"[\u3400-\u9fff][a-z]{2,}")      # 汉字后面直接接小写英文（“本ralizumab”）：半译半抄的名字，不要


def _same_label(a, b):
    """英文名相同（不计大小写和标点），或词数相同、只有一个词不同、至少两个词相同。"""
    wa, wb = re.findall(r"[a-z0-9]+", (a or "").lower()), re.findall(r"[a-z0-9]+", (b or "").lower())
    if wa == wb:
        return bool(wa)
    if len(wa) != len(wb):
        return False
    diff = sum(1 for x, y in zip(wa, wb) if x != y)
    return diff == 1 and len(wa) - diff >= 2


def member_renames(filings):
    """公司改了收入构成成员的科目名（例如 Ionis 把 Eplontersen 改成商品名 WAINUA、把拼错的 WainusRoyalties 改正）：
    新申报里同一期间、同一方向，旧名不见了、新名出现了，两者的数相同（非零、在容差内、一一对应），而且英文名相同或只换了
    一个词（至少两个词相同，例如 “Eplontersen Joint Development Revenue” → “WAINUA Joint Development Revenue”），就认定是改名。
    只看数相同不够（几个小产品的数可能碰巧一样）。旧名在新申报里不能再出现，新名在旧申报里也不能出现。返回 {方向: {旧名: 新名}}（已顺着连续改名接到最新的名字）。"""
    seq = sorted(filings.values(), key=lambda f: (f.get("filed") or "", f.get("period_end") or ""))
    used = []                                      # 每份申报：{方向: {期间: {成员: (数, 容差)}}}
    for f in seq:
        d = {}
        for per, axes in (f.get("periods") or {}).items():
            for axis, b in axes.items():
                ms = {m[0]: (m[4], m[5], m[2]) for m in b[3] if m[0] not in FIXED_ZH and m[4] is not None}
                d.setdefault(axis, {})[per] = ms
        used.append(d)
    names = [{axis: set().union(*per.values()) for axis, per in d.items()} for d in used]
    found, bad = {}, set()
    for j in range(1, len(seq)):
        for i in range(j):
            for axis, pers in used[j].items():
                old_all, new_all = names[i].get(axis, set()), names[j][axis]
                for per, new in pers.items():
                    old = used[i].get(axis, {}).get(per)
                    if not old:
                        continue
                    gone = {m: v for m, v in old.items() if m not in new_all and v[0]}
                    came = {m: v for m, v in new.items() if m not in old_all and v[0]}
                    for a, (va, ta, la) in gone.items():
                        hit = [b for b, (vb, tb, _) in came.items() if abs(va - vb) <= ta + tb]
                        back = [x for x, (vx, tx, _) in gone.items() if hit and abs(vx - came[hit[0]][0]) <= tx + came[hit[0]][1]]
                        if len(hit) == 1 and back == [a] and _same_label(la, came[hit[0]][2]):
                            prev = found.setdefault(axis, {}).setdefault(a, hit[0])
                            if prev != hit[0]:
                                bad.add((axis, a))
    out = {}
    for axis, ren in found.items():
        ren = {a: b for a, b in ren.items() if (axis, a) not in bad}
        final = {}
        for a in sorted(ren):
            path, b = [a], ren[a]
            while b in ren and b not in path and len(path) < 10:
                path.append(b)
                b = ren[b]
            if b in path or b in ren:
                # 改名绕成了圈（史赛克把 OtherOrthopaedics 改成 OrthopaedicsandSpine/OtherOrthopaedics 又改回去）：
                # 接到圈里最近还在用的名字（从最新的申报往前找）；以前按集合的顺序处理，每次运行结果来回变
                cyc = sorted(set(path + [b]))
                b = next((m for d in reversed(names) for m in cyc if m in d.get(axis, set())), cyc[0])
            final[a] = b
        final = {a: b for a, b in final.items() if a != b}
        if final:
            out[axis] = final
    return out


def fix_swapped_labels(seg_rows):
    """同一期里两个成员的英文名互换了（薛定谔 2026 年第 1、2 季的 10-Q 把 EMEA 成员标成 “APAC”、APAC 成员标成 “EMEA”，
    第 3 季又改回来；数跟着成员走，是对的）：成员在过半期间用的英文名是它的常用名；某一期成员 A 的名字是成员 B 的常用名，
    B 的名字又不是它自己的常用名，A、B 就各自改回常用名。只是换了叫法的（B 不在这一期、或 B 的名字没变）不动。
    返回 [(方向, 期间, 成员, 原名, 改成)]。"""
    from collections import Counter, defaultdict
    seen = defaultdict(Counter)
    for r in seg_rows:
        seen[(r["axis"], r["member"])][r["name_en"]] += 1
    usual = {}
    for k, c in seen.items():
        name, n = c.most_common(1)[0]
        if n * 2 > sum(c.values()):
            usual[k] = name
    per = defaultdict(list)
    for r in seg_rows:
        per[(r["axis"], r["fiscal_year"], r["fiscal_period"])].append(r)
    fixed = []
    for (axis, fy, fp), rs in sorted(per.items()):
        owner = {}
        for r in rs:
            u = usual.get((axis, r["member"]))
            if u:
                owner.setdefault(u, []).append(r)
        wrong = [r for r in rs if usual.get((axis, r["member"])) not in (None, r["name_en"])]
        swap = []
        for r in wrong:
            other = owner.get(r["name_en"]) or []
            if len(other) == 1 and other[0] is not r and other[0] in wrong:
                swap.append(r)
        for r in swap:
            u = usual[(axis, r["member"])]
            fixed.append((axis, fy + fp, r["member"], r["name_en"], u))
            r["name_en"] = u
    return fixed


def apply_renames(seg_rows, renames):
    """把改过名的成员接到新名上（改名后两个名字出现在同一期间的不接）。返回 [(方向, 新名, [旧名…])]。"""
    merged = []
    for axis, ren in renames.items():
        rows = [r for r in seg_rows if r["axis"] == axis]
        for b in sorted(set(ren.values())):
            olds = sorted(a for a, t in ren.items() if t == b)
            fam = [r for r in rows if r["member"] in olds or r["member"] == b]
            periods = [(r["fiscal_year"], r["fiscal_period"]) for r in fam]
            if len(set(periods)) != len(periods):
                continue
            latest = max(fam, key=lambda r: r["period_end"]) if fam else None
            for r in fam:
                r["member"] = b
                if latest is not None:
                    r["name_en"] = latest["name_en"]
            merged.append((axis, b, olds))
    return sorted(merged)


def harmonize_groups(seg_rows, pharma):
    """让同一产品在所有期间归同一组（公司改过分组方式或给事业部改过名时，历史期间按现在的结构）。规则都是确定的：
    1. 药企有产品在不同期间时而归治疗领域（AREAS）、时而归别的分组（例如百时美施贵宝的“在售产品 / 增长组合 / 传统组合”、
       按收入类型的分组）时，说明公司换过分组方式：这家公司只按治疗领域归组，其他分组去掉，没有领域的产品之后由 GPT 归类
       （经核对）。一直用自己的分组（例如吉利德的 HIV / 丙肝）的不动。
    2. 改名：旧组的产品后来都归到同一个新组（旧组最后出现在新组第一次出现之前），旧组名一律换成新组名。
    3. 每个产品取最近一期申报里的组，用到它的所有期间。
    4. 成员名只差大小写的（公司改过科目名的写法），统一成最近一期的写法。
    返回 [说明]。"""
    notes = []
    prod = [r for r in seg_rows if r["axis"] == "product" and r["member"] not in FIXED_ZH]
    seen = {}
    for r in prod:
        if r["group"]:
            seen.setdefault(r["member"].lower(), set()).add(r["group"] in AREAS)
    if pharma and any(len(v) == 2 for v in seen.values()):
        dropped = sorted({r["group"] for r in prod if r["group"] and r["group"] not in AREAS})
        for r in prod:
            if r["group"] not in AREAS:
                r["group"] = ""
        if dropped:
            notes.append("药企产品只按治疗领域归组，去掉申报里的其他分组：%s" % "、".join(dropped))
    key = lambda r: r["member"].lower()
    by = {}
    for r in prod:
        by.setdefault(key(r), []).append(r)
    span = {}            # 组 -> (第一次, 最后一次)
    for r in prod:
        if r["group"]:
            a, b = span.get(r["group"], (r["period_end"], r["period_end"]))
            span[r["group"]] = (min(a, r["period_end"]), max(b, r["period_end"]))
    succ = {}
    for rows in by.values():
        seq = sorted((r["period_end"], r["group"]) for r in rows if r["group"])
        for (d1, g1), (d2, g2) in zip(seq, seq[1:]):
            if g1 != g2 and span[g1][1] < span[g2][0]:
                succ.setdefault(g1, set()).add(g2)
    rename = {g1: next(iter(g2)) for g1, g2 in succ.items() if len(g2) == 1}
    if rename:
        for r in prod:
            r["group"] = rename.get(r["group"], r["group"])
        notes.append("分组改名后按新名：%s" % "；".join("%s → %s" % kv for kv in sorted(rename.items())))
    changed = 0
    for rows in by.values():
        latest = max(rows, key=lambda r: r["period_end"])
        grouped = [r for r in rows if r["group"]]
        g = max(grouped, key=lambda r: r["period_end"])["group"] if grouped else ""
        periods = [(r["fiscal_year"], r["fiscal_period"]) for r in rows]
        same_name = len(set(periods)) == len(periods)       # 两种写法出现在同一期间时不合并成员名
        for r in rows:
            m = latest["member"] if same_name else r["member"]
            if r["group"] != g or r["member"] != m:
                changed += 1
            r["group"], r["member"] = g, m
    if changed:
        notes.append("同一产品各期间统一为最近一期的分组和成员名（%d 行）" % changed)
    return notes


def gpt_labels(gpt, company, items, groups):
    """收入构成成员的中文名，以及产品的组（治疗领域或业务线）。items: [(键, 方向, 英文名, 要不要组)]。返回 {键: {name_zh, group}}（未核对）。"""
    instructions = (
        "给美国上市医药公司 XBRL 收入构成里的成员归组。product 只归组，name_zh 填空字符串，不翻译品牌或药物；"
        "地区、业务分部直接意译，不超过 20 个汉字。"
        "need_group 为 true 的成员再从给定的 groups 里选一个组（产品所属的治疗领域或业务线），合作收入、特许权使用费、其他收入选 Other（如果 groups 里有）；"
        "need_group 为 false 的 group 填空字符串。只输出 JSON。")
    user = {"company": company.get("name_en"), "groups": groups,
            "items": [{"id": k, "axis": a, "name": n, "need_group": bool(g)} for k, a, n, g in items],
            "output_format": {"items": [{"id": "<item id>", "name_zh": "中文名", "group": "<one of groups or empty>"}]}}
    schema = {"type": "object", "additionalProperties": False, "required": ["items"],
              "properties": {"items": {"type": "array", "items": {
                  "type": "object", "additionalProperties": False, "required": ["id", "name_zh", "group"],
                  "properties": {"id": {"type": "string"}, "name_zh": {"type": "string"}, "group": {"type": "string"}}}}}}
    r = gpt.respond(instructions, json.dumps(user, ensure_ascii=False), schema=schema, max_tokens=8000)
    return {x["id"]: x for x in ((r.get("data") or {}).get("items") or []) if isinstance(x, dict) and x.get("id")}


def verify_labels(items, proposed, groups):
    """产品只接收合规分组，不采信无原文的模型译名。其他方向核对中文名格式和长度。
    返回 ({键: 中文名}, {键: 组}, 不通过的个数)。"""
    names, grp, bad = {}, {}, 0
    for k, axis, name, need_group in items:
        p = proposed.get(k)
        if not p:
            bad += 1
            continue
        zh = " ".join(str(p.get("name_zh") or "").split())
        if axis == "product":
            bad += bool(zh)
        elif zh and len(zh) <= 40 and not MIXED.search(zh) and (CJK.search(zh) or zh.lower() == " ".join(name.split()).lower()):
            names[k] = zh
        else:
            bad += 1
        g = str(p.get("group") or "")
        if need_group:
            if g in groups:
                grp[k] = g
            else:
                bad += 1
    return names, grp, bad


# 公司自定义科目能补的字段：(所在报表, 标签里必须有的词, 中文说明)
EXT_FIELDS = {
    "cost_of_sales": ("income", r"\bcost of\b", "营业成本（销售成本）"),
    "rnd": ("income", r"research|development", "研发费用"),
    "sga": ("income", r"selling|general and administrative|marketing", "销售、一般及管理费用"),
    "acquired_iprd": ("income", r"in-?process|\bIPR&?D\b|acquired", "外购在研项目费用"),
    "receivables": ("balance", r"receivable", "应收账款"),
    "capex": ("cashflow", r"property|equipment|capital expenditure", "资本开支（购建固定资产）"),
}
EXT_EXCLUDE = re.compile(r"\btotal\b|income tax|deferred|percentage|per share", re.I)
# 只对某个字段排除的标签：应收账款是流动资产，“长期投资及应收利息”这类不算（Cullinan）；资本开支要现金流量表里的数，
# “计入应付账款的购建固定资产”这类非现金披露不算
EXT_FIELD_EXCLUDE = {"receivables": re.compile(r"long-?term|non-?current|investment", re.I),
                     "capex": re.compile(r"included in|accrued|unpaid|non-?cash", re.I)}


def plausible(field, row):
    """填进来的数是否说得通（与同一行的其他数比较）。"""
    v = row.get(field)
    if v is None:
        return True
    if field == "cost_of_sales":
        return 0 <= v <= (row.get("revenue") or 0) + 0.5
    if field in ("rnd", "sga", "capex"):
        return v > 0
    if field == "acquired_iprd":
        return v >= 0
    if field == "receivables":
        tca = row.get("total_current_assets")
        if not 0 <= v <= (tca if tca is not None else float("inf")):
            return False
        cash = row.get("cash_and_sti")
        if tca is not None and cash is not None:     # 现金及短期投资 + 应收 + 存货 不能超过流动资产合计（和网页的核对同一容差）
            return cash + v + (row.get("inventories") or 0) <= tca + max(2.0, abs(tca) * 0.001)
        return True
    return True


def gpt_pick_concept(gpt, company, field, desc, cands):
    """几个自定义科目都像时，让 GPT 选出对应这一行的那个。cands: [{id, label, value}]。返回科目或 ""（未核对）。"""
    instructions = ("你在给美国上市公司的财务报表做科目映射。下面是这家公司 XBRL 里的自定义科目（公司自己的标签和最近一期的数，百万美元）。"
                    "选出就是“%s”这一行本身的那个科目（不要合计，不要其中的一部分）；都不是就返回空字符串。只输出 JSON。" % desc)
    user = {"company": company.get("name_en"), "field": field, "candidates": cands,
            "output_format": {"concept": "<candidate id or empty>", "reason": "一句话"}}
    schema = {"type": "object", "additionalProperties": False, "required": ["concept", "reason"],
              "properties": {"concept": {"type": "string"}, "reason": {"type": "string"}}}
    r = gpt.respond(instructions, json.dumps(user, ensure_ascii=False), schema=schema, max_tokens=1500)
    concept = (r.get("data") or {}).get("concept")
    if not isinstance(concept, str) or (concept and concept not in {c["id"] for c in cands}):
        raise ValueError("没有返回候选科目编号或明确的空答案")
    return concept


# ---------------- 一家公司 ----------------
class Run:
    """一次运行里一家公司的数据：身份、companyfacts、收入构成状态、组装结果。"""

    def __init__(self, company, ctx, sec, res):
        self.co, self.ctx, self.sec, self.res = company, ctx, sec, res
        self.cid = company["id"]
        self.consumed = []
        self.state = ctx.load_state(self.cid)
        self.seg_path = os.path.join(ctx.state_dir(self.cid), SEG_FILE)
        self.seg = _read_json(self.seg_path, {"filings": {}})

    def load(self):
        info, subs = identify(self.co, self.ctx, self.sec, self.state)
        self.info, self.subs = info, subs
        self.state.update({k: v for k, v in info.items() if k != "kind"})
        self.state["form_type"] = info["kind"]
        return info

    def facts(self, refresh=True):
        """companyfacts（每次运行下载一次）+ 以前从 XBRL 实例补进来的数。"""
        if refresh or not hasattr(self, "_cf"):
            self._cf = self.sec.json("https://data.sec.gov/api/xbrl/companyfacts/CIK%s.json" % self.info["cik"], ttl=0)
        return self.with_instances(self._cf)

    def with_instances(self, companyfacts):
        """实时解析和离线复核使用同一组已核对的 XBRL 补充科目。"""
        self.f = F.Facts(companyfacts)
        for accn, ext in (self.seg.get("filings") or {}).items():       # 以前从实例补进来的数
            extra = {}
            for tag, start, end, val, kind in ext.get("extra") or []:
                extra.setdefault(tag, {})[(start, end)] = (val, kind)
            if extra:
                self.f.add_instance(accn, ext.get("form", ""), ext.get("filed", ""), extra)
        return self.f

    def segments(self, filings, built, need_op=False, gp_check=()):
        """处理还没拆过（或提取规则改过）的申报；need_op（有期间没有营业利润）时，旧申报没补算过营业利润的补算；
        gp_check（毛利 ≠ 营收 − 营业成本的申报）里的旧申报没看过利润表上有没有毛利行的，补看计算链接库。
        返回本次新处理的申报数。"""
        done = self.seg.setdefault("filings", {})
        exclude = {k: set(v) for k, v in (self.state.get("segment_exclude") or {}).items()}
        stmt_rev = {}
        for (lab, p), u in built.used.items():
            if u.get("revenue") is not None:
                stmt_rev[(u["start"], u["end"])] = u["revenue"]
        n = 0
        # “companyfacts 里有没有这份申报 / 这个数”要拿纯 companyfacts 比，不能拿已经补进旧提取结果的 self.f 比：
        # 否则重新拆（提取规则改版）时，以前补进来的数会被当成 companyfacts 已有而不再补，数据就丢了（2026-12-09 Alnylam、赛默飞、查尔斯河）
        base = F.Facts(self._cf) if hasattr(self, "_cf") else self.f
        for fl in filings:
            old = done.get(fl["accn"])
            if old and old.get("v") == EXTRACT_VERSION:
                if need_op and "op" not in old:
                    op, old["op"] = extract_operating(self.sec, self.info["cik"], fl["accn"])
                    old["extra"] = [e for e in old.get("extra") or [] if e[0] != OP_TAG] + [
                        [OP_TAG, start, end, val, "money"] for (start, end), val in sorted(op.items())]
                if fl["accn"] in gp_check and "gp_is" not in old:
                    old["gp_is"] = extract_gross_profit_line(self.sec, self.info["cik"], fl["accn"])
                continue
            ext, plain = extract_filing(self.sec, self.info["cik"], fl, stmt_rev, exclude)
            missing = fl["accn"] not in base.filings
            extra = []
            for tag, periods in plain.items():
                for (start, end), (val, kind) in periods.items():
                    if missing or tag.startswith(("ext:", "calc:")) or (tag in ("CostOfGoodsAndServicesSold", "CostOfRevenue") and
                                   not any(r[1] == fl["accn"] for r in base.by_tag.get(tag, {}).get((start, end), []))):
                        extra.append([tag, start, end, val, kind])
            if missing:
                self.res.notes.append(("数据说明", ["companyfacts 里没有 %s %s（%s），已用这份申报的 XBRL 实例补上" % (
                    fl["form"], fl["accn"], fl["filed"])]))
            ext["extra"] = extra
            done[fl["accn"]] = ext
            n += 1
        return n

    def resolve_pending(self):
        """收入构成拆不开的：让模型（排队给 Claude；GPT 开着时问 GPT）判断合计成员，核对通过就记下来，并把相关申报重新拆。
        返回是否有新的判定。排队还没回答的方向这次不写，下次再看。"""
        from ..core import llmq
        llm = self.ctx.llm(self.cid, "segments")
        if not llm.available:
            return False
        learned = self.state.setdefault("segment_exclude", {})
        unsplit = self.state.get("segment_unsplit") or {}   # 方向 → 判定过拆不开的那组成员的指纹：成员不变就不再问
        changed = False
        tried, queued = set(), []
        for accn, ext in sorted((self.seg.get("filings") or {}).items(), key=lambda x: x[1].get("filed", ""), reverse=True):
            for item in ext.get("pending") or []:
                fam = item["family"]
                if fam in tried or any(q in set(learned.get(fam, [])) for q, n, v in item["members"]):
                    continue
                tried.add(fam)
                fp = _pending_fp(item)
                if unsplit.get(fam) == fp:
                    self.res.notes.append(("数据说明", ["收入构成 %s 方向：申报里的成员不全（以前判定过拆不开），这些期间不写" % fam]))
                    continue
                ok, why, proposal, waiting = False, "", [], False
                base = "seg-%s-" % _key(fam)
                for attempt in range(2):            # 没通过核对时，把原因告诉模型再判断一次
                    try:
                        proposal = gpt_aggregates(llm.with_key(base + str(attempt + 1), "sec-segments"), self.co, item, feedback=why or None)
                    except llmq.Pending:            # 排队等回答：这一方向下次再看
                        waiting = True
                        break
                    except Exception as e:  # GPT 偶发失败只提醒
                        why = "调用失败：%s" % e
                        break
                    ok, why = verify_aggregates(item, proposal)
                    if ok or not proposal:          # 答“成员不全”：不用再问第二次
                        break
                if waiting:
                    queued.append(fam)
                    continue
                self.consumed.append((llm, base))  # 通过或问了两次没通过，写入成功后清理
                if ok:
                    learned[fam] = sorted(set(learned.get(fam, [])) | set(proposal))
                    self.state.get("segment_unsplit", {}).pop(fam, None)
                    changed = True
                    self.res.notes.append(("%s 判定（已核对）" % llm.who(), ["%s 方向去掉合计成员：%s" % (fam, "、".join(proposal))]))
                else:
                    if not why.startswith("调用失败"):   # 问完了还是拆不开：记下这组成员，申报变了才再问（不然每天重新排队）
                        self.state.setdefault("segment_unsplit", {})[fam] = fp
                    self.res.warnings.append("模型提议的收入构成拆法没有通过核对（%s），这一方向本次不写" % why)
        if queued:
            self.res.warnings.append("收入构成有 %d 个方向拆不开，已排队等 Claude 判断（%s），这些方向本次不写" % (
                len(queued), "、".join(queued[:5])))
        if changed:
            for ext in (self.seg.get("filings") or {}).values():
                if ext.get("pending"):
                    ext["v"] = 0          # 有待判定的申报重新拆
        return changed

    def label_members(self, seg_rows):
        """收入构成成员的中文名和产品的组：以前判定过的直接用，新成员让 GPT 判断（逐个核对），记在 state 里。"""
        # 以前照抄了 IFRS 标签结尾“[member]”的中文名不要（标签去掉后缀后重新命名）
        names = {k: v for k, v in (self.state.get("names_zh") or {}).items() if not re.search(r"\[member\]", v, re.I) and not MIXED.search(v)}
        groups = dict(self.state.get("product_groups") or {})
        pharma = bool(set(self.co.get("categories") or []) & PHARMA)
        count = {}
        for r in seg_rows:
            count[(r["axis"], r["member"])] = count.get((r["axis"], r["member"]), 0) + 1
        swapped = fix_swapped_labels(seg_rows)
        if swapped:
            self.res.notes.append(("收入构成英文名", ["%s %s 的申报把成员 %s 标成了 “%s”，和同期另一成员的名字互换，改回常用名 “%s”" % (
                p, {"geography": "地区", "segment": "分部", "product": "产品"}.get(a, a), m, old, new) for a, p, m, old, new in swapped]))
        merged = apply_renames(seg_rows, member_renames(self.seg.get("filings") or {}))
        for axis, b, olds in merged:               # 改名前后 GPT 各归过一次类时，用覆盖期间最多的那个名字的归类
            fam = [m for m in olds + [b] if m in groups]
            if axis == "product" and fam:
                groups[b] = groups[max(fam, key=lambda m: (count.get((axis, m), 0), m == b))]
        for r in seg_rows:                         # 以前 GPT 归过类的先填上，再统一各期间
            if r["axis"] == "product" and not r["group"] and r["member"] in groups:
                r["group"] = groups[r["member"]]
        hnotes = harmonize_groups(seg_rows, pharma)
        if merged:
            hnotes.insert(0, "成员改过科目名的接到新名上：%s" % "；".join(
                "%s → %s" % ("、".join(olds), b) for _, b, olds in merged))
        seg_names = sorted({r["name_en"] for r in seg_rows if r["axis"] == "segment" and r["member"] not in FIXED_ZH})
        if pharma:
            allowed = AREAS
        else:
            allowed = seg_names + ["Other"] if len(seg_names) >= 2 else []
        todo = {}
        for r in seg_rows:
            if r["member"] in FIXED_ZH:
                continue
            k = "%s|%s" % (r["axis"], r["member"])
            need_group = bool(r["axis"] == "product" and not r["group"] and allowed and r["member"] not in groups)
            if (r["axis"] != "product" and k not in names) or need_group:
                todo[k] = (k, r["axis"], r["name_en"], need_group)
        from ..core import llmq
        llm = self.ctx.llm(self.cid, "classify")
        # 已不再需要的旧批次（例如只问产品译名）仅在拆分完整且落盘后清理。
        if seg_rows and llm.queue and not self.state.get("retry_segments"):
            directory = os.path.join(self.ctx.state_dir(self.cid), "llm")
            batches = (len(todo) + 119) // 120
            if os.path.isdir(directory):
                for filename in os.listdir(directory):
                    match = re.fullmatch(r"labels-(\d+)\.ask\.json", filename)
                    if match and int(match[1]) >= batches:
                        self.consumed.append((llm, "labels-%s." % match[1]))
        if todo and llm.available:
            items = sorted(todo.values())
            got_n, got_g, bad, waiting = 0, 0, 0, 0
            for i in range(0, len(items), 120):
                part = items[i:i + 120]
                key = "labels-%d" % (i // 120)      # 答案按成员 id 逐个核对：材料后来多了少了也能用，没答到的下次再问
                try:
                    zh, grp, b = verify_labels(part, gpt_labels(llm.with_key(key, "sec-labels"), self.co, part, allowed), allowed)
                except llmq.Pending:
                    waiting += len(part)
                    continue
                except Exception as e:  # GPT 偶发失败只提醒
                    self.res.warnings.append("模型给收入构成成员命名、归类失败：%s" % e)
                    break
                self.consumed.append((llm, key + "."))
                names.update(zh)
                groups.update({k.split("|", 1)[1]: g for k, g in grp.items()})
                got_n, got_g, bad = got_n + len(zh), got_g + len(grp), bad + b
            self.state["names_zh"], self.state["product_groups"] = names, groups
            if got_n or got_g or bad:
                self.res.notes.append(("%s 判定（已核对）" % llm.who(), ["收入构成成员中文名 %d 个、产品归组 %d 个%s" % (
                    got_n, got_g, "；%d 处没通过核对，留空" % bad if bad else "")]))
            if waiting:
                self.res.warnings.append("收入构成有 %d 个成员的中文名或分组已排队等 Claude 回答，先留空" % waiting)
        for r in seg_rows:
            if r["axis"] == "product" and not r["group"]:
                r["group"] = groups.get(r["member"], "")
        harmonize_groups(seg_rows, pharma)         # GPT 新归的组也统一到各期间
        for r in seg_rows:
            r["name_zh"] = FIXED_ZH.get(r["member"]) or names.get("%s|%s" % (r["axis"], r["member"]), "")
            r["name_zh"] = public_zh(r)
        if hnotes:
            self.res.notes.append(("收入构成分组", hnotes))
        return seg_rows

    def map_extensions(self, facts, built):
        """大半期间都空着的字段，看看公司自定义科目里有没有这一行：标签里要有对应的词，几个都像时让 GPT 选；
        用上以后新填进来的数都要说得通、统一格式核对照样通过，才记进 state.json 的 mapping。返回是否有新映射。"""
        self.state.pop("pending_mapping", None)
        labels = {}
        for ext in (self.seg.get("filings") or {}).values():
            labels.update(ext.get("ext_labels") or {})
        if not labels:
            return False
        mapping = self.state.setdefault("mapping", {})
        tried = self.state.setdefault("mapping_tried", {})
        rows, _ = F.split_tol(built.rows)
        changed = False
        # 以前记下的映射每次都按现在的核对再看一遍：说不通了就不再用（Cullinan 的应收账款曾被映射到“长期投资及应收利息”）
        for field in [f for f in list(mapping) if f in EXT_FIELDS]:
            stmt, _, _ = EXT_FIELDS[field]
            bad = [r for r in rows[stmt] if not plausible(field, r)]
            labs = [labels.get(t, "") for t in mapping[field]]
            ex = EXT_FIELD_EXCLUDE.get(field)
            if bad or (ex and any(ex.search(l) for l in labs)):
                self.res.warnings.append("%s 以前映射到公司自定义科目 %s（“%s”），按现在的核对说不通（%s），不再使用" % (
                    field, "、".join(t[4:] for t in mapping[field]), "、".join(labs),
                    "数值不合理 %d 期" % len(bad) if bad else "标签不是这一项"))
                del mapping[field]
                changed = True
        for field, (stmt, kw, desc) in EXT_FIELDS.items():
            rs = rows[stmt]
            if field in mapping or not rs or sum(1 for r in rs if r.get(field) is None) * 2 < len(rs):
                continue
            ex = EXT_FIELD_EXCLUDE.get(field)
            cands = sorted(t for t, lab in labels.items() if t in facts.by_tag and re.search(kw, lab, re.I)
                           and not EXT_EXCLUDE.search(lab) and not (ex and ex.search(lab)))
            # 旧版多候选即使未请求模型也会记为已问过。新版只缓存有明确答案的判断。
            sig = ("answered:" if len(cands) > 1 else "") + ",".join(cands)
            if not cands or tried.get(field) == sig:
                continue
            pick = cands[0] if len(cands) == 1 else ""
            if len(cands) > 1:
                from ..core import llmq
                llm = self.ctx.llm(self.cid, "mapping")
                if not llm.available:
                    self.state.setdefault("pending_mapping", []).append(field)
                    continue
                info = []
                for t in cands:
                    latest = max(((k[1], recs) for k, recs in facts.by_tag[t].items()), key=lambda x: x[0])
                    info.append({"id": t, "label": labels[t], "value": round(latest[1][-1][3] / 1e6, 3)})
                key = "concept-%s" % field
                try:
                    pick = gpt_pick_concept(llm.with_key(key, "sec-concept"), self.co, field, desc, info)
                except llmq.Pending:            # 排队等回答：先不记 tried，下次再看
                    self.state.setdefault("pending_mapping", []).append(field)
                    self.res.warnings.append("%s 有 %d 个公司自定义科目都像，已排队等 Claude 选" % (field, len(cands)))
                    continue
                except Exception as e:  # GPT 偶发失败只提醒
                    self.state.setdefault("pending_mapping", []).append(field)
                    self.res.warnings.append("模型选科目失败，%s 下次重试：%s" % (field, e))
                    continue
                self.consumed.append((llm, key + "."))
            tried[field] = sig
            if pick not in cands:
                continue
            trial = dict(mapping, **{field: [pick]})
            b2 = self.statements(facts, trial)
            r2, _ = F.split_tol(b2.rows)
            filled = sum(1 for r in r2[stmt] if r.get(field) is not None) - sum(1 for r in rs if r.get(field) is not None)
            from ..core import schema as S
            bad = [r for r in r2[stmt] if not plausible(field, r)]
            probs = S.problems(stmt, r2[stmt])
            if filled > 0 and not bad and not probs and len(b2.errors) <= len(built.errors):
                mapping[field] = [pick]
                changed = True
                self.res.notes.append(("科目映射（已核对）", ["%s ← 公司自定义科目 %s（“%s”），补上 %d 期" % (
                    field, pick[4:], labels[pick], filled)]))
            else:
                self.res.warnings.append("%s 想用自定义科目 %s（“%s”），但核对没通过（%s），不采用" % (
                    field, pick[4:], labels[pick], "数值不合理 %d 期" % len(bad) if bad else ("；".join(probs[:2]) or "没补上新数")))
        return changed

    def gp_off(self):
        """计算链接库核对过利润表上没有毛利这一行的申报。"""
        return {a for a, ext in (self.seg.get("filings") or {}).items() if ext.get("gp_is") is False}

    def statements(self, facts, mapping=None):
        return F.build_statements(facts, FIRST_YEAR, self.state.get("mapping") if mapping is None else mapping, self.gp_off())

    def save(self):
        # 答案也属于本次更新。仅在报表、解析缓存和版本号均写入成功后清理。
        _write_json(self.seg_path, self.seg, compact=True)
        self.ctx.save_state(self.cid, self.state)
        self.clear_consumed()

    def clear_consumed(self):
        for llm, prefix in self.consumed:
            llm.clear(prefix)
        self.consumed.clear()


def current_asset_changes(rows, cik, archive):
    """用 SEC 合并资产负债表流动资产栏的原值复核正文里取整的合计。

    存档只收录原表的本期列。只接受完整闭合的流动资产小计，绝不用
    “流动资产减其余项目”反推证券余额。申报变化或与已有精确值冲突时停止。
    """
    if not archive:
        return []
    if (archive.get("table") != "Consolidated Balance Sheets / Current assets"
            or archive.get("unit") != "USD thousands" or not cik):
        raise ValueError("流动资产存档缺少有效身份、表名或单位")
    by_end = {r["period_end"]: r for r in rows}
    note = "；现金及短期投资由流动资产栏现金及现金等价物与有价证券相加"
    changes, seen = [], set()
    for item in archive["rows"]:
        end = item["period_end"]
        r = by_end.get(end)
        if not r or end in seen or r["currency"] != "USD" or r["unit"] != "millions":
            raise ValueError("%s 流动资产期间或币种不匹配" % end)
        seen.add(end)
        source = r["source"].removesuffix(note)
        accn = re.fullmatch(r"SEC 10-[KQ] (\d{10}-\d\d-\d{6})", source)
        if (not accn or not item["url"].endswith(end.replace("-", "") + ".htm")
                or not item["url"].startswith("https://www.sec.gov/Archives/edgar/data/%d/%s/" %
                                             (int(cik), accn[1].replace("-", "")))):
            raise ValueError("%s 流动资产申报不匹配" % end)
        cash, st, prepaid, total = (item[k] for k in ("cash", "marketable_securities", "prepaid_and_other", "total_current_assets"))
        ar = item.get("collaboration_receivable")
        if (any(type(v) is not int or v < 0 for v in (cash, st, prepaid, total, 0 if ar is None else ar))
                or cash + st + prepaid + (ar or 0) != total):
            raise ValueError("%s 存档流动资产分项与合计不一致" % end)
        def thousands(k):
            return None if r.get(k) in (None, "") else Decimal(str(r[k])) * 1000
        if (thousands("cash") != cash or thousands("total_current_assets") != total
                or thousands("short_term_investments") not in (None, st)
                or thousands("receivables") != ar or thousands("inventories") not in (None, 0)):
            raise ValueError("%s 流动资产原值与存档不一致" % end)
        combined = cash + st
        old = thousands("cash_and_sti")
        # 正文仅披露到一亿美元或十万美元时，原值必须恰好等于原表合计按该精度四舍五入。
        rounded = {Decimal(combined).quantize(Decimal(scale), rounding=ROUND_HALF_UP) for scale in ("1e5", "1e2")}
        if old not in (None, combined) and old not in rounded:
            raise ValueError("%s 现金及短期投资的差额不能用取整解释" % end)
        if old != combined or thousands("short_term_investments") is None or not r["source"].endswith(note):
            changes.append(dict(r, short_term_investments=st / 1000, cash_and_sti=combined / 1000, source=source + note))
    return changes


def build(company, ctx, sec, res, write_state=True, force=False):
    """取数、拆分、组装、核对。返回 rows（没有新申报且不需要重建时为 None）。"""
    run = Run(company, ctx, sec, res)
    info = run.load()
    if info["kind"] == "20-F":
        from . import sec_foreign as G
        return G.build(run, FIRST_YEAR, res, write_state, force, code_hash())
    if info["kind"] is None:
        res.error("近三年没有 10-K/10-Q 或 20-F 申报，无法确定数据来源")
        return None
    facts = run.facts()
    built = run.statements(facts)
    first_start = built.calendar[0][1] if built.calendar else "%d-01-01" % FIRST_YEAR
    filings = periodic_filings(run.subs, facts, first_start)
    known = set((run.seg.get("filings") or {}))
    new = [f["accn"] for f in filings if f["accn"] not in known]
    h = code_hash()
    have_data = os.path.exists(os.path.join(ctx.data_dir(company["id"]), "income.csv"))
    from ..core import llmq
    answered = llmq.has_answers(os.path.dirname(ctx.state_dir("_")), company["id"], ("seg-", "labels-", "concept-"))
    retry_mapping = run.state.get("pending_mapping") and ctx.gpt_ok("mapping")
    if not new and run.state.get("code_hash") == h and have_data and not force and not answered and not retry_mapping:
        res.notes.append(("SEC", ["没有新的 10-K/10-Q（最近一份：%s）" % (filings[-1]["filed"] if filings else "无")]))
        run.state["last_check"] = ctx.today.isoformat()
        if write_state:
            run.save()
        return None
    need_op = any(r.get("operating_income") is None and r.get("pretax_income") is not None for r in built.rows["income"])
    gp_check = set(built.mapper.gp_mismatch)
    n = run.segments(filings, built, need_op, gp_check)
    if run.resolve_pending():
        n += run.segments(filings, built, need_op, gp_check)
    if any(ext.get("extra") for ext in run.seg["filings"].values()) or run.gp_off():
        facts = run.facts(refresh=False)
        built = run.statements(facts)
    if run.map_extensions(facts, built):
        built = run.statements(facts)
    rows, tols = F.split_tol(built.rows)
    archive = ctx.load_state(run.cid, "sec_current_assets.json")
    if archive:
        changed = current_asset_changes(rows["balance"], info["cik"], archive)
        by_end = {r["period_end"]: r for r in changed}
        rows["balance"] = [by_end.get(r["period_end"], r) for r in rows["balance"]]
    seg_rows, seg_notes, seg_probs = build_segments(built, run.seg, facts.currency)
    seg_rows = run.label_members(seg_rows)
    rows["segments"] = seg_rows
    # 核对
    from ..core import schema as S
    for name in ("income", "balance", "cashflow", "segments"):
        probs = S.problems(name, rows[name])
        res.check("统一格式核对：%s" % name, not probs, "；".join(probs[:6]))
    for e in built.errors:
        res.error(e)
    seg_check = check_segments(seg_rows, rows["income"])
    res.check("收入构成之和 = 营收", not seg_check, "；".join(seg_check[:6]))
    res.warnings += built.warns + seg_probs[:10]
    fye = run.state.get("fiscal_year_end")
    if built.calendar and built.calendar[-2:] and company.get("fiscal_year_end_month"):
        ends = [e for lab, s, e in built.calendar if e]
        if ends and nominal_month(ends[-1]) != company["fiscal_year_end_month"]:
            res.warnings.append("公司清单的财年截止月 %s 与申报（%s）不一致" % (company["fiscal_year_end_month"], ends[-1]))
    lines = ["CIK %s，%s；%d 份 10-K/10-Q（本次新拆 %d 份）" % (info["cik"], info["name"], len(filings), n),
             "利润表 %d 行、资产负债表 %d 行、现金流量表 %d 行、收入构成 %d 行" % (
                 len(rows["income"]), len(rows["balance"]), len(rows["cashflow"]), len(seg_rows))]
    if rows["income"]:
        lines.append("期间：%s %s ~ %s %s" % (rows["income"][0]["fiscal_year"], rows["income"][0]["fiscal_period"],
                                           rows["income"][-1]["fiscal_year"], rows["income"][-1]["fiscal_period"]))
    res.notes.append(("SEC 取数", lines + built.notes + seg_notes[:10]))
    empty = [k for k in ("revenue", "gross_profit", "operating_income", "net_income", "eps_diluted")
             if rows["income"] and all(r.get(k) is None for r in rows["income"])]
    if empty:
        res.notes.append(("没有披露（留空）", ["%s：XBRL 里没有对应的标准科目" % "、".join(empty)]))
    run.state["code_hash"] = h
    run.state["last_check"] = ctx.today.isoformat()
    run.state["periods"] = len(rows["income"])
    if write_state and res.ok:
        res.on_applied = run.save  # framework apply 还需检查原有期间、核心字段有无丢失
    run.tols = tols
    res._run = run
    return rows


# ---------------- 适配器接口 ----------------
def update(company, ctx):
    res = Result(company["id"])
    try:
        sec = make_client(ctx)
        if run_reference_needed(company, ctx):
            ref = reference_backtest(ctx, sec)
            res.check("礼来回测（解析器检验）", ref["ok"], ref["summary"])
            if not ref["ok"]:
                return res
        rows = build(company, ctx, sec, res)
    except SecError as e:
        res.warnings.append("无法访问 SEC：%s（本次不更新）" % e)
        return res
    if rows is not None and res.ok:
        res.rows, res.replace = rows, True
    return res


def run_reference_needed(company, ctx):
    """程序改过（指纹变了）以后第一次运行时要先过礼来回测。"""
    return ctx.load_state(company["id"]).get("code_hash") != code_hash()


def backtest(company, ctx):
    """回测：先用礼来（CIK 0000059478）的 SEC 数据跑一遍解析器，核心科目必须与 data/lly 里已核对的数据在四舍五入范围内一致；
    再对这家公司做勾稽、季度/全年一致、收入构成之和 = 营收的核对（不写数据）。"""
    res = Result(company["id"])
    try:
        sec = make_client(ctx)
        ref = reference_backtest(ctx, sec)
        res.check("礼来回测（解析器检验）", ref["ok"], ref["summary"])
        if ref.get("lines") and not ref.get("reported"):
            res.notes.append(("礼来回测：SEC 数据 vs 已核对数据", ref["lines"]))
            ref["reported"] = True
        if company["id"] == LLY["id"]:
            return res
        rows = build(company, ctx, sec, res, write_state=False, force=True)
    except SecError as e:
        res.error("无法访问 SEC：%s" % e)
        return res
    if rows is not None:
        old = _existing(ctx, company["id"])
        if old:
            diffs = F.compare_reference(rows, getattr(res, "_run").tols, old)
            if diffs["mismatches"]:
                res.warnings.append("与现有数据不同 %d 处（可能是重述或规则改进）：%s" % (len(diffs["mismatches"]), "；".join(diffs["mismatches"][:5])))
    st = ctx.load_state(company["id"])
    st["backtest"] = {"date": ctx.today.isoformat(), "hash": code_hash(), "ok": res.ok}
    ctx.save_state(company["id"], st)
    return res


def _existing(ctx, cid):
    out = {}
    for name in ("income", "balance"):
        p = os.path.join(ctx.data_dir(cid), name + ".csv")
        if os.path.exists(p):
            import csv
            with open(p, encoding="utf-8", newline="") as f:
                out[name] = list(csv.DictReader(f))
    return out


def reference_backtest(ctx, sec):
    """礼来回测：每次运行只做一次。"""
    key = (ctx.root, code_hash())
    if key in _REFERENCE:
        return _REFERENCE[key]
    out = {"ok": False, "summary": "", "lines": []}
    ref = _existing(ctx, LLY["id"])
    if not ref.get("income"):
        out.update(ok=True, summary="没有礼来已核对数据，跳过")
        _REFERENCE[key] = out
        return out
    cf = sec.json("https://data.sec.gov/api/xbrl/companyfacts/CIK%s.json" % LLY["cik"], ttl=0)
    built = F.build_statements(F.Facts(cf), FIRST_YEAR)
    rows, tols = F.split_tol(built.rows)
    from ..core import schema as S
    probs = [p for n in ("income", "balance", "cashflow") for p in S.problems(n, rows[n])] + built.errors
    cmp = F.compare_reference(rows, tols, ref)
    out["ok"] = not cmp["mismatches"] and not probs and cmp["core_compared"] > 0
    out["summary"] = "比较 %d 个数（核心科目 %d 个），不一致 %d 个%s" % (
        cmp["compared"], cmp["core_compared"], len(cmp["mismatches"]), "；勾稽问题 %d 个" % len(probs) if probs else "")
    missing = ["已核对数据有、SEC 标准科目里没有（留空，不算不一致）：%s" % "、".join(
        "%s %d 个" % (k, v) for k, v in sorted(cmp["missing"].items()))] if cmp["missing"] else []
    out["lines"] = ([out["summary"]] + ["不一致：" + m for m in cmp["mismatches"][:20]] + ["勾稽：" + p for p in probs[:10]] +
                    cmp["notes"][:10] + missing)
    _REFERENCE[key] = out
    return out


def check(company, ctx):
    """数据核对：收入构成之和 = 同期营收。"""
    d = ctx.data_dir(company["id"])
    if not os.path.exists(os.path.join(d, "income.csv")):
        return []
    import csv
    with open(os.path.join(d, "income.csv"), encoding="utf-8", newline="") as f:
        inc = list(csv.DictReader(f))
    p = os.path.join(d, "segments.csv")
    seg = []
    if os.path.exists(p):
        with open(p, encoding="utf-8", newline="") as f:
            seg = list(csv.DictReader(f))
    problems = check_segments(seg, inc)
    archive = ctx.load_state(company["id"], "sec_current_assets.json")
    if archive:
        with open(os.path.join(d, "balance.csv"), encoding="utf-8", newline="") as f:
            balance = list(csv.DictReader(f))
        try:
            changes = current_asset_changes(balance, ctx.load_state(company["id"])["cik"], archive)
            if changes:
                problems.append("流动资产原表还有 %d 期未同步" % len(changes))
        except (KeyError, ValueError) as exc:
            problems.append(str(exc))
    return problems


def selftest(company, ctx):
    try:
        sec = make_client(ctx)
        st = ctx.load_state(company["id"])
        info, subs = identify(company, ctx, sec, st)
        return {"sec": "ok", "cik": info["cik"], "kind": info["kind"]}
    except SecError as e:
        return {"sec": str(e)}
