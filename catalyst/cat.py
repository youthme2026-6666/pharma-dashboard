#!/usr/bin/env python3
"""催化剂 · 维护工具（只用 Python 标准库）

    python3 cat.py build            合并数据 → 推算 → 核对 → 生成 dist/
    python3 cat.py check            只核对，打印问题
    python3 cat.py ls [--ticker T] [--days N] [--past]   列事件
    python3 cat.py show <id>        看一条事件（含预告史、暴露、关联）
    python3 cat.py set-window <id> --win 2027-H1 --by "公司 Q4 业绩会" --src URL [--basis company]
                                    更新时间窗：旧窗口进预告史，新窗口生效
    python3 cat.py happen <id> --date 2027-03-02 --res pos --text "..." --src URL [--move "SMMT:+12%:2027-03-03"]
                                    记录揭晓：结果、日期、股价反应
    python3 cat.py brief            给联网助手的任务书：逾期、临近窗口末端、时间未公布的事件
    python3 cat.py ics              导出日历文件（可订阅到 Google / Apple 日历）
    python3 cat.py sync ctgov       读 ClinicalTrials.gov 主要完成日，变化写进 dist/ctgov_changes.json 待确认
    python3 cat.py pull-pyramid clinical.html index.html   用金字塔新发布的页面刷新快照
    python3 cat.py pull-dashboard ../pharma-dashboard       复制财务看板各公司的事件文件
    python3 cat.py pull-funding ../pharma-dashboard/agent/funding/out/funding.json
    python3 cat.py pull-timing ../agent/timing/out/timing.json   # 时间线索：SEC 文件原话、EMA、FDA、国内受理
                                    用资金层的新输出刷新快照（现金跑道、融资、市值）

数据：data/curated.json（人工核对）、data/_pyramid_*.json（疾病金字塔快照）、
data/_dashboard_*_events.json（财务看板快照）、data/_funding.json（资金层快照）、data/tickers.json、data/mech.json、
data/calendar.json、data/sources.json、config/rules.json。
"""
import argparse
import datetime as dt
import hashlib
import json
import shutil
import os
import re
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(ROOT)
if os.path.exists(os.path.join(REPO, "master", "bridge.py")):
    if REPO not in sys.path:
        sys.path.insert(0, REPO)
    from master.bridge import LegacyDrugs, connect_catalyst
    from agent.core.segment_names import public_zh, public_en
    from agent.core.product_sources import merge_segments, supplement
else:
    LegacyDrugs = None
D = lambda *p: os.path.join(ROOT, *p)
VERSION = "1.0.0"


def load(path):
    with open(D(path), encoding="utf-8") as f:
        return json.load(f)


