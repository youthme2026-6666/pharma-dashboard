"""史赛克 10-K 附注 13 的季度摘要缺少费用等科目。与 10-Q 同季度合并利润表逐项核对。"""
import csv
from decimal import Decimal, InvalidOperation
from pathlib import Path


QUARTERS = Path(__file__).with_name("syk") / "quarterly.csv"
LABEL = "；史赛克次年 10-Q 合并利润表单季栏（上年同期）"
ANNUAL = {"2023": "SEC 10-K 0000310764-25-000023", "2024": "SEC 10-K 0000310764-26-000010"}
# 与年报同口径。2025 年起减值单列，2024 年比较期的销售及管理费用随之重列。
REPORTS = {"Q1": ("01-01", "03-31"), "Q2": ("04-01", "06-30"), "Q3": ("07-01", "09-30")}
ACCESSIONS = {"2023": ("064", "098", "115"), "2024": ("075", "107", "129")}
CONTROLS = ("revenue", "gross_profit", "pretax_income", "net_income", "eps_diluted")
FIELDS = ("rnd", "sga", "operating_income", "income_tax", "shares_diluted")


def _quarterly(path):
    out = {}
    with path.open(encoding="utf-8", newline="") as f:
        for item in csv.DictReader(f):
            key = item["period"]
            if key in out or key[:4] not in ANNUAL or key[4:] not in REPORTS:
                raise ValueError("史赛克 10-Q 期间错误或重复 " + key)
            end = REPORTS[key[4:]][1]
            year = str(int(key[:4]) + 1)
            accession = ACCESSIONS[key[:4]][int(key[-1]) - 1]
            url = ("https://www.sec.gov/Archives/edgar/data/310764/0000310764" + year[2:] + "000"
                   + accession + "/syk-" + year + end.replace("-", "") + ".htm")
            values = {k: (float(item[k]) if k in ("eps_diluted", "shares_diluted") else int(item[k]))
                      for k in CONTROLS + FIELDS}
            # 所得税直接抄录自 Income taxes。差额只作勾稽，不能替代披露。
            expenses = values["rnd"] + values["sga"] + int(item["amortization"])
            if year == "2025":
                expenses += int(item["impairment"])
            # 稀释股数按基本股数及员工股权激励影响核对，每股收益单独与 10-K 的同名科目核对。
            try:
                shares = Decimal(item["shares_basic"]) + Decimal(item["share_effect"])
            except InvalidOperation as exc:
                raise ValueError("史赛克 %s 加权股数无效" % key) from exc
            if (item["source"] != url or values["gross_profit"] - expenses != values["operating_income"]
                    or values["operating_income"] + int(item["other_net"]) != values["pretax_income"]
                    or values["pretax_income"] - values["income_tax"] != values["net_income"]
                    or not shares.is_finite() or shares <= 0 or shares != Decimal(item["shares_diluted"])):
                raise ValueError("史赛克 %s 季度利润表与原文或勾稽关系不符" % key)
            out[key] = values, url
    if set(out) != {year + fp for year in ANNUAL for fp in REPORTS}:
        raise ValueError("史赛克季度利润表未覆盖六个单季")
    return out


def complete(rows, path=QUARTERS):
    """只补与季度摘要核对一致的单季空项。保留原有 10-K 出处与金额。"""
    reports = _quarterly(path)
    updates = []
    for row in rows:
        year, fp = str(row["fiscal_year"]), row["fiscal_period"]
        key = year + fp
        if key not in reports:
            continue
        values, url = reports[key]
        start, end = REPORTS[fp]
        missing = [k for k in FIELDS if row.get(k) in (None, "")]
        original = ANNUAL[year]
        source = original + LABEL + " " + url
        if not missing and not row["source"].startswith(original) and LABEL not in row["source"]:
            continue  # 已有完整的新披露，保留其独立来源。
        if (row["source"] not in (original, source) or row["currency"] != "USD" or row["unit"] != "millions"
                or row["basis"] != "reported" or str(row["months"]) != "3"
                or row["period_start"] != year + "-" + start or row["period_end"] != year + "-" + end):
            raise ValueError("史赛克 %s 年报、单季期间或单位不符" % key)
        for k in CONTROLS + FIELDS:
            if k not in missing and (row.get(k) in (None, "") or float(row[k]) != values[k]):
                raise ValueError("史赛克 %s %s 与 10-Q 合并利润表不符" % (key, k))
        if missing:
            updates.append((row, {**{k: values[k] for k in missing}, "source": source}))
    for row, changes in updates:
        row.update(changes)
