"""公司管线采集的入口：python -m agent.pipelines.run [--company lilly az] [--series lilly:sec] [--force] [--dry-run]

对每个来源：找到最新一份文件 → 转成文字 → 和上次处理的内容比（没变就跳过）→ 挑出管线段落交给 GPT 整理 → 逐行核对原文
→ 写进 disease_pyramid/research/pipeline/<公司>/（保留原文引用，便于抽查）→ 调 pyr.py import-pipeline 导入金字塔。
一家公司、一个来源出问题只记下来，不影响其他的。
"""
import argparse
import datetime
import hashlib
import json
import os
import re
import subprocess
import sys
import time
import urllib.error
import urllib.request

from agent.pipeline.gpt import GPT
from agent.pipeline.sec import SEC
from agent.pipelines import extract as X
from agent.pipelines import text as T

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
PYR = os.path.join(ROOT, "disease_pyramid")
OUT = os.path.join(PYR, "research", "pipeline")
STATE = os.path.join(ROOT, "state", "pipelines.json")
UA = "pharma-dashboard research bot (+https://github.com/youthme2026-6666/pharma-dashboard)"
SHRINK = 0.6          # 新的一期行数不到上一期的 60%：多半是读漏了，不按整期导入（不移出任何条目）
MIN_ROWS = 3


def load_json(path, default):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


def save_json(path, obj):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=1)
        f.write("\n")
    os.replace(tmp, path)


class Web:
    """公司网站：表明身份、慢一点、不重试被拒绝的请求（403 就是不让自动访问，不绕开）。"""
    def __init__(self, interval=1.0):
        self.interval, self._last = interval, 0.0

    def get(self, url):
        wait = self.interval - (time.time() - self._last)
        if wait > 0:
            time.sleep(wait)
        self._last = time.time()
        req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "*/*"})
        try:
            with urllib.request.urlopen(req, timeout=90) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            raise RuntimeError("%s 返回 HTTP %s%s" % (url, e.code, "（网站不允许自动访问，改走 SEC 申报）" if e.code == 403 else ""))


# ---------------------------------------------------------------- 找最新的文件
def _sec_docs(sec, cik, accession):
    idx = sec.json(sec.folder(cik, accession) + "index.json")
    out = []
    for it in (idx.get("directory") or {}).get("item") or []:
        name = it.get("name", "")
        if name.lower().endswith((".htm", ".html")) and "index" not in name.lower():
            try:
                size = int(it.get("size") or 0)
            except ValueError:
                size = 0
            out.append((sec.folder(cik, accession) + name, name, size))
    return out


def discover(src, sec, web, today):
    t = src["type"]
    if t == "sec":
        subs = sec.submissions(src["cik"])
        f = next((x for x in subs if x["form"] in src["forms"]), None)
        if not f:
            raise RuntimeError("SEC 上找不到 %s" % "/".join(src["forms"]))
        url = sec.folder(src["cik"], f["accession"]) + f["primary"]
        return {"url": url, "date": f["filing_date"], "title": "%s（截至 %s）" % (f["form"], f["report_date"] or f["filing_date"]),
                "format": "html", "kind": "sec", "raw": sec.get(url)}
    if t == "sec-events":
        subs = sec.submissions(src["cik"])
        since = (datetime.date.fromisoformat(today) - datetime.timedelta(days=130)).isoformat()
        best = None
        for f in [x for x in subs if x["filing_date"] >= since][:40]:
            if f["form"] == "8-K" and "2.02" in f["items"]:
                # 附件名各家不一（ex99-1、q326lillysalesandearningsp、amgn-20260930earningsrelea）：除了 8-K 正文和 R 页都看，最大的在前
                docs = sorted((d for d in _sec_docs(sec, src["cik"], f["accession"])
                               if d[1] != f["primary"] and not re.match(r"R\d+\.htm", d[1])), key=lambda d: -d[2])[:2]
            elif f["form"] == "6-K":
                docs = [d for d in _sec_docs(sec, src["cik"], f["accession"]) if d[2] > 50000]
            else:
                continue
            for url, name, size in docs:
                raw = sec.get(url)
                txt = T.html_text(raw)
                if not re.search(r"revenue|sales", txt, re.I):
                    continue
                score = len(X.EVENT_HINT.findall(txt))
                if f["form"] == "6-K" and score < 15:
                    continue                                # 6-K 里大量是持股变动之类的短公告：研发进展写得多的才是业绩公告
                cand = (f["filing_date"], score)
                if best is None or cand > best[0]:
                    best = (cand, {"url": url, "date": f["filing_date"], "title": "%s 业绩公告（%s）" % (f["form"], f["filing_date"]),
                                   "format": "html", "kind": "sec", "raw": raw})
            if best:
                break                                   # 从新到旧找：最新一份业绩公告就够了
        if not best:
            raise RuntimeError("最近 130 天没有找到业绩公告")
        return best[1]
    if t == "url":
        return {"url": src["url"], "date": today, "title": src.get("title") or src["url"].rsplit("/", 1)[-1],
                "format": src["format"], "kind": "company", "raw": web.get(src["url"])}
    if t == "page-link":
        page = web.get(src["page"])
        hits = [u for u, _ in T.links(page, src["page"]) if re.search(src["link"], u.split("?")[0], re.I)]
        if not hits:
            raise RuntimeError("页面上没有找到匹配 %s 的文件链接" % src["link"])
        url = hits[0]
        return {"url": url, "date": today, "title": url.rsplit("/", 1)[-1], "format": src["format"], "kind": "company", "raw": web.get(url)}
    raise ValueError("不认识的来源类型 %s" % t)


