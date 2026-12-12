"""ClinicalTrials.gov API v2 适配器（只用标准库）。

做一件事：对催化剂里每个带 NCT 号的试验，读登记的主要完成日（预计 / 实际）、状态、最近更新日，
存成快照 data/_ctgov_snapshot.json；和上一次快照比，完成日变了就生成一条“预告史”候选
（依据 = 登记推算），写进 dist/ctgov_changes.json 等人确认。不直接改 curated.json。

在不能联网的环境里用 --fixture 读本地样例（测试用）。
"""
import json
import os
import re
import time
import urllib.request

API = "https://clinicaltrials.gov/api/v2/studies/{nct}?fields=protocolSection.identificationModule,protocolSection.statusModule&format=json"


def fetch(nct, timeout=20):
    req = urllib.request.Request(API.format(nct=nct), headers={"User-Agent": "yaocheng-catalysts/1.0"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


def parse(doc):
    st = (doc.get("protocolSection") or {}).get("statusModule") or {}
    pcd = st.get("primaryCompletionDateStruct") or {}
    cd = st.get("completionDateStruct") or {}
    up = st.get("lastUpdatePostDateStruct") or {}
    return {"status": st.get("overallStatus"), "pcd": pcd.get("date"), "pcd_type": pcd.get("type"),
            "cd": cd.get("date"), "updated": up.get("date")}


def ncts_from(cx):
    out = {}
    for t in cx.cln["trials"]:
        if t.get("nct") and t.get("status") == "ongoing":
            out[t["nct"]] = t["id"]
    for c in cx.cur["events"]:
        m = re.search(r"NCT\d{8}", c.get("trial_name") or "")
        if m:
            out[m.group(0)] = c["id"]
    return out


def sync(cx, root, fixture=None, sleep=0.4):
    snap_path = os.path.join(root, "data", "_ctgov_snapshot.json")
    old, fx = {}, None
    if os.path.exists(snap_path):
        with open(snap_path, encoding="utf-8") as f:
            old = json.load(f)
    if fixture:
        with open(fixture, encoding="utf-8") as f:
            fx = json.load(f)
    new, changes, errors = {}, [], []
    for nct, ref in sorted(ncts_from(cx).items()):
        try:
            doc = fx[nct] if fx is not None else fetch(nct)
        except Exception as e:  # 网络偶发失败只记提醒
            errors.append({"nct": nct, "err": str(e)[:200]})
            if nct in old:
                new[nct] = old[nct]
            continue
        rec = parse(doc)
        rec["ref"] = ref
        new[nct] = rec
        prev = old.get(nct)
        if prev and (prev.get("pcd") != rec.get("pcd") or prev.get("status") != rec.get("status")):
            changes.append({"nct": nct, "ref": ref, "from": {k: prev.get(k) for k in ("pcd", "pcd_type", "status")},
                            "to": {k: rec.get(k) for k in ("pcd", "pcd_type", "status")}, "updated": rec.get("updated"),
                            "suggest": {"asof": rec.get("updated"), "win": rec.get("pcd"), "basis": "registry",
                                        "by": "ClinicalTrials.gov 主要完成日 %s（%s）→ %s（%s）" % (prev.get("pcd"), prev.get("pcd_type"), rec.get("pcd"), rec.get("pcd_type")),
                                        "src": "https://clinicaltrials.gov/study/%s" % nct}})
        if fx is None:
            time.sleep(sleep)
    with open(snap_path, "w", encoding="utf-8") as f:
        json.dump(new, f, ensure_ascii=False, indent=1)
    os.makedirs(os.path.join(root, "dist"), exist_ok=True)
    with open(os.path.join(root, "dist", "ctgov_changes.json"), "w", encoding="utf-8") as f:
        json.dump({"changes": changes, "errors": errors}, f, ensure_ascii=False, indent=1)
    return new, changes, errors


# ---------------- 按药名找 III 期试验（给“三期 / 已申报却没有登记揭晓”的药补登记推算的读出窗口） ----------------
SEARCH = ("https://clinicaltrials.gov/api/v2/studies?query.intr={q}&filter.advanced={adv}&pageSize=50&format=json"
          "&fields=protocolSection.identificationModule,protocolSection.statusModule,protocolSection.designModule.phases,"
          "protocolSection.sponsorCollaboratorsModule,protocolSection.conditionsModule.conditions,"
          "protocolSection.armsInterventionsModule.interventions")
DISCOVER_V = 2        # 检索规则版本：改了匹配规则就加 1，下一次每日任务不等 6 天直接重查（2：合作方、子公司名也算申办方）
ACTIVE = ("RECRUITING", "ACTIVE_NOT_RECRUITING", "NOT_YET_RECRUITING", "ENROLLING_BY_INVITATION", "COMPLETED")
NOISE = re.compile(r"\d+\s*(?:mg|µg|mcg|ml)\b|^(?:once|twice|daily|weekly|monthly|oral|tablet|injection|placebo)\b", re.I)


def usable_names(names):
    """药名里能拿去检索的：去掉剂量、给药频率这类词，太短的（≤3 个字符）不用。"""
    out = []
    for n in names:
        n = re.sub(r"\s*[(（][^()（）]*$", "", (n or "").strip())     # 抽取截断的“islatravir (”：半个括号会让检索返回 400
        if len(n) <= 3 or NOISE.search(n) or n.lower() in (x.lower() for x in out):
            continue
        out.append(n)
    return out[:4]


def search(name, timeout=25):
    import urllib.parse
    url = SEARCH.format(q=urllib.parse.quote(name), adv=urllib.parse.quote("AREA[Phase](PHASE3)"))
    req = urllib.request.Request(url, headers={"User-Agent": "yaocheng-catalysts/1.0"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


def parse_study(s):
    ps = s.get("protocolSection") or {}
    idm, st = ps.get("identificationModule") or {}, ps.get("statusModule") or {}
    pcd = st.get("primaryCompletionDateStruct") or {}
    ints = [i.get("name") or "" for i in (ps.get("armsInterventionsModule") or {}).get("interventions") or []]
    for i in (ps.get("armsInterventionsModule") or {}).get("interventions") or []:
        ints += i.get("otherNames") or []
    return {"nct": idm.get("nctId"), "title": idm.get("briefTitle"), "acronym": idm.get("acronym"), "status": st.get("overallStatus"),
            "pcd": pcd.get("date"), "pcd_type": pcd.get("type"), "updated": (st.get("lastUpdatePostDateStruct") or {}).get("date"),
            "phases": (ps.get("designModule") or {}).get("phases") or [],
            "sponsor": ((ps.get("sponsorCollaboratorsModule") or {}).get("leadSponsor") or {}).get("name"),
            "collabs": [c.get("name") or "" for c in (ps.get("sponsorCollaboratorsModule") or {}).get("collaborators") or []][:6],
            "conds": ((ps.get("conditionsModule") or {}).get("conditions") or [])[:4], "ints": ints[:12]}


# 登记上用子公司名申办的：强生的试验多写 Janssen；罗氏写 Genentech / Hoffmann-La Roche；默沙东写 Merck Sharp & Dohme
SPONSOR_ALIASES = {"johnson": ["janssen"], "roche": ["genentech", "hoffmann"], "merck": ["msd"], "novo": ["nordisk"]}


def matches(rec, names, sponsors):
    """检索结果要真是这个药、这家公司：干预措施名里有这个药名（整词），申办方或合作方里有公司名的一个词（或公司没给名字时不看）。
    合作方也算：共同开发的药（例如 milvexian 由强生申办、百时美施贵宝合作）登记上只有一家是申办方。"""
    blob = " | ".join(rec.get("ints") or []).lower()
    if not any(re.search(r"(?<![a-z0-9])%s(?![a-z0-9])" % re.escape(n.lower()), blob) for n in names):
        return False
    sp = " | ".join([rec.get("sponsor") or ""] + list(rec.get("collabs") or [])).lower()
    words = [s.lower() for s in sponsors] + [a for s in sponsors for a in SPONSOR_ALIASES.get(s.lower(), [])]
    return not sponsors or any(re.search(r"(?<![a-z])%s" % re.escape(w), sp) for w in words)


def discover(targets, root, today, fixture=None, sleep=0.4):
    """targets：[{drug, names, sponsors}]。对每个药按名字检索 III 期试验，留住核对过“是这个药、这家公司申办”的、
    还在进行或刚完成（主要完成日不早于今天前 120 天）的试验。写 data/_ctgov_discover.json。"""
    import datetime as _dt
    fx = None
    if fixture:
        with open(fixture, encoding="utf-8") as f:
            fx = json.load(f)
    floor = (today - _dt.timedelta(days=120)).isoformat()
    out, errors = {}, []
    for t in targets:
        names = usable_names(t["names"])
        seen = {}
        for n in names:
            try:
                doc = fx.get(n, {"studies": []}) if fx is not None else search(n)
            except Exception as e:  # 网络偶发失败只记提醒
                errors.append({"drug": t["drug"], "name": n, "err": str(e)[:160]})
                continue
            for s in doc.get("studies") or []:
                rec = parse_study(s)
                if not rec["nct"] or rec["nct"] in seen or rec["status"] not in ACTIVE or not rec.get("pcd"):
                    continue
                if rec["pcd"][:10] < floor or not matches(rec, names, t.get("sponsors") or []):
                    continue
                seen[rec["nct"]] = rec
            if fx is None:
                time.sleep(sleep)
        if seen:
            out[t["drug"]] = sorted(seen.values(), key=lambda r: r["pcd"])[:4]
    snap = {"at": today.isoformat(), "v": DISCOVER_V, "drugs": out, "errors": errors[:50]}
    with open(os.path.join(root, "data", "_ctgov_discover.json"), "w", encoding="utf-8") as f:
        json.dump(snap, f, ensure_ascii=False, indent=1)
    return snap
