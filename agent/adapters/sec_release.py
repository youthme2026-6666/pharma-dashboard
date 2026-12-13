"""外国发行人的业绩公告（随 6-K 提交的 HTML）→ 统一格式：给 SEC 上只有 20-F 全年 XBRL、季度数只在公告里的公司
（葛兰素史克、诺和诺德、BioNTech）。

做法：把每份业绩公告里的利润表、资产负债表、现金流量表（HTML 表格）按“年初至今本期、上年同期”两列写成文字，
交给港股、A 股那套读法（cn_pdf：GPT 只给行号、程序读数、逐项核对、跨报告一致、季度由年初至今相减）。
一季度公告是 3 个月，二季度 6 个月，三季度 9 个月，全年业绩 12 个月，和 A 股的一季报、半年报、三季报、年报同样处理。

找公告：申报清单里 2023 年以来的 6-K，描述或文件名像业绩公告的（RESULTS / QUARTER / caq… / quarterly report …），
下载申报目录里的 HTML（永久缓存），有能读的利润表（表头能认出年份和期间长度、每行的数和表头对得上）才算一份公告。
同一期间有几份（例如 BioNTech 的季度报告和业绩新闻稿）时，用报表最全、发布最晚的一份。

表头怎么认：一行里每格有年份（“Q3 2026 £m”“9M 2026”“9 months 2026 £m”），或两行（“Nine months ended September 30,”
在上、“2026 2025”在下）。期间长度：Q1~Q4 / three months = 3，H1 / six months / half year = 6，9M / nine months = 9，
year ended / FY / 只写年份 = 12。资产负债表的表头是日期（“30 September 2026”）。
数：括号是负数，“–/—”是零；以“p”结尾的每股收益是便士，换算成镑（÷100，固定换算）。数前面的附注号不要。
"""
import datetime as dt
import html as H
import json
import os
import re
from html.parser import HTMLParser

from . import cn_pdf as P
from .base import Result  # noqa: F401  (保持和其他来源一样的导入)

SOURCE_ZH = "SEC 6-K 业绩公告"
STYLE = "ifrs"
MARKET = "A"            # 季度公告：资产负债表按季度编号（和 A 股一样）
ANALYSIS_VERSION = 5    # HTML → 报表文字 的规则；改了就重新分析（下载的原文不用重下）
RESULTS = re.compile(r"result|quarter|interim|half[- ]?year|\bcaq\d|q[1-4]\s*20\d\d|q[1-4]20\d\d|quarterlyre|earnings|"
                     r"financial report|annual report|\bq[1-4]\b|q4fy|fy\s*20\d\d|full[- ]?year", re.I)     # q4fy：BioNTech 的全年业绩
NOT_RESULTS = re.compile(r"phase|trial|agm|general meeting|date confirmed|block listing|holding|director|dealing|transaction in own|"
                         r"voting rights|topline|top-line|data|pdmr|notification", re.I)
CUR_WORD = {"GBP": ("£", "gbp", "pence", "sterling"), "DKK": ("dkk",), "EUR": ("€", "eur", "euro"), "USD": ("$", "usd", "us dollar"),
            "CHF": ("chf",)}
MONTHS = ["january", "february", "march", "april", "may", "june", "july", "august", "september", "october", "november", "december"]


def make_http(ctx):
    return P.Http(os.path.join(ctx.root, "agent", ".cache", "sec6k"), min_interval=0.2)


