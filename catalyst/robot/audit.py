"""静态排查：不开浏览器，直接读 dist/catalysts.json（页面用的同一份数据），把“点了没东西”的成批原因一次找全。

巡检机器人（patrol.py）像人一样点页面，但每家公司只抽几个资产，而且要浏览器；这里把每家公司、每个药、每个产品都过一遍，
专找“数据其实有、页面却连不上”和“规则上该有、实际没有”的两类，按原因归类计数。只报告，不改数据。

    python3 robot/audit.py              # 先 python3 cat.py build；写 dist/audit_report.md、dist/audit_report.json
    python3 robot/audit.py --co BMY     # 只看几家（代码）

检查项（键 → 含义 → 归类）：
  no_event      三期 / 已申报的药没有任何接下来的揭晓（药物详情里没有事件、没有颜色块）        → 材料没找到（补来源）
  no_event_appr 已上市的药一条揭晓都没有（接下来、已揭晓都没有）                               → 提示
  prod_unlinked 财报里的产品对不上药物库的药，也对不上公司管线采集的资产（产品详情“没对上”）     → 材料不全（缺商品名↔通用名）
  regimen       金字塔的“治疗方案”混进了公司的药物清单                                       → 计算 / 渲染
  mark          资产名里还留着商标、脚注符号或半个括号（同一个药会被拆成两个资产）              → 计算 / 渲染
  phase_mismatch 药物库阶段落后：公司申报里更靠后，或已有批准事件                                     → 材料不全（待核）
  approved_code 公司申报里“已上市”的资产名字是研发代号（多半是抽取把阶段读错了）               → 提示（待核）
"""
import argparse
import collections
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "dist", "catalysts.json")
OUT_MD = os.path.join(ROOT, "dist", "audit_report.md")
OUT_JSON = os.path.join(ROOT, "dist", "audit_report.json")

KIND = {"no_event": ("材料没找到", "三期 / 已申报药没有接下来的揭晓"),
        "prod_unlinked": ("材料不全", "财报产品对不上药"),
        "phase_mismatch": ("材料不全", "药物库阶段落后（公司申报更靠后或已批准）"),
        "regimen": ("计算 / 渲染", "治疗方案混进药物清单"),
        "mark": ("计算 / 渲染", "资产名残留商标符号或半个括号"),
        "no_event_appr": ("提示", "已上市药一条揭晓都没有"),
        "approved_code": ("提示", "研发代号标成已上市")}
PH_RANK = {"preclin": 0, "p1": 1, "p2": 2, "p3": 3, "filed": 4, "approved": 5}
# 财报里不对应单个药的行：合计、其他、分成、服务、地区、业务分部
NOT_A_DRUG = re.compile(r"other|其他|royalt|特许|许可|服务|service|收入$|revenue|未单列|合同|contract|分部|segment|业务|销售$|产品$|"
                        r"疫苗$|药物$|产品销售|goods|collaboration|license|licen", re.I)
NO_DRUG_CATS = {"devices", "supply_chain", "computing"}          # 器械、供应链、软件公司的产品行不是药，不查
# 治疗领域、业务大类（“肿瘤学”“免疫学”“外科手术”）也不是单个药
NOT_A_DRUG_ZH = re.compile(r"(学|领域|手术|产品|制品|设备|器械|诊断|护理|营养|疫苗|胰岛素)$")
MARK = re.compile(r"[®™ªº^]|[a-z]TM\b|\([^)]*$")
CODE = re.compile(r"^[A-Z]{2,6}-?\d{3,}[A-Z]?$")


def nk(s):
    """和页面的 nk() 一样：大写，只留字母、数字和汉字。"""
    return re.sub(r"[^A-Z0-9\u3400-\u9fff]", "", str(s or "").upper())


def keys(*names):
    return {k for k in map(nk, names) if len(k) >= 3 or (len(k) >= 2 and re.search(r"[\u3400-\u9fff]", k))}


