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