# ---------------------------------------------------------------- HTML 表格
class _Tables(HTMLParser):
    """HTML → 表格列表：{rows: [[(文字, 跨几列)]], before: 表格前面的文字（最后 300 字）}。"""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.tables, self.stack, self.text = [], [], []
        self.row = self.cell = None
        self.span = 1

    def handle_starttag(self, tag, attrs):
        if tag == "table":
            self.stack.append({"rows": [], "before": " ".join(self.text)[-300:]})
        elif tag == "tr" and self.stack:
            self.row = []
        elif tag in ("td", "th") and self.row is not None:
            self.cell = []
            try:
                self.span = max(1, int(dict(attrs).get("colspan") or 1))
            except ValueError:
                self.span = 1
        elif tag == "br" and self.cell is not None:
            self.cell.append(" ")

    def handle_endtag(self, tag):
        if tag in ("td", "th") and self.cell is not None and self.row is not None:
            self.row.append((re.sub(r"\s+", " ", "".join(self.cell)).strip(), self.span))
            self.cell = None
        elif tag == "tr" and self.row is not None and self.stack:
            if any(t for t, _ in self.row):
                self.stack[-1]["rows"].append(self.row)
            self.row = None
        elif tag == "table" and self.stack:
            self.tables.append(self.stack.pop())

    def handle_data(self, d):
        if self.cell is not None:
            self.cell.append(d)
        elif d.strip():
            self.text.append(d.strip())
            if len(self.text) > 200:
                self.text = self.text[-100:]


def html_tables(body):
    p = _Tables()
    p.feed(body if isinstance(body, str) else body.decode("utf-8", "replace"))
    return p.tables


# ---------------------------------------------------------------- 一行里的数
_NUM_CELL = re.compile(r"^\(?[-–]?[\d,]+(?:\.\d+)?\)?(?:p)?$|^[–—-]$")
_NOTE_TOKEN = re.compile(r"^\d{1,2}(?:\.\d{1,2})?$")


def row_numbers(row):
    """一行表格 → (行名, [数的原文])：把拆在几格里的“(”“1,234”“)”和货币符号合起来；百分数和“>100”之类不算数。"""
    cells = [P.norm(t).replace("−", "-") for t, _ in row]
    label, toks, opening = "", [], False
    for i, t in enumerate(cells):
        t = t.strip()
        if not t:
            continue
        if not toks and not label and not _NUM_CELL.match(t.replace(" ", "")):
            label = t
            continue
        if t in ("$", "€", "£", "DKK", "USD", "EUR", "GBP", "CHF", "US$"):
            continue
        if t == "(":
            opening = True
            continue
        if t in (")", ")%") and toks:
            toks[-1] = toks[-1] + ")"
            continue
        t = re.sub(r"^(?:\$|€|£|US\$)\s*", "", t).replace(" ", "")
        if opening:
            t, opening = "(" + t, False
        toks.append(t)
    return label, toks


def _value_token(t):
    """原文的一个格子 → 给 cn_pdf 的数（字符串）；不是数返回 None。便士（38.5p）换算成镑。"""
    t = t.strip()
    if re.match(r"^[–—-]$", t):
        return "–"
    pence = t.endswith("p")
    t2 = t[:-1] if pence else t
    if not re.match(r"^\(?-?[\d,]+(?:\.\d+)?\)?$", t2) or t2.count("(") != t2.count(")"):
        return None
    if pence:
        v = P.parse_value(t2)
        if v is None:
            return None
        s = ("%.6f" % (abs(v) / 100)).rstrip("0").rstrip(".")
        return "(%s)" % s if v < 0 else s
    return t2


# ---------------------------------------------------------------- 表头 → 每一列的期间
def _months_of(text):
    t = text.lower()
    if re.search(r"\bq[1-4]\b|three months|3 months|\bquarter\b|fourth quarter|third quarter|second quarter|first quarter", t):
        return 3
    if re.search(r"\bh1\b|six months|6 months|half[- ]year|first half", t):
        return 6
    if re.search(r"\b9m\b|nine months|9 months", t):
        return 9
    if re.search(r"\bfy\b|year ended|years ended|twelve months|12 months|full[- ]year", t):
        return 12
    return None