def to_text(doc):
    f = doc["format"]
    return T.pdf_text(doc["raw"]) if f == "pdf" else T.xlsx_text(doc["raw"]) if f == "xlsx" else T.html_text(doc["raw"])


# ---------------------------------------------------------------- 整理成导入金字塔的行
def pyr_rows(co, items, doc, mode):
    out = []
    for it in items:
        raw = it.get("phase", "")
        ph = X.canon_phase(raw) if raw else ""
        notes = []
        if it.get("trial"):
            notes.append("试验：" + it["trial"])
        if raw and ph and X._n(ph) != X._n(raw):
            notes.append("原文阶段：" + raw)
        asset, mech = X.clean_asset(it.get("asset", ""), it.get("mechanism", ""))
        asset, trial = X.strip_trial(asset, it.get("trial", ""))
        if trial and trial != it.get("trial"):
            notes = ["试验：" + trial] + [x for x in notes if not x.startswith("试验：")]
        base = {"company": co, "asset": asset, "indication": X.clean_indication(it.get("indication", "")), "phase": ph,
                "region": it.get("region", ""), "source": doc["url"], "source_title": doc["title"], "source_kind": doc["kind"],
                "quote": it.get("quote", "")}
        if mode == "events":
            base.update(event=it.get("event", ""), note="；".join([it.get("note", "")] + notes[:1]).strip("；"))
        else:
            if not ph:
                continue
            base.update(code=it.get("code", ""), inn=it.get("inn", ""), brand=it.get("brand", ""), mechanism=mech,
                        partner=it.get("partner", ""), status="removed" if it.get("status") == "discontinued" else "", conf="A",
                        note="；".join(notes))
        out.append(base)
    return out


PH_ORDER = ["preclinical", "phase 1", "phase 2", "phase 3", "filed", "approved"]


def _ph_rank(ph):
    t = (ph or "").translate(str.maketrans({"Ⅰ": "1", "Ⅱ": "2", "Ⅲ": "3", "Ⅳ": "4"})).lower()     # 先换罗马数字：Ⅲ 小写后是另一个字符
    if t in ("filed", "approved", "preclinical"):
        return PH_ORDER.index(t)
    m = re.search(r"phase\s*(iv|iii|ii|i|[1-4])|([1-4]|i{1,3}|iv)\s*期", t)
    if not m:
        return -1
    v = m.group(1) or m.group(2)
    n = {"i": 1, "ii": 2, "iii": 3, "iv": 4}.get(v, None) or int(v)
    return 5 if n == 4 else n


def collapse(rows):
    """同一资产、同一适应证只留一行（阶段取最高）；地区不进条目身份，写进备注：
    “美国已获批、欧日在审”这类分地区的说法统一成一条，免得同一件事在清单里出现几次。"""
    out, at = [], {}
    for r in rows:
        k = (X._n(r["asset"]), X._n(r["indication"]))
        reg = r.pop("region", "")
        if reg:
            r["note"] = "；".join(x for x in ("地区：" + reg, r.get("note", "")) if x)
        if k not in at:
            at[k] = len(out)
            out.append(r)
            continue
        cur = out[at[k]]
        if _ph_rank(r["phase"]) > _ph_rank(cur["phase"]):
            r["note"] = "；".join(x for x in (r.get("note", ""), cur.get("note", "")) if x)
            r["asset"], r["indication"] = cur["asset"], cur["indication"]        # 写法沿用第一次出现的，条目身份稳定
            out[at[k]] = r
        elif r.get("note") and r["note"] not in cur.get("note", ""):
            cur["note"] = "；".join(x for x in (cur.get("note", ""), r["note"]) if x)
    for r in out:
        if len(r.get("note", "")) > 240:
            r["note"] = r["note"][:239] + "…"
    return out


def pyr_import(path, as_of, snapshot, scope):
    cmd = [sys.executable, "pyr.py", "import-pipeline", path, "--by", "pipeline-bot", "--as-of", as_of]
    if snapshot:
        cmd += ["--snapshot", "--scope", scope]
    p = subprocess.run(cmd, cwd=PYR, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, universal_newlines=True)
    return p.returncode, p.stdout.strip()


