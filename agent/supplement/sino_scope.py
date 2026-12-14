"""中国生物制药 2022H2。上半年未重列终止经营，必须减自原版年报的同口径合并数。"""
from decimal import Decimal

HK = "https://www1.hkexnews.hk/listedco/listconews/sehk/"
ANNUAL = HK + "2023/0428/2023042803397.pdf"
INTERIM = HK + "2023/0926/2023092600529.pdf（上年同期比较数）"
RESTATED = HK + "2024/0429/2024042901184.pdf（上年同期比较数）"
ORIGINAL = RESTATED + " − " + INTERIM
SOURCE = ANNUAL + "（原年报第 67 页，含终止经营） − " + INTERIM
# 人民币千元。销售及分销成本加行政开支。重列数保留于 FY，不覆盖。
FIELDS = ("revenue", "cost_of_sales", "gross_profit", "rnd", "sga", "pretax_income",
          "income_tax", "net_income", "net_income_parent")
FULL = (28780412, 5795510, 22984902, 4253154, 10359310 + 2204697, 5778604, 775986, 5002618, 2543570)
FIRST = (15193738, 2959599, 12234139, 2048604, 6933904, 3754612, 571391, 3183221, 1921037)
RECAST = (26026164, 4487616, 21538548, 4164498, 11708780, 5214869, 696716, 5002618, 2543570)


def _matches(row, amounts):
    return all((row.get(k) in ("", None) if v is None else
                row.get(k) not in ("", None) and Decimal(str(row[k])) * 1000 == v)
               for k, v in zip(FIELDS, amounts))


def complete(rows):
    data = {r["fiscal_period"]: r for r in rows if str(r["fiscal_year"]) == "2022"}
    r = data.get("H2")
    if not r or r["source"] not in (ORIGINAL, SOURCE):
        return
    half, fy = data.get("H1", {}), data.get("FY", {})
    if (half.get("source") != INTERIM or fy.get("source") != RESTATED
            or not _matches(half, FIRST) or not _matches(fy, RECAST)
            or fy.get("after_tax_items") in ("", None) or Decimal(str(fy["after_tax_items"])) != Decimal("484.465")
            or any(x.get("currency") != "CNY" or x.get("unit") != "millions" for x in (half, fy, r))
            or half["period_start"] != fy["period_start"] or half["period_end"] != "2022-06-30"
            or fy["period_end"] != "2022-12-31" or r["period_start"] != "2022-07-01"
            or r["period_end"] != fy["period_end"] or int(r["months"]) != 6
            or r["basis"] != "derived" or r.get("after_tax_items") not in ("", None)):
        raise ValueError("中国生物制药 2022 年原表和重述比较列无法确认")
    h2 = tuple(a - b for a, b in zip(FULL, FIRST))
    old = tuple(None if k == "income_tax" else a - b for k, a, b in zip(FIELDS, RECAST, FIRST))
    if not (_matches(r, old) or _matches(r, h2)):
        raise ValueError("中国生物制药 2022H2 已有金额与归档列不符")
    for sequence in (FULL, FIRST, h2):
        rev, cost, gross, _, _, pretax, tax, net, _ = sequence
        if rev - cost != gross or pretax - tax != net:
            raise ValueError("中国生物制药 2022 年毛利或税后利润核对失败")
    r.update({key: value / 1000 for key, value in zip(FIELDS, h2)}, source=SOURCE)