def save(path, obj, indent=1):
    with open(D(path), "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=indent)


# ---------------------------------------------------------------- 日期与时间窗

def d(s):
    return dt.date.fromisoformat(s)


def add_months(x, n):
    y, m = divmod(x.month - 1 + n, 12)
    y += x.year
    m += 1
    last = [31, 29 if (y % 4 == 0 and (y % 100 or y % 400 == 0)) else 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31][m - 1]
    return dt.date(y, m, min(x.day, last))


def month_end(y, m):
    return add_months(dt.date(y, m, 1), 1) - dt.timedelta(days=1)


def prec_of_span(a, b):
    n = (b - a).days
    if n <= 0:
        return "D"
    if n <= 10:
        return "W"
    if n <= 40:
        return "M"
    if n <= 100:
        return "Q"
    if n <= 190:
        return "H"
    return "Y"


def parse_win(s):
    """时间窗写法 → (起, 止, 精度)。止为 None 表示开放。"""
    s = (s or "").strip()
    if s in ("", "未公布", "未定"):
        return None, None, "O"
    if s.startswith(">"):
        y = int(s[1:5])
        return dt.date(y + 1, 1, 1), None, "O"
    if "~" in s:
        a, b = s.split("~", 1)
        a0, _, _ = parse_win(a)
        _, b1, _ = parse_win(b)
        return a0, b1, prec_of_span(a0, b1)
    m = re.fullmatch(r"(\d{4})-H([12])", s)
    if m:
        y, h = int(m.group(1)), int(m.group(2))
        return (dt.date(y, 1, 1), dt.date(y, 6, 30), "H") if h == 1 else (dt.date(y, 7, 1), dt.date(y, 12, 31), "H")
    m = re.fullmatch(r"(\d{4})-Q([1-4])", s)
    if m:
        y, q = int(m.group(1)), int(m.group(2))
        return dt.date(y, 3 * q - 2, 1), month_end(y, 3 * q), "Q"
    m = re.fullmatch(r"mid-(\d{4})", s)
    if m:
        y = int(m.group(1))
        return dt.date(y, 5, 1), dt.date(y, 8, 31), "H"
    m = re.fullmatch(r"(\d{4})-年底", s)
    if m:
        y = int(m.group(1))
        return dt.date(y, 11, 1), dt.date(y, 12, 31), "M"
    m = re.fullmatch(r"(\d{4})-(\d{2})-(\d{2})", s)
    if m:
        x = d(s)
        return x, x, "D"
    m = re.fullmatch(r"(\d{4})-(\d{2})", s)
    if m:
        y, mo = int(m.group(1)), int(m.group(2))
        return dt.date(y, mo, 1), month_end(y, mo), "M"
    m = re.fullmatch(r"(\d{4})", s)
    if m:
        y = int(s)
        return dt.date(y, 1, 1), dt.date(y, 12, 31), "Y"
    raise ValueError("看不懂的时间窗：%r" % s)


def parse_asof(s):
    """预告史的“给出时间”：允许 2026-01（取月中）、≤2026-06-29（早于此日）。"""
    s = s.strip()
    early = s.startswith("≤")
    s = s.lstrip("≤")
    a, b, p = parse_win(s)
    mid = a + (b - a) / 2 if b else a
    return mid, early


def iso(x):
    return x.isoformat() if x else None


# ---------------------------------------------------------------- 输入

class Ctx:
    def __init__(self, today=None):
        self.cfg = load("config/rules.json")
        self.cur = load("data/curated.json")
        # 今天按真实日期算（每天的同步要让“到期 / 逾期”跟着日子走）；人工核对的日期另记在 curated_asof，页面上分开写
        self.today = d(today or dt.date.today().isoformat())
        self.curated_asof = self.cur.get("asof")
        self.tk = load("data/tickers.json")
        self.mech = load("data/mech.json")
        self.cal = load("data/calendar.json")
        self.srcs = load("data/sources.json")
        self.cln = load("data/_pyramid_clinical.json")
        self.ent = load("data/_pyramid_entities.json")
        self.dash = {}
        for fn in sorted(os.listdir(D("data"))):
            m = re.fullmatch(r"_dashboard_(\w+)_events\.json", fn)
            if m:
                self.dash[m.group(1)] = load("data/" + fn)
        self.issues = []
        # 资金层快照（pharma-dashboard 的 agent/funding 每个交易日生成；没有就不显示“公司”页的资金部分）
        self.funding = load("data/_funding.json") if os.path.exists(D("data/_funding.json")) else None
        # 财报摘要和管线记录（pull-dashboard 从同仓库的看板数据、疾病金字塔管线生成；公司页“经营”“产品”“管线”用）
        self.fin = load("data/_dashboard_fin.json") if os.path.exists(D("data/_dashboard_fin.json")) else {}
        self.pipe_rows = load("data/_pyramid_pipeline.json") if os.path.exists(D("data/_pyramid_pipeline.json")) else {}
        self.coassets = load("data/_pyramid_coassets.json") if os.path.exists(D("data/_pyramid_coassets.json")) else {}
        g = load("data/_pyramid_guidance.json") if os.path.exists(D("data/_pyramid_guidance.json")) else {}
        self.guidance, self.drug_names = g.get("rows") or [], g.get("names") or {}
        # 按药名在 ClinicalTrials.gov 找到的 III 期试验（cat.py discover ctgov，在能联网的工作流里跑）
        self.discovered = load("data/_ctgov_discover.json") if os.path.exists(D("data/_ctgov_discover.json")) else {}
        self.board = load("config/board.json")          # 适应症短名、领域、靶点短名的归类表
        # 时间线索快照（同仓库 agent/timing：SEC 文件里“预计何时”的原话、国内受理到批准的推算、EMA / FDA 官方记录）
        self.timing = load("data/_timing.json") if os.path.exists(D("data/_timing.json")) else {}

        # 公司 → 股票
        self.co2t = {}
        for t in self.tk["tickers"]:
            for c in t.get("pyr") or []:
                self.co2t[c] = t["id"]
        self.co2t.update({k: v for k, v in self.mech["company_ticker"].items()})
        self.tickers = {t["id"]: t for t in self.tk["tickers"]}
        self.dash2t = {t["dash"]: t["id"] for t in self.tk["tickers"] if t.get("dash")}
        # 公司名
        self.coname = {c["id"]: c["name"] for c in self.ent["c"]}
        self.coname.update({k: v for k, v in self.mech["companies_extra"].items() if not k.startswith("_")})
        self.coname.update({k: v for k, v in self.tk["unlisted"].items()})
        # 药物
        self.drugs = {}
        for r in self.ent["r"]:
            self.drugs[r["id"]] = {"name": r["name"], "en": r.get("en"), "mod": r.get("mod"), "targets": list(r.get("targets") or []),
                                   "cos": [c["c"] for c in (r.get("cos") or [])], "phase": r.get("phase"), "inds": r.get("inds") or [],
                                   "kind": r.get("kind")}
        for k, v in self.cln["drugs"].items():
            self.drugs.setdefault(k, {"name": v["name"], "en": v.get("en"), "mod": v.get("mod"), "targets": [], "cos": [c["c"] for c in v.get("cos", [])], "phase": v.get("phase")})
        for k, v in self.mech["drugs"].items():
            if k in self.drugs:
                if v.get("targets"):
                    self.drugs[k]["targets"] = v["targets"]
        for k, v in self.mech["named"].items():
            if k.startswith("_"):
                continue
            self.drugs[k] = {"name": v["name"], "mod": None, "targets": [], "cos": list(v["cos"]), "phase": None, "cls": v["cls"]}
        self.links = {k: v for k, v in self.mech["links"].items() if not k.startswith("_")}
        self.trials = {t["id"]: t for t in self.cln["trials"]}
        self.regimens = self.cln["regimens"]
        self.arenas = {a["id"]: a for a in self.cln["arenas"]}
        self.us_approved = set()
        for t in self.cln["trials"]:
            ap = (t.get("appr") or {}).get("us") or {}
            if ap.get("status") in ("approved", "accel"):
                self.us_approved.add(t["drug"])
        for r in self.ent["r"]:
            for ind in r.get("inds") or []:
                if ind.get("region") == "US":
                    self.us_approved.add(r["id"])

    def issue(self, level, eid, msg):
        self.issues.append({"level": level, "id": eid, "msg": msg})

    # 机制类
    def mech_of(self, drug):
        if not drug:
            return None
        ov = self.mech["drugs"].get(drug) or {}
        if ov.get("cls"):
            return ov["cls"]
        info = self.drugs.get(drug) or {}
        if info.get("cls"):
            return info["cls"]
        tg = set(info.get("targets") or [])
        mod = info.get("mod")
        for r in self.mech["rules"]:
            if r.get("if_mod") and r["if_mod"] != mod:
                continue
            if r.get("if_targets_all") and not set(r["if_targets_all"]) <= tg:
                continue
            if r.get("and_any") and not (set(r["and_any"]) & tg):
                continue
            if r.get("if_targets_any") and not (set(r["if_targets_any"]) & tg):
                continue
            return r["cls"]
        return None


# ---------------------------------------------------------------- 事件的分类

KINDS = {
    "readout": ("顶线 / 主要分析", "read"), "interim": ("期中分析", "read"), "update": ("数据更新", "read"),
    "present": ("大会全文", "read"), "enroll": ("入组完成", "read"),
    "filing": ("递交上市申请", "reg"), "accept": ("受理", "reg"), "decision": ("监管决定", "reg"), "adcom": ("专家会", "reg"),
    "nrdl": ("中国医保目录", "acc"), "cms": ("美国药价谈判", "acc"), "policy": ("政策", "acc"),
    "earnings": ("财报", "corp"), "deal": ("交易", "corp"), "corp": ("公司事件", "corp"),
}
CATS = {
    "read": {"name": "读出", "color": "#338ced"},
    "reg": {"name": "监管", "color": "#e76624"},
    "acc": {"name": "准入与政策", "color": "#00a888"},
    "corp": {"name": "公司与财报", "color": "#7d8a9c"},
}
DASH_KIND = {"获批": "decision", "并购": "deal", "业绩说明": "earnings", "定价与可及": "policy", "临床": "readout", "产能": "corp"}
SIGN = {"own": "+", "partner": "+", "investor": "+", "control": "−", "rival": "−", "class": "±"}
ROLE = {"own": "自有", "partner": "合作 / 分成", "investor": "股权投资", "control": "对照药被挑战", "rival": "同一群病人的竞争者", "class": "同机制映射"}


def family_of(name):
    if not name:
        return None
    m = re.match(r"[A-Za-z]+", name.strip())
    if not m:
        return None
    f = m.group(0).upper()
    return {"BE": "BE6A", "D": None}.get(f, f) if len(f) > 1 else None


def norm_date(s):
    """金字塔里的读出日期：YYYY-MM-DD 或 YYYY-MM。"""
    if not s:
        return None, None, None
    a, b, p = parse_win(s)
    return a, b, p


# ---------------------------------------------------------------- 合并

def build_events(cx):
    T = cx.today
    ev = {}

    def put(e):
        if e["id"] in ev:
            cx.issue("error", e["id"], "事件 id 重复")
        ev[e["id"]] = e

    # 1) 金字塔：已读出、结果更新、获批、进行中
    for t in cx.cln["trials"]:
        tid = t["id"]
        base = {"drug": t["drug"], "trial": tid, "tn": t["name"], "dis": t["dis"], "sub": t.get("sub"), "set": t.get("setting"),
                "ar": t.get("arena"), "fam": family_of(t["name"]), "from": "pyramid", "grade": t.get("conf") or "C",
                "src": [{"u": s.get("url"), "n": ""} for s in (t.get("sources") or [])[:3]], "ctrl_rx": t.get("ctrl_rx"), "arm_rx": t.get("arm_rx"),
                "phase": t.get("phase"), "n": t.get("n"), "pop": t.get("population")}
        eps = t.get("endpoints") or []
        if t.get("readout"):
            a, b, p = norm_date(t["readout"])
            main_eps = [x for x in eps if not x.get("date") or x["date"][:7] == t["readout"][:7]]
            res = {"positive": "pos", "negative": "neg"}.get(t["status"], "info")
            put(dict(base, id="t.%s.readout" % tid, kind="readout", title="%s 读出" % t["name"], s=a, e=b, p=p, basis="official",
                     past=True, date=iso(a) if p == "D" else None, res=res, rt=summarize_eps(main_eps), eps=[ep_out(x) for x in main_eps],
                     chain="t:" + tid, stage=0))
            for x in eps:
                if x.get("date") and x["date"][:7] != t["readout"][:7]:
                    a2, b2, p2 = norm_date(x["date"])
                    put(dict(base, id="%s.%s" % (tid, x["name"]), kind="update", title="%s %s 更新" % (t["name"], x["name"]),
                             s=a2, e=b2, p=p2, basis="official", past=True, date=iso(a2) if p2 == "D" else None,
                             res="pos" if (x.get("hr") or 1) < 1 else "info", rt=summarize_eps([x]), eps=[ep_out(x)], chain="t:" + tid, stage=1))
        for reg, ap in (t.get("appr") or {}).items():
            if ap and ap.get("status") in ("approved", "accel") and ap.get("date"):
                a, b, p = norm_date(ap["date"])
                put(dict(base, id="t.%s.appr.%s" % (tid, reg), kind="decision", region=reg,
                         title="%s 获批（%s，%s）" % (cx.drugs.get(t["drug"], {}).get("name", t["drug"]), {"us": "美国", "cn": "中国", "eu": "欧盟", "jp": "日本"}.get(reg, reg), t["name"]),
                         s=a, e=b, p=p, basis="official", past=True, date=iso(a) if p == "D" else None,
                         res="approved", rt="加速批准" if ap["status"] == "accel" else "获批", chain="t:" + tid, stage=3))
        if t["status"] == "ongoing":
            note = t.get("expect_note") or ""
            basis = "company" if re.search(r"业绩|Summit|指引|阿斯利康 20", note) else ("registry" if "ClinicalTrials" in note else ("third" if note and "转引" in note else "company"))
            if t.get("expect"):
                a, b, p = parse_win(t["expect"])
                if basis == "registry" and p == "M":
                    # 登记的是主要完成日，顶线再加 1~4 个月
                    lg = cx.cfg["lags"]["pcd_to_topline"]
                    a, b, p = add_months(a, lg["min"]), add_months(b, lg["max"]), "Q"
                    note = note + "；顶线按完成日 + 1~4 个月推算"
            else:
                a, b, p = None, None, "O"
            near = a is not None and basis == "company" and (a - T).days <= 540
            put(dict(base, id="t.%s.readout" % tid, kind="readout", title="%s 读出" % t["name"], s=a, e=b, p=p,
                     basis=basis if t.get("expect") else "company", past=False, note=note or "读出时间未公布",
                     chain="t:" + tid, stage=0, grade="B" if t.get("expect") else "C", w=3 if (near and t.get("arena")) else 2))

    # 2) 财务看板：已发生的重大事件
    for cid, lst in cx.dash.items():
        tk = cx.dash2t.get(cid)
        for x in lst:
            k = DASH_KIND.get(x["type"], "corp")
            a = d(x["date"])
            put({"id": "dash.%s.%s" % (cid, x["id"]), "kind": k, "title": x["title"], "s": a, "e": a, "p": "D", "basis": "official",
                 "grade": "A", "past": True, "date": x["date"], "res": "approved" if k == "decision" else "info", "rt": x.get("title_en"),
                 "src": [{"u": x.get("url"), "n": "财务看板事件（%s）" % x.get("title_en", "")[:60]}], "from": "dashboard",
                 "ex_extra": [{"t": tk, "kind": "own"}] if tk else [], "dn": x.get("product") or None, "w": 2 if k in ("decision", "readout", "deal") else 1})

    # 3) 人工核对：覆盖 / 新增
    covers = set()
    for c in cx.cur["events"]:
        for cv in c.get("covers") or []:
            covers.add(cv)
    for cid in covers:
        ev.pop(cid, None)
    for c in cx.cur["events"]:
        e = curated_to_event(cx, c)
        if c.get("overlay"):
            key = "t.%s.%s" % (c["trial"], c.get("kind", "readout"))
            if key not in ev:
                if c.get("trial") not in cx.trials:
                    cx.issue("warn", c["id"], "overlay 找不到自动事件 %s，按新事件加入" % key)
                put(e)
                continue
            base = ev[key]
            for k2, v in e.items():
                if k2 in ("id", "from"):
                    continue
                if v in (None, [], "") and k2 not in ("hist",):
                    continue
                if k2 == "src":
                    base["src"] = v + [s for s in base.get("src", []) if s.get("u") not in {x.get("u") for x in v}]
                else:
                    base[k2] = v
            base["cid"] = c["id"]
            base["from"] = "pyramid+curated"
        else:
            put(e)
    add_guidance_events(cx, ev)
    add_registry_events(cx, ev)
    # 公司指引、登记推算是在人工事件之后才加的；人工事件用 covers 点名的（例如指引已兑现、试验已揭晓），这里再压掉
    for cid in covers:
        if cid in ev and ev[cid].get("from") in ("guidance", "registry"):
            ev.pop(cid)
    return ev


KEY_KINDS = ("readout", "interim", "filing", "decision")


def _has_upcoming(ev, drug, kinds, a=None, b=None):
    for e in ev.values():
        if e.get("drug") == drug and not e.get("past") and e["kind"] in kinds:
            if a is None or not e.get("s") or not e.get("e") or (e["s"] <= b and e["e"] >= a):
                return True
    return False


def add_guidance_events(cx, ev):
    """公司指引：管线原始记录里公司自己说的“预计何时出数据 / 递交 / 审批”。同一个药已经有同类、时间窗重叠的揭晓就不加。"""
    T, seen = cx.today, set()
    for g in cx.guidance:
        if g["drug"] not in cx.drugs:
            continue
        try:
            a, b, p = parse_win(g["win"])
        except ValueError:
            continue
        if b is None or b < T or (g.get("date") and b < d(g["date"])):
            continue
        kinds = {"readout": ("readout", "interim"), "filing": ("filing",), "decision": ("decision",)}[g["kind"]]
        key = (g["drug"], g["kind"], g["win"], (g.get("ind") or "")[:40])
        if key in seen or _has_upcoming(ev, g["drug"], kinds, a, b):
            continue
        seen.add(key)
        name = cx.drugs[g["drug"]].get("name") or g["asset"]
        kn = {"readout": "数据读出", "filing": "递交上市申请", "decision": "监管决定"}[g["kind"]]
        eid = "g.%s.%s.%s.%s" % (g["co"], g["drug"], g["kind"], hashlib.md5((g["win"] + (g.get("ind") or "")).encode("utf-8")).hexdigest()[:6])
        if eid in ev:
            continue
        ev[eid] = {"id": eid, "kind": g["kind"], "drug": g["drug"], "title": "%s %s（%s）" % (name, kn, (g.get("ind") or "")[:40]),
                   "s": a, "e": b, "p": p, "basis": "company", "grade": "B", "from": "guidance", "past": False, "w": 2,
                   "note": "公司原话：%s（%s）" % (g["said"], g.get("t") or ""), "q": None,
                   "src": [{"u": g.get("u"), "n": g.get("t") or "公司申报", "q": (g.get("quote") or "")[:300]}]}


def add_registry_events(cx, ev):
    """III 期 / 已申报却没有登记揭晓的药：按药名在 ClinicalTrials.gov 找到、核对过是这个药和这家公司申办的 III 期试验，
    按主要完成日 + 1~4 个月推一个读出窗口（C 级，和已有试验的登记推算同一规则）。已有同一个登记号的事件不重复加。"""
    known = {(cx.trials.get(e.get("trial") or "") or {}).get("nct") for e in ev.values()} | {e.get("nct") for e in ev.values()}
    lg = cx.cfg["lags"]["pcd_to_topline"]
    for drug, recs in ((cx.discovered or {}).get("drugs") or {}).items():
        if drug not in cx.drugs:
            continue
        for r in recs[:3]:
            if r["nct"] in known or r.get("status") not in ("RECRUITING", "ACTIVE_NOT_RECRUITING", "NOT_YET_RECRUITING", "ENROLLING_BY_INVITATION", "COMPLETED"):
                continue
            a0, b0, _ = parse_win(r["pcd"][:7])
            a, b = add_months(a0, lg["min"]), add_months(b0, lg["max"])
            if b < cx.today:
                continue
            name = cx.drugs[drug].get("name") or drug
            tn = r.get("acronym") or r["nct"]
            ev["reg." + r["nct"]] = {
                "id": "reg." + r["nct"], "kind": "readout", "drug": drug, "title": "%s %s 读出（登记推算）" % (name, tn), "tn": tn,
                "s": a, "e": b, "p": "Q", "basis": "registry", "grade": "C", "from": "registry", "past": False, "w": 2, "nct": r["nct"],
                "note": "按登记主要完成日 %s（%s）+ 1~4 个月推算；公司给出时间后替换。试验：%s" % (r["pcd"], {"ACTUAL": "实际", "ESTIMATED": "预计"}.get(r.get("pcd_type"), r.get("pcd_type") or ""), (r.get("title") or "")[:120]),
                "src": [{"u": "https://clinicaltrials.gov/study/%s" % r["nct"], "n": "ClinicalTrials.gov %s" % r["nct"]}], "reg_status": r.get("status")}
            known.add(r["nct"])


def discover_targets(cx, ev):
    """要去 ClinicalTrials.gov 找试验的药：股票清单里公司的 III 期 / 已申报药，还没有登记任何接下来的读出、递交或审批。"""
    out = []
    for t in cx.tk["tickers"]:
        info = pipeline_of(cx, t)
        sponsors = [w for w in re.split(r"[\s,/&]+", t.get("en") or "") if len(w) >= 4 and w.lower() not in
                    ("pharma", "pharmaceuticals", "therapeutics", "biotherapeutics", "medicine", "medicines", "holdings", "group", "company")]
        for a in info.get("assets") or []:
            if a["ph"] not in ("p3", "filed") or _has_upcoming(ev, a["id"], KEY_KINDS):
                continue
            d0 = cx.drugs.get(a["id"], {})
            names = [x for x in [d0.get("en"), d0.get("name")] + list(cx.drug_names.get(a["id"], [])) if x]
            out.append({"drug": a["id"], "names": names, "sponsors": sponsors, "t": t["id"]})
    return out


def ep_out(x):
    o = {"ep": x.get("name")}
    for k1, k2 in (("arm", "arm"), ("control", "ctrl"), ("hr", "hr"), ("ci_lo", "lo"), ("ci_hi", "hi"), ("unit", "unit"), ("diff", "diff"), ("note", "note"), ("p", "pv")):
        if x.get(k1) is not None:
            o[k2] = x[k1]
    if x.get("arm_nr"):
        o["arm"] = "未达到"
    return o


def summarize_eps(eps):
    out = []
    for x in eps:
        seg = x.get("name", "")
        if x.get("arm") is not None and x.get("control") is not None:
            seg += " %s 对 %s%s" % (x["arm"], x["control"], {"mo": " 个月", "%": "%"}.get(x.get("unit"), ""))
        elif x.get("arm_nr"):
            seg += " 未达到 对 %s 个月" % x.get("control")
        if x.get("diff") is not None:
            seg += " 多 %s 个月" % x["diff"]
        if x.get("hr") is not None:
            seg += "，HR %s" % x["hr"]
            if x.get("ci_lo"):
                seg += "（%s–%s）" % (x["ci_lo"], x["ci_hi"])
        out.append(seg)
    return "；".join(out)


def curated_to_event(cx, c):
    k = c["kind"]
    e = {"id": c["id"], "kind": k, "title": c.get("title"), "q": c.get("q"), "from": "curated", "grade": c.get("grade", "B"),
         "basis": c.get("basis", "company"), "w": c.get("w", 2), "note": c.get("note"), "src": c.get("src", []),
         "chain": c.get("chain"), "stage": c.get("stage", 0), "conf": c.get("conf"), "region": c.get("region"), "app": c.get("app")}
    if c.get("drug"):
        e["drug"] = c["drug"]
    if c.get("x"):
        e["drug"] = c["x"]
    if c.get("drug_name"):
        e["dn"] = c["drug_name"]
    if c.get("trial"):
        e["trial"] = c["trial"]
        t = cx.trials.get(c["trial"])
        if t:
            e.setdefault("tn", t["name"])
            e.setdefault("drug", t["drug"])
            for k1, k2 in (("dis", "dis"), ("sub", "sub"), ("setting", "set"), ("arena", "ar"), ("ctrl_rx", "ctrl_rx"), ("arm_rx", "arm_rx")):
                if t.get(k1):
                    e[k2] = t[k1]
    if c.get("trial_name"):
        e["tn"] = c["trial_name"]
    for k1, k2 in (("dis", "dis"), ("sub", "sub"), ("setting", "set"), ("arena", "ar")):
        if c.get(k1):
            e[k2] = c[k1]
    e["fam"] = c.get("family") or family_of(e.get("tn"))
    if c.get("date"):
        a = d(c["date"])
        e.update(s=a, e=a, p="D", date=c["date"])
    elif c.get("win"):
        a, b, p = parse_win(c["win"])
        e.update(s=a, e=b, p=p)
    elif c.get("pcd"):
        a, b, p = parse_win(c["pcd"])
        lg = cx.cfg["lags"]["pcd_to_topline"]
        e.update(s=add_months(a, lg["min"]), e=add_months(b, lg["max"]), p="Q", pcd=c["pcd"])
    else:
        e.update(s=None, e=None, p="O")
    if c.get("disclosed"):
        e["disc"] = c["disclosed"]
    for k1 in ("ind", "ty", "acc", "cnk", "asof"):  # 适应症短名、审批类型（new / ext / min）、国内受理日、国内审评类别、这个日期是哪天核对的
        if c.get(k1):
            e[k1] = c[k1]
    oc = c.get("outcome")
    if oc:
        e["res"] = oc.get("res")
        e["rt"] = oc.get("text")
        if oc.get("eps"):
            e["eps"] = oc["eps"]
    e["past"] = bool(oc and oc.get("res") not in (None, "pending")) or (e.get("date") and d(e["date"]) <= cx.today and k not in ("decision",) and oc is None and False)
    if e.get("s") and e.get("e") and e["e"] < cx.today and not oc:
        # 已过去但没写结果：按已发生的“信息”类处理（会议、法定日等）或标为待核
        if k in ("nrdl", "cms", "earnings", "deal", "present", "corp", "policy"):
            e["past"] = True
            e["res"] = e.get("res") or "info"
    hist = []
    for h in c.get("hist") or []:
        when, early = parse_asof(h["asof"])
        a, b, p = parse_win(h["win"])
        hist.append({"a": iso(when), "early": early, "s": iso(a), "e": iso(b), "p": p, "by": h.get("by"), "src": h.get("src"), "b": h.get("basis", "company")})
    e["hist"] = hist
    e["mv"] = c.get("moves") or []
    e["ex_extra"] = c.get("exp") or []
    e["cond"] = c.get("cond", False)
    return e


# ---------------------------------------------------------------- 推算（揭晓链）

def area_confs(cx, dis):
    area = cx.cal["area_of"].get(dis)
    if not area:
        return []
    return sorted([c for c in cx.cal["conferences"] if area in c["areas"] and c.get("tier") == 1], key=lambda c: c["start"])


def derive(cx, ev):
    T = cx.today
    L = cx.cfg["lags"]
    gap = cx.cfg["congress"]["min_gap_days"]
    new = []
    have_present = {e.get("chain") for e in ev.values() if e["kind"] == "present"}
    for e in list(ev.values()):
        if e["kind"] != "readout" and e["kind"] != "filing":
            continue
        if e["kind"] == "readout":
            big = e.get("w", 2) >= 3
            if not big or not e.get("s") or e["p"] == "O":
                continue
            recent_past = e.get("past") and e["e"] and (T - e["e"]).days <= 120
            if e.get("past") and not recent_past:
                continue
            s0 = max(e["s"], T) if not e.get("past") else e["s"]
            e0 = e["e"] or s0
            confs = area_confs(cx, e.get("dis"))
            chain = e.get("chain") or ("t:" + e["id"])
            e["chain"] = chain
            # 全文
            if confs and chain not in have_present:
                lo = max(s0 + dt.timedelta(days=gap), T)
                hi = max(e0 + dt.timedelta(days=gap), T)
                first = next((c for c in confs if d(c["start"]) >= lo), None)
                last = next((c for c in confs if d(c["start"]) >= hi), None)
                if first:
                    ps, pe = d(first["start"]), d(last["end"]) if last else None
                    names = first["name"] if (not last or last["id"] == first["id"]) else "%s ~ %s" % (first["name"], last["name"])
                    new.append(mk_derived(e, "present", "预计全文：%s" % names, ps, pe, prec_of_span(ps, pe) if pe else "O",
                                          "顶线最早 / 最晚可能日各加 %d 天后的第一个%s大会" % (gap, {"lung": "肺癌", "breast": "乳腺癌", "obesity": "代谢", "heme": "血液", "cv": "心血管"}.get(cx.cal["area_of"].get(e.get("dis")), "")),
                                          stage=e.get("stage", 0) + 1, conf=first["id"] if (not last or last["id"] == first["id"]) else None, cx=cx))
            if e.get("past"):
                continue
            # 递交 → 决定（只对未来的、重要的顶线）
            if e.get("w", 2) < 3 and not e.get("ar"):
                continue
            lg = L["topline_to_filing"]
            fs, fe = add_months(s0, lg["min"]), add_months(e0, lg["max"])
            f = mk_derived(e, "filing", "（若成功）递交上市申请", fs, fe, prec_of_span(fs, fe), "顶线 + %d~%d 个月" % (lg["min"], lg["max"]), stage=e.get("stage", 0) + 2, cx=cx)
            f["region"] = "us"
            new.append(f)
            app = "filing_to_decision_supplement" if e.get("drug") in cx.us_approved else "filing_to_decision_original_any"
            lg2 = L[app]
            ds, de = add_months(fs, lg2["min"]), add_months(fe, lg2["max"])
            g = mk_derived(e, "decision", "（若递交）FDA 决定", ds, de, prec_of_span(ds, de), "递交 + %d~%d 个月（%s）" % (lg2["min"], lg2["max"], lg2["why"]), stage=e.get("stage", 0) + 3, cx=cx)
            g["region"] = "us"
            new.append(g)
        else:  # 公司指引的递交 → 决定
            if e.get("past") or not e.get("s"):
                continue
            app = "filing_to_decision_" + (e.get("app") or ("supplement" if e.get("drug") in cx.us_approved else "original_any"))
            app = app.replace("filing_to_decision_original_cnpv", "filing_to_decision_cnpv_possible")
            lg2 = L[app]
            ds, de = add_months(e["s"], lg2["min"]), add_months(e["e"], lg2["max"])
            g = mk_derived(e, "decision", "FDA 决定", ds, de, prec_of_span(ds, de), "递交 + %d~%d 个月（%s）" % (lg2["min"], lg2["max"], lg2["why"]), stage=e.get("stage", 0) + 1, cx=cx)
            g["region"] = "us"
            new.append(g)
    for g in new:
        ev[g["id"]] = g


def mk_derived(up, kind, label, s, e, p, why, stage, conf=None, cx=None):
    name = up.get("tn") or up.get("dn") or (cx.drugs.get(up.get("drug") or "", {}).get("name") if cx else None) or up.get("title")
    return {"id": "%s~%s" % (up["id"], kind), "kind": kind, "title": "%s · %s" % (name, label), "q": up.get("q"), "s": s, "e": e, "p": p,
            "basis": "rule", "grade": "C", "past": False, "der": why, "up": up["id"], "chain": up.get("chain"), "stage": stage, "cond": kind != "present" or not up.get("past"),
            "drug": up.get("drug"), "dn": up.get("dn"), "trial": up.get("trial"), "tn": up.get("tn"), "fam": up.get("fam"), "dis": up.get("dis"), "sub": up.get("sub"),
            "set": up.get("set"), "ar": up.get("ar"), "w": max(1, up.get("w", 2) - 1), "src": [], "from": "rule", "conf": conf,
            "ctrl_rx": up.get("ctrl_rx"), "arm_rx": up.get("arm_rx"), "ex_extra": up.get("ex_extra", [])}


# ---------------------------------------------------------------- 暴露（股票）与状态

def exposures(cx, e):
    out = {}

    def add(t, kind, why):
        if not t or t not in cx.tickers:
            return
        cur = out.get(t)
        rank = ["own", "partner", "investor", "control", "rival", "class"]
        if cur and rank.index(cur["k"]) <= rank.index(kind):
            return
        out[t] = {"t": t, "k": kind, "why": why}

    drug = e.get("drug")
    if drug:
        info = cx.drugs.get(drug, {})
        for c in info.get("cos", []):
            add(cx.co2t.get(c), "own", "药物权益方（%s）" % cx.coname.get(c, c))
        for l in cx.links.get(drug, []):
            add(cx.co2t.get(l["c"]), l["kind"], l["role"])
        for x in cx.ent.get("dl", []):
            if x.get("drug") == drug and x.get("status") == "active":
                for c in (x.get("licensor"), x.get("licensee")):
                    add(cx.co2t.get(c), "partner", "授权交易（%s）" % x["id"])
    for rx_key, kind in (("arm_rx", "partner"), ("ctrl_rx", "control")):
        rx = cx.regimens.get(e.get(rx_key) or "")
        if rx:
            for dg in rx.get("drugs") or []:
                if dg == drug:
                    continue
                for c in cx.drugs.get(dg, {}).get("cos", []):
                    add(cx.co2t.get(c), kind, ("联用药 %s" if kind == "partner" else "对照方案 %s") % rx["name"])
    for x in e.get("ex_extra") or []:
        t = x.get("t")
        if t not in cx.tickers:
            cx.issue("warn", e["id"], "暴露里的股票 %s 不在股票登记里" % t)
            continue
        out[t] = {"t": t, "k": x["kind"], "why": x.get("why") or ROLE[x["kind"]]}
    # 同机制映射：同类里其他药的上市公司
    m = e.get("mech")
    if m and m not in ("other", "io_mab"):
        for dg, info in cx.drugs.items():
            if dg == drug or cx.mech_of(dg) != m:
                continue
            for c in list(info.get("cos", [])) + [l["c"] for l in cx.links.get(dg, [])]:
                add(cx.co2t.get(c), "class", "同机制：%s" % info.get("name"))
    return sorted(out.values(), key=lambda x: ["own", "partner", "investor", "control", "rival", "class"].index(x["k"]))


def status_of(cx, e):
    T = cx.today
    near = cx.cfg["overdue"]["near_days"]
    if e.get("past"):
        return "done"
    if e.get("res") == "pending":
        return "due"
    if not e.get("s"):
        return "open"
    if e.get("e") and e["e"] < T:
        return "overdue"
    if e.get("e") and (e["e"] - T).days <= near and e["s"] <= T:
        return "closing"
    if e.get("p") == "D" and 0 <= (e["s"] - T).days <= 14:
        return "imminent"
    return "upcoming"


def punctuality(cx, e):
    if not e.get("hist") or not e.get("past") or not e.get("s"):
        return None
    actual = e["s"]
    lead = cx.cfg["punctuality"]["lead_days"]
    cand = [h for h in e["hist"] if h.get("s") and d(h["a"]) <= actual - dt.timedelta(days=lead)]
    if not cand:
        return None
    h = cand[-1]
    hs, he = d(h["s"]), d(h["e"]) if h.get("e") else None
    tol = dt.timedelta(days=7 if h.get("p") == "D" else 0)
    if actual < hs - tol:
        r = "early"
    elif he and actual > he:
        r = "late"
    else:
        r = "ontime"
    return {"r": r, "ref": h["by"], "ref_s": h["s"], "ref_e": h["e"]}


# ---------------------------------------------------------------- 先例：确定性召回（模型再从候选里挑）

CLIN_KINDS = ("readout", "interim", "update", "present", "decision", "filing")


def is_upcoming_clinical(e):
    return (not e.get("past")) and e.get("from") != "rule" and e["kind"] in CLIN_KINDS and e.get("drug") and e.get("dis")


def is_past_result(e):
    return e.get("past") and e["kind"] in ("readout", "interim", "update", "present", "decision") and e.get("drug") and \
        (e.get("eps") or e.get("res") in ("pos", "neg", "mixed", "crl"))


def pop_key(e):
    return e.get("ar") or ((e.get("dis"), e.get("sub"), e.get("set")) if e.get("dis") and e.get("sub") and e.get("set") else None)


def gkey(c):
    """先例分组：同一试验的读出与更新算一组；监管决定单独成组"""
    return (c.get("trial") or c.get("tn") or c["id"], c["kind"] == "decision")


def candidates(cx, ev, e):
    W = cx.cfg["precedent"]["weights"]
    ctrl = cx.regimens.get(e.get("ctrl_rx") or "") or {}
    ctrl_drugs = set(ctrl.get("drugs") or [])
    out = []
    for c in ev.values():
        if c is e or not is_past_result(c):
            continue
        f, sc = [], 0.0
        if e.get("trial") and c.get("trial") == e.get("trial"):
            f.append("同一试验"); sc += W["same_trial"]
        elif c.get("drug") == e.get("drug"):
            f.append("同药"); sc += W["same_drug"]
        if e.get("ctrl_rx") and c.get("arm_rx") == e.get("ctrl_rx"):
            f.append("对照方案的成绩"); sc += W["control_benchmark"]
        elif c.get("drug") in ctrl_drugs and c.get("dis") == e.get("dis") and c.get("set") == e.get("set"):
            f.append("对照药的成绩"); sc += W["control_benchmark"] / 2
        if e.get("mech") and c.get("mech") == e.get("mech") and c.get("drug") != e.get("drug"):
            f.append("同机制"); sc += W["same_mech"]
        elif set(e.get("tg") or []) & set(c.get("tg") or []) and c.get("drug") != e.get("drug"):
            f.append("共享靶点"); sc += W["shared_target"]
        if pop_key(e) and pop_key(c) == pop_key(e):
            f.append("同一群病人"); sc += W["same_pop"]
        elif c.get("dis") == e.get("dis"):
            f.append("同疾病"); sc += W["same_dis"]
            if c.get("set") and c.get("set") == e.get("set"):
                sc += W["same_setting"]
        if e.get("fam") and c.get("fam") == e.get("fam") and "同一试验" not in f:
            f.append("同系"); sc += W["same_family"]
        if c.get("res") in ("neg", "crl", "mixed"):
            sc += W["negative_bonus"]
        if c["kind"] == "decision" and c.get("res") == "crl" and c.get("drug") == e.get("drug"):
            f.append("同药监管反例"); sc += W["regulatory_counter"]
        if sc >= 2.5:
            out.append({"id": c["id"], "s": round(sc, 1), "f": f, "_t": gkey(c), "_k": 0 if c["kind"] == "readout" else 1})
    groups = {}
    for x in out:  # 同一试验只留一条（优先主读出），分数取组内最高，免得 OS / PFS 更新挤占名额
        groups.setdefault(x["_t"], []).append(x)
    res = []
    for g in groups.values():
        rep = sorted(g, key=lambda x: (x["_k"], -x["s"]))[0]
        res.append({"id": rep["id"], "s": max(x["s"] for x in g), "f": rep["f"]})
    res.sort(key=lambda x: (-x["s"], x["id"]))
    return res[: cx.cfg["precedent"]["top_k"]]


def attach_precedents(cx, ev):
    import os as _os
    pj = load("data/precedents.json") if _os.path.exists(D("data/precedents.json")) else {"items": {}}
    alias = {e.get("cid"): e["id"] for e in ev.values() if e.get("cid")}
    lim = cx.cfg["precedent"]["limits"]
    for e in ev.values():
        if is_upcoming_clinical(e):
            e["cand"] = candidates(cx, ev, e)
    for key, it in pj.get("items", {}).items():
        eid = alias.get(key, key)
        e = ev.get(eid)
        if not e:
            cx.issue("error", key, "先例判断指向不存在的事件")
            continue
        links = []
        pool = set()
        texts = [e.get("title") or "", e.get("q") or "", e.get("rt") or "", e.get("note") or "", e.get("pop") or "", e.get("tn") or "", json.dumps(e.get("eps") or [], ensure_ascii=False)]
        for l in it.get("links", []):
            pid = alias.get(l["p"], l["p"])
            pe = ev.get(pid)
            if not pe or not pe.get("past"):
                cx.issue("error", key, "先例 %s 不存在或尚未揭晓" % l["p"])
                continue
            cand_ids = {x["id"] for x in e.get("cand", [])}
            cand_groups = {gkey(ev[x]) for x in cand_ids}
            # 候选只给待揭晓的事件算；事件揭晓后没有候选，判断是揭晓前做的、当时已核对过，不再比
            if "cand" in e and pid not in cand_ids and gkey(pe) not in cand_groups:
                cx.issue("warn", key, "先例 %s 不在确定性候选里（模型越界挑选，请人工确认）" % l["p"])
            texts += [pe.get("title") or "", pe.get("rt") or "", json.dumps(pe.get("eps") or [], ensure_ascii=False), pe.get("tn") or "", pe.get("pop") or ""]
            for sib in ev.values():  # 同一试验的其它结果（如 OS 更新）里的数字也算
                if pe.get("trial") and sib.get("trial") == pe.get("trial") and sib.get("past"):
                    texts += [sib.get("rt") or "", json.dumps(sib.get("eps") or [], ensure_ascii=False)]
            if len(l.get("why", "")) > lim["why"]:
                cx.issue("warn", key, "先例理由超过 %d 字" % lim["why"])
            links.append(dict(l, p=pid))
            pool.add(pid)
        blob = " ".join(texts)
        for fld in ("line", "bar"):
            if len(it.get(fld, "")) > lim[fld]:
                cx.issue("warn", key, "%s 超过 %d 字" % (fld, lim[fld]))
        for fld_text in [it.get("line", ""), it.get("bar", "")] + [l.get("why", "") for l in links]:
            for num in re.findall(r"\d+(?:\.\d+)?", fld_text):
                if num not in blob and not re.fullmatch(r"20\d\d|[1-9]", num):
                    cx.issue("error", key, "数字 %s 在事件和所引先例里找不到（模型不得自带数字）" % num)
        e["pre"] = {"line": it.get("line"), "bar": it.get("bar"), "links": links, "by": pj.get("by"), "at": pj.get("at"), "v": pj.get("version")}
        for pid in pool:
            if e["id"] not in ev[pid].setdefault("cited", []):
                ev[pid]["cited"].append(e["id"])


# ---------------------------------------------------------------- 简报层（模型维护、代码把关）

def evidence_blob(cx, ev, e):
    """一条事件能引用的全部文字：自身、先例、候选，以及它们同一试验的其它结果。读法里的数字必须出自这里。"""
    def txt(x):
        names = [cx.regimens.get(x.get(k), {}).get("name", "") for k in ("arm_rx", "ctrl_rx") if x.get(k)]
        return " ".join([x.get("title") or "", x.get("q") or "", x.get("rt") or "", x.get("note") or "", x.get("pop") or "",
                         x.get("tn") or "", x.get("dn") or "", json.dumps(x.get("eps") or [], ensure_ascii=False),
                         iso(x.get("s")) or "", iso(x.get("e")) or "", iso(x.get("d")) or ""] + names)
    ids = [l["p"] for l in (e.get("pre") or {}).get("links", [])] + [c["id"] for c in e.get("cand", [])]
    parts = [txt(e)]
    trials = set()
    for i in ids:
        p = ev.get(i)
        if p:
            parts.append(txt(p))
            if p.get("trial"):
                trials.add(p["trial"])
    if e.get("trial"):
        trials.add(e["trial"])
    for x in ev.values():
        if x.get("trial") in trials and x.get("past"):
            parts.append(txt(x))
    return " ".join(parts)


def bad_numbers(text, blob):
    return [n for n in re.findall(r"\d+(?:\.\d+)?", text or "") if n not in blob and not re.fullmatch(r"20\d\d|[1-9]", n)]


def attach_digest(cx, ev):
    path = D("data/digest.json")
    dj = load("data/digest.json") if os.path.exists(path) else {"items": {}}
    cx.digest_meta = {k: dj.get(k) for k in ("version", "by", "at")}
    cfg = cx.cfg["digest"]
    lim = cfg["limits"]
    alias = {e.get("cid"): e["id"] for e in ev.values() if e.get("cid")}
    for key, it in dj.get("items", {}).items():
        eid = alias.get(key, key)
        e = ev.get(eid)
        if not e:
            cx.issue("error", key, "简报读法指向不存在的事件")
            continue
        blob = evidence_blob(cx, ev, e)
        for f, n in lim.items():
            if len(it.get(f) or "") > n:
                cx.issue("error", key, "简报 %s 超过 %d 字：%s" % (f, n, it.get(f)))
            for num in bad_numbers(it.get(f), blob):
                cx.issue("error", key, "简报 %s 的数字 %s 在本条事件、先例和候选里都找不到" % (f, num))
        tks = {x["t"] for x in e.get("ex", [])}
        for t in it.get("tk", []):
            if t not in tks:
                cx.issue("error", key, "简报股票 %s 不在这条事件的股票里" % t)
        if len(it.get("tk", [])) > cfg["max_tk"]:
            cx.issue("error", key, "简报股票超过 %d 只" % cfg["max_tk"])
        if it.get("odds", "na") not in ("high", "mid", "low", "na"):
            cx.issue("error", key, "把握只能是 high / mid / low / na")
        stale = None
        if not e.get("past") and it.get("win") and it["win"] != fmt_win(e):
            stale = "时间窗变了（写读法时 %s，现在 %s）" % (it["win"], fmt_win(e))
        elif e.get("past") and it.get("upcoming"):
            stale = "已经揭晓，读法还是揭晓前写的"
        if stale:
            cx.issue("warn", key, "读法待复核：" + stale)
        e["dg"] = {k: it.get(k) for k in ("h", "say", "odds", "bar", "look", "num", "tk", "chg", "at") if it.get(k)}
        if stale:
            e["dg"]["stale"] = stale
    T = cx.today
    for e in ev.values():
        if is_upcoming_clinical(e) and e.get("w", 1) >= 2 and not e.get("dg") and e.get("s") and (e["s"] - T).days <= cfg["need_within_days"]:
            cx.issue("info", e.get("cid") or e["id"], "一年内的临床揭晓还没有简报读法（cat.py digest-brief）")


# ---------------------------------------------------------------- 核对

def check(cx, ev):
    T = cx.today
    for e in ev.values():
        if e.get("from") in ("curated", "pyramid+curated") and not e.get("src"):
            cx.issue("error", e["id"], "人工事件没有来源")
        if e.get("from") == "curated" and e.get("basis") in ("company", "official", "statutory") and not any(s.get("u") or s.get("n") for s in e.get("src", [])):
            cx.issue("error", e["id"], "依据是公司 / 官方，但没有原文链接")
        st = e.get("status")
        if st == "overdue":
            cx.issue("warn", e["id"], "已过窗口末端（%s）仍未揭晓：去找最新指引，或标记推迟" % iso(e.get("e")))
        if st == "due":
            cx.issue("warn", e["id"], "目标日已过，结果待核")
        if st == "closing":
            cx.issue("info", e["id"], "窗口只剩 %d 天" % (e["e"] - T).days)
        if e.get("grade") == "C" and e.get("from") == "curated" and not e.get("past"):
            cx.issue("info", e["id"], "C 级（第三方或历史同期），找到公司 / 官方原文后升级")
        if e.get("from") != "rule" and not e.get("past") and e.get("p") == "O" and e.get("w", 1) >= 2:
            cx.issue("info", e["id"], "时间未公布")
        for x in e.get("mv") or []:
            if x.get("t") not in cx.tickers:
                cx.issue("error", e["id"], "股价记录的股票 %s 不在登记里" % x.get("t"))
        if e.get("past") and e.get("from") == "curated" and not e.get("res"):
            cx.issue("warn", e["id"], "已发生但没写结果")


# ---------------------------------------------------------------- 主流程

def rule_earnings(cx, ev):
    """每家公司接下来约 4 次财报：按上市地的法定期限推一个窗口（规则推算，C 级）。已有确认日期的财报不重复。"""
    T = cx.today
    import calendar as _cal
    def mend(y, m):
        while m > 12:
            y, m = y + 1, m - 12
        while m < 1:
            y, m = y - 1, m + 12
        return dt.date(y, m, _cal.monthrange(y, m)[1])
    have = {}
    for e in ev.values():
        if e["kind"] == "earnings" and e.get("s"):
            for x in e.get("ex") or []:
                have.setdefault(x["t"], []).append(e["s"])
    n = 0
    for t in cx.tk["tickers"]:
        tid = t["id"]
        reg = "HK" if tid.endswith(".HK") else "CN" if tid.endswith((".SH", ".SZ")) else "JP" if tid.endswith(".T") or tid == "TAK" else "EU" if t.get("cat") == "big_pharma_eu" or t.get("region") == "EU" else "US"
        fy = t.get("fy_end") or (3 if reg == "JP" else 12)
        for k in range(-2, 6):
            qe = mend(T.year, fy + 3 * k)
            qi = ((qe.month - fy - 1) % 12) // 3 + 1
            fy_year = qe.year + (1 if qe.month > fy else 0)
            annual = qi == 4
            if reg == "US":
                a, b = (20, 60) if annual else (18, 40)
            elif reg == "EU":
                a, b = (20, 50)
            elif reg == "JP":
                a, b = (25, 45)
            elif reg == "HK":
                if qi not in (2, 4):
                    continue
                a, b = (60, 90) if annual else (40, 62)
            else:
                a, b = {1: (15, 30), 2: (40, 62), 3: (15, 31), 4: (80, 120)}[qi]
            s0, e0 = qe + dt.timedelta(days=a), qe + dt.timedelta(days=b)
            if e0 < T or (s0 - T).days > 400:
                continue
            if any(abs((d - s0).days) < 45 for d in have.get(tid, [])):
                continue
            label = "%d 年%s" % (fy_year, "年报" if annual else {1: "一季报", 2: "中报" if reg in ("HK", "CN") else "二季报", 3: "三季报"}[qi])
            eid = "earn.%s.%d%s" % (slug_id(tid), fy_year, qi)
            ev[eid] = {"id": eid, "kind": "earnings", "title": "%s %s" % (t["name"], label), "s": s0, "e": e0, "p": "M",
                       "basis": "rule", "grade": "C", "from": "earnrule", "past": False, "w": 1, "cat": "corp",
                       "q": "按%s法定期限推算的窗口；公司确认日期后替换" % {"US": "美国 SEC", "EU": "欧洲惯例", "JP": "东京交易所", "HK": "港交所", "CN": "沪深交易所"}[reg],
                       "ex": [{"t": tid, "k": "own", "why": "自有"}], "punct": None}
            ev[eid]["status"] = status_of(cx, ev[eid])
            n += 1
    return n


def slug_id(x):
    return re.sub(r"[^a-z0-9]+", "_", str(x).lower()).strip("_")


def apply_registry(cx, ev, snap=None):
    """登记号 → 读出窗口：没有公司指引的读出，用 ClinicalTrials.gov 的主要完成日推一个窗口（完成日 + 1~4 个月，C 级）。
    快照由 `cat.py sync ctgov` 生成（建议放在能联网的 GitHub Actions 里每天跑）。"""
    if snap is None:
        path = D("data/_ctgov_snapshot.json")
        if not os.path.exists(path):
            return 0
        snap = load("data/_ctgov_snapshot.json")
    trials = cx.trials if isinstance(cx.trials, dict) else {t["id"]: t for t in cx.trials}
    lg = cx.cfg["lags"]["pcd_to_topline"]
    n = 0
    for e in ev.values():
        if e.get("past") or e["kind"] not in ("readout", "interim") or e.get("basis") in ("company", "official", "statutory") and e.get("s"):
            continue
        nct = (trials.get(e.get("trial") or "") or {}).get("nct")
        rec = snap.get(nct) if nct else None
        if not rec or not rec.get("pcd") or rec.get("status") in ("TERMINATED", "WITHDRAWN", "SUSPENDED"):
            continue
        a, b, p = parse_win(rec["pcd"][:7])
        e.update(s=add_months(a, lg["min"]), e=add_months(b, lg["max"]), p="Q", basis="registry", grade="C",
                 note="按登记主要完成日 %s（%s）+ 1~4 个月推算；公司给出时间后替换" % (rec["pcd"], {"ACTUAL": "实际", "ESTIMATED": "预计"}.get(rec.get("pcd_type"), rec.get("pcd_type") or "")),
                 nct=nct, reg_status=rec.get("status"), reg_updated=rec.get("updated"))
        e["status"] = status_of(cx, e)
        n += 1
    return n


# ---------- 时间线索：把“什么时候”尽量说准（agent/timing 每天读 SEC 文件全文、EMA、FDA、国内受理公告） ----------
# 疾病 → 原话里会出现的英文写法（config/dis_words.json）。只用来判断“这句话说的是不是同一个适应证”，认不出就不算同一个。
_DW = load("config/dis_words.json")
DIS_ZH, IND_KEY = _DW["zh"], _DW["key"]
_DIS_RX = {k: re.compile(r"\b(?:%s)" % v, re.I) for k, v in _DW["en"].items()}
TM_KIND = {"decision": ("decision",), "readout": ("readout", "interim"), "filing": ("filing",), "adcom": ("adcom",)}
TM_NAME = {"decision": "监管决定", "readout": "数据读出", "filing": "递交上市申请", "adcom": "FDA 专家会"}
REG_ZH = {"us": "FDA", "eu": "欧盟", "cn": "中国", "jp": "日本"}


def _tn(s):
    return re.sub(r"[^a-z0-9]", "", re.sub(r"（.*?）|\(.*?\)|\b(?:SQ|NSQ)\b", "", s or "").lower())


def ev_dis(e):
    """事件的适应证键：事件自带的疾病，没有就从适应症短名、标题里认。"""
    if e.get("dis"):
        return {e["dis"]}
    t = (e.get("ind") or "") + (e.get("title") or "")
    got = {k for k, w in IND_KEY if w in t}
    return got or {k for k, rx in _DIS_RX.items() if rx.search(t)}


def _days(a, b):
    return (b - a).days if a and b else 9999


def _hist_add(e, asof, s, t, p, by, u, basis="company"):
    e.setdefault("hist", [])
    if not any(h.get("s") == iso(s) and h.get("e") == iso(t) and h.get("a") == asof for h in e["hist"]):
        e["hist"].append({"a": asof, "early": False, "s": iso(s), "e": iso(t), "p": p, "by": by, "src": u, "b": basis})
        e["hist"].sort(key=lambda h: h["a"])


def _tm_src(e, g):
    n = "%s（%s）" % (g.get("form") or "公司文件", g.get("filed"))
    if not any(x.get("u") == g["u"] for x in e.get("src") or []):
        e["src"] = [{"u": g["u"], "n": n, "q": (g.get("quote") or "")[:300]}] + list(e.get("src") or [])


def bounds2(win):
    a, b, _ = parse_win(win)
    return a, b


def tm_match(ev, g, idx):
    """一组时间说法 → 对应的待揭晓事件。返回 (事件, 原因)；对不准时事件为 None。"""
    c = [e for e in idx.get(g["drug"], []) if e["kind"] in TM_KIND[g["kind"]] and not e.get("past") and (not g.get("reg") or not e.get("region") or e["region"] == g["reg"])]
    if not c:
        return None, "没有对应的事件"
    if g.get("hard") and g["s"] == g["e"]:                       # 写死的目标日：日期一样的就是同一件事；只有一个时间窗装得下它的，也是
        for test in (lambda e: e.get("s") == e.get("e") == d(g["s"]), lambda e: e.get("s") and e.get("e") and e["s"] <= d(g["s"]) <= e["e"]):
            hit = [e for e in c if test(e)]
            if len(hit) == 1:
                return hit[0], ""
    if g.get("trial"):
        same = [e for e in c if e.get("tn") and _tn(e["tn"]) == _tn(g["trial"])]
        if len(same) == 1:
            return same[0], ""
        if len(same) > 1:                                          # 同一试验分鳞癌、非鳞癌两个队列
            q = g.get("quote") or ""
            nsq = bool(re.search(r"non-?\s?squamous", q, re.I))
            sq = bool(re.search(r"(?<!non-)(?<!non )(?<!non)squamous", q, re.I))
            co = [e for e in same if re.search(r"\bNSQ\b" if nsq else r"\bSQ\b", e["tn"])] if nsq != sq else []
            if len(co) == 1:
                return co[0], ""
            return None, "同一试验有几个待揭晓"
        c = [e for e in c if not e.get("tn")]
        if not c:
            return None, "试验对不上"
    said = {k for k, rx in _DIS_RX.items() if rx.search((g.get("quote") or "") + " " + (g.get("ctx") or ""))}
    if said:
        hit = [e for e in c if ev_dis(e) & said]
        if len(hit) == 1:
            return hit[0], ""
        if hit:
            return None, "同一适应证有几个待揭晓"
        c = [e for e in c if not ev_dis(e)]
        if not c:
            return None, "适应证对不上"
    if len(c) == 1 and (g.get("hard") or g.get("reg") or len([e for e in idx.get(g["drug"], []) if not e.get("past")]) == 1):
        return c[0], ""
    return None, "这个药有几个待揭晓，原话没写是哪个"


def apply_timing(cx, ev, tm=None):
    """用公司文件里的原话、官方记录和国内受理日，把待揭晓事件的时间收窄、改期或确认。
    规矩：只用对得准的（同一个药、同一类事，试验名或适应证也对得上，或者只有这一个待揭晓）；带“可能”“如果”的不拿来改；
    对不准的、互相矛盾的、像是已经有结果的，全部列进 dist/timing_todo.md 由维护会话去查，不自动改。"""
    tm = cx.timing if tm is None else tm
    cx.tm = {"todo": [], "log": []}
    if not tm:
        return
    T, todo, log = cx.today, cx.tm["todo"], cx.tm["log"]
    covered = {i for c in cx.cur["events"] for i in c.get("covers") or []}        # 人工事件已经写明取代的，不再自动生成
    idx = {}
    for e in ev.values():
        if e.get("drug"):
            idx.setdefault(e["drug"], []).append(e)

    def nm(i):
        return (cx.drugs.get(i) or {}).get("name") or i

    ZH = {"approved": "批准", "crl": "拒批"}
    done = [(x["drug"], x["filed"], x.get("reg") or "us", ZH[x["what"]], x["u"], x["quote"]) for x in tm.get("outcome") or [] if x["what"] in ZH]
    done += [(x["drug"], x["d"], "us", "批准", "https://www.accessdata.fda.gov/scripts/cder/daf/index.cfm?event=overview.process&ApplNo=" + re.sub(r"\D", "", x.get("app") or ""), "openFDA：" + "、".join(x.get("names") or [])) for x in tm.get("fda") or []]

    # 1) 公司原话
    for g in tm.get("st") or []:
        if g["kind"] not in TM_KIND or g["drug"] not in cx.drugs or d(g["e"]) < T:
            continue
        a, b = d(g["s"]), d(g["e"])
        said = "%s 原话“%s”" % (g.get("form") or "", g["said"])
        # 待揭晓里正好有同一天的目标日：就是它，别的适应证有没有结果都不影响
        exact = g.get("hard") and g["s"] == g["e"] and any(not p.get("past") and p["kind"] == "decision" and p.get("s") and p.get("e") and p["s"] <= a <= p["e"] for p in idx.get(g["drug"], []))
        # 说这话之后同一类事已经有结果了：旧话，不用
        if not exact and any(p.get("past") and p["kind"] in TM_KIND[g["kind"]] and p.get("s") and iso(p["s"]) >= g["filed"] and (not g.get("reg") or not p.get("region") or p["region"] == g["reg"])
               and (not g.get("trial") or not p.get("tn") or _tn(p["tn"]) == _tn(g["trial"])) for p in idx.get(g["drug"], [])):
            log.append(("past", g["drug"], "", g["win"]))
            continue
        dn = next((x for x in done if x[0] == g["drug"] and x[1] > g["filed"] and x[2] == (g.get("reg") or "us")), None) if g["kind"] == "decision" and not exact else None
        if dn:                                                   # 说了目标日之后，又有文件写着已经批了 / 被拒了：提醒去核对，不当待揭晓
            if not any(p.get("past") and p["kind"] == "decision" and p.get("s") and abs(_days(p["s"], d(dn[1]))) <= 60 for p in idx.get(g["drug"], [])):
                todo.append({"t": "可能已有结果", "why": "%s 的文件写已%s" % (dn[1], dn[3]), "id": None, "drug": nm(g["drug"]), "kind": "decision", "win": g["win"], "filed": g["filed"], "u": dn[4], "q": dn[5][:300]})
            continue
        e, why = tm_match(ev, g, idx)
        rec = {"drug": g["drug"], "kind": g["kind"], "win": g["win"], "said": g["said"], "filed": g["filed"], "form": g.get("form"), "u": g["u"], "q": (g.get("quote") or "")[:300]}
        if e is None:
            ds = [g["dis"]] if g.get("dis") else []
            if g.get("hard") or g["kind"] == "adcom" or (g.get("prose") and not g.get("hedge") and not g.get("vague") and g.get("carry", 0) == 0 and _days(a, b) <= 185 and (g.get("trial") or ds)):
                dup = _has_upcoming(ev, g["drug"], TM_KIND[g["kind"]], a, b)
                if not dup:
                    zh = "、".join(DIS_ZH.get(k) or cx.cln["dis"].get(k, {}).get("name") or k for k in ds[:2])
                    eid = "tm.%s.%s.%s" % (g["drug"], g["kind"], hashlib.md5(("%s|%s|%s" % (g["win"], g.get("reg"), g.get("trial"))).encode()).hexdigest()[:6])
                    if eid in covered:
                        continue
                    lab = g.get("trial") or zh
                    ev[eid] = {"id": eid, "kind": g["kind"], "drug": g["drug"], "region": g.get("reg"), "tn": g.get("trial"), "dis": ds[0] if len(ds) == 1 and ds[0] in cx.cln["dis"] else None,
                               "title": "%s %s%s%s" % (nm(g["drug"]), (REG_ZH.get(g.get("reg")) or "") + " " if g["kind"] == "decision" and g.get("reg") else "", {"decision": "决定", "readout": "读出"}.get(g["kind"], TM_NAME[g["kind"]]), "（%s）" % lab if lab else ""),
                               "ind": zh or None, "s": a, "e": b, "p": prec_of_span(a, b) if a != b else "D", "basis": "official" if g.get("hard") else "company", "grade": "B", "from": "timing", "past": False, "w": 2,
                               "note": "公司%s（%s 申报），程序从文件正文里抄出" % (said, g["filed"]), "tm": dict(rec, act="new"), "src": []}
                    if a == b:
                        ev[eid]["date"] = iso(a)
                    _tm_src(ev[eid], g)
                    idx.setdefault(g["drug"], []).append(ev[eid])
                    log.append(("new", eid, "", g["win"]))
                    continue
            todo.append({"t": "对不上", "why": why, "drug": nm(g["drug"]), **{k: rec[k] for k in ("kind", "win", "filed", "u", "q")}})
            continue
        s0, e0 = e.get("s"), e.get("e")
        was = fmt_span(s0, e0)
        last = max([h["a"] for h in e.get("hist") or []] + [e.get("asof") or ""])
        soft = not g.get("hard") and (g.get("hedge") or g.get("vague") or not g.get("prose", True) or g.get("carry", 0) > 1)
        alt = [bounds2(w) for w in g.get("alts") or []]           # 同一批文件里对同一类事的别的说法
        if not s0:
            act = "hold" if soft else "set"
        elif a == s0 and b == e0:
            act = "confirm"
        elif s0 == e0 and e.get("basis") == "official" and not g.get("hard"):
            act = "confirm" if a <= s0 <= b else "hold"          # 已经有目标日了，笼统的说法不改它
        elif a >= s0 and e0 and b <= e0 or e0 is None and a >= s0:
            act = "hold" if soft else "narrow"
        elif e0 and e.get("basis") in ("registry", "history") and not soft and a <= e0 and b >= s0 and not (a <= s0 and e0 <= b) and _days(a, b) <= 185:
            act = "move"                                         # 登记推算的有一截落在公司说的时间外面：听公司的
        elif e0 and a <= e0 and b >= s0 and _days(a, b) >= _days(s0, e0):
            act = "confirm"                                      # 新说法更宽、包得住原来的
        elif s0 and any(x <= (e0 or x) and y >= s0 for x, y in alt):
            act = "confirm"                                      # 同一批文件里另一句和现在的对得上：说的是两件事，不改
        elif g["filed"] <= last[:10]:
            act = "old"                                          # 文件比已知的最近一次改期还早
        else:
            act = "hold" if soft or _days(a, b) > 185 or (s0 == e0 and e.get("from") == "curated" and not last and not g.get("hard")) else "move"
        rec.update(act=act, was=was)
        if act in ("set", "narrow", "move"):
            if s0:
                _hist_add(e, last[:10] or (g.get("hist") or [{}])[-1].get("filed") or e.get("asof") or g["filed"], s0, e0, e.get("p"), "原来的时间窗", (e.get("src") or [{}])[0].get("u"), e.get("basis"))
            _hist_add(e, g["filed"], a, b, "D" if a == b else prec_of_span(a, b), "公司 %s" % said, g["u"])
            e.update(s=a, e=b, p="D" if a == b else prec_of_span(a, b), basis="official" if g.get("hard") else "company", grade="A" if e.get("grade") == "A" or g.get("hard") else "B")
            e.pop("date", None)
            if a == b:
                e["date"] = iso(a)
            _tm_src(e, g)
            log.append((act, e["id"], was, g["win"]))
        elif act == "confirm":
            # 公司说的只在和现在一样细、或更细时才算“公司给的时间”；公司只说到年，登记推算到季度的，仍算推算
            if e.get("grade") == "C" and e0 and _days(a, b) <= _days(s0, e0) * 1.5 + 1:
                e["grade"] = "B"
                e["basis"] = "official" if g.get("hard") else "company"
            _tm_src(e, g)
            log.append((act, e["id"], was, g["win"]))
        elif act == "hold":
            todo.append({"t": "要人看", "why": "带“可能 / 如果”或上下文不够确定", "id": e.get("cid") or e["id"], "was": was, "drug": nm(g["drug"]), **{k: rec[k] for k in ("kind", "win", "filed", "u", "q")}})
        if act == "old" and g.get("hard") and a == b and s0 and a < s0:
            _hist_add(e, g["filed"], a, b, "D", "公司 %s" % said, g["u"], "official")      # 旧文件里的目标日比现在早：说明推迟过，记进预告史
        if act != "old":
            cur = e.get("tm")
            rec["pr"] = bool(g.get("prose", True))
            rank = lambda r: (r.get("act") in ("set", "narrow", "move"), r.get("act") == "confirm", bool(r.get("pr")), r["filed"])      # 同样是确认：成句的话优先于幻灯片，再看新旧
            if not cur or rank(rec) >= rank(cur):
                e["tm"] = rec

    # 2) EMA：评审会给了正面意见的，欧盟委员会 67 天内决定；已经决定的直接记结果（官方总表）
    for x in tm.get("ema") or []:
        if x["drug"] not in cx.drugs:
            continue
        near = [e for e in idx.get(x["drug"], []) if e["kind"] == "decision" and e.get("region") == "eu"]
        src = {"u": x.get("u") or "https://www.ema.europa.eu/en/medicines/download-medicine-data", "n": "EMA 药品总表（%s）" % (x.get("n") or "")}
        done = x.get("ma")
        if x.get("due") and d(x["due"]) < T:                         # 期限过了，总表还没更新（总表常比委员会决定晚两三周）
            if not any(e.get("past") and e.get("s") and e["s"] >= d(x["op"]) for e in near):
                todo.append({"t": "可能已有结果", "why": "欧盟委员会 67 天期限 %s 已过，EMA 总表还没更新" % x["due"], "id": None, "drug": nm(x["drug"]), "kind": "decision", "win": "", "filed": x["op"], "u": src["u"], "q": "%s（%s）" % (x.get("n"), (x.get("ind") or "")[:160])})
        elif x.get("due"):
            pend = [e for e in near if not e.get("past")]
            a, b = max(T, d(x["op"])), max(T, d(x["due"]))
            if len(pend) == 1:
                pend[0].update(s=a, e=b, p="D" if a == b else prec_of_span(a, b), note="CHMP %s 给了正面意见；欧盟委员会一般在 67 天内（%s 前）决定" % (x["op"], x["due"]))
                pend[0].pop("date", None)
                pend[0]["src"] = [src] + [q for q in pend[0].get("src") or [] if q.get("u") != src["u"]]
            elif not pend and not [e for e in near if e.get("past") and e.get("s") and _days(d(x["op"]), e["s"]) >= 0]:
                eid = "ema.%s.%s" % (x["drug"], x["op"])
                ev[eid] = {"id": eid, "kind": "decision", "region": "eu", "drug": x["drug"], "title": "%s 欧盟决定" % nm(x["drug"]), "s": a, "e": b, "p": prec_of_span(a, b) if a != b else "D", "basis": "rule", "grade": "C", "from": "timing",
                           "past": False, "w": 2, "note": "CHMP %s 给了正面意见；欧盟委员会一般在 67 天内（%s 前）决定。适应证：%s" % (x["op"], x["due"], (x.get("ind") or "")[:160]), "src": [src]}
                idx.setdefault(x["drug"], []).append(ev[eid])
                log.append(("new", eid, "", x["due"]))
        elif done and _days(d(done), T) <= 120:
            pend = [e for e in near if not e.get("past") and (not e.get("s") or e["s"] <= d(done) + dt.timedelta(days=100))]
            if len(pend) == 1:
                pend[0].update(past=True, res="approved", rt="欧盟委员会批准（%s）" % (x.get("n") or ""), s=d(done), e=d(done), p="D", date=done, basis="official", grade="A")
                pend[0]["src"] = [src] + list(pend[0].get("src") or [])
                log.append(("done", pend[0]["id"], "", done))

    # 3) 国内：受理日 + 真实先例的天数
    m = tm.get("cn_model") or {}
    KN = {"new": "新药首次申请", "ext": "增加适应症", "pri": "优先审评"}
    bydrug = {}
    for x in tm.get("cn") or []:
        if x.get("drug") in cx.drugs and not x.get("late"):
            bydrug.setdefault(x["drug"], []).append(x)
        elif x.get("drug") in cx.drugs:
            todo.append({"t": "国内审批超过八成先例", "why": "受理 %s，已经比八成先例都久：可能已经批了、在补资料，或撤回了" % x["acc"], "drug": nm(x["drug"]), "kind": "decision", "win": "", "filed": x["acc"], "u": x["u"], "q": x["t"]})

    def cn_note(x):
        s = m.get(x["kind"]) or {}
        like = "%s，近年 %d 个先例" % (KN[x["kind"]], s.get("n") or 0) if not s.get("as") else "%s，这类先例太少，借用%s的 %d 个先例" % (KN[x["kind"]], {"ext": "增加适应症"}.get(s["as"], "各类申请"), s.get("n") or 0)
        return "%s 受理。%s：中间六成从受理到批准用了 %s–%s 天（中位 %s）" % (x["acc"], like, s.get("p20"), s.get("p80"), s.get("p50"))
    for e in list(ev.values()):
        if e["kind"] != "decision" or e.get("region") != "cn" or e.get("past") or (e.get("s") and e.get("basis") in ("company", "official")):
            continue
        xs = bydrug.get(e.get("drug")) or []
        x = next((x for x in xs if e.get("acc") and abs(_days(d(x["acc"]), d(e["acc"]))) <= 21), None) or (xs[0] if len(xs) == 1 and not e.get("acc") else None)
        if not x and e.get("acc") and m.get(e.get("cnk") or "new"):
            q = m[e.get("cnk") or "new"]
            lo, hi = (d(e["acc"]) + dt.timedelta(days=q[k]) for k in ("p20", "p80"))
            if hi >= T:
                x = {"acc": e["acc"], "kind": e.get("cnk") or "new", "s": iso(max(lo, T)), "e": iso(hi), "u": None}
        if x:
            a, b = d(x["s"]), d(x["e"])
            e.update(s=a, e=b, p=prec_of_span(a, b), basis="rule", grade="C", note="；".join(q for q in (e.get("note"), cn_note(x)) if q))
            if x.get("u"):
                e["src"] = list(e.get("src") or []) + [{"u": x["u"], "n": "受理公告（%s）" % x["acc"]}]
                x["used"] = True
            log.append(("cn", e["id"], "", "%s~%s" % (x["s"], x["e"])))
    for xs in bydrug.values():
        for x in xs:
            if x.pop("used", None) or any(e["kind"] == "decision" and e.get("region") == "cn" and e.get("acc") and abs(_days(d(x["acc"]), d(e["acc"]))) <= 21 for e in idx.get(x["drug"], [])):
                continue
            eid = "cn.%s.%s" % (x["drug"], x["acc"])
            if eid in covered:
                continue
            a, b = d(x["s"]), d(x["e"])
            t = re.search(r"治疗(.{2,18}?)(?:的?新药|的?新增|的?上市|适应症|上市许可|$)|用于(?:治疗)?(.{2,18}?)的", x["t"])
            ind = next((g for g in (t.groups() if t else ()) if g), None)
            tk = next((t for t in cx.tickers.values() if t.get("dash") == x.get("co")), {})
            first = (cx.drugs[x["drug"]].get("cos") or [None])[0]
            who = tk.get("name") if first and first not in (tk.get("pyr") or []) else ""      # 不是原研公司的（合作方、仿制药）标明是谁的申请
            ev[eid] = {"id": eid, "kind": "decision", "region": "cn", "drug": x["drug"], "ind": ind, "title": "%s%s 中国审批（%s）" % (nm(x["drug"]), "（%s）" % who if who else "", ind or "%s 受理" % x["acc"]), "acc": x["acc"], "s": a, "e": b, "p": prec_of_span(a, b),
                       "basis": "rule", "grade": "C", "from": "timing", "past": False, "w": 2, "note": cn_note(x), "src": [{"u": x["u"], "n": "受理公告（%s）" % x["acc"]}]}
            idx.setdefault(x["drug"], []).append(ev[eid])
            log.append(("new", eid, "", "%s~%s" % (x["s"], x["e"])))

    # 4) 像是已经有结果的：只提醒，不自动改（补充申请分不清是哪个适应证）
    WH = {"approved": "批准", "crl": "完全回应函", "extended": "审评延期"}
    # 数据读出：公司文件里写着“达到 / 没达到主要终点”“公布顶线”，而这个药同一试验、同一适应证（或唯一一个）的读出还列着待揭晓
    seenr = set()
    for x in sorted((x for x in tm.get("outcome") or [] if x["what"] == "readout"), key=lambda x: x["filed"], reverse=True):
        up = [e for e in idx.get(x["drug"], []) if e["kind"] in ("readout", "interim") and not e.get("past") and e.get("from") != "rule"]
        same = [e for e in up if x.get("trial") and e.get("tn") and _tn(e["tn"]) == _tn(x["trial"])]
        if not same and not (x.get("trial") and all(e.get("tn") and not e["tn"].startswith("NCT") for e in up)):
            same = [e for e in up if x.get("dis") and x["dis"] in ev_dis(e) and not (x.get("trial") and e.get("tn") and not e["tn"].startswith("NCT"))]
            same = same or (up if len(up) == 1 and not (x.get("dis") and ev_dis(up[0])) and not (x.get("trial") and up[0].get("tn") and not up[0]["tn"].startswith("NCT")) else [])
        for e in same:
            known = max([h["a"][:10] for h in e.get("hist") or []] + [e.get("asof") or ""])
            if e["id"] in seenr or x["filed"] <= known or any(p.get("past") and p["kind"] in ("readout", "interim", "update") and p.get("s") and abs(_days(p["s"], d(x["filed"]))) <= 60 for p in idx.get(x["drug"], [])):
                continue
            seenr.add(e["id"])
            todo.append({"t": "可能已有结果", "why": "公司文件写到读出结果", "id": e.get("cid") or e["id"], "was": fmt_span(e.get("s"), e.get("e")), "drug": nm(x["drug"]), "kind": "readout", "win": "", "filed": x["filed"], "u": x["u"], "q": x["quote"][:300]})
    sig = [(x["drug"], x["what"], x["filed"], x["u"], x["quote"], x.get("reg")) for x in tm.get("outcome") or [] if x["what"] in WH]
    sig += [(x["drug"], "approved", x["d"], "https://www.accessdata.fda.gov/scripts/cder/daf/index.cfm?event=overview.process&ApplNo=" + re.sub(r"\D", "", x.get("app") or ""), "openFDA：%s %s %s" % ("、".join(x.get("names") or []), x.get("type"), x.get("cls") or ""), "us") for x in tm.get("fda") or []]
    sig += [(i, "crl", x["d"], "https://open.fda.gov/apis/transparency/completeresponseletters", "FDA 公开的拒批信：%s %s" % (x.get("co") or "", x.get("app") or ""), "us") for x in tm.get("crl") or [] for i in x["drugs"]]
    sig += [(x["drug"], "approved", x["d"], x["u"], x["t"], "cn") for x in tm.get("cn_approved") or []]
    seen = set()
    for i, what, day, u, q, reg in sorted(sig, key=lambda z: z[2], reverse=True):
        if i not in cx.drugs or _days(d(day), T) > 75:
            continue
        for e in idx.get(i, []):
            if e["kind"] != "decision" or e.get("past") or reg and e.get("region") and e["region"] != reg or not e.get("s") or _days(T, e["s"]) > 200:
                continue
            # 结果日之后又核对过、或公司文件里仍写着待决的，说的是别的适应证
            if day <= max([h["a"][:10] for h in e.get("hist") or []] + [e.get("asof") or "", (e.get("tm") or {}).get("filed") or ""]):
                continue
            # 同一天前后已经记过结果的（别的适应证）不再提醒
            if any(p.get("past") and p["kind"] == "decision" and p.get("s") and abs(_days(p["s"], d(day))) <= 45 for p in idx.get(i, [])) or (e["id"], what) in seen:
                continue
            seen.add((e["id"], what))
            todo.append({"t": "可能已有结果", "why": WH[what], "id": e.get("cid") or e["id"], "was": fmt_span(e.get("s"), e.get("e")), "drug": nm(i), "kind": "decision", "win": "", "filed": day, "u": u, "q": q[:300]})
    # 5) 写死了目标日、但药没登记的；没对上药的专家会：最值得补的漏项
    for x in tm.get("unknown") or []:
        todo.append({"t": "没登记的药", "why": "公司写了目标日，药库里没有", "drug": "%s（%s）" % (x.get("name") or "？", x["co"]), "kind": "decision", "win": x["win"], "filed": x["filed"], "u": x["u"], "q": x["quote"]})
    for x in tm.get("cn") or []:
        if not x.get("drug") and _days(d(x["acc"]), T) <= 60 and re.search(r"[A-Z]{2,5}-?\d{3,}|「|新药", x["t"] + x["n"]):
            todo.append({"t": "没登记的药", "why": "国内刚受理，药库里没有", "drug": "%s（%s）" % (x["n"], x["co"]), "kind": "decision", "win": "", "filed": x["acc"], "u": x["u"], "q": x["t"]})
    for x in tm.get("adcom_unknown") or []:
        todo.append({"t": "没登记的药", "why": "FDA 专家会", "drug": x["t"].split("-")[-1][:80], "kind": "adcom", "win": x["win"], "filed": x["pub"], "u": x["u"], "q": x["t"]})
    # 6) 专家会通知
    for x in tm.get("adcom") or []:
        for i in x["drugs"]:
            if i in cx.drugs and not _has_upcoming(ev, i, ("adcom",)):
                a, b, p = parse_win(x["win"])
                eid = "adcom.%s.%s" % (i, x["win"])
                ev[eid] = {"id": eid, "kind": "adcom", "region": "us", "drug": i, "title": "%s FDA 专家会" % nm(i), "s": a, "e": b, "p": p, "date": x["win"] if p == "D" else None, "basis": "official", "grade": "A", "from": "timing", "past": False, "w": 3,
                           "note": x["t"], "src": [{"u": x["u"], "n": "Federal Register（%s）" % x["pub"]}]}
                idx.setdefault(i, []).append(ev[eid])


def fmt_span(a, b):
    return "没有日期" if not a else iso(a) if a == b else "%s 以后" % iso(a) if not b else "%s ~ %s" % (iso(a), iso(b))


def timing_report(cx, ev):
    """dist/timing_todo.md：时间上还要人查的，按要紧程度排；同时算“一年内的审批和读出，时间准到什么程度”。"""
    T, out = cx.today, []
    up = [e for e in ev.values() if not e.get("past") and e["kind"] in ("decision", "readout", "interim", "adcom") and e.get("from") != "rule" and e.get("s") and e.get("e") and 0 <= (e["e"] - T).days <= 365]
    lv = {"到日": 0, "一个月内": 0, "一个季度内": 0, "半年内": 0, "更宽": 0}
    for e in up:
        w = (e["e"] - max(e["s"], T)).days
        lv["到日" if e["s"] == e["e"] else "一个月内" if w <= 31 else "一个季度内" if w <= 92 else "半年内" if w <= 184 else "更宽"] += 1
    offi = sum(1 for e in up if e.get("basis") in ("official", "company", "statutory"))
    cx.tm_stats = {"n": len(up), "levels": lv, "company": offi}
    tm = getattr(cx, "tm", None) or {"todo": [], "log": []}
    n = {}
    for a, *_ in tm["log"]:
        n[a] = n.get(a, 0) + 1
    st = (cx.timing or {}).get("stats") or {}
    out += ["# 催化剂时间：还要查的（%s）" % T, "",
            "这次读了 %s 家公司 %s 份文件、%s 条时间说法。自动处理：收窄 %d，改期 %d，补上日期 %d，确认 %d，新增 %d，国内按先例推 %d，已有结果 %d。" % (
                st.get("companies", 0), st.get("docs", 0), st.get("rows", 0), n.get("narrow", 0), n.get("move", 0), n.get("set", 0), n.get("confirm", 0), n.get("new", 0), n.get("cn", 0), n.get("done", 0)),
            "一年内的审批和读出 %d 条：%s；其中 %d 条的时间来自公司或官方。" % (len(up), "，".join("%s %d" % kv for kv in lv.items()), offi), ""]
    for a, i, was, win in tm["log"]:
        if a in ("move", "narrow", "set"):
            out.append("- %s `%s`：%s → %s" % ({"move": "改期", "narrow": "收窄", "set": "补上"}[a], (ev.get(i) or {}).get("cid") or i, was, win))
    order = ["可能已有结果", "没登记的药", "要人看", "国内审批超过八成先例", "对不上"]
    for t in order:
        xs = [x for x in tm["todo"] if x["t"] == t]
        if not xs:
            continue
        out += ["", "## %s（%d）" % (t, len(xs)), ""]
        for x in sorted(xs, key=lambda x: x["filed"], reverse=True)[:60]:
            out.append("- %s%s %s：%s%s [%s](%s)｜%s" % ("`%s` " % x["id"] if x.get("id") else "", x["drug"], TM_NAME.get(x["kind"], x["kind"]), x["why"], "，文件写 %s，现在记的是 %s" % (x["win"], x.get("was")) if x.get("was") and x["win"] else "，文件写 %s" % x["win"] if x["win"] else "", x["filed"], x["u"], x["q"][:220].replace("\n", " ")))
    wide = sorted((e for e in up if (e["e"] - max(e["s"], T)).days > 92 and (e["s"] - T).days <= 200), key=lambda e: (-e.get("w", 1), e["e"]))
    out += ["", "## 时间还太宽的（%d）：去财报电话会、投资者演示、会议日程、行业报道里找更具体的说法" % len(wide), "",
            "找法：先搜“药名 + topline / data + 年份”和“公司名 + investor day / JPM / earnings call transcript”；再看会议摘要标题和日程；入组完成日 + 随访期也能推。找到后用 set-window 写入，第三方说法只能 C 级。", ""]
    for e in wide[:50]:
        out.append("- `%s` %s｜%s（%s）" % (e.get("cid") or e["id"], e.get("title"), fmt_span(e["s"], e["e"]), cx.cfg["basis"].get(e.get("basis"), {}).get("name", "")))
    return "\n".join(out) + "\n"


# ---------- 结果页：每个试验一份“先看结论”的结果卡 ----------
# 模型维护 data/results.json（显著与否、小字里的事、里程碑生存率、剂量组……），代码核对数字都出自原文；
# 没有模型记录的试验，用事件里的终点数据自动拼一份（标“自动整理”），保证每个读出都有结果页。
RES_LVL = ("bad", "warn", "info")
RES_READ_KINDS = ("readout", "interim", "update", "present")
AUTO_FLAG_RULES = [
    (r"非劣效未达", "非劣效没达到", "bad"),
    (r"未达(到)?统计学显著|未达显著|未显著|未达到显著", "{ep}未达统计学显著", "bad"),
    (r"提前终止", "试验已提前终止", "warn"),
    (r"名义 ?p", "名义 p 值，未做多重校正", "warn"),
    (r"探索性", "有探索性分析，不能当结论", "warn"),
    (r"未公布", "关键数字没公布", "warn"),
    (r"期中", "期中分析", "info"),
    (r"开放标签", "开放标签", "info"),
    (r"研究者评估", "研究者评估（非独立评审）", "info"),
]


def result_key(e):
    return e.get("trial") or e["id"]


def _nk(x):
    try:
        return "%g" % abs(float(x))
    except (TypeError, ValueError):
        return None


def _num_tokens(text):
    t = re.sub(r"(?<=\d),(?=\d{3})", "", text or "")          # 3,417 → 3417
    t = re.sub(r"(?<![\d.])\.(?=\d)", "0.", t)                 # P=.0252 → 0.0252
    t = t.replace("·", ".")                                     # Lancet 的中点小数
    return {_nk(n) for n in re.findall(r"\d+(?:\.\d+)?", t)}


def _ev_text(cx, x):
    names = [cx.regimens.get(x.get(k), {}).get("name", "") for k in ("arm_rx", "ctrl_rx") if x.get(k)]
    return " ".join([x.get("title") or "", x.get("rt") or "", x.get("note") or "", x.get("pop") or "", x.get("tn") or "",
                     json.dumps(x.get("eps") or [], ensure_ascii=False)] + names)


def _result_numbers(it):
    """记录里所有要核对的数字（字段名, 数值）。"""
    out = []
    def add(where, v):
        if isinstance(v, (int, float)) and not isinstance(v, bool):
            out.append((where, v))
        elif isinstance(v, str):
            for n in re.findall(r"\d+(?:\.\d+)?", v):
                out.append((where, n))
    d = it.get("design") or {}
    add("design.n", d.get("n"))
    add("verdict", (it.get("verdict") or {}).get("t"))
    for f in it.get("flags") or []:
        add("flag", f.get("t"))
    for grp in ("primary", "more", "sub", "safety"):
        for r in it.get(grp) or []:
            for k in ("arm", "ctrl", "hr", "lo", "hi", "p"):
                add("%s.%s" % (grp, r.get("ep") or r.get("k")), r.get(k))
    for b in it.get("bars") or []:
        for x in b.get("items") or []:
            add("bars.%s" % x.get("k"), x.get("v"))
    for ep, c in (it.get("curves") or {}).items():
        for side in ("arm", "ctrl"):
            for t, v in c.get(side) or []:
                if v == 50:
                    add("curves.%s.%s 中位" % (ep, side), t)
                else:
                    add("curves.%s.%s" % (ep, side), v)
    return out


def check_result(cx, ev, key, it):
    lim = dict({"verdict": 32, "flag": 24, "max_flags": 4}, **(cx.cfg.get("results") or {}))
    errs = []
    v = it.get("verdict") or {}
    if v.get("met") not in ("yes", "no", "partial"):
        errs.append("verdict.met 只能是 yes / no / partial")
    if len(v.get("t") or "") > lim["verdict"]:
        errs.append("结论超过 %d 字：%s" % (lim["verdict"], v.get("t")))
    prim = it.get("primary") or []
    if not prim:
        errs.append("没有主要终点")
    mets = [p.get("met") for p in prim]
    if any(m not in (True, False, None) for m in mets):
        errs.append("primary.met 只能是 true / false / null（未公布）")
    if False in mets and v.get("met") == "yes":
        errs.append("有主要终点没达到，结论却写“达到”")
    if mets and all(m is True for m in mets) and v.get("met") == "no":
        errs.append("主要终点都达到了，结论却写“没达到”")
    fl = it.get("flags") or []
    if len(fl) > lim["max_flags"]:
        errs.append("小字提示最多 %d 条" % lim["max_flags"])
    for f in fl:
        if f.get("lvl") not in RES_LVL:
            errs.append("flag.lvl 只能是 bad / warn / info")
        if len(f.get("t") or "") > lim["flag"]:
            errs.append("提示超过 %d 字：%s" % (lim["flag"], f.get("t")))
    if False in mets and not any(f.get("lvl") == "bad" for f in fl):
        errs.append("主要终点没达到，必须有一条 bad 提示放在最前面")
    for ep, c in (it.get("curves") or {}).items():
        for side in ("arm", "ctrl"):
            pts = c.get(side) or []
            for (t1, v1), (t2, v2) in zip(pts, pts[1:]):
                if not (t2 > t1 and v2 <= v1):
                    errs.append("曲线 %s.%s 的点必须时间递增、比例不升：%s" % (ep, side, pts))
                    break
            if any(not (0 < v <= 100) for _, v in pts):
                errs.append("曲线 %s.%s 比例要在 0–100 之间" % (ep, side))
    blob = " ".join(it.get("evidence") or []) + " " + " ".join(_ev_text(cx, ev[i]) for i in it.get("ev") or [] if i in ev)
    toks = _num_tokens(blob)
    for where, n in _result_numbers(it):
        k = _nk(n)
        if k is None or re.fullmatch(r"(19|20)\d\d|\d", k) or k in ("0", "50", "100"):
            continue
        if k not in toks:
            errs.append("%s 的数字 %s 在原文依据和事件资料里都找不到" % (where, n))
    return errs


def auto_result(cx, es):
    es = sorted(es, key=lambda x: x.get("d") or x.get("s") or dt.date(1900, 1, 1))
    e0 = next((x for x in es if x.get("eps")), es[0])
    unit = lambda u: "月" if u == "mo" else (u or "")
    NOT = AUTO_FLAG_RULES[1][0]
    EPS = r"(PFS|OS|ORR|DFS|EFS|pCR|体重|iORR)"
    prim, more, curves, bars, flags = [], [], {}, [], []
    def add_flag(t, lvl):
        f = {"t": t, "lvl": lvl}
        if f not in flags and not any(g["t"].endswith(t) for g in flags):
            flags.append(f)
    def flag_from(text, ep=""):
        for sg in re.split(r"[；;。]", text or ""):
            m = re.search(EPS, sg)
            e_ = ep or (m.group(1) if m else "")
            for pat, t, lvl in AUTO_FLAG_RULES:
                if re.search(pat, sg):
                    add_flag(t.format(ep=(e_ + " ") if e_ else ""), lvl)
    def met_from_rt(ep):
        for sg in re.split(r"[；;。]", e0.get("rt") or ""):
            if ep and ep in sg:
                if re.search(NOT, sg):
                    return False
                if re.search(r"达到|显著改善|越过|显著延长", sg):
                    return True
        return None
    for x in es:
        when = iso(x.get("d") or x.get("s"))
        for j, p in enumerate(x.get("eps") or []):
            note = p.get("note") or ""
            ep = p.get("ep") or ""
            r = {k: p.get(k) for k in ("ep", "arm", "ctrl", "hr", "lo", "hi") if p.get(k) not in (None, "")}
            r.update(unit=unit(p.get("unit")), p=p.get("pv") or "", note=note, ana=when)
            if x is e0:
                met = met_from_rt(ep)
                if re.search(NOT, note):
                    met = False
                elif met is None and j == 0:
                    met = {"pos": True, "neg": False}.get(x.get("res"))
                r["met"] = met
                prim.append(r)
            else:
                r["ep"] = "%s（%s）" % (ep, when[:7] if when else "更新")
                more.append(r)
            if es.index(x) >= es.index(e0):
                flag_from(note, ep)
            EP = ep.upper()
            if EP in ("PFS", "OS") and isinstance(p.get("arm"), (int, float)) and isinstance(p.get("ctrl"), (int, float)) and (x is e0 or EP not in curves):
                curves[EP] = {"ana": when, "arm": [[p["arm"], 50]], "ctrl": [[p["ctrl"], 50]]}
            if EP in ("体重", "ORR", "IORR") and isinstance(p.get("arm"), (int, float)) and isinstance(p.get("ctrl"), (int, float)):
                bars.append({"t": "%s%s" % (ep, "（" + note + "）" if note else ""), "unit": "%",
                             "items": [{"k": "试验组", "v": p["arm"]}, {"k": "对照", "v": p["ctrl"], "role": "pbo"}]})
        if es.index(x) >= es.index(e0):
            flag_from(x.get("rt") or "")
    order = {l: i for i, l in enumerate(RES_LVL)}
    flags = sorted(flags, key=lambda f: order[f["lvl"]])[:4]
    met = {"pos": "yes", "neg": "no", "mixed": "partial"}.get(e0.get("res"), "partial")
    if any(p.get("met") is False for p in prim) and met == "yes":
        met = "partial"
    names = [cx.regimens.get(e0.get(k), {}).get("name") for k in ("arm_rx", "ctrl_rx")]
    vt = "；".join(re.split(r"[；;]", e0.get("rt") or e0.get("title") or "")[:2])
    return {"ev": [x["id"] for x in es], "auto": True,
            "design": {"pop": e0.get("pop"), "arms": [n for n in names if n]},
            "verdict": {"met": met, "t": vt[:48]},
            "primary": prim, "more": more, "flags": flags, "curves": curves, "bars": bars,
            "src": [{"n": s.get("n") or "", "u": s.get("u")} for x in es for s in (x.get("src") or []) if s.get("u")][:4]}


def attach_results(cx, ev):
    path = D("data/results.json")
    rj = load("data/results.json") if os.path.exists(path) else {"items": {}}
    cx.results_meta = {k: rj.get(k) for k in ("version", "by", "at")}
    groups = {}
    for e in ev.values():
        if e.get("past") and e["kind"] in RES_READ_KINDS and (e.get("eps") or e.get("rt")):
            groups.setdefault(result_key(e), []).append(e)
    out = {}
    for key, it in rj.get("items", {}).items():
        miss = [i for i in it.get("ev") or [] if i not in ev]
        if miss or not it.get("ev"):
            cx.issue("error", "res." + key, "结果记录挂的事件不存在：%s" % "、".join(miss or ["（空）"]))
            continue
        errs = check_result(cx, ev, key, it)
        for m in errs:
            cx.issue("error", "res." + key, m)
        if errs:
            continue
        rec = {k: v for k, v in it.items() if k != "evidence"}
        rec.update(auto=False, ev=list(it["ev"]))
        out[key] = rec
    for key, es in groups.items():
        if key not in out:
            out[key] = auto_result(cx, es)
        else:
            out[key]["ev"] = sorted(set(out[key]["ev"]) | {x["id"] for x in es}, key=lambda i: iso(ev[i].get("d") or ev[i].get("s")) or "")
    for key, r in out.items():
        e0 = ev[r["ev"][0]]
        last = max((ev[i] for i in r["ev"]), key=lambda x: x.get("d") or x.get("s") or dt.date(1900, 1, 1))
        r["hist"] = [{"id": i, "d": iso(ev[i].get("d") or ev[i].get("s")), "t": ev[i].get("rt") or ev[i].get("title") or "", "res": ev[i].get("res"), "kind": ev[i]["kind"]} for i in r["ev"]]
        r.update(tn=e0.get("tn") or e0.get("title"), dis=e0.get("dis"), ar=e0.get("ar"), drug=e0.get("drug"), dn=e0.get("dn"),
                 mech=e0.get("mech"), d=iso(last.get("d") or last.get("s")), res=e0.get("res"), nct=e0.get("nct"))
    for e in ev.values():
        k = result_key(e)
        if k in out:
            e["rk"] = k
    cx.results = out
    n_auto = sum(1 for r in out.values() if r.get("auto"))
    return len(out) - n_auto, n_auto


def assemble(cx):
    ev = build_events(cx)
    apply_timing(cx, ev)
    for e in ev.values():
        e["mech"] = cx.mech_of(e.get("drug"))
    derive(cx, ev)
    for e in ev.values():
        e.setdefault("mech", cx.mech_of(e.get("drug")))
        if not e.get("mech"):
            e["mech"] = cx.mech_of(e.get("drug"))
        e.setdefault("w", 2 if e.get("ar") else 1)
        if e.get("from") == "pyramid" and e["kind"] == "readout" and e.get("ar"):
            e["w"] = max(e["w"], 2)
        e["cat"] = KINDS.get(e["kind"], ("", "corp"))[1]
        info = cx.drugs.get(e.get("drug") or "", {})
        if not e.get("dn") and info:
            e["dn"] = info.get("name")
        e["tg"] = info.get("targets") or []
        e["ex"] = exposures(cx, e)
        e["status"] = status_of(cx, e)
        e["punct"] = punctuality(cx, e)
    apply_registry(cx, ev)
    rule_earnings(cx, ev)
    attach_precedents(cx, ev)
    attach_digest(cx, ev)
    attach_results(cx, ev)
    check(cx, ev)
    return ev


PH_ORDER = ("approved", "filed", "p3", "p2", "p1", "preclin")


def pipeline_of(cx, t):
    """金字塔里这家公司的在研 / 上市药物，按阶段计数，并列出资产（给全景图的管线条用）。"""
    cos = set(t.get("pyr") or []) | {c for c, tid in cx.co2t.items() if tid == t["id"]}
    assets = []
    for did, d in cx.drugs.items():
        # 金字塔里按试验整理的“治疗方案”（例如 CheckMate 816 的术前纳武利尤＋化疗）也是一种药物节点，但不是公司的一个药，不列
        if cos & set(d.get("cos") or []) and d.get("phase") in PH_ORDER and d.get("kind") != "regimen":
            assets.append({"id": did, "n": d.get("name") or did, "ph": d["phase"], "m": cx.mech_of(did) or ""})
    assets.sort(key=lambda a: (PH_ORDER.index(a["ph"]), a["n"]))
    pipe = {ph: sum(1 for a in assets if a["ph"] == ph) for ph in PH_ORDER}
    return {"pipe": pipe, "assets": assets[:60]} if assets else {}


def _namekey(s):
    return re.sub(r"[^A-Z0-9]", "", str(s or "").upper())


def coassets_of(cx, t, known):
    """公司页“管线”要列全：公司管线采集里这家公司的资产，去掉已经在药物清单（known：药物库 id）里的，
    以及名字和清单里的药一样的（例如没归并的“TRIKAFTA”和药物库的“TRIKAFTA/KAFTRIO”）。
    返回 {"xa": [...], "xu": [出处链接]}（没有时为 {}）。"""
    cos = list(t.get("pyr") or []) + sorted(c for c, tid in cx.co2t.items() if tid == t["id"] and c not in (t.get("pyr") or []))
    names = set()
    for did in known:
        d = cx.drugs.get(did) or {}
        for n in [d.get("name"), d.get("en")] + list(cx.drug_names.get(did, [])):
            names.update(_namekey(x) for x in re.split(r"[/、,]", n or "") if len(_namekey(x)) >= 3)
    xa, xu = [], []
    for c in cos:
        co = cx.coassets.get(c)
        if not co:
            continue
        base = len(xu)
        xu.extend(co["u"])
        for a in co["a"]:
            if (a["drug"] and a["drug"] in known) or _namekey(a["n"]) in names or (a["g"] and _namekey(a["g"]) in names):
                continue
            xa.append(dict(a, i=[[x[0], x[1], x[2], x[3], x[4] + base] for x in a["i"]], drug=a["drug"] if a["drug"] in cx.drugs else None))
    xa.sort(key=lambda a: (PH_ORDER.index(a["ph"]), a["n"].lower()))
    return {"xa": xa, "xu": xu} if xa else {}


def asset_aliases(cx, t, assets):
    """药物清单里的药，补上公司管线采集里归并到它的名字（商品名、代号）：财报产品按商品名列（Mounjaro、Opdivo），
    药物库按通用名（tirzepatide、nivolumab），页面靠这些别名把产品和药连起来。写进每个资产的 al。"""
    cos = list(t.get("pyr") or []) + sorted(c for c, tid in cx.co2t.items() if tid == t["id"] and c not in (t.get("pyr") or []))
    by = {a["id"]: a for a in assets}
    if LegacyDrugs:
        master = LegacyDrugs("catalyst_drugs", by)
        for did, a in by.items():
            a["al"] = master.names(did)
    for c in cos:
        for x in (cx.coassets.get(c) or {}).get("a", []):
            a = by.get(x.get("drug"))
            if not a:
                continue
            d = cx.drugs.get(a["id"]) or {}
            have = {_namekey(n) for n in [a.get("n"), d.get("en")] + list(a.get("al") or [])}
            for n in [x.get("n"), x.get("g")] + list(x.get("al") or []):
                k = _namekey(n)
                if len(k) >= 3 and k not in have:
                    have.add(k)
                    a.setdefault("al", []).append(n)
    for a in assets:
        if a.get("al"):
            a["al"] = a["al"][:8]


def ticker_json(cx, t):
    o = dict({k: t.get(k) for k in ("id", "name", "en", "codes", "group", "watch", "dash", "cat")}, **pipeline_of(cx, t))
    asset_aliases(cx, t, o.get("assets") or [])
    o.update(coassets_of(cx, t, {a["id"] for a in o.get("assets") or []}))
    return o


def promote_approved(cx, ev):
    """药物库（金字塔）的阶段跟不上时，已经有“已批准”的审批事件（人工核对或官方来源）就按已上市显示，
    免得药物详情一边写“已申报”一边列着批准事件；同时记一条信息，提醒金字塔那边更新。"""
    for e in ev.values():
        d = cx.drugs.get(e.get("drug") or "")
        if not d or not e.get("past") or e.get("kind") != "decision" or e.get("res") != "approved" or e.get("basis") not in ("official", "company"):
            continue
        if d.get("phase") in ("filed", "p3", "p2", "p1", "preclin"):
            cx.issue("info", e["id"], "药物库里 %s 还是 %s，已有批准事件（%s），按已上市显示；金字塔待更新" % (d.get("name") or e["drug"], d.get("phase"), iso(e.get("s")) or e.get("date") or ""))
            d["phase"] = "approved"
        if (e.get("region") or "us") == "us" and e.get("from") != "dashboard":
            cx.us_approved.add(e["drug"])


def where(C, e):
    """事件 → [适应症短名, 领域]，认不出是 None。C 是 config/board.json（归类表）。线索台的行和时间带的泳道都用它。"""
    t = e.get("title") or ""
    hit = C["nct"].get((e.get("nct") or "")[3:]) if e.get("from") == "registry" else None
    hit = hit or next((x[1:] for x in C["ind"] if x[0] in t), None)
    ind = e.get("ind") if e.get("ind") and re.search(r"[一-龥A-Z]", e["ind"]) and len(e["ind"]) <= 30 else None
    if ind and (not hit or e.get("from") == "curated" and e.get("ty")):
        ar = (C["ids"].get(e.get("cid") or e["id"]) or {}).get("ar") or next((a for w, a in C["ar"] if re.search(w, ind)), None)
        return [ind, ar or (hit or [None, "其他"])[1]]
    return hit


def lane_of(cx, ev, e, depth=0):
    """时间带的泳道：先按疾病，再按归类表的领域，推算的下一步跟着它的上一步。"""
    L = cx.cfg["lanes"]
    got = L["ids"].get(e["id"]) or next((x["id"] for x in L["list"] if e.get("dis") in x["dis"]), None)
    if not got and e.get("up") in ev and depth < 6:
        got = lane_of(cx, ev, ev[e["up"]], depth + 1)
        got = None if got == L["list"][-1]["id"] else got
    if not got:
        w = where(cx.board, e) or [None, next((a for x, a in cx.board["ar"] if re.search(x, e.get("title") or "")), None)]
        got = next((x["id"] for x in L["list"] if w[1] in (x.get("area") or [])), None)
    return got or L["list"][-1]["id"]


def to_json(cx, ev):
    T = cx.today
    promote_approved(cx, ev)
    evs = []
    for e in sorted(ev.values(), key=lambda x: (x.get("s") or dt.date(2100, 1, 1), x["id"])):
        o = {k: v for k, v in e.items() if k not in ("ex_extra", "arm_rx", "ctrl_rx", "phase", "n", "pop", "from") and v not in (None, [], "", False)}
        tr = cx.trials.get(e.get("trial") or "") if isinstance(cx.trials, dict) else None
        if tr and tr.get("nct"):
            o["nct"] = tr["nct"]
        o["lane"] = lane_of(cx, ev, e)
        o["arm_rx"] = e.get("arm_rx")
        o["s"], o["e"] = iso(e.get("s")), iso(e.get("e"))
        o["from"] = e.get("from")
        if e.get("ctrl_rx") and e["ctrl_rx"] in cx.regimens:
            o["ctrl"] = cx.regimens[e["ctrl_rx"]]["name"]
        if e.get("arm_rx") and e["arm_rx"] in cx.regimens:
            o["arm"] = cx.regimens[e["arm_rx"]]["name"]
        for k in ("pop", "n"):
            if e.get(k):
                o[k] = e[k]
        evs.append(o)
    used_dis = {e.get("dis") for e in evs}
    out = {
        "meta": {"title": "催化剂", "asof": iso(T), "curated": cx.curated_asof, "built": dt.datetime.now().strftime("%Y-%m-%d %H:%M"), "version": VERSION,
                 "rules_version": cx.cfg["version"], "counts": {"events": len(evs), "past": sum(1 for e in evs if e.get("past")), "future": sum(1 for e in evs if not e.get("past"))},
                 "inputs": {"pyramid": cx.cln["meta"].get("dataVersion"), "pyramid_built": cx.cln.get("built"), "dashboard": sorted(cx.dash.keys())}},
        "rules": {"precision": cx.cfg["precision"], "basis": cx.cfg["basis"], "lags": {k: v for k, v in cx.cfg["lags"].items() if not k.startswith("_")},
                  "congress_gap": cx.cfg["congress"]["min_gap_days"], "near_days": cx.cfg["overdue"]["near_days"]},
        "kinds": {k: {"name": v[0], "cat": v[1]} for k, v in KINDS.items()},
        "cats": CATS,
        "roles": {k: {"name": ROLE[k], "sign": SIGN[k]} for k in ROLE},
        "groups": cx.tk["groups"],
        "tickers": [ticker_json(cx, t) for t in cx.tk["tickers"]],
        "mech": [m for m in cx.mech["classes"]],
        "targets": {g["id"]: g["sym"] for g in cx.ent["g"]},
        "conf": cx.cal["conferences"],
        "regcal": cx.cal["regulators"],
        "rel_areas": {k: v for k, v in (cx.cal.get("rel_areas") or {}).items() if not k.startswith("_")},
        "area_names": cx.cal.get("area_names") or {},
        "arenas": {k: v["name"] for k, v in cx.arenas.items()},
        "dis": {k: v["name"] for k, v in cx.cln["dis"].items() if k in used_dis},
        "subs": {k: v["name"] for k, v in cx.cln["subs"].items()},
        "settings": {x["id"]: x["name"] for x in cx.cln["tax"]["settings"]},
        "sources": cx.srcs["sources"],
        "results": getattr(cx, "results", {}),
        "results_meta": getattr(cx, "results_meta", {}),
        "lanes": [{"id": l["id"], "name": l["name"]} for l in cx.cfg["lanes"]["list"]],
        "categories": cx.tk.get("categories", []),
        "drugs": {k: {"n": d.get("name") or k, "en": d.get("en"), "ph": d.get("phase"), "m": cx.mech_of(k) or "", "tg": d.get("targets") or [],
                      "t": sorted({cx.co2t[c] for c in d.get("cos") or [] if c in cx.co2t}), "us": k in cx.us_approved,
                      "i": inds_of(d)} for k, d in cx.drugs.items()},
        "trials": [{"id": t["id"], "n": t.get("name"), "nct": t.get("nct"), "d": t.get("drug"), "dis": t.get("dis"), "set": t.get("setting"), "ph": t.get("phase"), "st": t.get("status")}
                   for t in (cx.trials.values() if isinstance(cx.trials, dict) else cx.trials)],
        "digest": {"prompt": open(D("config/digest_prompt.md"), encoding="utf-8").read(), "limits": cx.cfg["digest"]["limits"], "odds": cx.cfg["digest"]["odds"],
                   "max_tk": cx.cfg["digest"]["max_tk"], "recent_days": cx.cfg["digest"]["recent_days"], **getattr(cx, "digest_meta", {})},
        "judge": {"prompt": open(D("config/judge_prompt.md"), encoding="utf-8").read(), "types": cx.cfg["precedent"]["types"],
                  "limits": cx.cfg["precedent"]["limits"], "pick_max": cx.cfg["precedent"]["pick_max"]},
        "issues": cx.issues,
        "funding": funding_of(cx),
        "fin": {k: v for k, v in cx.fin.items() if k in cx.tickers},
        "pipe": {k: v for k, v in cx.pipe_rows.items() if k in cx.drugs},
        "events": evs,
    }
    extra_dis = {"crc": "结直肠癌", "mm": "多发性骨髓瘤", "htn": "高血压", "epilepsy": "癫痫", "et": "特发性震颤", "copd": "慢阻肺", "psoriasis": "银屑病",
                 "dmd": "杜氏肌营养不良", "achondroplasia": "软骨发育不全", "igan": "IgA 肾病", "endometrial": "子宫内膜癌", "btc": "胆道癌"}
    for k, v in extra_dis.items():
        if k in used_dis:
            out["dis"].setdefault(k, v)
    return out


FUNDING_STALE_DAYS = 10


def inds_of(d):
    """药的适应证（疾病金字塔）：[[疾病 id, 原文写法]]，同一疾病只留一条，最多 6 条。"""
    out, seen = [], set()
    for x in d.get("inds") or []:
        k = (x.get("dis"), x.get("text"))
        if k in seen or not (x.get("dis") or x.get("text")):
            continue
        seen.add(k)
        out.append([x.get("dis"), x.get("text") or ""])
    return out[:6]


def funding_of(cx):
    """资金层快照 → 页面用的结构；只留“公司”页和右侧面板要用的字段。快照太旧时记一条提醒。"""
    f = cx.funding
    if not f:
        cx.issue("info", "funding", "没有资金层快照：公司页只显示事件，不显示现金跑道。用 cat.py pull-funding 拉一次")
        return None
    age = (cx.today - d(f["asof"])).days
    if age > FUNDING_STALE_DAYS:
        cx.issue("warn", "funding", "资金层快照是 %s 的，已经 %d 天没更新" % (f["asof"], age))
    known = set(cx.tickers)
    for c in f["companies"]:
        if c["id"] not in known:
            cx.issue("warn", "funding", "资金层里的 %s 不在股票清单里" % c["id"])
    return f


def cmd_pull_funding(args):
    with open(args.path, encoding="utf-8") as fh:
        f = json.load(fh)
    keep_c = ("id", "name", "en", "group", "market", "source_kind", "note", "risk", "risk_why", "runway", "guidance", "doubt",
              "doubt_past", "dilution_1y", "flags")
    out = {k: f[k] for k in ("asof", "metrics", "risk_rules", "fx") if k in f}
    out["sources"] = f.get("sources") or []
    out["companies"] = []
    known = {t["id"] for t in load("data/tickers.json")["tickers"]}
    skipped = 0
    for c in f["companies"]:
        if c["id"] not in known:          # 资金层也覆盖看板上的器械、供应链等公司；催化剂只留股票清单里有的
            skipped += 1
            continue
        o = {k: c.get(k) for k in keep_c}
        m = dict(c.get("metrics") or {}) if c.get("metrics") else None
        if m:
            m.pop("fin_tags", None)
        o["metrics"] = m
        md = dict(c.get("market_data") or {})
        if md.get("weekly"):
            md["weekly"] = md["weekly"][-60:]
        o["market_data"] = md
        o["events"] = (c.get("events") or [])[:15]
        out["companies"].append(o)
    save("data/_funding.json", out, indent=None)
    n = len([c for c in out["companies"] if c.get("risk")])
    print("已更新资金层快照：%d 家公司，其中 %d 家有资金数据（截至 %s；不在股票清单里的 %d 家没收）" % (len(out["companies"]), n, out["asof"], skipped))


def cmd_build(args):
    cx = Ctx(args.today)
    ev = assemble(cx)
    data = to_json(cx, ev)
    if LegacyDrugs:
        from master.catalog import Catalog
        connect_catalyst(data, Catalog(REPO).add_sales(os.path.join(REPO, "data")))
    os.makedirs(D("dist"), exist_ok=True)
    save("dist/catalysts.json", data, indent=None)
    tpl = open(D("web/template.html"), encoding="utf-8").read()
    blob = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    html = tpl.replace("/*__CAT_DATA__*/null", blob)
    with open(D("dist/catalysts.html"), "w", encoding="utf-8") as f:
        f.write(html)
    # 在线版：页面与数据分开，数据更新只换 catalysts.json
    os.makedirs(D("dist/site"), exist_ok=True)
    with open(D("dist/site/index.html"), "w", encoding="utf-8") as f:
        f.write(tpl.replace("/*__CAT_DATA__*/null", "null"))
    save("dist/site/catalysts.json", data, indent=None)
    write_ics(cx, ev)
    write_report(cx, ev)
    with open(D("dist/timing_todo.md"), "w", encoding="utf-8") as f:
        f.write(timing_report(cx, ev))
    n = data["meta"]["counts"]
    errs = [i for i in cx.issues if i["level"] == "error"]
    print("事件 %d（已揭晓 %d，待揭晓 %d）；问题：错误 %d，提醒 %d，信息 %d" % (n["events"], n["past"], n["future"], len(errs),
          sum(1 for i in cx.issues if i["level"] == "warn"), sum(1 for i in cx.issues if i["level"] == "info")))
    for i in errs:
        print("  错误", i["id"], i["msg"])
    print("→ dist/catalysts.html（离线单文件，%.0f KB）、dist/site/（在线版：index.html + catalysts.json）、dist/catalysts.ics、dist/check_report.md" % (len(html.encode()) / 1024))
    return 1 if errs else 0


def write_report(cx, ev):
    lines = ["# 核对报告（%s）" % cx.today, ""]
    for lv, name in (("error", "错误（必须修）"), ("warn", "提醒"), ("info", "信息")):
        xs = [i for i in cx.issues if i["level"] == lv]
        lines.append("## %s：%d" % (name, len(xs)))
        for i in xs:
            t = ev.get(i["id"], {}).get("title", "")
            lines.append("- `%s` %s — %s" % (i["id"], t, i["msg"]))
        lines.append("")
    open(D("dist/check_report.md"), "w", encoding="utf-8").write("\n".join(lines))


def write_ics(cx, ev):
    rows = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//yaocheng//catalysts//ZH", "X-WR-CALNAME:催化剂"]
    for e in ev.values():
        if e.get("past") or not e.get("s") or e.get("p") not in ("D", "W") or e.get("from") == "rule":
            continue
        s = e["s"]
        en = (e.get("e") or s) + dt.timedelta(days=1)
        tick = " ".join(x["t"] for x in exposures(cx, e) if x["k"] in ("own", "partner"))
        rows += ["BEGIN:VEVENT", "UID:%s@yaocheng-catalysts" % re.sub(r"[^\w.-]", "_", e["id"]), "DTSTAMP:%s" % dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ"),
                 "DTSTART;VALUE=DATE:%s" % s.strftime("%Y%m%d"), "DTEND;VALUE=DATE:%s" % en.strftime("%Y%m%d"),
                 "SUMMARY:%s" % ics_escape(("[%s] " % tick if tick else "") + (e.get("title") or "")),
                 "DESCRIPTION:%s" % ics_escape("%s｜依据：%s｜%s" % (e.get("q") or "", cx.cfg["basis"].get(e.get("basis"), {}).get("name", ""), (e.get("src") or [{}])[0].get("u") or "")),
                 "END:VEVENT"]
    rows.append("END:VCALENDAR")
    open(D("dist/catalysts.ics"), "w", encoding="utf-8").write("\r\n".join(rows) + "\r\n")


def ics_escape(s):
    return s.replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\n", "\\n")


def find(ev, eid):
    if eid in ev:
        return ev[eid]
    for e in ev.values():
        if e.get("cid") == eid:
            return e
    sys.exit("找不到事件 %s" % eid)


def fmt_win(e):
    if not e.get("s"):
        return "未公布"
    if e["p"] == "D":
        return iso(e["s"])
    return "%s ~ %s（%s）" % (iso(e["s"]), iso(e.get("e")) or "开放", e["p"])


def cmd_ls(args):
    cx = Ctx(args.today)
    ev = assemble(cx)
    T = cx.today
    rows = []
    for e in ev.values():
        if bool(e.get("past")) != bool(args.past):
            continue
        if args.ticker and not any(x["t"] == args.ticker for x in e["ex"]):
            continue
        if args.days and (not e.get("s") or (e["s"] - T).days > args.days):
            continue
        rows.append(e)
    rows.sort(key=lambda e: e.get("s") or dt.date(2100, 1, 1), reverse=bool(args.past))
    for e in rows[: args.limit]:
        tk = ",".join(x["t"] for x in e["ex"] if x["k"] in ("own", "partner"))
        print("%-26s %-8s %-10s %-24s %s" % (fmt_win(e)[:26], e["status"], tk[:10], e["id"][:24], e.get("title") or ""))


def cmd_show(args):
    cx = Ctx(args.today)
    ev = assemble(cx)
    e = find(ev, args.id)
    print(e.get("title"))
    print("问题：", e.get("q") or "")
    print("时间：", fmt_win(e), "｜依据：", cx.cfg["basis"].get(e.get("basis"), {}).get("name"), "｜等级：", e.get("grade"), "｜状态：", e["status"])
    if e.get("der"):
        print("推算：", e["der"])
    for h in e.get("hist") or []:
        print("  预告史 %s → %s ~ %s ｜ %s" % (h["a"], h["s"], h["e"], h["by"]))
    if e.get("rt"):
        print("结果：", e["rt"])
    for x in e["ex"]:
        print("  %s %-10s %s" % (SIGN[x["k"]], x["t"], x["why"]))
    for s in e.get("src") or []:
        print("  来源", s.get("n") or "", s.get("u") or "")


def cmd_set_window(args):
    cur = load("data/curated.json")
    for c in cur["events"]:
        if c["id"] == args.id:
            parse_win(args.win)
            old = c.get("win") or c.get("date")
            c.setdefault("hist", [])
            c["hist"].append({"asof": args.asof or dt.date.today().isoformat(), "win": args.win, "by": args.by, "src": args.src, "basis": args.basis})
            c.pop("date", None)
            if re.fullmatch(r"\d{4}-\d{2}-\d{2}", args.win):
                c["date"] = args.win
                c.pop("win", None)
            else:
                c["win"] = args.win
            c["basis"] = args.basis
            # 目标日过了、记成“待核”的结果，换了新窗口就不再是待核
            if (c.get("outcome") or {}).get("res") == "pending":
                c.pop("outcome")
            save("data/curated.json", cur)
            print("已更新 %s：%s → %s（旧窗口留在预告史里）" % (args.id, old, args.win))
            return
    sys.exit("data/curated.json 里没有 %s；金字塔自动事件请先在 curated 里加一条 overlay" % args.id)


def cmd_happen(args):
    cur = load("data/curated.json")
    for c in cur["events"]:
        if c["id"] == args.id:
            c["outcome"] = {"res": args.res, "text": args.text}
            c["date"] = args.date
            c.pop("win", None)
            c.pop("pcd", None)
            c.setdefault("src", []).append({"u": args.src, "n": args.src_name or "揭晓原文"})
            for m in args.move or []:
                t, chg, on = m.split(":")
                c.setdefault("moves", []).append({"t": t, "d": chg, "on": on, "src": args.src})
            save("data/curated.json", cur)
            print("已记录 %s 于 %s 揭晓：%s" % (args.id, args.date, args.res))
            return
    sys.exit("data/curated.json 里没有 %s" % args.id)


def cmd_brief(args):
    cx = Ctx(args.today)
    ev = assemble(cx)
    lines = ["# 催化剂更新任务书（%s）" % cx.today, "",
             "请联网逐条核对下面的事件，只用公司公告、监管机构或会议主办方的原文；每条返回：事件 id、新时间窗（按 config/rules.json 的写法）、依据（company / official / statutory / registry / third）、原文链接、原文里那句话（≤30 字）。没找到就写“未找到”，不要猜。", ""]
    for st, title in (("overdue", "已过窗口末端仍未揭晓"), ("due", "目标日已过、结果待核"), ("closing", "窗口只剩 30 天内")):
        xs = [e for e in ev.values() if e["status"] == st]
        lines.append("## %s（%d）" % (title, len(xs)))
        for e in xs:
            lines.append("- `%s` %s｜当前：%s" % (e.get("cid") or e["id"], e.get("title"), fmt_win(e)))
        lines.append("")
    xs = [e for e in ev.values() if e["status"] == "open" and e.get("w", 1) >= 2]
    lines.append("## 时间未公布、但分量较重（%d）" % len(xs))
    for e in xs:
        lines.append("- `%s` %s" % (e.get("cid") or e["id"], e.get("title")))
    lines.append("")
    need = [i for i in cx.issues if "简报读法" in i["msg"]]
    lines.append("## 一年内的临床揭晓还没有读法（%d）：cat.py digest-brief → 写 → import-digest" % len(need))
    for i in need:
        e = find(ev, i["id"]) if i["id"] else None
        lines.append("- `%s` %s｜%s" % (i["id"], (e or {}).get("title", ""), fmt_win(e) if e else ""))
    lines.append("")
    xs = [e for e in ev.values() if not e.get("past") and e.get("grade") == "C" and e.get("from") == "curated"]
    lines.append("## C 级（第三方 / 历史同期），请找原文升级（%d）" % len(xs))
    for e in xs:
        lines.append("- `%s` %s｜当前：%s" % (e["id"], e.get("title"), fmt_win(e)))
    out = "\n".join(lines)
    open(D("dist/brief.md"), "w", encoding="utf-8").write(out)
    print(out)


def cmd_check(args):
    cx = Ctx(args.today)
    assemble(cx)
    for i in cx.issues:
        print("%-5s %-28s %s" % (i["level"], i["id"], i["msg"]))
    return 1 if any(i["level"] == "error" for i in cx.issues) else 0


def cmd_ics(args):
    cx = Ctx(args.today)
    ev = assemble(cx)
    write_ics(cx, ev)
    print("→ dist/catalysts.ics")


def cmd_discover(args):
    sys.path.insert(0, ROOT)
    from adapters import ctgov
    cx = Ctx(args.today)
    old = cx.discovered or {}
    if old.get("at") and not args.force and old.get("v") == ctgov.DISCOVER_V and (cx.today - d(old["at"])).days < args.max_age:
        print("ClinicalTrials.gov 检索快照是 %s 的，不到 %d 天，不重查（--force 强制）" % (old["at"], args.max_age))
        return 0
    cx.discovered = {}
    ev = build_events(cx)
    targets = discover_targets(cx, ev)
    snap = ctgov.discover(targets, ROOT, cx.today, fixture=args.fixture)
    print("ClinicalTrials.gov：查了 %d 个 III 期 / 已申报药，%d 个找到对得上的 III 期试验，失败 %d 次 → data/_ctgov_discover.json" % (
        len(targets), len(snap["drugs"]), len(snap["errors"])))
    return 0


def cmd_pull_timing(args):
    """时间线索（同仓库 agent/timing/out/timing.json）→ data/_timing.json。"""
    with open(args.file, encoding="utf-8") as fh:
        t = json.load(fh)
    save("data/_timing.json", t, indent=None)
    print("时间线索：%s" % json.dumps(t.get("stats"), ensure_ascii=False))


def cmd_sync(args):
    sys.path.insert(0, ROOT)
    from adapters import ctgov
    cx = Ctx(args.today)
    if args.source != "ctgov":
        sys.exit("目前只有 ctgov 适配器；其它来源见 data/sources.json 的状态")
    new, changes, errors = ctgov.sync(cx, ROOT, fixture=args.fixture)
    print("ClinicalTrials.gov：%d 项试验，完成日或状态变化 %d 项，失败 %d 项 → dist/ctgov_changes.json" % (len(new), len(changes), len(errors)))
    for c in changes:
        print("  %s %s：%s → %s" % (c["nct"], c["ref"], c["from"], c["to"]))
    return 0


def _extract(html_path, script_id):
    s = open(html_path, encoding="utf-8").read()
    m = re.search(r'<script[^>]*id="%s"[^>]*>' % script_id, s)
    if not m:
        sys.exit("%s 里找不到 id=%s 的数据块" % (html_path, script_id))
    return json.loads(s[m.end(): s.find("</script>", m.end())])


def cmd_pull_pyramid(args):
    """两个参数：临床页和金字塔页（都刷新）；一个参数：只用金字塔页刷新药物、靶点、公司（仓库里的 disease_pyramid 每天能构建，
    临床页的试验数据暂时保持上一次的快照）。"""
    if len(args.paths) == 2:
        clinical, index = args.paths
        cln = _extract(clinical, "CLN")
        save("data/_pyramid_clinical.json", cln)
    else:
        index = args.paths[0]
        cln = load("data/_pyramid_clinical.json")
    pyr = _extract(index, "PYR")
    keep = {"r": [dict({k: x.get(k) for k in ("id", "name", "en", "mod", "year", "phase", "targets", "cos", "inds")},
                       **({"kind": "regimen"} if (x.get("research") or {}).get("kind") == "治疗方案" else {})) for x in pyr["r"]],
            "g": pyr["g"], "c": pyr["c"], "dl": pyr["dl"], "meta": pyr["meta"]}
    save("data/_pyramid_entities.json", keep, indent=None)
    print("已更新金字塔快照：试验 %d，药物 %d，靶点 %d，公司 %d，交易 %d（数据 %s）" % (len(cln["trials"]), len(keep["r"]), len(keep["g"]), len(keep["c"]), len(keep["dl"]), cln["meta"].get("dataVersion")))


DASH_SITE = "https://youthme2026-6666.github.io/pharma-dashboard/c/%s/"
FIN_FIELDS = ("revenue", "cost_of_sales", "gross_profit", "rnd", "sga", "operating_income", "net_income")
FIN_KEEP = 9          # 最近 9 期：近四期 + 上年同期都在


def _csv(path):
    import csv
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def _num(v):
    try:
        return round(float(v), 3) if v not in (None, "") else None
    except ValueError:
        return None


def dashboard_fin(repo, dash):
    """看板统一格式数据 → 公司页“经营”“产品”两栏用的摘要：最近 9 期利润表（单季，没有单季用半年，再没有用全年）
    和同样期间的产品拆分（没有产品拆分时用业务分部）。只摘录，数字原样来自 data/<公司>/ 的统一格式文件。"""
    d = os.path.join(repo, "data", dash)
    inc = _csv(os.path.join(d, "income.csv"))
    if not inc:
        return None
    for months, per in (("3", "Q"), ("6", "H"), ("12", "Y")):
        rows = [r for r in inc if r.get("months") == months]
        if len(rows) >= 2:
            break
    rows = sorted(rows, key=lambda r: r["period_end"])[-FIN_KEEP:]
    if not rows:
        return None
    out = {"ccy": rows[-1].get("currency"), "per": per, "page": DASH_SITE % dash,
           "p": [[r["fiscal_year"] + r["fiscal_period"], r["period_end"]] for r in rows],
           "inc": {k: [_num(r.get(k)) for r in rows] for k in FIN_FIELDS},
           "src": rows[-1].get("source")}
    seg = _csv(os.path.join(d, "segments.csv"))
    ends = [r["period_end"] for r in rows]
    if LegacyDrugs:
        seg = merge_segments(d, seg)
        for row in seg:
            row["name_zh"] = public_zh(row)
            row["name_en"] = public_en(row)
    elif any(r.get("axis") == "product" and (r.get("source") or "").startswith("SEC ") for r in seg):
        for row in seg:
            if row.get("axis") == "product" and (row.get("source") or "").startswith("SEC "):
                row["name_zh"] = ""
    axes = (("product", "产品"),) if any(r.get("axis") == "product" and r.get("value") for r in seg) else (("segment", "业务分部"),)
    for axis, label in axes:
        xs = [r for r in seg if r.get("axis") == axis and r["period_end"] in ends and r.get("months") == rows[-1].get("months")]
        if not xs:
            continue
        out["prod"] = {"axis": axis, "label": label, "items": _prod_items(xs, ends)}
        break
    if "prod" not in out:
        # 收入构成比利润表粗（例如 20-F 公司只有全年的产品拆分、季度数来自业绩公告；A 股只有年报、中报里有产品）：
        # 产品栏用收入构成自己的期间（半年，没有就全年），营收取同样期间的利润表行
        for months, per2 in (("3", "Q"), ("6", "H"), ("12", "Y")):
            if months == rows[-1].get("months"):
                continue
            for axis, label in axes:
                xs = [r for r in seg if r.get("axis") == axis and r.get("months") == months]
                if not xs:
                    continue
                ends2 = sorted({r["period_end"] for r in xs})[-FIN_KEEP:]
                incm = {r["period_end"]: r for r in inc if r.get("months") == months}
                lab = {r["period_end"]: r["fiscal_year"] + r["fiscal_period"] for r in xs}
                if months == "3" and LegacyDrugs:
                    verified = supplement(dash)[1]
                    for end in ends2:
                        if lab[end] in verified:
                            incm.setdefault(end, {"revenue": verified[lab[end]]})
                out["prod"] = {"axis": axis, "label": label, "items": _prod_items([r for r in xs if r["period_end"] in ends2], ends2),
                               "per": per2, "p": [[lab[e], e] for e in ends2], "rev": [_num((incm.get(e) or {}).get("revenue")) for e in ends2]}
                break
            if "prod" in out:
                break
    return out


def _prod_items(xs, ends):
    items = {}
    for r in xs:
        it = items.setdefault(r["member"], {"m": r["member"], "n": r.get("name_zh") or r.get("name_en") or r["member"],
                                           "en": r.get("name_en") or "", "g": r.get("group") or "", "v": [None] * len(ends)})
        it["v"][ends.index(r["period_end"])] = _num(r.get("value"))
    return sorted(items.values(), key=lambda it: -(it["v"][-1] or 0))


def pyramid_pipeline(repo):
    """疾病金字塔的公司管线（disease_pyramid/data/pipeline.json）→ 每个药最近的几条在研 / 上市记录（适应证、阶段、出处）。
    只留还在申报里出现的（status 不是 unlisted），同一适应证只留最新一条。"""
    pdir = os.path.join(repo, "disease_pyramid", "data")
    pp = os.path.join(pdir, "pipeline.json")
    if not os.path.exists(pp):
        return {}
    with open(pp, encoding="utf-8") as fh:
        rows = json.load(fh)
    with open(os.path.join(pdir, "assets.json"), encoding="utf-8") as fh:
        a2d = {a["id"]: a.get("drug") for a in json.load(fh)}
    best = {}
    for r in rows:
        drug = a2d.get(r.get("aid"))
        if not drug or r.get("status") == "unlisted":
            continue
        k = (drug, r.get("ikey") or r.get("ind"))
        if k not in best or (r.get("src") or {}).get("date", "") > (best[k].get("src") or {}).get("date", ""):
            best[k] = r
    out = {}
    for (drug, _), r in best.items():
        src = r.get("src") or {}
        out.setdefault(drug, []).append({"ind": r.get("ind"), "dis": r.get("dis"), "ph": r.get("phase"), "st": r.get("status"),
                                         "partner": r.get("partner") or None, "u": src.get("url"), "t": src.get("title"), "d": src.get("date"),
                                         "conf": r.get("conf")})
    for drug in out:
        out[drug].sort(key=lambda x: (PH_ORDER.index(x["ph"]) if x["ph"] in PH_ORDER else 9, -(int((x["d"] or "0").replace("-", "")[:8] or 0))))
        out[drug] = out[drug][:8]
    return out


COASSET_ROWS = 8          # 每个资产最多留几条适应证


def pyramid_coassets(repo):
    """公司管线采集的全部资产（disease_pyramid/data/pipeline.json + assets.json），按金字塔公司分：
    {公司: {"u": [出处链接], "a": [{id, n, g, drug, ph, mod, last, i: [[适应证, 阶段, 状态, 日期, 出处序号]]}]}}。
    只留还在申报里的（在研 / 已上市）；没对上药物库的资产（drug 为空）也留——公司页的管线要列全。"""
    pdir = os.path.join(repo, "disease_pyramid", "data")
    pp, ap = os.path.join(pdir, "pipeline.json"), os.path.join(pdir, "assets.json")
    if not (os.path.exists(pp) and os.path.exists(ap)):
        return {}
    with open(pp, encoding="utf-8") as fh:
        rows = json.load(fh)
    with open(ap, encoding="utf-8") as fh:
        assets = {a["id"]: a for a in json.load(fh)}
    by = {}
    for r in rows:
        if r.get("status") not in ("active", "approved") or r.get("phase") not in PH_ORDER or r.get("aid") not in assets:
            continue
        k = (r["aid"], r.get("ikey") or r.get("ind"))
        if k not in by or (r.get("src") or {}).get("date", "") > (by[k].get("src") or {}).get("date", ""):
            by[k] = r
    per = {}
    for (aid, _), r in by.items():
        per.setdefault(aid, []).append(r)
    out = {}
    for aid, rs in per.items():
        a = assets[aid]
        rs.sort(key=lambda r: (PH_ORDER.index(r["phase"]), -(int(((r.get("src") or {}).get("date") or "0").replace("-", "")[:8] or 0))))
        co = out.setdefault(a.get("co"), {"u": [], "a": [], "_u": {}})
        inds = []
        for r in rs[:COASSET_ROWS]:
            u = (r.get("src") or {}).get("url") or ""
            if u not in co["_u"]:
                co["_u"][u] = len(co["u"])
                co["u"].append(u)
            inds.append([r.get("ind") or "", r["phase"], r["status"], (r.get("src") or {}).get("date") or "", co["_u"][u]])
        names = [n for n, kind in a.get("names") or [] if kind in ("inn", "code", "brand")]
        co["a"].append({"id": aid, "n": rs[0].get("asset") or a.get("name") or aid, "g": a.get("name") or "",
                        "al": [n for n in names if n not in (a.get("name"), rs[0].get("asset"))][:4],
                        "drug": a.get("drug") or None, "ph": rs[0]["phase"], "mod": a.get("mod") or "",
                        "last": max((r.get("src") or {}).get("date") or "" for r in rs), "more": max(0, len(rs) - COASSET_ROWS), "i": inds})
    for co in out.values():
        co.pop("_u")
        co["a"].sort(key=lambda x: (PH_ORDER.index(x["ph"]), x["n"].lower()))
    return out


# ---------- 公司指引：管线原始记录（GPT 摘录、逐行核对过原文）里带“预计何时”的原话 → 读出 / 递交 / 审批事件 ----------
_Y = r"(20[2-3]\d)"
GUIDE_WIN = [
    (re.compile(r"\b(?:first|1st)\s+half\s+(?:of\s+)?" + _Y, re.I), lambda m: "%s-H1" % m.group(1)),
    (re.compile(r"\b(?:second|2nd)\s+half\s+(?:of\s+)?" + _Y, re.I), lambda m: "%s-H2" % m.group(1)),
    (re.compile(r"\b(?:1H|H1)\s*'?" + _Y, re.I), lambda m: "%s-H1" % m.group(1)),
    (re.compile(r"\b(?:2H|H2)\s*'?" + _Y, re.I), lambda m: "%s-H2" % m.group(1)),
    (re.compile(r"\bmid-?\s?" + _Y, re.I), lambda m: "mid-%s" % m.group(1)),
    (re.compile(r"\b(first|second|third|fourth)\s+quarter\s+(?:of\s+)?" + _Y, re.I),
     lambda m: "%s-Q%d" % (m.group(2), ("first", "second", "third", "fourth").index(m.group(1).lower()) + 1)),
    (re.compile(r"\bQ([1-4])\s*'?" + _Y, re.I), lambda m: "%s-Q%s" % (m.group(2), m.group(1))),
    (re.compile(r"\b(?:the\s+)?(?:end|close)\s+of\s+" + _Y, re.I), lambda m: "%s-Q4" % m.group(1)),
    (re.compile(r"\byear[- ]end\s+(?:of\s+)?" + _Y, re.I), lambda m: "%s-Q4" % m.group(1)),
    (re.compile(r"\b(January|February|March|April|May|June|July|August|September|October|November|December)\s+(?:of\s+)?" + _Y, re.I),
     lambda m: "%s-%02d" % (m.group(2), ("january", "february", "march", "april", "may", "june", "july", "august", "september", "october",
                                         "november", "december").index(m.group(1).lower()) + 1)),
    (re.compile(r"\bearly\s+" + _Y, re.I), lambda m: "%s-H1" % m.group(1)),
    (re.compile(r"\blate\s+" + _Y, re.I), lambda m: "%s-H2" % m.group(1)),
    (re.compile(r"\b(?:in|during|by)\s+" + _Y + r"\b(?!\s*(?:-|–|/|to)\s*(?:H|20))", re.I), lambda m: m.group(1)),
]
GUIDE_KIND = [
    ("decision", re.compile(r"PDUFA|target action date|(?:approval|regulatory)\s+decision|decision\s+(?:is\s+)?(?:expected|anticipated)", re.I)),
    ("filing", re.compile(r"\b(?:submit|submission|file|filing)\w*\b.{0,90}?\b(?:NDA|BLA|MAA|sNDA|sBLA|regulatory|marketing authori[sz]ation|approvals?)\b"
                          r"|\b(?:NDA|BLA|MAA|sNDA|sBLA|regulatory|FDA|EMA|PMDA|NMPA|global|U\.?S\.?|EU)\s+(?:submissions?|filings?)", re.I)),
    ("readout", re.compile(r"\b(?:share|report|announce|present|disclose|release)\w*\b.{0,70}?\b(?:results|data|top-?line|read-?outs?)\b"
                           r"|\b(?:results|data|top-?line|read-?outs?)\b.{0,50}?\b(?:expected|anticipated|planned)\b", re.I)),
]
GUIDE_FUT = re.compile(r"\b(?:expect\w*|anticipat\w*|plans?|planned|on track|will|intends?|guid\w*|projected|targeting)\b|^\s*(?:also\s+)?to\s+(?:share|report|submit|file|present)", re.I)
GUIDE_SPLIT = re.compile(r"(?<=[.;])\s+|\s+and\s+(?:also\s+)?(?=to\s+(?:share|report|submit|file|present))", re.I)


def guide_events(quote):
    """一句原话 → [(种类, 时间窗写法, 原文里的时间说法)]。只认将来时（预计、计划、on track、will……）；
    时间说法取离动作最近、在它后面的那个（“2026 年底完成入组，2027 年中公布结果” → 结果是 2027 年中）。"""
    out = []
    for clause in GUIDE_SPLIT.split(quote or ""):
        if not GUIDE_FUT.search(clause):
            continue
        for kind, rx in GUIDE_KIND:
            m = rx.search(clause)
            if not m:
                continue
            best = None
            for wrx, f in GUIDE_WIN:
                for w in wrx.finditer(clause):
                    dist = w.start() - m.end() if w.start() >= m.start() else (m.start() - w.end()) + 200
                    if best is None or dist < best[0]:
                        best = (dist, f(w), w.group(0))
            if best:
                out.append((kind, best[1], best[2]))
            break
    return out


GUIDE_LOOKBACK_DAYS = 200          # 公司指引只看最近 200 天的文件（两个季度多一点）


def d0(s):
    return dt.date.fromisoformat(s[:10])


def _names_norm(s):
    return re.sub(r"[^a-z0-9]", "", (s or "").lower())


def guide_win(phrase):
    """一个时间说法（“mid-2027”“H1 2027”“November 2026”）→ 时间窗写法；认不出返回 None。"""
    for wrx, f in GUIDE_WIN:
        m = wrx.search(" " + (phrase or "") + " ")
        if m:
            return f(m)
    return None


def pyramid_guidance(repo):
    """公司说的“预计何时”→ 候选事件。两处来源，同一个药、同一类事件、同一个适应证只用最新、优先级高的说法：
    1) research/milestones/<公司>/：业绩公告里的里程碑（GPT 摘录：种类、时间说法、原话，核对过原话在文件里、时间说法在原话里）；
    2) research/pipeline/<公司>/：管线原始记录的原话里顺带写的时间（固定规则认）。只看最近 200 天的文件。药按资产别名对到金字塔的药 id。"""
    import glob
    pdir = os.path.join(repo, "disease_pyramid")
    ap = os.path.join(pdir, "data", "assets.json")
    if not os.path.exists(ap):
        return [], {}
    with open(ap, encoding="utf-8") as fh:
        assets = json.load(fh)
    alias, names = {}, {}
    for a in assets:
        if not a.get("drug"):
            continue
        for n, _k in a.get("names") or []:
            alias.setdefault((a.get("co"), _names_norm(n)), a["drug"])
            names.setdefault(a["drug"], [])
            if n not in names[a["drug"]]:
                names[a["drug"]].append(n)
    rows, took = [], set()
    for sub, is_ms in (("milestones", True), ("pipeline", False)):
        base = os.path.join(pdir, "research", sub)
        if not os.path.isdir(base):
            continue
        for co in sorted(os.listdir(base)):
            d = os.path.join(base, co)
            if not os.path.isdir(d):
                continue
            files = sorted(glob.glob(os.path.join(d, "*.json")), key=lambda f: os.path.basename(f).rsplit("_", 1)[-1], reverse=True)
            if not files:
                continue
            newest = os.path.basename(files[0]).rsplit("_", 1)[-1][:10]
            floor = (d0(newest) - dt.timedelta(days=GUIDE_LOOKBACK_DAYS)).isoformat() if re.match(r"\d{4}-\d{2}-\d{2}", newest) else ""
            for f in files:
                date = os.path.basename(f).rsplit("_", 1)[-1][:10]
                if date < floor:
                    break
                with open(f, encoding="utf-8") as fh:
                    rec = json.load(fh)
                src = rec.get("source") or {}
                got = set()
                for r in rec.get("rows") or []:
                    drug = alias.get((co, _names_norm(r.get("asset_raw") or r.get("asset"))))
                    if not drug:
                        continue
                    if is_ms:
                        kind, win = r.get("milestone"), guide_win(r.get("when"))
                        found = [(kind, win, r.get("when"))] if kind in ("readout", "filing", "decision") and win else []
                    else:
                        found = guide_events(r.get("quote"))
                    for kind, win, said in found:
                        k = (drug, kind, _names_norm(r.get("indication"))[:30])
                        if k in took:
                            continue
                        got.add(k)
                        rows.append({"co": co, "drug": drug, "asset": r.get("asset"), "ind": r.get("indication"), "kind": kind, "win": win,
                                     "said": said, "quote": r.get("quote"), "u": src.get("url"), "t": src.get("title"), "date": src.get("date"),
                                     "via": "milestones" if is_ms else "pipeline"})
                took |= got
    return rows, names


def cmd_pull_dashboard(args):
    n = 0
    base = os.path.join(args.repo, "data")
    for cid in sorted(os.listdir(base)):
        f = os.path.join(base, cid, "events.json")
        if os.path.exists(f):
            with open(f, encoding="utf-8") as fh:
                save("data/_dashboard_%s_events.json" % cid, json.load(fh))
            n += 1
    print("已复制 %d 家公司的事件文件（财务看板 %s）" % (n, args.repo))
    fin = {}
    for t in load("data/tickers.json")["tickers"]:
        if t.get("dash"):
            x = dashboard_fin(args.repo, t["dash"])
            if x:
                fin[t["id"]] = x
    save("data/_dashboard_fin.json", fin, indent=None)
    print("公司财报摘要：%d 家（其中有产品或分部拆分 %d 家）→ data/_dashboard_fin.json" % (len(fin), sum(1 for x in fin.values() if x.get("prod"))))
    pipe = pyramid_pipeline(args.repo)
    save("data/_pyramid_pipeline.json", pipe, indent=None)
    print("管线记录：%d 个药 → data/_pyramid_pipeline.json" % len(pipe))
    coa = pyramid_coassets(args.repo)
    save("data/_pyramid_coassets.json", coa, indent=None)
    print("公司管线资产：%d 家公司、%d 个资产（其中没对上药物库的 %d 个）→ data/_pyramid_coassets.json" % (
        len(coa), sum(len(c["a"]) for c in coa.values()), sum(1 for c in coa.values() for a in c["a"] if not a["drug"])))
    guide, names = pyramid_guidance(args.repo)
    save("data/_pyramid_guidance.json", {"rows": guide, "names": names}, indent=None)
    print("公司指引原话：%d 条（%d 个药）→ data/_pyramid_guidance.json" % (len(guide), len({g["drug"] for g in guide})))


def _fb():
    return load("data/feedback.json") if os.path.exists(D("data/feedback.json")) else {"docs": []}


def cmd_judge_brief(args):
    """给任意模型的先例判断任务书：提示词 + 每条待揭晓的候选 + 用户上次的对 / 不对。"""
    cx = Ctx(args.today)
    ev = assemble(cx)
    fb = _fb()
    no = {(d["event"], d["precedent"]) for d in fb["docs"] if d.get("verdict") == "no"}
    miss = {d["event"]: d.get("note", "") for d in fb["docs"] if d.get("kind") == "missing" and d.get("note")}
    want = set(args.id or [])
    xs = [e for e in ev.values() if e.get("cand") and (e["id"] in want or (not want and (args.all or not e.get("pre") or e["id"] in miss or any(k[0] == e["id"] for k in no))))]
    xs.sort(key=lambda e: (e.get("s") or dt.date(2100, 1, 1)))
    out = [open(D("config/judge_prompt.md"), encoding="utf-8").read(), "",
           "# 本轮任务（%s，%d 条）" % (cx.today, len(xs)),
           "按事件 id 输出一个 JSON 对象：{\"<事件 id>\": {\"line\", \"bar\", \"links\": [...]}, ...}。只从该事件的候选里挑；候选里没有合适的就给空 links。", ""]
    for e in xs:
        out.append("## `%s` %s" % (e.get("cid") or e["id"], e.get("title")))
        out.append("- 要回答的问题：%s" % (e.get("q") or "—"))
        out.append("- 试验：%s｜试验组：%s｜对照：%s｜人群：%s" % (e.get("tn") or "—", e.get("arm") or "—", e.get("ctrl") or "—", e.get("pop") or "—"))
        out.append("- 时间窗：%s" % fmt_win(e))
        if e.get("pre"):
            out.append("- 上一轮：%s｜线：%s｜先例：%s" % (e["pre"].get("line"), e["pre"].get("bar"), "、".join("%s(%s)" % (l["p"], l["type"]) for l in e["pre"]["links"]) or "无"))
        bad = [p for (eid, p) in no if eid == e["id"]]
        if bad:
            out.append("- 用户标了“不对”：%s（别再选，除非你有新理由并写进 why）" % "、".join(bad))
        if e["id"] in miss:
            out.append("- 用户说漏了：%s" % miss[e["id"]])
        out.append("- 候选：")
        for c in e["cand"]:
            p = ev[c["id"]]
            out.append("  - `%s` %s｜%s｜%s｜召回理由：%s" % (c["id"], iso(p.get("d") or p.get("s")), p.get("title"), (p.get("rt") or "")[:90], "、".join(c["f"])))
        out.append("")
    text = "\n".join(out)
    open(D("dist/judge_brief.md"), "w", encoding="utf-8").write(text)
    print("→ dist/judge_brief.md（%d 条待判断）" % len(xs))


def cmd_import_precedents(args):
    """把模型输出并入 data/precedents.json：旧判断进 history，新一轮升版本；核对不过就整轮退回。"""
    with open(args.file, encoding="utf-8") as f:
        new = json.load(f)
    new = new.get("items", new)
    path = D("data/precedents.json")
    with open(path, encoding="utf-8") as f:
        raw = f.read()
    pj = json.loads(raw)
    n = int(re.sub(r"\D", "", pj.get("version", "p0")) or 0) + 1
    ver = args.version or "p%d" % n
    today = iso(Ctx(args.today).today)
    for k, it in new.items():
        if k in pj["items"]:
            pj["history"].append(dict(pj["items"][k], event=k, v=pj.get("version"), at=pj.get("at")))
        pj["items"][k] = {"line": it.get("line", ""), "bar": it.get("bar", ""), "links": it.get("links", [])}
    pj.update(version=ver, by=args.by, at=today)
    save("data/precedents.json", pj)
    cx = Ctx(args.today)
    assemble(cx)
    errs = [i for i in cx.issues if i["level"] == "error" and i["id"] in new]
    warns = [i for i in cx.issues if i["level"] == "warn" and i["id"] in new]
    if errs:
        with open(path, "w", encoding="utf-8") as f:
            f.write(raw)
        for i in errs:
            print("error %-28s %s" % (i["id"], i["msg"]))
        print("核对没过，已退回，precedents.json 没有改。")
        return 1
    for i in warns:
        print("warn  %-28s %s" % (i["id"], i["msg"]))
    print("已并入 %d 条，版本 %s（旧判断进 history）" % (len(new), ver))


def cmd_digest_brief(args):
    """简报读法任务书：缺读法、待复核、或指定的事件，附全部资料。"""
    cx = Ctx(args.today)
    ev = assemble(cx)
    T = cx.today
    fb = _fb()
    bad = {d["event"] for d in fb["docs"] if d.get("kind") == "read" and d.get("verdict") == "no"}
    want = set(args.id or [])
    def need(e):
        if want:
            return (e.get("cid") or e["id"]) in want or e["id"] in want
        if e.get("dg"):
            return args.all or e["dg"].get("stale") or e["id"] in bad
        if is_upcoming_clinical(e) and e.get("w", 1) >= 2 and e.get("s") and (e["s"] - T).days <= args.days:
            return True
        return False
    xs = sorted([e for e in ev.values() if need(e)], key=lambda e: (e.get("s") or dt.date(2100, 1, 1)))
    out = [open(D("config/digest_prompt.md"), encoding="utf-8").read(), "", "# 本轮（%s，%d 条）" % (T, len(xs)), ""]
    for e in xs:
        out.append("## `%s` %s" % (e.get("cid") or e["id"], e.get("title")))
        out.append("- 状态：%s｜时间：%s｜依据：%s %s 级" % ("已揭晓 " + (e.get("res") or "") if e.get("past") else "待揭晓", fmt_win(e), e.get("basis"), e.get("grade")))
        for k, n in (("q", "问题"), ("tn", "试验"), ("pop", "人群"), ("rt", "结果"), ("note", "备注")):
            if e.get(k):
                out.append("- %s：%s" % (n, e[k]))
        out.append("- 可用股票：%s" % "、".join("%s(%s)" % (x["t"], x["k"]) for x in e.get("ex", [])))
        if e.get("dg"):
            out.append("- 现有读法：%s" % json.dumps({k: v for k, v in e["dg"].items() if k != "chg"}, ensure_ascii=False))
        if e["id"] in bad:
            out.append("- 用户标了“读法不对”，请重写并在 chg 里说明改了什么")
        for l in (e.get("pre") or {}).get("links", []):
            p = ev[l["p"]]
            out.append("- 先例（%s）：%s｜%s｜%s" % (l["type"], p.get("title"), (p.get("rt") or "")[:90], l.get("why")))
        for c in e.get("cand", [])[:8]:
            p = ev[c["id"]]
            out.append("- 候选：%s %s｜%s" % (iso(p.get("d") or p.get("s")), p.get("title"), (p.get("rt") or "")[:90]))
        out.append("")
    open(D("dist/digest_brief.md"), "w", encoding="utf-8").write("\n".join(out))
    print("→ dist/digest_brief.md（%d 条）" % len(xs))


def cmd_import_digest(args):
    """并入模型写的简报读法：先核对，有错整轮退回；通过则记下写读法时的时间窗，以后窗口一变就标“待复核”。"""
    with open(args.file, encoding="utf-8") as f:
        new = json.load(f)
    new = new.get("items", new)
    path = D("data/digest.json")
    raw = open(path, encoding="utf-8").read() if os.path.exists(path) else json.dumps({"items": {}, "history": []})
    dj = json.loads(raw)
    dj.setdefault("history", [])
    cx0 = Ctx(args.today)
    ev0 = assemble(cx0)
    alias = {e.get("cid"): e["id"] for e in ev0.values() if e.get("cid")}
    today = iso(cx0.today)
    for k, it in new.items():
        e = ev0.get(alias.get(k, k))
        old = dj["items"].get(k)
        if old:
            dj["history"].append(dict(old, event=k))
        it = dict(it)
        it["chg"] = (old or {}).get("chg", []) + [c for c in it.get("chg", []) if c not in (old or {}).get("chg", [])]
        it["at"] = today
        if e is not None:
            it["win"] = fmt_win(e)
            it["upcoming"] = not e.get("past")
        dj["items"][k] = it
    n = int(re.sub(r"\D", "", dj.get("version", "d0")) or 0) + 1
    dj.update(version=args.version or "d%d" % n, by=args.by, at=today)
    save("data/digest.json", dj)
    cx = Ctx(args.today)
    assemble(cx)
    errs = [i for i in cx.issues if i["level"] == "error" and (i["id"] in new or alias.get(i["id"]) in new)]
    if errs:
        open(path, "w", encoding="utf-8").write(raw)
        for i in errs:
            print("error %-28s %s" % (i["id"], i["msg"]))
        print("核对没过，已退回，digest.json 没有改。")
        return 1
    print("已并入 %d 条读法，版本 %s" % (len(new), dj["version"]))


def cmd_results_brief(args):
    """结果页任务书：还是“自动整理”的试验，按要紧程度排（被待揭晓事件当先例 / 基准的在前）。"""
    cx = Ctx(args.today)
    ev = assemble(cx)
    R = cx.results
    cited = {}
    for e in ev.values():
        if is_upcoming_clinical(e):
            for l in (e.get("pre") or {}).get("links", []):
                k = ev.get(l["p"], {}).get("rk")
                if k:
                    cited[k] = cited.get(k, 0) + 1
    keys = [k for k, r in R.items() if (r.get("auto") or (args.key and k in args.key)) and (not args.key or k in args.key)]
    keys.sort(key=lambda k: (-cited.get(k, 0), -(len(R[k].get("primary") or [])), R[k].get("d") or ""), reverse=False)
    keys = keys[: args.n]
    out = [open(D("config/results_prompt.md"), encoding="utf-8").read(), "", "# 待写的试验（%d 个，共 %d 个是自动整理）" % (len(keys), sum(1 for r in R.values() if r.get("auto"))), ""]
    for k in keys:
        r = R[k]
        out.append("## `%s` %s（被 %d 个待揭晓事件引用）" % (k, r.get("tn"), cited.get(k, 0)))
        for i in r["ev"]:
            e = ev[i]
            out.append("- `%s` %s %s｜%s｜终点 %s" % (i, iso(e.get("d") or e.get("s")), e["kind"], e.get("rt") or e.get("title") or "", json.dumps(e.get("eps") or [], ensure_ascii=False)))
            for s_ in e.get("src") or []:
                out.append("  - 来源 %s" % s_.get("u"))
        out.append("- 自动整理的小字提示：%s" % ("、".join(f["t"] for f in r.get("flags") or []) or "无"))
        out.append("")
    open(D("dist/results_brief.md"), "w", encoding="utf-8").write("\n".join(out))
    print("→ dist/results_brief.md（%d 个试验）" % len(keys))


def cmd_import_results(args):
    with open(args.file, encoding="utf-8") as f:
        new = json.load(f)
    path = D("data/results.json")
    raw = open(path, encoding="utf-8").read() if os.path.exists(path) else None
    old = json.loads(raw) if raw else {"items": {}}
    items = dict(old.get("items", {}))
    items.update(new.get("items", {}))
    n = int(re.sub(r"\D", "", old.get("version", "r0")) or 0) + 1
    save("data/results.json", {"version": "r%d" % n, "by": args.by, "at": iso(Ctx(args.today).today), "items": items})
    cx = Ctx(args.today)
    assemble(cx)
    errs = [i for i in cx.issues if i["level"] == "error" and str(i["id"]).startswith("res.")]
    if errs:
        if raw is None:
            os.remove(path)
        else:
            open(path, "w", encoding="utf-8").write(raw)
        for i in errs:
            print("error %-24s %s" % (i["id"], i["msg"]))
        print("核对没过，已退回。")
        return 1
    print("结果页已更新（r%d，新增 / 改写 %d 个试验）" % (n, len(new.get("items", {}))))


def _tid(listing):
    ex, code = listing["exchange"].upper(), str(listing["code"])
    if ex in ("HKEX", "HK"):
        return "%d.HK" % int(code)
    if ex in ("SSE", "SH"):
        return code + ".SH"
    if ex in ("SZSE", "SZ"):
        return code + ".SZ"
    if ex in ("TSE", "TYO"):
        return code + ".T"
    return code


def cmd_sync_registry(args):
    """把财务看板的公司清单（companies/registry.json）并入股票清单：新公司自动成为一行，按名字对上金字塔里的公司，药物和试验自动挂上。"""
    reg = json.load(open(os.path.join(args.repo, "companies", "registry.json"), encoding="utf-8"))
    tk = load("data/tickers.json")
    cx = Ctx(args.today)
    have = {t.get("dash"): t for t in tk["tickers"] if t.get("dash")}
    ids = {t["id"] for t in tk["tickers"]}
    norm = lambda x: re.sub(r"[^a-z0-9]", "", (x or "").lower())
    cats = {c["id"]: c["zh"] for c in reg.get("categories", [])}
    tk["categories"] = [{"id": k, "name": v} for k, v in cats.items()]
    # 看板 2026-12 起有“美国中小型生物科技”（biotech_us）方向：催化剂原来的 us_bio 组并进去，不再单列
    us_bio = "biotech_us" if "biotech_us" in cats else "us_bio"
    gmap = {"us_pharma": "big_pharma_us", "eu_jp": "big_pharma_eu", "us_bio": us_bio, "cn": "china_innovative"}
    if us_bio == "us_bio":
        tk["categories"].insert(5, {"id": "us_bio", "name": "美股生物科技"})
    for c in tk["categories"]:
        if c["id"] == "big_pharma_eu":
            c["name"] = "头部药企·欧洲 / 日本"
    added = 0
    for c in reg["companies"]:
        cat_id = (c.get("categories") or ["other"])[0]
        en = norm(c.get("name_en"))
        match = lambda: [k for k, v in cx.coname.items() if k == c["id"] or (len(norm(k)) > 3 and norm(k) in en) or v == c.get("name_zh")]
        if c["id"] in have:
            have[c["id"]]["cat"] = cat_id
            if not have[c["id"]].get("pyr"):           # 金字塔后来才有这家公司（例如新接入公司管线）：补上对照
                have[c["id"]]["pyr"] = match()
            continue
        lst = c.get("listings") or []
        if not lst:
            continue
        tid = _tid(lst[0])
        if tid in ids:
            next(t for t in tk["tickers"] if t["id"] == tid).update(dash=c["id"], cat=cat_id)
            continue
        pyr = match()
        tk["tickers"].append({"id": tid, "name": c.get("name_zh") or c.get("name_en"), "en": c.get("name_en"),
                              "codes": " · ".join("%s（%s）" % (l["code"], l["exchange"]) for l in lst), "group": cat_id, "cat": cat_id,
                              "pyr": pyr, "dash": c["id"], "watch": False, "fy_end": c.get("fiscal_year_end_month", 12),
                              "region": c.get("region")})
        ids.add(tid)
        added += 1
    for t in tk["tickers"]:
        t.setdefault("cat", gmap.get(t.get("group"), t.get("group")))
    save("data/tickers.json", tk)
    print("公司清单：新增 %d 家，共 %d 家" % (added, len(tk["tickers"])))


def main():
    p = argparse.ArgumentParser(description="催化剂 · 维护工具")
    p.add_argument("--today", help="把“今天”设为某天（回放 / 测试用）")
    sp = p.add_subparsers(dest="cmd", required=True)
    sp.add_parser("build")
    sp.add_parser("check")
    sp.add_parser("brief")
    sp.add_parser("ics")
    q = sp.add_parser("sync")
    q.add_argument("source", choices=["ctgov"])
    q.add_argument("--fixture", help="离线样例（测试用）")
    q = sp.add_parser("pull-pyramid")
    q.add_argument("paths", nargs="+", help="clinical.html index.html（两个都刷新），或只给金字塔页 disease_pyramid/dist/disease_pyramid.html")
    q = sp.add_parser("pull-dashboard")
    q.add_argument("repo", help="pharma-dashboard 仓库根目录")
    q = sp.add_parser("discover", help="按药名在 ClinicalTrials.gov 找 III 期试验（给没有登记揭晓的三期 / 已申报药）")
    q.add_argument("source", choices=["ctgov"])
    q.add_argument("--fixture", help="测试用：药名 → 检索结果的本地样例")
    q.add_argument("--force", action="store_true", help="快照不旧也重查")
    q.add_argument("--max-age", type=int, default=6, help="快照不到这么多天不重查（默认 6）")
    q = sp.add_parser("pull-timing", help="用时间线索（agent/timing）的输出刷新快照")
    q.add_argument("file")
    q = sp.add_parser("pull-funding", help="用资金层输出刷新快照")
    q.add_argument("path", help="pharma-dashboard/agent/funding/out/funding.json")
    q = sp.add_parser("ls")
    q.add_argument("--ticker")
    q.add_argument("--days", type=int)
    q.add_argument("--past", action="store_true")
    q.add_argument("--limit", type=int, default=60)
    q = sp.add_parser("show")
    q.add_argument("id")
    q = sp.add_parser("set-window")
    q.add_argument("id")
    q.add_argument("--win", required=True)
    q.add_argument("--by", required=True)
    q.add_argument("--src", required=True)
    q.add_argument("--basis", default="company")
    q.add_argument("--asof")
    q = sp.add_parser("happen")
    q.add_argument("id")
    q.add_argument("--date", required=True)
    q.add_argument("--res", required=True, choices=["pos", "neg", "mixed", "approved", "crl", "info"])
    q.add_argument("--text", required=True)
    q.add_argument("--src", required=True)
    q.add_argument("--src-name")
    q.add_argument("--move", action="append")
    q = sp.add_parser("judge-brief", help="先例判断任务书（给模型）")
    q.add_argument("--id", action="append", help="只判断这些事件")
    q.add_argument("--all", action="store_true", help="已判断过的也重判")
    q = sp.add_parser("import-precedents", help="并入模型判断（先核对）")
    q.add_argument("file")
    q.add_argument("--by", default="模型判断")
    q.add_argument("--version")
    q = sp.add_parser("digest-brief", help="简报读法任务书（给模型）")
    q.add_argument("--id", action="append")
    q.add_argument("--all", action="store_true")
    q.add_argument("--days", type=int, default=760, help="缺读法的事件看多远（天）")
    q = sp.add_parser("import-digest", help="并入模型写的简报读法（先核对）")
    q.add_argument("file")
    q.add_argument("--by", default="模型维护")
    q.add_argument("--version")
    q = sp.add_parser("sync-registry", help="并入财务看板的公司清单")
    q.add_argument("repo")
    q = sp.add_parser("results-brief", help="结果页任务书（给模型）")
    q.add_argument("--key", action="append", help="只写这些试验（含已写过的）")
    q.add_argument("-n", type=int, default=12)
    q = sp.add_parser("import-results", help="并入模型写的结果页（先核对）")
    q.add_argument("file")
    q.add_argument("--by", default="Claude")
    a = p.parse_args()
    fn = {"build": cmd_build, "check": cmd_check, "ls": cmd_ls, "show": cmd_show, "set-window": cmd_set_window,
          "happen": cmd_happen, "brief": cmd_brief, "ics": cmd_ics, "sync": cmd_sync,
          "pull-pyramid": cmd_pull_pyramid, "pull-dashboard": cmd_pull_dashboard, "pull-funding": cmd_pull_funding, "pull-timing": cmd_pull_timing, "discover": cmd_discover,
          "judge-brief": cmd_judge_brief, "digest-brief": cmd_digest_brief, "sync-registry": cmd_sync_registry, "results-brief": cmd_results_brief, "import-results": cmd_import_results, "import-digest": cmd_import_digest, "import-precedents": cmd_import_precedents}[a.cmd]
    sys.exit(fn(a) or 0)


if __name__ == "__main__":
    main()
