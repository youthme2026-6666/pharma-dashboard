"""公司页内容清单（page/contents.json）：读清单、对照页面模板、生成人看的 docs/page-contents.md。

清单回答四件事：每一项内容放在哪个板块、哪个模块（同一个量、同一粒度只有一个主位置，能看出同一趋势的也算），用哪些数据字段，
用什么形式展示，在什么公司出现。往公司页加内容之前先查清单；已有就不再往前台加，新内容先登记。
agent/tests/test_page_contents.py 核对模板和清单：没登记、登记了却不在页面上、重复、按产品拆的放错板块、下钻表默认显示别处已有的走势、
控件里带数，又没登记在 debts（还欠的）里的，测试就不过；debts 只能减少。master/check_site.py 发布前逐家核对出现条件。

重新生成人看的版本并列出问题：python3 -m agent.core.page_contents
"""
import json
import os
import re
import sys
from collections import OrderedDict
from html.parser import HTMLParser

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
PATH = os.path.join(ROOT, "page", "contents.json")
TEMPLATE = os.path.join(ROOT, "page", "index.html")
SNIPPETS = (os.path.join(ROOT, "agent", "core", "pagedata.py"),)   # 替换进页面的 HTML 片段里也有 data-draw
DOC = os.path.join(ROOT, "docs", "page-contents.md")
BLOCK_TAGS = ("header", "section", "article", "details")
VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "track", "wbr"}
EXEMPT_ROLES = ("control", "note")          # 控件、说明不参加“同一个量只出现一次”的核对


def load(path=PATH):
    with open(path, encoding="utf-8") as f:
        return json.load(f, object_pairs_hook=OrderedDict)


def token(draw, k=None):
    return draw + ("." + k if k else "")


class _Scan(HTMLParser):
    """模板里的块（不在别的块里、带 id 的 header/section/article/details）和每个块里的 data-draw、data-co。

    板块容器 <section class="ly-section" id="sec-…"> 不算块：里面的块照常认，并记下每个块放在哪个板块（placed）、
    板块标题 <h2 class="ly-section-title"> 的文字（titles）。"""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.stack, self.blocks, self.draws, self.cos = [], [], [], []
        self.sections, self.placed, self.titles, self._title = [], {}, {}, None

    def _block(self):
        return next((b for _, b, _ in reversed(self.stack) if b), None)

    def _section(self):
        return next((x for _, _, x in reversed(self.stack) if x), None)

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        outer = self._block()
        cls = (a.get("class") or "").split()
        sec = a.get("id") if tag == "section" and "ly-section" in cls and a.get("id") and outer is None else None
        if sec:
            self.sections.append(sec)
        if tag == "h2" and "ly-section-title" in cls and self._section():
            self._title = [self._section(), ""]
        bid = a.get("id") if not sec and tag in BLOCK_TAGS and a.get("id") and outer is None else None
        if bid:
            self.blocks.append((bid, a.get("data-co")))
            self.placed[bid] = self._section()
        here = bid or outer
        if "data-draw" in a:
            self.draws.append((here, token(a["data-draw"], a.get("data-k"))))
        if "data-co" in a and not bid:
            self.cos.append((here, a["data-co"]))
        if tag not in VOID:
            self.stack.append((tag, bid, sec))

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if tag not in VOID:
            self.stack.pop()

    def handle_data(self, data):
        if self._title:
            self._title[1] += data

    def handle_endtag(self, tag):
        if tag == "h2" and self._title:
            self.titles[self._title[0]] = " ".join(self._title[1].split())
            self._title = None
        for i in range(len(self.stack) - 1, -1, -1):
            if self.stack[i][0] == tag:
                del self.stack[i:]
                break


def scan(html):
    s = _Scan()
    s.feed(html)
    return s


def snippet_tokens(paths=SNIPPETS):
    """Python 里拼进页面的 HTML 片段（例如没有营收时换上的研发投入卡）里出现的 data-draw。"""
    out = set()
    for p in paths:
        with open(p, encoding="utf-8") as f:
            text = f.read()
        for tag in re.findall(r'<[a-zA-Z][^<>]*\bdata-draw="[^"]+"[^<>]*>', text):
            d = re.search(r'data-draw="([^"]+)"', tag).group(1)
            k = re.search(r'data-k="([^"]+)"', tag)
            out.add(token(d, k.group(1) if k else None))
    return out