def _date_of(text):
    """'30 September 2026' / 'September 30, 2026' / '31 Dec 2025' → date；没有返回 None。"""
    t = text.lower()
    m = re.search(r"(\d{1,2})\s+(%s)[a-z]*,?\s+(20\d\d)" % "|".join(x[:3] for x in MONTHS), t) or \
        re.search(r"(%s)[a-z]*\s+(\d{1,2}),?\s+(20\d\d)" % "|".join(x[:3] for x in MONTHS), t)
    if not m:
        return None
    if m.group(1).isdigit():
        d, mon, y = int(m.group(1)), m.group(2), int(m.group(3))
    else:
        mon, d, y = m.group(1), int(m.group(2)), int(m.group(3))
    try:
        return dt.date(y, [x[:3] for x in MONTHS].index(mon[:3]) + 1, d)
    except ValueError:
        return None


def columns(header_rows, n):
    """表头几行 → 每个数据列的 (年份, 期间月数, 日期)。认不出返回 None。n：数据行里的数的个数。"""
    rows = [[P.norm(t) for t, _ in r if t.strip()] for r in header_rows]
    rows = [r for r in rows if r]
    yearish = re.compile(r"\b(20\d\d)\b")
    # 一行里正好 n 格带年份：“Q3 2026 £m”“9M 2026”“30 September 2026 £m”
    for r in reversed(rows):
        cells = [c for c in r if yearish.search(c)]
        if len(cells) == n and not all(re.fullmatch(r"\(?20\d\d\)?\*?", c.strip()) for c in cells):
            out = [(int(yearish.findall(c)[-1]), _months_of(c), _date_of(c), c) for c in cells]
            return _fill_months(out, rows)
    # 两行：上面是期间（或月日），下面是年份
    for i in range(len(rows) - 1, 0, -1):
        years = [c for c in rows[i] if re.fullmatch(r"\(?20\d\d\)?\*?", c.strip())]
        if len(years) != n:
            continue
        for j in range(i - 1, -1, -1):
            top = [c for c in rows[j] if _months_of(c) or re.search(r"(%s)" % "|".join(MONTHS), c.lower())]
            if top and n % len(top) == 0:
                k = n // len(top)
                out = []
                for idx, y in enumerate(years):
                    c = top[idx // k]
                    yy = int(re.search(r"20\d\d", y).group(0))
                    out.append((yy, _months_of(c), _date_of(c + " " + str(yy)), c + " " + str(yy)))
                return out
        return _fill_months([(int(re.search(r"20\d\d", y).group(0)), None, None, y) for y in years], rows)
    for r in reversed(rows):              # 只有一行、只写年份（“DKK million 2025 2024”）
        years = [c for c in r if re.fullmatch(r"\(?20\d\d\)?\*?", c.strip())]
        if len(years) == n:
            return _fill_months([(int(re.search(r"20\d\d", y).group(0)), None, None, y) for y in years], rows)
    return None


def _fill_months(cols, rows):
    """只写了年份的列：表头别处写了期间（“Nine months ended …”）就用它；都没有时当全年。"""
    if all(c[1] is None for c in cols):
        m = None
        for r in rows:
            for c in r:
                m = m or _months_of(c)
        return [(y, m or 12, d, t) for y, _, d, t in cols]
    return [(y, mm or 12, d, t) for y, mm, d, t in cols]


# ---------------------------------------------------------------- 认表
KIND_TITLE = {"income": "Consolidated Statement of Profit or Loss", "balance": "Consolidated Statement of Financial Position",
              "cashflow": "Consolidated Statement of Cash Flows"}
_REV = re.compile(r"^(?:total )?(?:turnover|revenues?|net sales|total revenues?|sales)\b", re.I)
_PBT = re.compile(r"(?:profit|loss|income)(?: / \(loss\)| ?/ ?\(?loss\)?)? before (?:income )?tax", re.I)
_TA = re.compile(r"^total assets$", re.I)
_TE = re.compile(r"^total (?:equity|liabilities)", re.I)
_CFO = re.compile(r"operating activities", re.I)
_CFI = re.compile(r"investing activities", re.I)


def classify(labels):
    joined = labels
    if any(_REV.search(x) for x in joined) and any(_PBT.search(x) for x in joined):
        return "income"
    if any(_TA.search(x.strip()) for x in joined) and any(_TE.search(x.strip()) for x in joined):
        return "balance"
    if any(_CFO.search(x) for x in joined) and any(_CFI.search(x) for x in joined):
        return "cashflow"
    return None


def analyse_table(tb):
    """一张 HTML 表 → {kind, cols, rows: [(行名, [数])], unit_text} 或 None（不是能读的报表）。"""
    data_at, parsed = None, []
    for i, r in enumerate(tb["rows"]):
        label, toks = row_numbers(r)
        vals = [_value_token(t) for t in toks]
        parsed.append((label, toks, vals))
        nums = [t for t, v in zip(toks, vals) if v is not None]
        if data_at is None and label and len(nums) >= 2 and not all(re.fullmatch(r"\(?20\d\d\)?", t) for t in nums):
            data_at = i                    # 只有年份的行（“DKK million 2025 2024”）是表头
    if data_at is None:
        return None
    labels = [p[0] for p in parsed[data_at:] if p[0]]
    kind = classify(labels)
    if not kind:
        return None
    counts = {}
    for label, toks, vals in parsed[data_at:]:
        k = len([v for v in vals if v is not None])
        if k:
            counts[k] = counts.get(k, 0) + 1
    cols = None
    for n in sorted(counts, key=lambda k: (-counts[k], -k)) + [k - 1 for k in counts]:     # 有附注号那一列时，数的个数多 1
        cols = columns(tb["rows"][:data_at], n) if n >= 2 else None
        if cols:
            break
    if not cols:
        return None
    rows, odd, pence = [], 0, []
    for label, toks, vals in parsed[data_at:]:
        nums = [v for v in vals if v is not None]
        if len(nums) == n + 1 and _NOTE_TOKEN.match(toks[0]):     # 数前面的附注号
            nums = nums[1:]
        elif len(nums) == n + 1 and not _NOTE_TOKEN.match(toks[0]) and any("%" in t for t in toks):
            odd += 1
            continue
        if nums and len(nums) != n:
            odd += 1
            continue
        if not label and not nums:
            continue
        rows.append((label, nums))
        if any(t.strip().endswith("p") for t in toks):
            pence.append((label, nums))         # 便士已经换算成镑：写成文字时在行名里注明
    if odd > max(2, len(rows) // 4):
        return None                        # 不少行的数和表头对不上：不是简单的报表（例如带同比、汇率影响的摘要表）
    head = " ".join(P.norm(t) for r in tb["rows"][:data_at] for t, _ in r) + " " + tb["before"][-200:]
    return {"kind": kind, "cols": cols, "rows": rows, "unit_text": head, "pence": pence}


def unit_line(text, currency):
    """表头里的单位 → 给 cn_pdf 认的写法（“GBP million”）。认不出返回 None。"""
    t = P.norm(text).lower()
    words = CUR_WORD.get(currency, (currency.lower(),))
    if not any(w in t for w in words) and currency.lower() not in t:
        return None
    if re.search(r"thousand|'000|’000|\bk\b|\$000|£000|€000", t):
        return "%s thousand" % currency
    if re.search(r"million|£m\b|€m\b|\$m\b|\bm\b|\bmn\b|dkk million|millions", t):
        return "%s million" % currency
    return None


def statement_pages(analysed, currency):
    """几张报表 → (文字页, 期间)：每张表一页，“行名 本期 上期”。期间：{fiscal_year, months, period_end}。"""
    inc = next((a for a in analysed if a["kind"] == "income"), None)
    if not inc:
        return [], None
    years = [c[0] for c in inc["cols"]]
    fy = max(years)
    months = max((c[1] for c in inc["cols"] if c[0] == fy), default=None)
    cur = next((i for i, c in enumerate(inc["cols"]) if c[0] == fy and c[1] == months), None)
    prior = next((i for i, c in enumerate(inc["cols"]) if c[0] == fy - 1 and c[1] == months), None)
    if months not in (3, 6, 9, 12) or cur is None or prior is None:
        return [], None
    # 这里只接收年初至今的列。单列 12 月末三个月的 Q4 快报不能当作 3 月末 Q1。
    chosen = inc["cols"][cur]
    if chosen[2] and chosen[2].month != months:
        return [], None
    if months == 3 and re.search(r"\b(?:q[234]|(?:second|third|fourth) quarter)\b", chosen[3], re.I):
        return [], None
    pages = []
    for a in analysed:
        if a["kind"] in ("income", "cashflow"):
            ci = next((i for i, c in enumerate(a["cols"]) if c[0] == fy and c[1] == months), None)
            pi = next((i for i, c in enumerate(a["cols"]) if c[0] == fy - 1 and c[1] == months), None)
        else:
            dated = sorted(((c[2] or dt.date(c[0], 12, 31)), i) for i, c in enumerate(a["cols"]))
            if len(dated) < 2:
                continue
            ci, pi = dated[-1][1], dated[-2][1]
        if ci is None or pi is None:
            continue
        unit = unit_line(a["unit_text"], currency)
        if not unit:
            continue
        lines = [KIND_TITLE[a["kind"]], "%d %d" % (a["cols"][ci][0], a["cols"][pi][0]), unit]
        for label, nums in a["rows"]:
            label = re.sub(r"\s+", " ", label).strip()
            while True:       # 行名末尾的脚注号（“(1)”“*”“¹”）：写成文字后会被当成数
                t = re.sub(r"\s*(?:\((?:\d{1,2}|[a-z])\)|\*+|[\u00b9\u00b2\u00b3\u2070-\u2079]+)$", "", label)
                if t == label:
                    break
                label = t
            label = label or "[subtotal]"
            if nums and (label, nums) in a.get("pence", ()):
                label = re.sub(r"\s*\((?:pence|p)\)", "", label, flags=re.I) + " (%s, converted from pence)" % currency
            lines.append("%s %s %s" % (label, nums[ci], nums[pi]) if nums else label)
        pages.append("\n".join(lines))
        if len({p.split("\n", 1)[0] for p in pages}) == 3:
            break
    return pages, {"fiscal_year": fy, "months": months}


def _continuation(tb, n):
    """紧跟在报表后面、中间没有文字的表（报表跨页被拆开，例如只剩“TOTAL EQUITY”一行）：每行是“行名 + n 个数”或只有行名。"""
    rows = []
    for r in tb["rows"]:
        label, toks = row_numbers(r)
        nums = [v for v in (_value_token(t) for t in toks) if v is not None]
        if len(nums) == n + 1 and _NOTE_TOKEN.match(toks[0]):
            nums = nums[1:]
        if (nums and len(nums) != n) or (not label and not nums) or (toks and not nums):
            return None
        rows.append((label, nums))
    return rows or None


def analyse_document(body, currency):
    """一份 HTML → (文字页, 期间, 重述说明)。只取每种报表的第一张能读的表（摘要表通常带百分数，过不了表头核对）；
    报表跨页拆成几张表时接起来。重述说明：全文里提到 restated / reclassified 等的句子（跨报告比对时用）。"""
    found, seen = [], set()
    tables = html_tables(body)
    for i, tb in enumerate(tables):
        a = analyse_table(tb)
        if a and a["kind"] not in seen:
            j = i + 1
            while j < len(tables) and tables[j]["before"] == tb["before"]:
                more = _continuation(tables[j], len(a["cols"]))
                if not more:
                    break
                a["rows"] += more
                j += 1
            found.append(a)
            seen.add(a["kind"])
    pages, period = statement_pages(found, currency)
    text = re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", " ", body if isinstance(body, str) else body.decode("utf-8", "replace"))))
    notes = P.restatement_texts([text])
    if pages and notes:
        pages.append("\n".join(["Notes to the announcement"] + ["- " + x for x in notes]))     # “Notes to …”让上一张表在这里结束
    return pages, period


# ---------------------------------------------------------------- 找公告（cn_pdf 的来源接口）
def _filing_docs(http, cik, accn):
    folder = "https://www.sec.gov/Archives/edgar/data/%d/%s/" % (int(cik), accn.replace("-", ""))
    idx = http.json(folder + "index.json", ttl=None)
    items = (idx.get("directory") or {}).get("item") or []
    out = []
    for it in items:
        name = it.get("name", "")
        try:
            size = int(it.get("size") or 0)
        except ValueError:
            size = 0
        if name.lower().endswith((".htm", ".html")) and "index" not in name.lower() and size > 20000:
            out.append(folder + name)
    return out


def _analysis(http, url, currency):
    """下载并分析一份 HTML（分析结果也缓存，按 ANALYSIS_VERSION）。"""
    path = os.path.join(http.cache_dir, "analysis", P._sha(url + currency)[:24] + ".json") if http.cache_dir else None
    if path and os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            c = json.load(f)
        if c.get("v") == ANALYSIS_VERSION:
            return c["pages"], c["period"]
    body = http.get(url, suffix=".htm")
    pages, period = analyse_document(body.decode("utf-8", "replace"), currency)
    if path:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            json.dump({"v": ANALYSIS_VERSION, "url": url, "pages": pages, "period": period}, f, ensure_ascii=False)
    return pages, period


def doc_pages(http, doc):
    """cn_pdf.process_doc 用：这份公告的报表文字页。"""
    pages, _ = _analysis(http, doc["url"], doc["currency"])
    return pages


def discover(company, ctx, http, state, res):
    """2023 年以来的业绩公告：[{id, title, url, published, fiscal_year, months, kind, format, currency}]。"""
    cik = state.get("cik")
    if not cik:
        raise P.FetchError("还不知道 CIK（先要跑一次 SEC 身份核对）")
    subs = http.json("https://data.sec.gov/submissions/CIK%s.json" % str(cik).zfill(10), ttl=3 * 3600)
    r = subs.get("filings", {}).get("recent", {})
    cur = company.get("currency") or "USD"
    since = "%d-01-01" % P.FIRST_YEAR
    best = {}
    for i, form in enumerate(r.get("form") or []):
        if form not in ("6-K", "6-K/A") or r["filingDate"][i] < since:
            continue
        desc = "%s %s" % (r.get("primaryDocDescription", [""] * (i + 1))[i] or "", r["primaryDocument"][i] or "")
        if not RESULTS.search(desc) or NOT_RESULTS.search(desc):
            continue
        accn = r["accessionNumber"][i]
        for url in _filing_docs(http, cik, accn):
            pages, period = _analysis(http, url, cur)
            if not pages or not period:
                continue
            fy, months = period["fiscal_year"], period["months"]
            # 有些跨行表头只剩两个年份，用公告标题与文件名交叉检查单季。
            if months == 3 and re.search(r"(?:q[234](?:20\d\d|fy|\b)|(?:second|third|fourth) quarter)",
                                         desc + " " + url.rsplit("/", 1)[-1], re.I):
                continue
            if fy < P.FIRST_YEAR:
                continue
            d = {"id": "%d-%s" % (fy, P.SPAN_ID[months]), "title": H.unescape(desc.strip()) or url.rsplit("/", 1)[-1],
                 "url": url, "published": r["filingDate"][i], "fiscal_year": fy, "months": months, "kind": "report",
                 "format": "html", "currency": cur, "_n": len(pages)}
            old = best.get(d["id"])
            if old is None or (d["_n"], d["published"]) > (old["_n"], old["published"]):
                best[d["id"]] = d
    return sorted(best.values(), key=lambda d: (d["published"], d["id"]))


def update(company, ctx):
    return P.run_update(company, ctx, _this())


def _this():
    import sys
    return sys.modules[__name__]
