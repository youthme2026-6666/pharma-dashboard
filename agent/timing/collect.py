"""时间线索采集（要联网，在 GitHub Actions 里跑）：把公司向 SEC 交的文件逐份读一遍，抄下所有“预计何时”的原话。

读什么：8-K 和 6-K 的正文与新闻稿附件（受理、审评延期、业绩公告都在这里）、10-Q / 10-K / 20-F 全文（时间常常只写在正文的小字里）。
第一次读最近 240 天，以后每次只读新交的。每份文件只留时间说法那几句原话，不存全文。
结果 raw/<公司>.json：{docs: 读过的文件, rows: 时间说法}。规则（grammar.py）改了就从缓存重读一遍。

官方来源一并在这里取（raw/_official.json）：
  EMA 药品总表（评审会意见日、欧盟委员会批准日）、FDA 专家会会议通知（Federal Register）、
  openFDA 新批准记录（drugsfda）和公开的完全回应函（transparency/crl）。
某一家、某个来源出错只记下来，不影响别的。
"""
import argparse
import datetime as dt
import hashlib
import json
import os
import re
import sys
import time
import traceback
import urllib.error
import urllib.parse
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
from agent.pipelines import text as TX            # noqa: E402
from agent.timing import grammar as G, names as N  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
RAW = os.path.join(HERE, "raw")
CACHE = os.path.join(ROOT, "agent", ".cache", "timing")
LOOKBACK = 240            # 第一次往回读多少天；10-K / 20-F 往回找 400 天，保证每家至少有一份年报
KEEP_ROWS = 420           # 时间说法保留多少天（看得出推迟过几次）
EIGHTK = {"1.01", "2.02", "7.01", "8.01"}
MAX_DOCS = 90             # 每家每次最多读多少份文件


def rules_hash():
    with open(os.path.join(HERE, "grammar.py"), "rb") as f:
        return hashlib.sha1(f.read()).hexdigest()[:10]


def load(path, default):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


def save(path, obj):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=1)
        f.write("\n")
    os.replace(tmp, path)


def pick_filings(subs, today, done):
    """要读的文件：[(申报记录, 只看附件?)]，从旧到新。"""
    floor, floor_y = (today - dt.timedelta(days=LOOKBACK)).isoformat(), (today - dt.timedelta(days=400)).isoformat()
    out, annual = [], False
    for f in subs:
        form = f["form"].replace("/A", "")
        if form in ("10-K", "20-F"):
            ok = f["filing_date"] >= floor_y and not annual
            annual = annual or ok
        elif form == "8-K":
            ok = f["filing_date"] >= floor and EIGHTK & set(re.split(r"[,\s]+", f["items"] or ""))
        elif form in ("10-Q", "6-K"):
            ok = f["filing_date"] >= floor
        else:
            ok = False
        if ok and f["accession"] not in done:
            out.append(f)
    return sorted(out, key=lambda f: f["filing_date"])[-MAX_DOCS:]


def docs_of(sec, cik, f):
    """一份申报里要读的网页文件：[(网址, 说明)]。"""
    form = f["form"].replace("/A", "")
    base = sec.folder(cik, f["accession"])
    if form in ("10-Q", "10-K", "20-F"):
        return [(base + f["primary"], form)]
    out = []
    idx = sec.json(base + "index.json", ttl=None)
    for it in (idx.get("directory") or {}).get("item") or []:
        name = it.get("name", "")
        if not name.lower().endswith((".htm", ".html")) or "index" in name.lower() or re.match(r"R\d+\.htm", name):
            continue
        try:
            size = int(it.get("size") or 0)
        except ValueError:
            size = 0
        out.append((base + name, "新闻稿" if name != f["primary"] else form, size))
    out.sort(key=lambda x: -x[2])
    return [(u, k) for u, k, _ in out[:4]]


def company(sec, co, today, rules):
    path = os.path.join(RAW, co["id"] + ".json")
    old = load(path, {})
    same = old.get("rules") == rules
    done = {d["a"]: d for d in old.get("docs") or []} if same else {}
    rows = list(old.get("rows") or []) if same else []
    subs = sec.submissions(co["cik"])
    todo = pick_filings(subs, today, done)
    n = 0
    for f in todo:
        filed = dt.date.fromisoformat(f["filing_date"])
        cnt = 0
        for url, what in docs_of(sec, co["cik"], f):
            txt = TX.html_text(sec.get(url))
            for r in G.statements(txt, filed, co["aliases"], co["trials"], co.get("fye", 12)):
                r.update(co=co["id"], u=url, form=f["form"], doc=what, filed=f["filing_date"])
                r["i"] = hashlib.sha1(("%s|%s|%s|%s|%s|%s" % (url, r["drug"], r["kind"], r.get("win"), r.get("trial"), r.get("what"))).encode("utf-8")).hexdigest()[:12]
                rows.append(r)
                cnt += 1
        done[f["accession"]] = {"a": f["accession"], "form": f["form"], "d": f["filing_date"], "n": cnt}
        n += 1
    floor = (today - dt.timedelta(days=KEEP_ROWS)).isoformat()
    rows = sorted({r["i"]: r for r in rows if r["filed"] >= floor}.values(), key=lambda r: (r["filed"], r["i"]), reverse=True)
    docs = sorted((d for d in done.values() if d["d"] >= floor), key=lambda d: (d["d"], d["a"]), reverse=True)
    new = {"id": co["id"], "cik": co["cik"], "rules": rules, "docs": docs, "rows": rows}
    if new != old:
        save(path, new)
    return n, len(rows)