def items(reg):
    for card in reg["cards"]:
        for it in card["items"]:
            yield card, it


def _claims(it, tok):
    for d in it.get("draws", []):
        if d == tok or (d.endswith(".*") and tok.startswith(d[:-1])):
            return True
    return False


PRODUCT_WORD = "产品"                       # 粒度里带“产品”的（当期×产品、逐期×产品）只能放在「产品」板块
OWNED_OFFERS = {"产品": "products", "营收分组": "revenue"}   # 下钻表的选项里不能有的组：它们在这些板块里有主位置
CONDITION_DEBT = "条件未实现"               # 这一类问题要看每家公司的页面，由 master/check_site.py 发布前核对


def views(it):
    """这一项作为主位置展示的（量，粒度）：主体、核心指标卡的小折线（逐期）、“顺带显示”的。"""
    out = [(it["measure"], g) for g in it.get("grain", [])]
    spark = any(d.startswith("spark.") for d in it.get("draws", []))
    if spark and not it.get("trend_of") and (it["measure"], "逐期") not in out:
        out.append((it["measure"], "逐期"))
    out += [tuple(v) for v in it.get("also", [])]
    return out


def debt_key(rule, item_ids, on):
    return "%s|%s|%s" % (rule, "+".join(sorted(item_ids)), on)


def _violations(reg, s):
    """按清单规则找出的问题：[(规则, 涉及的项, 在哪, 说明)]。已经登记在 debts 里的由 problems() 放过。"""
    out = []
    cards = OrderedDict((c["id"], c) for c in reg["cards"])
    by_id = {it["id"]: (c, it) for c, it in items(reg)}
    order = [x["id"] for x in reg.get("sections", [])]
    # 板块顺序：按模板里的顺序，各板块要连成一段，并按 sections 的先后排
    seq = [cards[b]["section"] for b, _ in s.blocks if b in cards and cards[b].get("section")]
    runs = [x for i, x in enumerate(seq) if i == 0 or seq[i - 1] != x]          # 连成段之后的板块顺序
    rank = lambda xs: [order.index(x) if x in order else len(order) for x in xs]
    if len(set(runs)) != len(runs) or rank(runs) != sorted(rank(runs)):
        # 找出挪开它其余就顺了的那个板块；找不到就报第一处颠倒
        bad = next((x for x in runs if rank([y for y in runs if y != x]) == sorted(rank([y for y in runs if y != x]))
                    and runs.count(x) == 1 and len(set(runs) - {x}) == len([y for y in runs if y != x])), None)
        if bad is None:
            bad = next(runs[i + 1] for i in range(len(runs) - 1) if rank(runs[i:i + 2]) != sorted(rank(runs[i:i + 2])))
        ids = [b for b, _ in s.blocks if b in cards and cards[b].get("section") == bad]
        out.append(("板块顺序", ids, bad, "「%s」板块的模块（%s）不在该在的位置：页面顺序要按 %s" % (
            next((x["name"] for x in reg["sections"] if x["id"] == bad), bad), "、".join(ids),
            " → ".join(x["name"] for x in reg["sections"]))))
    # 同一个量、同一粒度只有一个主位置
    home = {}
    for card, it in items(reg):
        if it["role"] != "primary":
            continue
        for v in views(it):
            other = home.get(v)
            if other and other != it["id"]:
                out.append(("重复", [other, it["id"]], "%s · %s" % v,
                            "“%s · %s”已经在 %s，%s 又画了一遍：已有的不再往前台加，去掉其一" % (v[0], v[1], other, it["id"])))
            home.setdefault(v, it["id"])
    trend_measures = {m: owner for (m, g), owner in home.items() if g == "逐期"}
    for card, it in items(reg):
        role = it["role"]
        # 按产品拆的只放在「产品」板块
        if role in ("primary", "source"):
            for g in it.get("grain", []):
                if PRODUCT_WORD in g and card.get("section") != "products":
                    out.append(("板块", [it["id"]], g, "%s 按产品拆（%s），只能放在「产品」板块" % (it["id"], g)))
        # 下钻表：默认科目、快捷按钮不能是别处已有走势的量；选项不放别的板块的内容
        if role == "source":
            dup = sorted({m for m in [it.get("default")] + it.get("shortcuts", []) if m and m in trend_measures})
            if dup:
                out.append(("下钻默认", [it["id"]], "、".join(dup), "%s 默认或快捷显示 %s：这些量的走势已经在 %s" % (
                    it["id"], "、".join(dup), "、".join(sorted({trend_measures[m] for m in dup})))))
            bad = sorted(g for g in it.get("offers", []) if g in OWNED_OFFERS and OWNED_OFFERS[g] != card.get("section"))
            if bad:
                out.append(("下钻选项", [it["id"]], "、".join(bad), "%s 的选项里有 %s：它们在别的板块有主位置" % (it["id"], "、".join(bad))))
        # 控件不含数据
        if role == "control" and it.get("shows"):
            v = " / ".join("%s · %s" % tuple(x) for x in it["shows"])
            out.append(("控件带数", [it["id"]], v, "控件 %s 里显示了数（%s）" % (it["id"], v)))
    return out


