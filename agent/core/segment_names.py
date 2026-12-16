"""收入构成的公开名称。规则见 master/SPEC.md §3–5、§7。"""
import csv
import os
import shutil


# 由程序汇总的剩余项不是产品品牌，与 sec_xbrl.OTHER_MEMBER / OTHER_REVENUE 对应。
FIXED_ZH = {"OtherNotItemized": "其他（未单列）", "OtherRevenue": "其他收入"}

# 仅为报表中精确匹配的独立品牌行提供中国大陆展示名，不用作跨模块合并或组合产品映射。
# 采用公司原文，每条摘录须同时包含中英文名。原模型提议仍保留在 state 供审查。
_NOVO = "https://www.novonordisk.com.cn/content/dam/nncorp/cn/zh_cn/ir-materials/pdfs/2025/2025062701.pdf#page=4"
_ZAI = ("https://ir.zailaboratory.com/zh-hans/news-releases/news-release-details/"
        "us-fda-accepts-gsks-snda-application-zejula-niraparib-first-line/")
CN_BRANDS = {
    "Ozempic": ("诺和泰", _NOVO, "2025-06-27", "Ozempic®（司美格鲁肽，国内商品名为诺和泰®）"),
    "Rybelsus": ("诺和忻", _NOVO, "2025-06-27", "Rybelsus®（司美格鲁肽片，国内商品名为诺和忻®）"),
    "Zejula": ("则乐", _ZAI, "2020-02-25", "尼拉帕利（英文商品名Zejula）…尼拉帕利（商品名：则乐）"),
}


# SEC 收入、成本会复用 ProductMember / ServiceMember。成员的简短标签有时取自成本行。
# state/{crl,gehc}/sec_segments.json 对应 0001100682-26-000157、0001932393-24-000034
# 等申报，两个成员的数值都在 RevenueFromContractWithCustomerExcludingAssessedTax 下。
_COST_LABELS = {
    "Product": {"Cost of products", "Cost of products sold (excluding amortization of intangible assets)"},
    "Service": {"Cost of services", "Cost of services provided (excluding amortization of intangible assets)"},
}


# Only the reviewed accession and the exact source member. Preserve member and amount.
# The amounts also appear in the next annual report under the corrected spelling.
# https://www.sec.gov/Archives/edgar/data/901832/000110465924025553/azn-20211231x20f.htm
# https://www.sec.gov/Archives/edgar/data/353278/000035327826000006/caq42025.htm
# https://www.sec.gov/Archives/edgar/data/353278/000162828025003924/caq42024.htm
_FILING_LABELS = {
    ("SEC 20-F 0001104659-24-025553", "Orphatys"): "Orpathys",
    ("SEC 20-F 0000353278-26-000012", "Awigli"): "Awiqli",
    ("SEC 20-F 0001628280-25-003920", "Awigli"): "Awiqli",
}


def public_en(row):
    """SEC 收入拆分中的成本标签回退到申报成员名。只匹配已核对的成员与标签组合。"""
    text = row.get("name_en") or ""
    member = row.get("member")
    if (row.get("axis") == "product" and (row.get("source") or "").startswith("SEC ")
            and text in _COST_LABELS.get(member, ())):
        return member
    if row.get("axis") == "product" and text == member:
        return _FILING_LABELS.get((row.get("source"), member), text)
    return text


def public_zh(row):
    """历史 SEC 数据的产品中文名仅有模型提议，不能据此识别或展示药物。回退到申报原名。

    仅采用有原文的中文名。分部、地区和中港公司原名不受影响。
    收入类型（产品销售、许可收入等）没有中文原名时，用 revenue_items 定下的固定叫法（type_zh，只从 TYPE_ZH 里选，不是药名）。
    """
    if row.get("type_zh"):
        return row["type_zh"]
    if row.get("axis") == "product" and (row.get("source") or "").startswith("SEC "):
        member = row.get("member")
        if member in CN_BRANDS and (row.get("name_en") or "").casefold() == member.casefold():
            zh, url, date, quote = CN_BRANDS[member]
            if member in quote and zh in quote and url and date:
                return zh
        return FIXED_ZH.get(member, "")
    return row.get("name_zh") or ""


def copy_download(src, dst):
    """全站和公司页使用相同的公开名称，保留成员编号、金额、申报编号及列序。"""
    if os.path.basename(src) != "segments.csv":
        shutil.copy(src, dst)
        return
    with open(src, encoding="utf-8", newline="") as f, open(dst, "w", encoding="utf-8", newline="") as out:
        reader = csv.DictReader(f)
        if not reader.fieldnames:
            return
        # 每项是什么（kind）、属于哪一套拆分（scheme）由 merge_segments 补上；旧文件没有这两列时加在后面
        fields = list(reader.fieldnames) + [c for c in ("kind", "scheme") if c not in reader.fieldnames]
        writer = csv.DictWriter(out, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        from .product_sources import merge_segments
        for row in merge_segments(os.path.dirname(src), reader):
            if "name_zh" in row:
                row["name_zh"] = public_zh(row)
            if "name_en" in row:
                row["name_en"] = public_en(row)
            row.pop("type_zh", None)
            row.pop("series", None)
            row.pop("brand_source", None)       # 归到品牌所据的公司原文在 agent/supplement/brand_lines.json
            writer.writerow(row)