# ---------------------------------------------------------------- 官方来源
def http_json(url, timeout=60, tries=3):
    for k in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "pharma-dashboard (public research; github.com/youthme2026-6666/pharma-dashboard)", "Accept": "application/json"})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return json.loads(r.read().decode("utf-8-sig"))
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return {}
            if k == tries - 1 or e.code == 403:
                raise
        except (urllib.error.URLError, TimeoutError, ConnectionError):
            if k == tries - 1:
                raise
        time.sleep(3 * (k + 1))
    return {}


EMA = "https://www.ema.europa.eu/en/documents/report/medicines-output-medicines_json-report_en.json"
EMA_XLSX = "https://www.ema.europa.eu/en/documents/report/medicines-output-medicines-report_en.xlsx"


def _dmy(s):
    m = re.fullmatch(r"(\d{2})/(\d{2})/(\d{4})", (s or "").strip())
    return "%s-%s-%s" % (m[3], m[2], m[1]) if m else None


def ema(today):
    """评审会近一年给过意见的药：意见日、欧盟委员会决定日（没有 = 还在等，一般 67 天内）。"""
    data = http_json(EMA, timeout=180)
    rows = data.get("data") if isinstance(data, dict) else data
    floor, out, first = (today - dt.timedelta(days=400)).isoformat(), [], {}
    for r in rows or []:                 # 每个成分最早的欧盟批准日：后来的同成分产品是仿制药、生物类似药
        low = {re.sub(r"[^a-z]", "", k.lower()): v for k, v in r.items()}
        k, ma = (low.get("internationalnonproprietarynameinncommonname") or low.get("activesubstance") or "").lower().strip(), _dmy(low.get("marketingauthorisationdate"))
        if k and ma and ma < first.get(k, "9999"):
            first[k] = ma
    for r in rows or []:
        low = {re.sub(r"[^a-z]", "", k.lower()): v for k, v in r.items()}
        op = _dmy(low.get("opinionadopteddate"))
        ec = _dmy(low.get("europeancommissiondecisiondate"))
        ma = _dmy(low.get("marketingauthorisationdate"))
        if not op and not ec or max(op or "", ec or "") < floor:
            continue
        out.append({"n": low.get("nameofmedicine"), "inn": low.get("internationalnonproprietarynameinncommonname") or low.get("activesubstance"), "st": low.get("medicinestatus"),
                    "first": first.get((low.get("internationalnonproprietarynameinncommonname") or low.get("activesubstance") or "").lower().strip()), "opst": low.get("opinionstatus"), "op": op, "ec": ec, "ma": ma, "h": (low.get("marketingauthorisationdeveloperapplicantholder") or "")[:80],
                    "ind": (low.get("therapeuticindication") or "")[:260], "u": low.get("medicineurl")})
    return sorted(out, key=lambda x: (x["op"] or x["ec"] or "", x["n"] or ""), reverse=True)


def adcom(today):
    """FDA 药品和生物制品专家会：Federal Register 的会议通知，会议日写在 dates 里。"""
    q = [("conditions[term]", '"advisory committee" "notice of meeting"'), ("conditions[agencies][]", "food-and-drug-administration"),
         ("conditions[publication_date][gte]", (today - dt.timedelta(days=200)).isoformat()), ("order", "newest"), ("per_page", "100")]
    q += [("fields[]", x) for x in ("title", "publication_date", "abstract", "dates", "html_url")]
    data = http_json("https://www.federalregister.gov/api/v1/documents.json?" + urllib.parse.urlencode(q))
    return [{"t": r.get("title"), "pub": r.get("publication_date"), "dates": r.get("dates"), "x": (r.get("abstract") or "")[:900], "u": r.get("html_url")} for r in data.get("results") or []]


