"""ClinicalTrials.gov 登记快照：试验详情页的“登记信息”和“登记库里的结果”都从这里来。

要联网，只在工作流 evidence-registry.yml 里跑（手动触发），把快照提交到触发它的分支；网站生成不联网，只读快照。

    python3 evidence/registry.py fetch [--only hcc/cares310 ...]   # 按 registry/map.json 抓取并精简，写 registry/NCT*.json 和 report.json
    python3 evidence/registry.py check                             # 不联网：map.json 和快照对得上、快照能读

map.json 一项试验一行：{"<病>/<试验 id>": {"nct": "NCT…"} 或 {"q": "检索词"}}。
只给 q 的，report.json 里列出检索到的前几个候选，人工确认后再写 nct。
抓到的登记号会核对简称或标题里是否出现试验名（match），对不上的在 report.json 里标出来，人工看过再用。
只用标准库。"""
import json
import os
import re
import sys
import time
import urllib.parse
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
REG = os.path.join(HERE, "registry")
API = "https://clinicaltrials.gov/api/v2/studies"
UA = "pharma-dashboard evidence registry snapshot (https://github.com/youthme2026-6666/pharma-dashboard)"


def _get(url, tries=4):
    last = None
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json"})
            with urllib.request.urlopen(req, timeout=40) as r:
                return json.loads(r.read().decode("utf-8"))
        except Exception as ex:  # noqa: BLE001 — 网络偶发失败重试，最后一次的错误写进报告
            last = ex
            time.sleep(2 * (i + 1))
    raise RuntimeError("%s：%s" % (url, last))


def _cut(s, n):
    s = (s or "").strip()
    return s if len(s) <= n else s[:n].rstrip() + "…"


def _date(m, k):
    return ((m or {}).get(k) or {}).get("date")


def trim(study):
    """CT.gov v2 的完整记录 → 详情页要用的部分（几十 KB → 十几 KB）。"""
    p = study.get("protocolSection", {})
    idm, stm = p.get("identificationModule", {}), p.get("statusModule", {})
    spm, dsm = p.get("sponsorCollaboratorsModule", {}), p.get("designModule", {})
    aim, om = p.get("armsInterventionsModule", {}), p.get("outcomesModule", {})
    elm, clm = p.get("eligibilityModule", {}), p.get("contactsLocationsModule", {})
    di = dsm.get("designInfo", {}) or {}
    locs = clm.get("locations", []) or []
    countries = {}
    for l in locs:
        c = l.get("country")
        if c:
            countries[c] = countries.get(c, 0) + 1
    out = {
        "nct": idm.get("nctId"), "acronym": idm.get("acronym"), "title": idm.get("briefTitle"),
        "official": idm.get("officialTitle"),
        "sponsor": (spm.get("leadSponsor") or {}).get("name"),
        "collab": [c.get("name") for c in spm.get("collaborators", []) or []],
        "status": stm.get("overallStatus"), "why_stopped": stm.get("whyStopped"),
        "start": _date(stm, "startDateStruct"), "pc": _date(stm, "primaryCompletionDateStruct"),
        "done": _date(stm, "completionDateStruct"), "results_posted": _date(stm, "resultsFirstPostDateStruct"),
        "updated": _date(stm, "lastUpdatePostDateStruct"),
        "conditions": (p.get("conditionsModule", {}) or {}).get("conditions", []),
        "type": dsm.get("studyType"), "phases": dsm.get("phases", []),
        "allocation": di.get("allocation"), "model": di.get("interventionModel"),
        "masking": (di.get("maskingInfo") or {}).get("masking"),
        "masked": (di.get("maskingInfo") or {}).get("whoMasked", []),
        "enroll": (dsm.get("enrollmentInfo") or {}).get("count"),
        "enroll_type": (dsm.get("enrollmentInfo") or {}).get("type"),
        "arms": [{"label": a.get("label"), "type": a.get("type"), "desc": _cut(a.get("description"), 500),
                  "iv": a.get("interventionNames", [])} for a in aim.get("armGroups", []) or []],
        "primary": [{"m": _cut(o.get("measure"), 300), "t": _cut(o.get("timeFrame"), 200)} for o in om.get("primaryOutcomes", []) or []],
        "secondary": [{"m": _cut(o.get("measure"), 300), "t": _cut(o.get("timeFrame"), 200)} for o in (om.get("secondaryOutcomes", []) or [])[:20]],
        "sex": elm.get("sex"), "min_age": elm.get("minimumAge"), "max_age": elm.get("maximumAge"),
        "criteria": _cut(elm.get("eligibilityCriteria"), 5000),
        "countries": sorted(countries.items(), key=lambda kv: -kv[1]), "sites": len(locs),
        "refs": [{"pmid": r.get("pmid"), "type": r.get("type"), "cite": _cut(r.get("citation"), 300)}
                 for r in (p.get("referencesModule", {}) or {}).get("references", []) or [] if r.get("type") == "RESULT"][:12],
        "has_results": bool(study.get("hasResults")),
    }
    rs = study.get("resultsSection")
    if rs:
        out["results"] = _trim_results(rs)
    return out