def problems(reg, html, extra_tokens=()):
    """清单与页面模板对不上、或违反清单规则又没登记在 debts 的地方，一条一句话；空列表表示一致。"""
    out = []
    roles, forms, conds = reg["roles"], reg["forms"], reg["conditions"]
    s = scan(html)
    cards = OrderedDict((c["id"], c) for c in reg["cards"])
    sections = {x["id"] for x in reg.get("sections", [])}
    by_id = {}
    for card, it in items(reg):
        if it["id"] in by_id:
            out.append("清单里有两项都叫 %s" % it["id"])
        by_id[it["id"]] = (card, it)
        for key in ("name", "role", "form"):
            if not it.get(key):
                out.append("%s 缺少 %s" % (it["id"], key))
        if it.get("role") not in roles:
            out.append("%s 的角色 %r 不在 roles 里" % (it["id"], it.get("role")))
        if it.get("form") not in forms:
            out.append("%s 的形式 %r 不在 forms 里" % (it["id"], it.get("form")))
        if it.get("when", "总有") not in conds:
            out.append("%s 的出现条件 %r 不在 conditions 里" % (it["id"], it.get("when")))
        if it.get("role") not in EXEMPT_ROLES and not (it.get("measure") and it.get("grain")):
            out.append("%s 要写明量（measure）和粒度（grain）" % it["id"])
    for c in reg["cards"]:
        if c.get("when", "总有") not in conds:
            out.append("模块 %s 的出现条件 %r 不在 conditions 里" % (c["id"], c.get("when")))
        if c.get("module") and c.get("section") not in sections:
            out.append("模块 %s 要写明属于哪个板块（section：%s）" % (c["id"], "、".join(sorted(sections))))
        if not c.get("module") and c.get("section"):
            out.append("%s 不是模块，不属于任何板块" % c["id"])

    # 1. 模块：顺序、id、模块自己的 data-co 和清单一致
    tpl = [b for b, _ in s.blocks]
    if tpl != list(cards):
        out.append("模块顺序和模板不一致：模板 %s，清单 %s" % (" ".join(tpl), " ".join(cards)))
    for bid, co in s.blocks:
        if bid in cards and (cards[bid].get("co") or None) != co:
            out.append("模块 %s 的 data-co：模板是 %r，清单是 %r" % (bid, co, cards[bid].get("co")))

    # 1b. 板块：模板里的板块容器（<section class="ly-section" id="sec-…">）和清单的 sections 一一对应、标题一致，
    #     每个模块放在清单写的板块里，不是模块的（页头、期间、核心指标、说明）放在板块外
    want = ["sec-" + x["id"] for x in reg.get("sections", [])]
    if s.sections != want:
        out.append("模板里的板块和清单不一致：模板 %s，清单 %s" % (" ".join(s.sections) or "（没有）", " ".join(want)))
    for x in reg.get("sections", []):
        got = s.titles.get("sec-" + x["id"])
        if got is not None and got != "%s %s" % (x["name"], x.get("en", "")):
            out.append("板块 sec-%s 的标题：模板是“%s”，清单是“%s %s”" % (x["id"], got, x["name"], x.get("en", "")))
    for bid, _ in s.blocks:
        if bid not in cards:
            continue
        got, need = s.placed.get(bid), ("sec-" + cards[bid]["section"]) if cards[bid].get("section") else None
        if got != need:
            out.append("模块 %s 在模板里放在 %s，清单写的是 %s" % (bid, got or "板块外", need or "板块外"))

    # 2. 模块里的每个 data-co 都要登记；登记了的要在模板里
    seen_co = {}
    for bid, key in s.cos:
        seen_co.setdefault(bid, []).append(key)
    for bid, c in cards.items():
        listed = set(c.get("co_keys", {}))
        found = set(seen_co.get(bid, []))
        for k in sorted(found - listed):
            out.append("模块 %s 里的 data-co=%s 没有登记（写进 co_keys，说明它是什么）" % (bid, k))
        for k in sorted(listed - found):
            out.append("清单里模块 %s 的 co_keys 有 %s，模板里没有" % (bid, k))
    for bid in seen_co:
        if bid not in cards:
            out.append("模板里有不在任何模块里的 data-co：%s" % " ".join(seen_co[bid]))
    for card, it in items(reg):
        if it.get("co") and it["co"] not in card.get("co_keys", {}) and it["co"] != card.get("co"):
            out.append("%s 的 co=%s 不是模块 %s 里登记的 data-co" % (it["id"], it["co"], card["id"]))

    # 3. 每个 data-draw 都由所在模块里恰好一项登记；登记了的都要在页面上
    present = set()
    for bid, tok in s.draws:
        owners = [it["id"] for it in (cards[bid]["items"] if bid in cards else []) if _claims(it, tok)]
        if not owners:
            out.append("模块 %s 里的 data-draw=%s 没有登记：先查清单，已有的内容只能链接过去，新内容在 page/contents.json 登记" % (bid, tok))
        elif len(owners) > 1:
            out.append("data-draw=%s 被 %s 重复登记" % (tok, "、".join(owners)))
        present.add((bid, tok))
    for tok in extra_tokens:
        if not any(_claims(it, tok) for _, it in items(reg)):
            out.append("脚本拼进页面的 data-draw=%s 没有登记" % tok)
    for card, it in items(reg):
        for d in it.get("draws", []):
            hit = any(b == card["id"] and (t == d or (d.endswith(".*") and t.startswith(d[:-1]))) for b, t in present)
            if not hit and d not in extra_tokens:
                out.append("清单里 %s 登记了 %s，模块 %s 里没有" % (it["id"], d, card["id"]))

    # 4. 同一个元素出现在两个模块（控件、说明除外）
    where = {}
    for bid, tok in s.draws:
        where.setdefault(tok, set()).add(bid)
    for tok, bids in sorted(where.items()):
        if len(bids) > 1:
            owners = [it for _, it in items(reg) if _claims(it, tok)]
            if any(it["role"] not in EXEMPT_ROLES for it in owners):
                out.append("data-draw=%s 同时出现在 %s：同一个内容只放一处，别处写“见某某模块”" % (tok, "、".join(sorted(bids))))

    # 5. 摘要、详情、引用、小折线要写明复述的是哪一项，而且量一致
    if sum(1 for _, it in items(reg) if it["role"] == "summary") > 1:
        out.append("摘要最多一条：页头只留一句话，其余的数放在各自的主位置")
    for card, it in items(reg):
        if it["role"] in ("summary", "detail"):
            ref = it.get("of")
            if ref not in by_id:
                out.append("%s 是%s，要用 of 写明复述的是哪一项" % (it["id"], roles[it["role"]]["zh"]))
            elif by_id[ref][1]["measure"] != it["measure"]:
                out.append("%s 复述 %s，两者的量不一致" % (it["id"], ref))
        if it.get("trend_of"):
            ref = by_id.get(it["trend_of"])
            if not ref or (it["measure"], "逐期") not in views(ref[1]):
                out.append("%s 的小折线写的是 %s 的走势，那一项没有“%s · 逐期”" % (it["id"], it["trend_of"], it["measure"]))
        for r in it.get("refs", []):
            ref = by_id.get(r.get("of"))
            if not ref or ref[1]["role"] != "primary" or tuple(r["view"]) not in views(ref[1]):
                out.append("%s 引用的“%s”要指向它的主位置（of），%s 不是" % (it["id"], " · ".join(r["view"]), r.get("of")))

    # 6. 清单规则：重复、板块、下钻、控件。已登记在 debts 的放过，清掉了的要从 debts 删掉
    owed = {debt_key(d["rule"], d["items"], d["on"]) for d in reg.get("debts", [])}
    found = set()
    for rule, ids, on, msg in _violations(reg, s):
        key = debt_key(rule, ids, on)
        found.add(key)
        if key not in owed:
            out.append(msg)
    for d in reg.get("debts", []):
        for x in d["items"]:
            if x not in by_id and x not in cards:
                out.append("debts 里的 %s 不在清单里" % x)
        if not d.get("fix"):
            out.append("debts 里的 %s 要写明打算怎么清掉（fix）" % debt_key(d["rule"], d["items"], d["on"]))
        if d["rule"] == CONDITION_DEBT:
            unit = by_id.get(d["items"][0], (None, cards.get(d["items"][0])))[1]
            if not unit or unit.get("when") != d["on"]:
                out.append("debts 里的 %s：这一项的出现条件不是“%s”" % (d["items"][0], d["on"]))
            continue
        if debt_key(d["rule"], d["items"], d["on"]) not in found:
            out.append("debts 里的“%s：%s（%s）”已经清掉了，从清单里删掉这条" % (d["rule"], "、".join(d["items"]), d["on"]))
    return out


