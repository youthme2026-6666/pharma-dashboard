"""赛诺菲 20-F / 6-K 现金流量表把固定资产与无形资产合列。仅从实付分部附注还原固定资产。"""
import csv
from pathlib import Path


SPLITS = Path(__file__).with_name("sny") / "capex.csv"
LABEL = "；购建固定资产"


def _splits(path):
    out = {}
    with path.open(encoding="utf-8", newline="") as f:
        for item in csv.DictReader(f):
            key = item["period"]
            cfo, ppe, intangible, total = (int(item[k]) for k in ("cfo", "ppe", "intangibles", "combined"))
            if (key in out or key[-2:] not in ("H1", "FY") or min(ppe, intangible) < 0
                    or ppe + intangible != total or not item["note"]
                    or not item["source"].startswith("https://www.sec.gov/Archives/edgar/data/1121404/")):
                raise ValueError("赛诺菲 %s 固定资产及无形资产购置款与原表不符或缺少出处" % key)
            # Opella 单列经营现金流时，分部表购置款只含持续经营。不可从合并经营现金流扣除。
            separate = bool(item["opella_cfo"])
            if (separate != bool(item["continuing_cfo"])
                    or separate and int(item["continuing_cfo"]) + int(item["opella_cfo"]) != cfo):
                raise ValueError("赛诺菲 %s 需复核 Opella 终止经营范围" % key)
            out[key] = (cfo, ppe, separate, item["note"] + " " + item["source"])
    for key in list(out):
        y = key[:4]
        if key == y + "FY" and y + "H1" in out:
            fy, h1 = out[key], out[y + "H1"]
            if fy[2] != h1[2] or fy[1] < h1[1]:
                raise ValueError("赛诺菲 %s 固定资产购置款不能直接相减" % y)
            out[y + "H2"] = (fy[0] - h1[0], fy[1] - h1[1], fy[2], fy[3] + " − " + h1[3])
    return out


def complete(rows, path=SPLITS):
    """原表经营现金流、期间、币种和范围均匹配才补空。已有数字不同则交给人工复核。"""
    splits = _splits(path)
    for row in rows:
        y, fp = str(row["fiscal_year"]), row["fiscal_period"]
        key = y + fp
        if key not in splits:
            continue
        cfo, ppe, separate, source = splits[key]
        original = row["source"].partition(LABEL)[0]
        if (row["currency"] != "EUR" or row["unit"] != "millions" or not original.startswith("SEC ")
                or int(row["months"]) != (12 if fp == "FY" else 6)
                or row["period_start"] != y + ("-07-01" if fp == "H2" else "-01-01")
                or row["period_end"] != y + ("-06-30" if fp == "H1" else "-12-31")
                or row["basis"] != ("derived" if fp == "H2" else "reported")
                or row.get("cfo") in ("", None) or float(row["cfo"]) != cfo):
            raise ValueError("赛诺菲 %s 期间、单位或合并经营现金流与原表不符" % key)
        if separate:
            # 将来如披露合并口径，保留新数据，撤下旧范围说明。
            if row.get("capex") not in ("", None):
                row["source"] = original
                continue
            note = "仅有持续经营支出 %d 百万欧元，合并经营现金流含 Opella" % ppe
        else:
            for name, amount in (("capex", ppe), ("fcf", cfo - ppe)):
                if row.get(name) not in ("", None) and float(row[name]) != amount:
                    raise ValueError("赛诺菲 %s %s 与原表不符" % (key, name))
                row[name] = amount
            note = "按实付金额，不含无形资产"
        method = "（全年减上半年）" if fp == "H2" else ""
        row["source"] = original + LABEL + method + note + "，" + source
