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


def public_zh(row):
    """历史 SEC 数据的产品中文名仅有模型提议，不能据此识别或展示药物。回退到申报原名。

    仅采用有原文的中文名。分部、地区和中港公司原名不受影响。
    """
    if row.get("axis") == "product" and (row.get("source") or "").startswith("SEC "):
        member = row.get("member")
        if member in CN_BRANDS and (row.get("name_en") or "").casefold() == member.casefold():
            zh, url, date, quote = CN_BRANDS[member]
            if member in quote and zh in quote and url and date:
                return zh
        return FIXED_ZH.get(member, "")
    return row.get("name_zh") or ""


def copy_download(src, dst):
    """全站和公司页面提供同一版下载，保留原名、金额、申报编号及列序。"""
    if os.path.basename(src) != "segments.csv":
        shutil.copy(src, dst)
        return
    with open(src, encoding="utf-8", newline="") as f, open(dst, "w", encoding="utf-8", newline="") as out:
        reader = csv.DictReader(f)
        if not reader.fieldnames:
            return
        writer = csv.DictWriter(out, fieldnames=reader.fieldnames, lineterminator="\n")
        writer.writeheader()
        for row in reader:
            if "name_zh" in row:
                row["name_zh"] = public_zh(row)
            writer.writerow(row)