def prod_keys(it):
    return keys(it.get("n"), it.get("en"), it.get("m"), *re.split(r"[（()）/]", it.get("n") or ""))


def load_coassets():
    """公司管线采集（金字塔的 coassets）：页面数据里只带“还没进药物清单”的资产，阶段比对要看全的，直接读采集结果。
    返回 {ticker: [资产]}（读不到时为 {}）。"""
    try:
        with open(os.path.join(ROOT, "data", "tickers.json"), encoding="utf-8") as f:
            tk = json.load(f)
        with open(os.path.join(ROOT, "data", "_pyramid_coassets.json"), encoding="utf-8") as f:
            co = json.load(f)
    except (OSError, ValueError):
        return {}
    out = {}
    for t in tk.get("tickers") or []:
        for c in t.get("pyr") or []:
            out.setdefault(t["id"], []).extend((co.get(c) or {}).get("a") or [])
    return out


def audit(d, only=None, coassets=None):
    """返回 [{k, co, name, what, where}]；d 是 catalysts.json，coassets 是 {ticker: [采集资产]}（缺省只看页面数据里的 xa）。"""
    out = []
    by = collections.defaultdict(list)
    for e in d.get("events") or []:
        by[e.get("drug")].append(e)
    drugs = d.get("drugs") or {}

    def add(k, t, name, what, where):
        out.append({"k": k, "co": t["id"], "coname": t.get("name"), "name": name, "what": what, "where": "#companies/c-%s/%s" % (t["id"].lower(), where)})

    for t in d.get("tickers") or []:
        if only and t["id"] not in only:
            continue
        assets, xa = t.get("assets") or [], t.get("xa") or []
        for a in assets:
            evs = by.get(a["id"], [])
            dr = drugs.get(a["id"]) or {}
            if a["id"].startswith("reg_"):
                add("regimen", t, a["n"], "“%s”是试验里的治疗方案，不是公司的一个药" % a["n"], "d-" + a["id"])
            appr = [e for e in evs if e.get("past") and e.get("kind") == "decision" and e.get("res") == "approved"]
            if a["ph"] != "approved" and appr:
                add("phase_mismatch", t, a["n"], "“%s”药物库写%s，但已有批准事件（%s）" % (a["n"], a["ph"], appr[-1].get("date") or ""), "d-" + a["id"])
            elif a["ph"] in ("p3", "filed") and not any(not e.get("past") for e in evs):
                last = max((e.get("date") or "" for e in evs if e.get("past")), default="")
                add("no_event", t, a["n"], "%s药“%s”（%s）没有接下来的读出、递交或审批%s" % ({"p3": "III 期", "filed": "已申报"}[a["ph"]], a["n"], dr.get("en") or "",
                                                                                 "（最近一次已揭晓 %s）" % last if last else ""), "d-" + a["id"])
            elif a["ph"] == "approved" and not evs:
                add("no_event_appr", t, a["n"], "已上市药“%s”没有任何揭晓（接下来、已揭晓都没有）" % a["n"], "d-" + a["id"])
        # 公司申报里的阶段（只看归并到药物库的）和药物库阶段
        for x in xa:
            if MARK.search(" ".join([x.get("n") or "", x.get("g") or ""] + list(x.get("al") or []))):
                add("mark", t, x["n"], "资产名“%s”里有商标 / 脚注符号或半个括号" % x["n"], "x-" + x["id"])
            if x.get("ph") == "approved" and CODE.match(x.get("n") or "") and not x.get("al"):
                add("approved_code", t, x["n"], "“%s”在公司申报里标“已上市”，名字却是研发代号" % x["n"], "x-" + x["id"])
        F = (d.get("fin") or {}).get(t["id"])
        if F and F.get("prod") and F["prod"].get("axis") == "product" and t.get("cat") not in NO_DRUG_CATS:
            dk = {a["id"]: keys(a.get("n"), (drugs.get(a["id"]) or {}).get("en"), *(a.get("al") or [])) for a in assets}
            xk = [keys(x.get("n"), x.get("g"), *(x.get("al") or [])) for x in xa]
            for it in F["prod"].get("items") or []:
                txt = (it.get("n") or "") + " " + (it.get("en") or "")
                if (NOT_A_DRUG.search(txt) or NOT_A_DRUG_ZH.search(it.get("n") or "")) and not re.search(r"联盟收入|alliance revenue", txt, re.I):
                    continue
                pk = prod_keys(it)
                if not pk or any(pk & v for v in dk.values()) or any(pk & v for v in xk):
                    continue
                add("prod_unlinked", t, it.get("n"), "产品“%s”对不上药物库的药，也对不上公司申报里的资产（缺商品名 ↔ 通用名）" % it.get("n"), "p-" + str(it.get("m")))
    # 阶段：药物库 vs 公司申报（coassets 里归并到这个药的最新阶段）
    for t in d.get("tickers") or []:
        if only and t["id"] not in only:
            continue
        cph = {}
        for x in (coassets or {}).get(t["id"], t.get("xa") or []):
            if x.get("drug") and x.get("ph") in PH_RANK:
                cph[x["drug"]] = max(cph.get(x["drug"], x["ph"]), x["ph"], key=PH_RANK.get)
        for a in t.get("assets") or []:
            cp = cph.get(a["id"])
            if any(i["k"] == "phase_mismatch" and i["co"] == t["id"] and i["where"].endswith("d-" + a["id"]) for i in out):
                continue
            if cp and a["ph"] in PH_RANK and PH_RANK[cp] > PH_RANK[a["ph"]]:     # 公司申报走得更远 = 药物库落后（反过来多半是管线图不列已上市的老适应症）
                add("phase_mismatch", t, a["n"], "“%s”药物库写%s，公司申报最新写%s" % (a["n"], a["ph"], cp), "d-" + a["id"])
    return out


