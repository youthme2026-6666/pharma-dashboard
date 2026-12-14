"""从已核验的境内、港交所合并资产负债表读取借款期限和应付账款。"""
import math
import re

from ..adapters.cn_pdf import parse_value


_PRIOR = "（上年末比较数）"
_CURRENT = re.compile(r"流动负债合计|(?:total|\[小计\]) current liabilities(?: 流動負債)?")
_LONG = re.compile(r"非流动负债合计|(?:total|\[小计\]) non[- ]current liabilities(?: 非流動負債)?")
_BORROWING = re.compile(
    r"短期借款|长期借款|应付债券|(?:(?:short[- ]term|long[- ]term|interest[- ]bearing) )?"
    r"(?:bank (?:loans and |and )?(?:other )?)?borrowings(?: 短期借款| 長期銀行借款)?"
    r"|bonds payable|convertible bonds(?: [–-] debt component)?")


def _same(a, b):
    return a is not None and b is not None and math.isfinite(float(a)) and abs(float(a) - float(b)) < 0.0000011


def components(rec, row):
    """金额单位为百万。只沿用原表 total_debt 对应的行，合并列示的应付项目不拆分。"""
    if rec.get("status") != "ok" or rec.get("style") not in ("cas", "ifrs"):
        return {}
    source = row.get("source") or ""
    prior = source.endswith(_PRIOR)
    if not rec.get("url") or source != rec["url"] + (_PRIOR if prior else ""):
        return {}
    try:
        date = str(int(rec["fiscal_year"]) - 1) + "-12-31" if prior else rec["period_end"]
        unit = rec["unit"]
        scale = float(unit["scale"])
        if (date != row["period_end"] or not row["currency"] or unit["currency"] != row["currency"]
                or row["unit"] != "millions" or not math.isfinite(scale) or scale <= 0):
            return {}
        controls = rec["values"]["balance"]["prior" if prior else "cur"]
        for k in ("total_assets", "total_current_liabilities", "total_liabilities"):
            if not _same(row[k], controls[k]):
                return {}
        lines = rec["statements"]["balance"]["lines"]
        labels = [" ".join(line[0].lower().split()) for line in lines]
        col = 3 if prior else 2

        def value(index):
            return parse_value(lines[index][col]) * scale

        # 港交所报表可能先列非流动负债。逐个小计核对，按各项目后第一个负债小计归类。
        cur, = [i for i, label in enumerate(labels) if _CURRENT.fullmatch(label)]
        long, = [i for i, label in enumerate(labels) if _LONG.fullmatch(label)]
        current = value(cur)
        noncurrent = value(long)
        if (not _same(current, row["total_current_liabilities"])
                or not _same(current + noncurrent, row["total_liabilities"]) or min(current, noncurrent) < 0):
            return {}
        start = max(i for i, label in enumerate(labels[:min(cur, long)])
                    if label in ("资产总计", "total assets", "total equity", "total current assets", "[小计] current assets"))

        def section(index):
            if start < index < min(cur, long):
                return min(cur, long)
            if min(cur, long) < index < max(cur, long):
                return max(cur, long)
            return None

        result = {}
        payables = [i for i, label in enumerate(labels) if label in ("应付账款", "trade payables", "accounts payable")
                    and section(i) == cur]
        if len(payables) == 1 and 0 <= value(payables[0]) <= current:
            result["accounts_payable"] = round(value(payables[0]), 6)
        debt = rec["mapping"]["balance"].get("total_debt")
        if not isinstance(debt, list) or not debt or len(debt) != len(set(debt)):
            return result
        if not _same(row.get("total_debt") or None, controls.get("total_debt")):
            return result
        amounts = {}
        for i in debt:
            if type(i) is not int or section(i) is None or not _BORROWING.fullmatch(labels[i]):
                return result
            subtotal = section(i)
            if (subtotal == cur and labels[i].startswith(("长期", "long"))
                    or subtotal == long and labels[i].startswith(("短期", "short"))):
                return result
            amount = value(i)
            if not math.isfinite(amount) or amount < 0:
                return result
            amounts[subtotal] = amounts.get(subtotal, 0) + amount
        if (not _same(sum(amounts.values()), row["total_debt"])
                or amounts.get(cur, 0) + result.get("accounts_payable", 0) > current + 1e-6
                or amounts.get(long, 0) > noncurrent + 1e-6):
            return result
        for subtotal, key in ((cur, "short_term_debt"), (long, "long_term_debt")):
            if subtotal in amounts:
                result[key] = round(amounts[subtotal], 6)
        return result
    except (AttributeError, IndexError, KeyError, TypeError, ValueError, OverflowError):
        return {}