def process(co, src, ctx):
    series = src["series"]
    mode = "events" if src["type"] == "sec-events" else "rows"
    st = ctx["state"].get(series) or {}
    doc = discover(src, ctx["sec"], ctx["web"], ctx["today"])
    text = to_text(doc)
    sha = hashlib.sha1(text.encode("utf-8")).hexdigest()
    if st.get("sha") == sha and not ctx["force"]:
        return "没变（%s，%s）" % (doc["title"], doc["url"])
    chunks = X.sections(text, hint=X.EVENT_HINT if mode == "events" else X.PIPE_HINT)
    log = []
    items, dropped = X.run_gpt(ctx["gpt"], chunks, co, doc["title"], kind=mode, log=log)
    samples = log.pop() if log and isinstance(log[-1], list) else []
    rows = pyr_rows(co, items, doc, mode)
    if mode == "rows":
        rows = collapse(rows)
    as_of = doc["date"]
    path = os.path.join(OUT, co, "%s_%s.json" % (series.split(":", 1)[1], as_of))
    save_json(path, {"series": series, "source": {k: doc[k] for k in ("url", "title", "date", "kind", "format")},
                     "chars": len(text), "chunks": len(chunks), "dropped": dropped, "rows": rows, "dropped_samples": samples})
    rel = os.path.relpath(path, PYR)
    msg = "%s：%s，%d 段，通过核对 %d 行%s" % (doc["title"], doc["url"], len(chunks), len(rows),
                                         ("，丢弃 " + "、".join("%s %d" % kv for kv in dropped.items())) if dropped else "")
    if ctx["dry"]:
        return msg + "（试运行，没有导入）"
    snapshot = mode == "rows" and src.get("snapshot", True)
    prev = st.get("rows") or 0
    if len(rows) < MIN_ROWS and snapshot:
        ctx["warn"].append("%s 只读出 %d 行，没有导入（文件可能换了格式）" % (series, len(rows)))
        return msg + "；行数太少，没有导入"
    if snapshot and prev and len(rows) < SHRINK * prev:
        snapshot = False
        ctx["warn"].append("%s 这一期 %d 行，比上一期 %d 行少很多：只合并，不移出条目，请人工看一下" % (series, len(rows), prev))
    if not rows:
        code, out = 0, "没有事件"
    else:
        code, out = pyr_import(rel, as_of, snapshot, series)
    if code:
        raise RuntimeError("pyr.py 导入失败：\n" + out)
    ctx["state"][series] = {"url": doc["url"], "sha": sha, "as_of": as_of, "rows": len(rows) if mode == "rows" else st.get("rows", 0),
                            "events": len(rows) if mode == "events" else None, "file": rel,
                            "at": datetime.datetime.utcnow().replace(microsecond=0).isoformat() + "Z"}
    return msg + "\n    " + out.replace("\n", "\n    ")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--company", nargs="*", help="金字塔公司 id（默认全部）")
    ap.add_argument("--series", nargs="*", help="只跑这几个来源系列，如 lilly:sec az:6k")
    ap.add_argument("--force", action="store_true", help="内容没变也重新处理")
    ap.add_argument("--dry-run", action="store_true", help="只抽取、写 research 文件，不导入金字塔")
    a = ap.parse_args(argv)
    cfg = load_json(os.path.join(ROOT, "agent", "config.json"), {})
    sources = {k: v for k, v in load_json(os.path.join(os.path.dirname(__file__), "sources.json"), {}).items() if not k.startswith("_")}
    ctx = {"sec": SEC(cache_dir=os.path.join(ROOT, "agent", ".cache", "pipelines")), "web": Web(), "gpt": GPT(cfg),
           "state": load_json(STATE, {}), "today": datetime.date.today().isoformat(), "force": a.force, "dry": a.dry_run, "warn": []}
    if not ctx["gpt"].available:
        print("没有 OPENAI_API_KEY，无法整理管线")
        return 1
    failed = []
    for co, srcs in sources.items():
        if a.company and co not in a.company:
            continue
        for src in srcs:
            if a.series and src["series"] not in a.series:
                continue
            try:
                print("[%s] %s" % (src["series"], process(co, src, ctx)), flush=True)
            except Exception as e:  # noqa: BLE001 —— 一个来源失败不影响其他
                failed.append(src["series"])
                print("[%s] 失败：%s: %s" % (src["series"], type(e).__name__, e), flush=True)
            if not a.dry_run:
                save_json(STATE, ctx["state"])
    for w in ctx["warn"]:
        print("提醒：" + w)
    u = ctx["gpt"].usage
    print("GPT：%d 次调用，输入 %d、输出 %d tokens；失败的来源：%s" % (u["calls"], u["input_tokens"], u["output_tokens"], "、".join(failed) or "无"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
