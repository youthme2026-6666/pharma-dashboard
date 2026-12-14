"""Dyne 2024。按 10-Q 同期比较列补充 Q1/Q2，并用首次申报复核 Q3 比较列冲突。"""
from decimal import Decimal


_SEC = "https://www.sec.gov/Archives/edgar/data/1818794/"
_LINK = {
    "Q1": _SEC + "000095017025066386/dyn-20250331.htm",
    "Q2": _SEC + "000095017025099161/dyn-20250630.htm",
    "Q3": _SEC + "000095017024124572/dyn-20240930.htm",
    "9M": _SEC + "000119312525266882/dyn-20250930.htm",
    "FY": _SEC + "000119312526084178/dyn-20251231.htm",
}
# 利润表，千美元。研发、管理费用、营业损益、营业外收支净额、净损益。
# Q3 首次申报与次年 10-Q 管理层讨论均列营业损失 105,659。
# 次年利润表 Q3 比较列单行误列 105,569，与同表营业费用合计、净亏损不符。
_STATEMENTS = {
    "Q1": (44539, 24618, -69157, 3508, -65649),
    "Q2": (62263, 9699, -71962, 6860, -65102),
    "H1": (106802, 34317, -141119, 10368, -130751),
    "Q3": (92800, 12859, -105659, 8534, -97125),
    "9M": (199601, 47177, -246778, 18902, -227876),
    "FY": (281406, 62480, -343886, 26468, -317418),
}
# 每股亏损（美元）、加权平均股数（股），基本与稀释合列。
_SHARES = {"Q1": (-0.81, 81043741), "Q2": (-0.70, 92507815), "Q3": (-0.96, 100882042), "FY": (-3.37, 94143565)}
_DATES = {"Q1": ("01-01", "03-31"), "Q2": ("04-01", "06-30"), "Q3": ("07-01", "09-30"),
          "Q4": ("10-01", "12-31"), "FY": ("01-01", "12-31")}
_LABEL = "；Dyne 2024 利润表核对"


def complete(rows):
    periods = {r["fiscal_period"]: r for r in rows if str(r["fiscal_year"]) == "2024"}
    if not _DATES.keys() <= periods.keys():
        return
    figures = dict(_STATEMENTS)
    figures["Q4"] = tuple(a - b for a, b in zip(figures["FY"], figures["9M"]))
    for p, (rnd, sga, op, other, net) in figures.items():
        if rnd + sga != -op or op + other != net:
            raise ValueError("Dyne 2024%s 费用、营业及净损益未对平" % p)
    # 原表按千美元列示，单季和累计的分项差异正好相抵，不向季度摊派。
    for end, quarters, delta in (("H1", 2, (0, 0, 0, 0, 0)), ("9M", 3, (1, -1, 0, 0, 0)),
                                 ("FY", 4, (1, -1, 0, 0, 0))):
        totals = [sum(figures["Q%d" % i][j] for i in range(1, quarters + 1)) for j in range(5)]
        if tuple(a - b for a, b in zip(totals, figures[end])) != delta:
            raise ValueError("Dyne 2024%s 累计与单季未对平" % end)
    pending = []
    for fp, (start, end) in _DATES.items():
        row = periods[fp]
        origin = row["source"].partition(_LABEL)[0]
        if (row["currency"] != "USD" or row["unit"] != "millions" or not origin.startswith("SEC ")
                or row["period_start"] != "2024-" + start or row["period_end"] != "2024-" + end
                or int(row["months"]) != (12 if fp == "FY" else 3)
                or row["basis"] != ("derived" if fp == "Q4" else "reported")):
            raise ValueError("Dyne 2024%s 期间、币种或单位不符" % fp)
        rnd, sga, op, _, net = figures[fp]
        values = dict(rnd=rnd / 1000, sga=sga / 1000, operating_income=op / 1000, net_income=net / 1000)
        if fp in _SHARES:
            eps, shares = _SHARES[fp]
            if round(net * 1000 / shares, 2) != eps:
                raise ValueError("Dyne 2024%s 稀释每股亏损与股数不符" % fp)
            values.update(eps_diluted=eps, shares_diluted=shares / 1e6)
        changes = {}
        for field, target in values.items():
            current = row.get(field)
            if current in (None, "") and (field == "shares_diluted" or fp in ("Q1", "Q2") and field != "net_income"):
                changes[field] = target
            elif (fp == "Q3" and field == "operating_income" and origin == "SEC 10-Q 0001193125-25-266882"
                  and str(current) == "-105.569"):
                changes[field] = target
            elif current in (None, "") or Decimal(str(current)) != Decimal(str(target)):
                raise ValueError("Dyne 2024%s %s 与原表不符" % (fp, field))
        if fp in _LINK:
            note = "，基本与稀释股数合列 " + _LINK[fp]
            if fp == "Q3":
                note = ("，营业亏损采用首次申报 105,659 千美元，与次年管理层讨论及前三季累计一致。"
                        "次年同期比较列为 105,569。前三季单季合计较累计列的研发、管理费用分别相差 +1、−1 千美元，保留原数 "
                        + _LINK[fp] + " 及 " + _LINK["9M"])
            changes["source"] = origin + _LABEL + note
        pending.append((row, changes))
    for row, changes in pending:
        row.update(changes)
