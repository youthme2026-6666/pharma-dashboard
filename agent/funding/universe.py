"""资金层的公司清单 = universe.json（催化剂关注的公司，含不在看板上的中小型生物科技）
+ 看板公司清单 companies/registry.json 里所有已上线 / 接入中的公司（自动补齐，不用另外维护）。

两边是同一家公司时（universe.json 的 dash 字段 = 看板 id）以 universe.json 为准。
看板公司自动生成的条目：
- id：美股用代码（JNJ），港股用“代码.HK”（2269.HK，去掉前导 0），A 股用“代码.SH / .SZ”。
- 行情：同时在 A 股和港股上市的，用 A 股（报表是人民币）；美股用美股代码（外国公司为存托凭证）。
- sec_ticker：只给数据来源是 SEC / 礼来细数据、并且在美国上市的公司；采集时再按申报类型分：
  10-K / 10-Q 申报人走 SEC，20-F 申报人（诺和诺德、阿斯利康等）的财务数从财务看板取。
"""
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
US = ("NYSE", "NASDAQ")
MARKET = {"NYSE": "us", "NASDAQ": "us", "HKEX": "hk", "SSE": "sh", "SZSE": "sz"}
QUOTE_CCY = {"us": "USD", "hk": "HKD", "sh": "CNY", "sz": "CNY"}


def _entry(co):
    ls = co.get("listings") or []
    pick = next((l for l in ls if l["exchange"] in ("SSE", "SZSE")), None) or next((l for l in ls if l["exchange"] in US), None) \
        or next((l for l in ls if l["exchange"] == "HKEX"), None)
    if not pick:
        return None
    mk, code = MARKET[pick["exchange"]], pick["code"]
    if mk == "us":
        cid, quote = code.upper(), code.lower() + ".us"
    elif mk == "hk":
        cid, quote = "%s.HK" % code.lstrip("0").zfill(4), "hk" + code.zfill(5)
    else:
        cid, quote = "%s.%s" % (code, mk.upper()), mk + code
    us_code = next((l["code"] for l in ls if l["exchange"] in US), None)
    out = {"id": cid, "name": co["name_zh"], "en": co["name_en"], "group": (co.get("categories") or [""])[0], "dash": co["id"],
           "market": mk, "quote": quote, "quote_ccy": QUOTE_CCY[mk], "from_registry": True}
    if us_code and co.get("source") in ("sec", "lilly_deep"):
        out["sec_ticker"] = us_code.upper()
    return out


def load(root=ROOT):
    with open(os.path.join(HERE, "universe.json"), encoding="utf-8") as f:
        own = json.load(f)["companies"]
    reg_path = os.path.join(root, "companies", "registry.json")
    if not os.path.exists(reg_path):
        return own
    with open(reg_path, encoding="utf-8") as f:
        reg = json.load(f)["companies"]
    have_dash = {c.get("dash") for c in own if c.get("dash")}
    have_id = {c["id"] for c in own}
    out = list(own)
    for co in reg:
        if co.get("status") not in ("active", "onboarding") or co["id"] in have_dash:
            continue
        e = _entry(co)
        if e and e["id"] not in have_id:
            out.append(e)
            have_id.add(e["id"])
    return out