# ---------- 每家公司满足哪些出现条件（页面生成时写进 <meta name="ly-conditions">，发布前逐家核对） ----------

PHARMA = {"big_pharma_us", "big_pharma_eu", "biotech_us", "china_innovative", "gene_rare", "rna", "cell_therapy"}


def _net_debt(f):
    from .funds import has_net_debt
    return has_net_debt(f)


def conditions_for(co, flags, fund_rows, source_key=None):
    """这家公司满足的出现条件（page/contents.json 的 conditions）。

    co：companies/registry.json 里的一项；flags：pagedata.company_page 的 flags（has_revenue、has_products、has_mix、has_prv、
    mode、has_iprd）；fund_rows：funds.page_rows 的结果；source_key：pagedata._source_key 的结果（礼来传 None）。"""
    f = (fund_rows.get("funding") or [None])[0] if fund_rows else None
    cats = set(co.get("categories") or [])
    src = source_key or co.get("source")
    have = {
        "总有": True,
        "有营收": flags.get("has_revenue"), "有收入构成": flags.get("has_mix"), "有价量拆分": flags.get("has_prv"),
        "有产品收入": flags.get("has_products"), "产品超过两项": flags.get("product_tree", flags.get("has_products")),
        "有现金流量表": bool(fund_rows and fund_rows.get("cash_flow")), "有资金数据": bool(f),
        "有市值": bool(f and f.get("mcap") is not None),
        "非自给": bool(f and not f.get("self_funded")), "自给": bool(f and f.get("self_funded")),
        "有净负债": _net_debt(f),
        "有外购在研": flags.get("has_iprd"),
        "季度报告": flags.get("mode") == "q", "半年报告": flags.get("mode") == "h",
        "美股季报": src in ("sec", "lilly_deep"), "外国发行人": src in ("sec_foreign", "sec_foreign_us", "sec_release"),
        "港股": co.get("source") == "hkex", "A股": co.get("source") == "cninfo",
        "药企": bool(cats & PHARMA), "器械": "devices" in cats, "CRO与工具": "supply_chain" in cats, "计算": "computing" in cats,
    }
    return [k for k, v in have.items() if v]