def _meas(classes, ncat=8):
    res = []
    for c in (classes or [])[:ncat]:
        cats = []
        for cat in (c.get("categories") or [])[:ncat]:
            cats.append({"t": cat.get("title"), "v": [{"g": m.get("groupId"), "v": m.get("value"), "sp": m.get("spread"),
                                                       "lo": m.get("lowerLimit"), "hi": m.get("upperLimit")}
                                                      for m in cat.get("measurements", []) or []]})
        res.append({"t": c.get("title"), "cats": cats})
    return res


def _trim_results(rs):
    out = {}
    bm = rs.get("baselineCharacteristicsModule")
    if bm:
        out["baseline"] = {
            "groups": [{"id": g.get("id"), "t": g.get("title")} for g in bm.get("groups", []) or []],
            "n": [{"g": c.get("groupId"), "v": c.get("value")} for d in (bm.get("denoms") or [])[:1] for c in d.get("counts", []) or []],
            "measures": [{"t": m.get("title"), "unit": m.get("unitOfMeasure"), "param": m.get("paramType"),
                          "disp": m.get("dispersionType"), "classes": _meas(m.get("classes"))}
                         for m in (bm.get("measures") or [])[:14]],
        }
    omm = rs.get("outcomeMeasuresModule")
    if omm:
        ms = omm.get("outcomeMeasures", []) or []
        keep = [m for m in ms if m.get("type") == "PRIMARY"] + [m for m in ms if m.get("type") != "PRIMARY"][:12]
        out["outcomes"] = [{
            "type": m.get("type"), "t": _cut(m.get("title"), 300), "tf": _cut(m.get("timeFrame"), 200),
            "unit": m.get("unitOfMeasure"), "param": m.get("paramType"), "disp": m.get("dispersionType"),
            "pop": _cut(m.get("populationDescription"), 300),
            "groups": [{"id": g.get("id"), "t": g.get("title")} for g in m.get("groups", []) or []],
            "n": [{"g": c.get("groupId"), "v": c.get("value")} for d in (m.get("denoms") or [])[:1] for c in d.get("counts", []) or []],
            "classes": _meas(m.get("classes"), 6),
            "an": [{"g": a.get("groupIds", []), "param": a.get("paramType"), "v": a.get("paramValue"), "ci": a.get("ciPctValue"),
                    "lo": a.get("ciLowerLimit"), "hi": a.get("ciUpperLimit"), "p": a.get("pValue"), "method": a.get("statisticalMethod")}
                   for a in (m.get("analyses") or [])[:4]],
        } for m in keep]
    am = rs.get("adverseEventsModule")
    if am:
        def top(evs):
            def tot(e):
                return sum(s.get("numAffected") or 0 for s in e.get("stats", []) or [])
            return [{"term": e.get("term"), "organ": e.get("organSystem"),
                     "s": [{"g": s.get("groupId"), "n": s.get("numAffected"), "at": s.get("numAtRisk")} for s in e.get("stats", []) or []]}
                    for e in sorted(evs or [], key=tot, reverse=True)[:12]]
        out["ae"] = {
            "tf": _cut(am.get("timeFrame"), 200), "threshold": am.get("frequencyThreshold"),
            "groups": [{"id": g.get("id"), "t": g.get("title"),
                        "death": [g.get("deathsNumAffected"), g.get("deathsNumAtRisk")],
                        "serious": [g.get("seriousNumAffected"), g.get("seriousNumAtRisk")],
                        "other": [g.get("otherNumAffected"), g.get("otherNumAtRisk")]} for g in am.get("eventGroups", []) or []],
            "serious": top(am.get("seriousEvents")), "other": top(am.get("otherEvents")),
        }
    return out


