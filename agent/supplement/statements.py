"""在统一格式写入前，从原始申报补回经过独立核对的财报字段。"""


def complete(co, tables):
    cid = co["id"]
    income, cashflow = tables.get("income"), tables.get("cashflow")
    if income and co.get("source") == "hkex" and cid == "sinobiopharm":
        from . import sino_scope
        sino_scope.complete(income)
    if co.get("source") != "sec":
        return
    if income and cid in ("tem", "prax"):
        from . import us_tax
        us_tax.complete(income, cid)
    if income and cid == "syk":
        from . import syk_tax
        syk_tax.complete(income)
    if income and cid == "srpt":
        from . import srpt_income
        srpt_income.complete(income)
    if income and cid == "dyn":
        from . import dyn_income
        dyn_income.complete(income)
    if income and cid == "gsk":
        from . import gsk_tax
        gsk_tax.complete(income)
    if cashflow and cid == "sny":
        from . import sanofi_cash
        sanofi_cash.complete(cashflow)
    if cashflow and cid == "cgem":
        from . import cullinan_cash
        cullinan_cash.complete(cashflow)