def units_with_conditions(reg):
    """有出现条件的模块和项：[(id, 条件, 所在模块, data-draw 列表, data-co 或 None, 是否模块)]。"""
    out = []
    for c in reg["cards"]:
        if c.get("when", "总有") != "总有":
            out.append((c["id"], c["when"], c["id"], [], None, True))
    for c, it in items(reg):
        if it.get("when", "总有") != "总有" and c.get("when", "总有") != it["when"]:
            out.append((it["id"], it["when"], c["id"], [d for d in it.get("draws", []) if not d.endswith(".*")], it.get("co"), False))
    return out


def page_condition_problems(reg, doc, conds):
    """一家公司的页面：不满足出现条件的模块和项不能出现。返回 (问题, 命中的“条件未实现”债务 key)。"""
    s = scan(doc)
    blocks = {b for b, _ in s.blocks}
    draws_at, cos_at = set(s.draws), set(s.cos)
    owed = {d["items"][0]: debt_key(d["rule"], d["items"], d["on"]) for d in reg.get("debts", []) if d["rule"] == CONDITION_DEBT}
    out, hit = [], set()
    for uid, cond, card, draws, co, is_card in units_with_conditions(reg):
        if cond in conds:
            continue
        there = (uid in blocks) if is_card else (any((card, d) in draws_at for d in draws) or (card, co) in cos_at)
        if not there:
            continue
        if uid in owed:
            hit.add(owed[uid])
        else:
            out.append("%s 只该在“%s”的公司出现" % (uid, cond))
    return out, hit