def fda_approvals(today, days=120):
    """openFDA drugsfda：近几个月新批准的申请和补充申请（只覆盖药品中心管的药，细胞和基因治疗不在里面）。"""
    a, out, skip = (today - dt.timedelta(days=days)).strftime("%Y%m%d"), [], 0
    while skip < 3000:
        q = urllib.parse.urlencode({"search": "submissions.submission_status_date:[%s TO %s] AND submissions.submission_status:AP" % (a, today.strftime("%Y%m%d")), "limit": 100, "skip": skip})
        data = http_json("https://api.fda.gov/drug/drugsfda.json?" + q)
        got = data.get("results") or []
        for r in got:
            subs = [s for s in r.get("submissions") or [] if s.get("submission_status") == "AP" and (s.get("submission_status_date") or "") >= a
                    and (s.get("submission_type") == "ORIG" or "EFFICACY" in (s.get("submission_class_code_description") or s.get("submission_class_code") or "").upper())]
            if not subs or r.get("application_number", "").startswith("ANDA"):
                continue
            pr = r.get("products") or []
            nm = sorted({p.get("brand_name") or "" for p in pr} | {i.get("name") or "" for p in pr for i in p.get("active_ingredients") or []})
            for s in subs:
                d = s["submission_status_date"]
                out.append({"app": r["application_number"], "names": [x for x in nm if x][:6], "co": r.get("sponsor_name"), "d": "%s-%s-%s" % (d[:4], d[4:6], d[6:]),
                            "type": s.get("submission_type"), "no": s.get("submission_number"), "cls": s.get("submission_class_code_description")})
        skip += 100
        if len(got) < 100:
            break
    return sorted(out, key=lambda x: (x["d"], x["app"], x["no"] or ""), reverse=True)


def fda_crl(today, days=200):
    """FDA 公开的完全回应函（拒批信）。"""
    out, skip = [], 0
    while skip < 2000:
        data = http_json("https://api.fda.gov/transparency/crl.json?" + urllib.parse.urlencode({"limit": 100, "skip": skip}))
        got = data.get("results") or []
        for r in got:
            m = re.fullmatch(r"(\d{2})/(\d{2})/(\d{4})", r.get("letter_date") or "")
            d = "%s-%s-%s" % (m[3], m[1], m[2]) if m else None
            if d and d >= (today - dt.timedelta(days=days)).isoformat():
                out.append({"d": d, "co": r.get("company_name"), "app": r.get("application_number"), "f": r.get("file_name"), "x": re.sub(r"\s+", " ", r.get("text") or "")[:700]})
        skip += 100
        if len(got) < 100:
            break
    return sorted(out, key=lambda x: (x["d"], str(x["app"])), reverse=True)


def official(today):
    path = os.path.join(RAW, "_official.json")
    old, new, err = load(path, {}), {}, {}
    for k, fn in (("ema", ema), ("adcom", adcom), ("approvals", fda_approvals), ("crl", fda_crl)):
        try:
            got = fn(today)
            if not got:
                raise RuntimeError("返回是空的")
            new[k] = got
            print("  官方来源 %s：%d 条" % (k, len(got)))
        except Exception as e:  # noqa: BLE001 —— 一个来源出错沿用上次的
            err[k] = "%s: %s" % (type(e).__name__, str(e)[:200])
            new[k] = old.get(k) or []
            print("  官方来源 %s 没取到（%s），沿用上次 %d 条" % (k, err[k], len(new[k])))
    new["err"] = err
    if {k: v for k, v in old.items() if k != "asof"} != new:
        save(path, dict(new, asof=today.isoformat()))
    return err


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", nargs="*")
    ap.add_argument("--no-official", action="store_true")
    ap.add_argument("--minutes", type=float, default=50)
    a = ap.parse_args(argv)
    from agent.pipeline.sec import SEC
    sec, today, t0 = SEC(cache_dir=CACHE, min_interval=0.13), dt.date.today(), time.time()
    cos, miss = N.companies(sec)
    if a.only:
        cos = [c for c in cos if c["id"] in set(a.only)]
    print("公司 %d 家%s" % (len(cos), "；SEC 代码清单里查不到：" + "、".join(miss) if miss else ""))
    rules, bad = rules_hash(), {}
    # 最久没查过的先来：时间不够时下一次接着
    cos.sort(key=lambda c: os.path.getmtime(os.path.join(RAW, c["id"] + ".json")) if os.path.exists(os.path.join(RAW, c["id"] + ".json")) else 0)
    for c in cos:
        if time.time() - t0 > a.minutes * 60:
            print("时间到，剩下的下次接着读")
            break
        try:
            n, m = company(sec, c, today, rules)
            if n:
                print("  %-14s 新读 %2d 份，时间说法共 %3d 条" % (c["id"], n, m))
        except Exception as e:  # noqa: BLE001 —— 一家公司出错不影响别的
            bad[c["id"]] = "%s: %s" % (type(e).__name__, str(e)[:160])
            print("  %-14s 出错：%s" % (c["id"], bad[c["id"]]))
            if not isinstance(e, RuntimeError):
                traceback.print_exc()
    if not a.no_official and not a.only:
        official(today)
    print("SEC 请求 %d 次，用时 %.0f 秒，出错 %d 家" % (sec.requests, time.time() - t0, len(bad)))
    return 1 if len(bad) > max(3, len(cos) // 4) else 0


if __name__ == "__main__":
    sys.exit(main())