def render(items, d):
    n = collections.Counter(i["k"] for i in items)
    lines = ["# 催化剂 · 静态排查报告", "", "读 `dist/catalysts.json`（数据截至 %s），每家公司、每个药、每个产品都过一遍；只报告，不改数据。" % ((d.get("meta") or {}).get("today") or (d.get("meta") or {}).get("asof") or ""), "",
             "| 归类 | 检查项 | 条数 |", "|---|---|---|"]
    for k, (cls, nm) in KIND.items():
        lines.append("| %s | %s（`%s`） | %d |" % (cls, nm, k, n.get(k, 0)))
    for k, (cls, nm) in KIND.items():
        xs = [i for i in items if i["k"] == k]
        if not xs:
            continue
        lines += ["", "## %s · %s（%d）" % (cls, nm, len(xs))]
        by = collections.defaultdict(list)
        for i in xs:
            by[(i["co"], i["coname"])].append(i)
        for (co, cn), ys in sorted(by.items(), key=lambda kv: -len(kv[1])):
            show = (lambda y: y["what"]) if k in ("no_event", "phase_mismatch") else (lambda y: y["name"])   # 这两类要看阶段和日期
            lines.append("- **%s %s**（%d）：%s" % (co, cn or "", len(ys), "；".join("%s `%s`" % (show(y), y["where"]) for y in ys[:12]) + ("…" if len(ys) > 12 else "")))
    return "\n".join(lines) + "\n"


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--co", nargs="*")
    ap.add_argument("--data", default=DATA)
    a = ap.parse_args(argv)
    with open(a.data, encoding="utf-8") as f:
        d = json.load(f)
    items = audit(d, set(a.co) if a.co else None, load_coassets())
    with open(OUT_JSON, "w", encoding="utf-8") as f:
        json.dump(items, f, ensure_ascii=False, indent=1)
    with open(OUT_MD, "w", encoding="utf-8") as f:
        f.write(render(items, d))
    n = collections.Counter(i["k"] for i in items)
    print("静态排查：" + "，".join("%s %d" % (KIND[k][1], n.get(k, 0)) for k in KIND) + " → dist/audit_report.md")
    return 0


if __name__ == "__main__":
    sys.exit(main())