def check():
    with open(TEMPLATE, encoding="utf-8") as f:
        html = f.read()
    return problems(load(), html, snippet_tokens())


# ---------- 人看的版本 ----------

def _cell(x):
    return str(x).replace("|", "\\|").replace("\n", " ")


def render(reg):
    roles, forms, conds = reg["roles"], reg["forms"], reg["conditions"]
    by_id = {it["id"]: (c, it) for c, it in items(reg)}
    sec_name = {x["id"]: x["name"] for x in reg.get("sections", [])}
    L = ["# 公司页内容清单", "",
         "> 由 `page/contents.json` 生成，不要手改；改清单后运行 `python3 -m agent.core.page_contents`。", "",
         reg["about"], "", "## 加内容之前", ""]
    L += ["%d. %s" % (i + 1, step) for i, step in enumerate(reg["before_adding"])]
    L += ["", "## 板块（按页面顺序）", "", "| 板块 | 模块 | 放什么 |", "|---|---|---|"]
    for x in reg.get("sections", []):
        mods = "、".join(c["name"] for c in reg["cards"] if c.get("section") == x["id"]) or "—"
        L.append("| %s %s | %s | %s |" % (x["name"], x.get("en", ""), mods, _cell(x.get("about", ""))))
    L += ["", "## 角色", "", "| 角色 | 规则 |", "|---|---|"]
    L += ["| %s | %s |" % (v["zh"], _cell(v["rule"])) for v in roles.values()]
    L += ["", "## 展现形式", "", "| 形式 | 规则 |", "|---|---|"]
    L += ["| %s | %s |" % (v["zh"], _cell(v["rule"])) for v in forms.values()]
    L += ["", "## 数字格式", "", "| 什么数 | 怎么写 |", "|---|---|"]
    L += ["| %s | %s |" % (k, _cell(v)) for k, v in reg.get("formats", {}).items()]
    L += ["", "## 出现条件", "", "| 条件 | 判断 |", "|---|---|"]
    L += ["| %s | %s |" % (k, _cell(v)) for k, v in conds.items()]
    L += ["", "## 模块一览（按页面顺序）", "", "| 模块 | 板块 | 出现条件 | 主位置的内容 |", "|---|---|---|---|"]
    for c in reg["cards"]:
        main = "、".join(it["name"] for it in c["items"] if it["role"] == "primary") or "—"
        L.append("| %s %s | %s | %s | %s |" % (c["name"], c.get("en", ""), sec_name.get(c.get("section"), "—"), c.get("when", "总有"), _cell(main)))
    L += ["", "## 量的索引（找某个数在哪，按页面顺序）", "", "| 量 | 粒度 | 主位置 | 别处 |", "|---|---|---|---|"]
    index = OrderedDict()
    for c, it in items(reg):
        if it["role"] in EXEMPT_ROLES:
            for m, g in it.get("shows", []):
                index.setdefault((m, g), []).append((c, it, "控件里带的数"))
            continue
        if it["role"] == "primary":
            for m, g in [v for v in views(it) if list(v) not in it.get("also", [])]:
                index.setdefault((m, g), []).append((c, it, roles[it["role"]]["zh"]))
        else:
            for m, g in [(it["measure"], g) for g in it.get("grain", [])]:
                index.setdefault((m, g), []).append((c, it, roles[it["role"]]["zh"]))
        if it.get("trend_of"):
            index.setdefault((it["measure"], "逐期"), []).append((c, it, "小折线"))
        for m, g in it.get("also", []):
            index.setdefault((m, g), []).append((c, it, "顺带显示"))
        for r in it.get("refs", []):
            index.setdefault(tuple(r["view"]), []).append((c, it, "引用"))
    for (m, g), hits in index.items():
        prim = [h for h in hits if h[2] == roles["primary"]["zh"]]
        rest = [h for h in hits if h not in prim[:1]]
        fmt = lambda h: "%s · %s（%s）" % (h[0]["name"], h[1]["name"], h[2])
        L.append("| %s | %s | %s | %s |" % (m, g, fmt(prim[0]) if prim else "—", "；".join(fmt(h) for h in rest) or ""))
    L += ["", "## 还欠的（现有页面违反规则、按计划清掉的；只能减少）", ""]
    if reg.get("debts"):
        L += ["| 规则 | 涉及 | 在哪 | 怎么清 |", "|---|---|---|---|"]
        for d in reg["debts"]:
            names = "、".join((by_id[x][1]["name"] if x in by_id else next((c["name"] for c in reg["cards"] if c["id"] == x), x)) for x in d["items"])
            L.append("| %s | %s | %s | %s |" % (d["rule"], _cell(names), _cell(d["on"]), _cell(d["fix"])))
    else:
        L.append("没有。")
    for c in reg["cards"]:
        L += ["", "## %s %s" % (c["name"], c.get("en", "")), "",
              "页面位置 `#%s` · 板块：%s · 出现条件：%s%s" % (c["id"], sec_name.get(c.get("section"), "—"), c.get("when", "总有"),
                                                     "（`data-co=\"%s\"`）" % c["co"] if c.get("co") else ""), ""]
        if c.get("purpose"):
            L += [c["purpose"], ""]
        L += ["| 内容 | 角色 | 量 · 粒度 | 形式 | 单位 | 数据字段 | 页面元素 | 出现条件 |", "|---|---|---|---|---|---|---|---|"]
        for it in c["items"]:
            mg = "—" if it["role"] in EXEMPT_ROLES else "%s · %s" % (it["measure"], "、".join(it["grain"]))
            if it.get("of"):
                mg += "（复述 %s）" % by_id[it["of"]][1]["name"]
            if it.get("trend_of"):
                mg += "（小折线复述 %s 的走势）" % by_id[it["trend_of"]][1]["name"]
            for r in it.get("refs", []):
                mg += "（引用 %s 的%s）" % (by_id[r["of"]][1]["name"], r["view"][0])
            extra = []
            if it.get("default"):
                extra.append("默认 " + it["default"])
            if it.get("shortcuts"):
                extra.append("快捷按钮 " + "、".join(it["shortcuts"]))
            if it.get("offers"):
                extra.append("选项 " + "、".join(it["offers"]))
            name = it["name"] + ("：" + it["note"] if it.get("note") else "") + ("（%s）" % "；".join(extra) if extra else "")
            draws = " ".join("`%s`" % d for d in it.get("draws", [])) or "—"
            if it.get("co"):
                draws += " `data-co=%s`" % it["co"]
            L.append("| %s | %s | %s | %s | %s | %s | %s | %s |" % (
                _cell(name), roles[it["role"]]["zh"], _cell(mg), forms[it["form"]]["zh"], it.get("unit", "—"),
                _cell("、".join(it.get("data", [])) or "—"), draws, it.get("when", "总有")))
        if c.get("co_keys"):
            L += ["", "可替换的文字（`data-co`）：" + "；".join("`%s` %s" % (k, v) for k, v in c["co_keys"].items())]
    return "\n".join(L) + "\n"


def main(argv=None):
    reg = load()
    text = render(reg)
    os.makedirs(os.path.dirname(DOC), exist_ok=True)
    with open(DOC, "w", encoding="utf-8") as f:
        f.write(text)
    issues = check()
    print("已生成 %s" % os.path.relpath(DOC, ROOT))
    for p in issues:
        print("· " + p)
    print("清单与页面一致。" if not issues else "共 %d 处对不上。" % len(issues))
    return 1 if issues else 0


if __name__ == "__main__":
    sys.exit(main())
