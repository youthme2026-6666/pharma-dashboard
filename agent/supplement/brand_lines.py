"""财报只写“产品净收入”、公司原文写明某一期全部来自一个品牌时，把这一期的行归到这个品牌。

只在读出时改（agent/core/product_sources.merge_segments），data/ 里的申报原名和金额不动。每一期都要有公司原文
（brand_lines.json）：
- 摘句里要有品牌名，以及这一期的金额（“$146.0 million”）；几笔金额（美国 + 其他地区）相加后
  与这一期的行相差不超过每笔半个最小单位（0.05 × 笔数）；
- 全年的行可以只写全年金额（“The full year 2025 net product revenue was $362.4 million”），但这一财年的四个季度
  必须都已归到这个品牌（逐季有原文，或申报本身就单列了这个品牌）。
对不上的期间不改，沿用申报原名（以后的申报重述了金额，也只是退回原名，不会把错的数挂到品牌上）。
没列出的期间（例如新药获批以后）一律不改：产品净收入可能不再只有一个品牌，要重新找原文。
"""
import json
import re
from functools import lru_cache
from pathlib import Path

_FILE = Path(__file__).with_name("brand_lines.json")


@lru_cache(None)
def entries():
    return json.loads(_FILE.read_text(encoding="utf-8"))


def _amount_quoted(amount, quote):
    return re.search(r"\$%s million" % re.escape("%.1f" % amount), quote) is not None


def _brand_quoted(brand, quote):
    return re.search(r"(?<![A-Za-z0-9])%s(?![A-Za-z0-9])" % re.escape(brand), quote, re.I) is not None


def _period(r):
    return "%s%s" % (r.get("fiscal_year"), r.get("fiscal_period"))


def _value(r):
    try:
        return float(r.get("value") or "")
    except ValueError:
        return None


def problems(cid, rows):
    """{期间: 原因}：列出的期间里哪些这次没有归到品牌（测试和发布检查用）。"""
    e = entries().get(cid)
    if not e:
        return {}
    done = {_period(r) for r in apply(cid, [dict(r) for r in rows])
            if r.get("axis") == "product" and r.get("member") == e["to_member"] and r.get("brand_source")}
    native = {_period(r) for r in rows if r.get("axis") == "product" and r.get("member") == e["to_member"]}
    return {p: "没有归到 %s" % e["brand"] for p in e["periods"] if p not in done and p not in native}


def apply(cid, rows):
    """就地改并返回 rows。"""
    e = entries().get(cid)
    if not e:
        return rows
    ok = {}
    for p, ev in e["periods"].items():
        quote, amounts = ev["quote"], ev["amounts"]
        if not (ev.get("url", "").startswith("https://") and ev.get("date") and amounts
                and all(_amount_quoted(a, quote) for a in amounts)):
            continue
        ok[p] = ev
    # 先改季度，再看全年（全年可以只写金额，四个季度要都已是这个品牌）
    brand_q = {_period(r) for r in rows if r.get("axis") == "product" and r.get("member") == e["to_member"]}
    for quarterly in (True, False):
        for r in rows:
            p = _period(r)
            if (r.get("axis") != "product" or r.get("member") != e["member"] or p not in ok
                    or p.endswith("FY") == quarterly):
                continue
            ev, v = ok[p], _value(r)
            if v is None or abs(sum(ev["amounts"]) - v) > 0.05 * len(ev["amounts"]) + 1e-9:
                continue
            if not _brand_quoted(e["brand"], ev["quote"]):
                year = str(r.get("fiscal_year"))
                if quarterly or not all(year + q in brand_q for q in ("Q1", "Q2", "Q3", "Q4")):
                    continue
            r.update(member=e["to_member"], name_en=e["brand"], name_zh="", group=e["group"],
                     brand_source="%s %s" % (ev["date"], ev["url"]))
            if quarterly:
                brand_q.add(p)
    return rows