def _norm(s):
    return re.sub(r"[^a-z0-9]", "", (s or "").lower())


def match(name, snap):
    """试验名（去掉空格标点）出现在登记简称、标题或正式标题里，算对得上。"""
    n = _norm(name)
    if not n:
        return False
    hay = _norm(" ".join([snap.get("acronym") or "", snap.get("title") or "", snap.get("official") or ""]))
    return n in hay or (snap.get("acronym") and _norm(snap["acronym"]) in n)


def load_map():
    with open(os.path.join(REG, "map.json"), encoding="utf-8") as f:
        return json.load(f)


def fetch(only=None, out_dir=REG):
    mp = load_map()
    os.makedirs(out_dir, exist_ok=True)
    report = {}
    for key, ent in sorted(mp.items()):
        if only and key not in only:
            continue
        r = {"name": ent.get("name")}
        try:
            if ent.get("nct"):
                st = _get(API + "/" + ent["nct"])
                snap = trim(st)
                with open(os.path.join(out_dir, snap["nct"] + ".json"), "w", encoding="utf-8") as f:
                    json.dump(snap, f, ensure_ascii=False, separators=(",", ":"))
                r.update({"nct": snap["nct"], "acronym": snap["acronym"], "title": snap["title"], "phases": snap["phases"],
                          "enroll": snap["enroll"], "status": snap["status"], "sponsor": snap["sponsor"],
                          "has_results": snap["has_results"], "match": match(ent.get("name") or "", snap),
                          "arms": [x["label"] for x in snap["arms"]][:4]})
            elif ent.get("q"):
                url = API + "?" + urllib.parse.urlencode({"query.term": ent["q"], "pageSize": 6})
                res = _get(url)
                r["candidates"] = [{"nct": s["nct"], "acronym": s["acronym"], "title": s["title"], "phases": s["phases"],
                                    "enroll": s["enroll"], "status": s["status"], "sponsor": s["sponsor"], "start": s["start"]}
                                   for s in (trim(x) for x in res.get("studies", []) or [])]
        except Exception as ex:  # noqa: BLE001
            r["error"] = str(ex)
        report[key] = r
        time.sleep(0.4)
    with open(os.path.join(out_dir, "report.json"), "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=1)
    bad = [k for k, v in report.items() if v.get("error") or (v.get("nct") and not v.get("match"))]
    print("%d 项；出错或名字对不上 %d 项：%s" % (len(report), len(bad), "、".join(bad[:20])))
    return report


def check():
    """不联网：map.json 里有 nct 的都要有快照、快照能读、登记号一致。返回问题列表。"""
    errs = []
    try:
        mp = load_map()
    except (OSError, ValueError) as ex:
        return ["registry/map.json 读不到：%s" % ex]
    for key, ent in mp.items():
        n = ent.get("nct")
        if not n:
            continue
        if not re.match(r"^NCT\d{8}$", n):
            errs.append("%s 的登记号格式不对：%s" % (key, n))
            continue
        path = os.path.join(REG, n + ".json")
        if not os.path.exists(path):
            continue      # 还没抓的不算错，详情页只是不显示登记信息
        try:
            with open(path, encoding="utf-8") as f:
                s = json.load(f)
        except ValueError as ex:
            errs.append("%s 快照读不了：%s" % (n, ex))
            continue
        if s.get("nct") != n:
            errs.append("%s 快照里的登记号是 %s" % (n, s.get("nct")))
    return errs


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser(description="ClinicalTrials.gov 登记快照")
    ap.add_argument("cmd", choices=("fetch", "check"))
    ap.add_argument("--only", nargs="*")
    ap.add_argument("--out", default=REG)
    a = ap.parse_args()
    if a.cmd == "fetch":
        fetch(set(a.only) if a.only else None, a.out)
    else:
        e = check()
        print("登记快照：%d 处问题" % len(e) + ("".join("\n- " + x for x in e)))
        sys.exit(1 if e else 0)
