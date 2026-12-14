"""公司页内容清单（page/contents.json）：读清单、对照页面模板、生成人看的 docs/page-contents.md。

清单回答三件事：每一项内容放在哪个模块（同一个量、同一粒度只有一个主位置），用哪些数据字段，用什么形式展示。
往公司页加内容之前先查清单；新内容先登记。agent/tests/test_page_contents.py 核对模板和清单是否一致，
不一致（没登记、登记了却不在页面上、同一个量同一粒度出现两次又没写明理由）测试就不过。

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
    """模板里的块（不在别的块里、带 id 的 header/section/article/details）和每个块里的 data-draw、data-co。"""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.stack, self.blocks, self.draws, self.cos = [], [], [], []

    def _block(self):
        return next((b for _, b in reversed(self.stack) if b), None)

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        outer = self._block()
        bid = a.get("id") if tag in BLOCK_TAGS and a.get("id") and outer is None else None
        if bid:
            self.blocks.append((bid, a.get("data-co")))
        here = bid or outer
        if "data-draw" in a:
            self.draws.append((here, token(a["data-draw"], a.get("data-k"))))
        if "data-co" in a and not bid:
            self.cos.append((here, a["data-co"]))
        if tag not in VOID:
            self.stack.append((tag, bid))

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if tag not in VOID:
            self.stack.pop()

    def handle_endtag(self, tag):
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


def views(it):
    """这一项展示的（量，粒度）：主体加上“顺带显示”的。"""
    out = [(it["measure"], g) for g in it.get("grain", [])]
    out += [(m, g) for m, g in it.get("also", [])]
    return out


def problems(reg, html, extra_tokens=()):
    """清单与页面模板对不上的地方，一条一句话；空列表表示一致。"""
    out = []
    roles, forms, conds = reg["roles"], reg["forms"], reg["conditions"]
    s = scan(html)
    cards = OrderedDict((c["id"], c) for c in reg["cards"])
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

    # 1. 模块：顺序、id、模块自己的 data-co 和清单一致
    tpl = [b for b, _ in s.blocks]
    if tpl != list(cards):
        out.append("模块顺序和模板不一致：模板 %s，清单 %s" % (" ".join(tpl), " ".join(cards)))
    for bid, co in s.blocks:
        if bid in cards and (cards[bid].get("co") or None) != co:
            out.append("模块 %s 的 data-co：模板是 %r，清单是 %r" % (bid, co, cards[bid].get("co")))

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

    # 5. 同一个量、同一粒度只有一个主位置；摘要、详情要写明复述的是哪一项
    declared = set()
    for ov in reg.get("overlaps", []):
        a, b = ov["items"]
        for x in (a, b):
            if x not in by_id:
                out.append("重叠登记里的 %s 不在清单里" % x)
        if not ov.get("why") or ov.get("status") not in ("保留", "待定"):
            out.append("重叠 %s / %s 要写理由（why）和状态（保留 / 待定）" % (a, b))
        declared.add(frozenset((a, b)))
    home, hit = {}, set()
    if sum(1 for _, it in items(reg) if it["role"] == "summary") > 1:
        out.append("摘要最多一条：页头只留一句话，其余的数放在各自的主位置")
    for card, it in items(reg):
        if it["role"] in ("summary", "detail"):
            ref = it.get("of")
            if ref not in by_id:
                out.append("%s 是%s，要用 of 写明复述的是哪一项" % (it["id"], roles[it["role"]]["zh"]))
            elif by_id[ref][1]["measure"] != it["measure"]:
                out.append("%s 复述 %s，两者的量不一致" % (it["id"], ref))
            continue
        if it["role"] != "primary":
            continue
        for v in views(it):
            other = home.get(v)
            if other and other != it["id"]:
                pair = frozenset((other, it["id"]))
                hit.add(pair)
                if pair not in declared:
                    out.append("“%s · %s”已经在 %s，%s 又画了一遍：去掉其一，或在 overlaps 写明为什么保留" % (v[0], v[1], other, it["id"]))
            home.setdefault(v, it["id"])
    for pair in declared - hit:
        out.append("overlaps 里的 %s 已经不重叠了，从清单里删掉这条" % " / ".join(sorted(pair)))
    return out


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
    L = ["# 公司页内容清单", "",
         "> 由 `page/contents.json` 生成，不要手改；改清单后运行 `python3 -m agent.core.page_contents`。", "",
         reg["about"], "", "## 加内容之前", ""]
    L += ["%d. %s" % (i + 1, step) for i, step in enumerate(reg["before_adding"])]
    L += ["", "## 角色", "", "| 角色 | 规则 |", "|---|---|"]
    L += ["| %s | %s |" % (v["zh"], _cell(v["rule"])) for v in roles.values()]
    L += ["", "## 展现形式", "", "| 形式 | 规则 |", "|---|---|"]
    L += ["| %s | %s |" % (v["zh"], _cell(v["rule"])) for v in forms.values()]
    L += ["", "## 数字格式", "", "| 什么数 | 怎么写 |", "|---|---|"]
    L += ["| %s | %s |" % (k, _cell(v)) for k, v in reg.get("formats", {}).items()]
    L += ["", "## 出现条件", "", "| 条件 | 判断 |", "|---|---|"]
    L += ["| %s | %s |" % (k, _cell(v)) for k, v in conds.items()]
    L += ["", "## 模块一览（按页面顺序）", "", "| 模块 | 出现条件 | 主位置的内容 |", "|---|---|---|"]
    for c in reg["cards"]:
        main = "、".join(it["name"] for it in c["items"] if it["role"] == "primary") or "—"
        L.append("| %s %s | %s | %s |" % (c["name"], c.get("en", ""), c.get("when", "总有"), _cell(main)))
    L += ["", "## 量的索引（找某个数在哪，按页面顺序）", "", "| 量 | 粒度 | 主位置 | 别处 |", "|---|---|---|---|"]
    index = OrderedDict()
    for c, it in items(reg):
        if it["role"] in EXEMPT_ROLES:
            continue
        for m, g in [(it["measure"], g) for g in it.get("grain", [])]:
            index.setdefault((m, g), []).append((c, it, roles[it["role"]]["zh"]))
        for m, g in it.get("also", []):
            index.setdefault((m, g), []).append((c, it, "顺带显示"))
    for (m, g), hits in index.items():
        prim = [h for h in hits if h[2] == roles["primary"]["zh"]]
        rest = [h for h in hits if h not in prim[:1]]
        fmt = lambda h: "%s · %s（%s）" % (h[0]["name"], h[1]["name"], h[2])
        L.append("| %s | %s | %s | %s |" % (m, g, fmt(prim[0]) if prim else "—", "；".join(fmt(h) for h in rest) or ""))
    L += ["", "## 已知重叠", ""]
    if reg.get("overlaps"):
        L += ["| 状态 | 两处 | 重叠在哪 | 理由 / 打算 |", "|---|---|---|---|"]
        for ov in reg["overlaps"]:
            a, b = (by_id[x] for x in ov["items"])
            L.append("| %s | %s · %s ↔ %s · %s | %s | %s |" % (
                ov["status"], a[0]["name"], a[1]["name"], b[0]["name"], b[1]["name"], _cell(ov.get("what", "")), _cell(ov["why"])))
    else:
        L.append("没有。")
    for c in reg["cards"]:
        L += ["", "## %s %s" % (c["name"], c.get("en", "")), "",
              "页面位置 `#%s` · 出现条件：%s%s" % (c["id"], c.get("when", "总有"), "（`data-co=\"%s\"`）" % c["co"] if c.get("co") else ""), ""]
        if c.get("purpose"):
            L += [c["purpose"], ""]
        L += ["| 内容 | 角色 | 量 · 粒度 | 形式 | 单位 | 数据字段 | 页面元素 | 出现条件 |", "|---|---|---|---|---|---|---|---|"]
        for it in c["items"]:
            mg = "—" if it["role"] in EXEMPT_ROLES else "%s · %s" % (it["measure"], "、".join(it["grain"]))
            if it.get("of"):
                mg += "（复述 %s）" % by_id[it["of"]][1]["name"]
            name = it["name"] + ("：" + it["note"] if it.get("note") else "")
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
