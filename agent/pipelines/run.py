"""公司管线采集（v2）：python -m agent.pipelines.run [--company lilly az] [--series lilly:10k] [--years 5] [--force] [--max-minutes 300]

对每个来源：找到这一期（或回补时：过去若干年每一期）的文件 → 转成文字 → 和上次处理的内容比（没变就跳过）
→ 挑出管线段落交给 GPT 整理 → 逐行核对原文 → 写成一份原始记录：disease_pyramid/research/pipeline/<公司>/<系列>_<日期>.json。
原始记录只增不改；归并（资产、别名、条目、变化）由金字塔的 pyr.py pipeline-build 整体重算。
sec-milestones 来源（同一份季度业绩公告）另外摘录公司说的“预计何时”（读出、递交、审批……，时间说法必须在原话里），
写在 disease_pyramid/research/milestones/<公司>/，管线归并不读，催化剂（cat.py pull-dashboard）用来补揭晓。
一家公司、一个来源、一份文件出问题只记下来，不影响其他的。
"""
import argparse
import datetime
import glob
import hashlib
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request

from agent.core import llmq
from agent.pipeline.gpt import GPT
from agent.pipeline.sec import SEC
from agent.pipelines import extract as X
from agent.pipelines import text as T

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
PYR = os.path.join(ROOT, "disease_pyramid")
OUT = os.path.join(PYR, "research", "pipeline")
OUT_MS = os.path.join(PYR, "research", "milestones")   # 公司说的“预计何时”（业绩公告里的里程碑）：催化剂用，管线归并不读
STATE = os.path.join(ROOT, "state", "pipelines")
UA = "pharma-dashboard research bot (+https://github.com/youthme2026-6666/pharma-dashboard)"
EVENT_YEARS_CAP = 3                              # 回补时业绩公告最多回看 3 年（太老的研发事件用处不大）
MAX_QUEUED = 60                                  # 排队给 Claude 时：一家公司待回答的段超过这么多就先不排新文件（回补时不一下子排几千段）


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


# ---------------------------------------------------------------- 找文件（回补时找过去若干年的每一份）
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


def _since(today, years, days=0):
    d = datetime.date.fromisoformat(today)
    return (d - datetime.timedelta(days=int(365.25 * years) + days)).isoformat()


def ticker_cik(sec, ticker):
    """美股代码 → CIK（SEC 的代码清单）。"""
    data = sec.json("https://www.sec.gov/files/company_tickers.json", ttl=86400)
    for row in data.values():
        if str(row.get("ticker", "")).upper() == ticker.upper():
            return int(row["cik_str"])
    raise RuntimeError("SEC 代码清单里查不到 %s" % ticker)


def discover(src, ctx, years=0):
    """返回这个来源要处理的文件：[{url, date, title, format, kind, fetch()}]，从旧到新。years=0 只要最新一份。"""
    t, today, sec, web = src["type"], ctx["today"], ctx["sec"], ctx["web"]
    if t in ("sec", "sec-events", "sec-milestones") and not src.get("cik"):
        src = dict(src, cik=ticker_cik(sec, src["ticker"]))
    if t == "sec":
        subs = sec.submissions(src["cik"], include_older=years > 1)
        fs = [x for x in subs if x["form"] in src["forms"]]
        fs = [x for x in fs if x["filing_date"] >= _since(today, years, 30)] if years else fs[:1]
        if not fs:
            raise RuntimeError("SEC 上找不到 %s" % "/".join(src["forms"]))
        out = []
        for f in fs:
            url = sec.folder(src["cik"], f["accession"]) + f["primary"]
            out.append({"url": url, "date": f["filing_date"], "title": "%s（截至 %s）" % (f["form"], f["report_date"] or f["filing_date"]),
                        "format": "html", "kind": "sec", "fetch": (lambda u=url: sec.get(u))})
        return sorted(out, key=lambda d: d["date"])
    if t in ("sec-events", "sec-milestones"):
        subs = sec.submissions(src["cik"], include_older=years > 1)
        since = _since(today, min(years, EVENT_YEARS_CAP), 30) if years else _since(today, 0, 130)
        out = []
        for f in [x for x in subs if x["filing_date"] >= since]:
            if f["form"] == "8-K" and "2.02" in f["items"]:
                # 附件名各家不一（ex99-1、q326lillysalesandearningsp、amgn-20260930earningsrelea）：除了 8-K 正文和 R 页都看，最大的在前
                docs = sorted((d for d in _sec_docs(sec, src["cik"], f["accession"])
                               if d[1] != f["primary"] and not re.match(r"R\d+\.htm", d[1])), key=lambda d: -d[2])[:2]
            elif f["form"] == "6-K":
                docs = [d for d in _sec_docs(sec, src["cik"], f["accession"]) if d[2] > 50000]
            else:
                continue
            best = None
            for url, name, size in docs:
                raw = sec.get(url)
                txt = T.html_text(raw)
                if not re.search(r"revenue|sales", txt, re.I):
                    continue
                score = len(X.EVENT_HINT.findall(txt))
                if f["form"] == "6-K" and score < 15:
                    continue                                # 6-K 里大量是持股变动之类的短公告：研发进展写得多的才是业绩公告
                if best is None or score > best[0]:
                    best = (score, {"url": url, "date": f["filing_date"], "title": "%s 业绩公告（%s）" % (f["form"], f["filing_date"]),
                                    "format": "html", "kind": "sec", "fetch": (lambda r=raw: r)})
            if best:
                out.append(best[1])
                if not years:
                    break                                   # 日常：最新一份业绩公告就够了
        if not out:
            raise RuntimeError("没有找到业绩公告")
        return sorted(out, key=lambda d: d["date"])
    if t == "hkex":
        return _hkex_reports(src["code"], today, years)
    if t == "url":
        return [{"url": src["url"], "date": today, "title": src.get("title") or src["url"].rsplit("/", 1)[-1], "format": src["format"],
                 "kind": "company", "fetch": (lambda: web.get(src["url"]))}]
    if t == "page-link":
        page = web.get(src["page"])
        hits = [u for u, _ in T.links(page, src["page"]) if re.search(src["link"], u.split("?")[0], re.I)]
        if not hits:
            raise RuntimeError("页面上没有找到匹配 %s 的文件链接" % src["link"])
        url = hits[0]
        return [{"url": url, "date": today, "title": url.rsplit("/", 1)[-1], "format": src["format"], "kind": "company",
                 "fetch": (lambda: web.get(url))}]
    raise ValueError("不认识的来源类型 %s" % t)


_HK = {}


def hk_http():
    """港交所披露易：和看板的港股适配器用同一个客户端（声明身份、限速、重试、缓存）。"""
    if "http" not in _HK:
        from agent.adapters import cn_pdf as P
        _HK["http"] = P.Http(os.path.join(ROOT, "agent", ".cache", "pipelines", "hkex"), min_interval=1.0)
    return _HK["http"]


def _hkex_reports(code, today, years):
    """年报和中报（港股公司的管线写在“业务回顾 / 研发”里）。years=0 只要最新一份。"""
    from agent.adapters import hkex as H
    http = hk_http()
    body = http.get(H.PREFIX % code, ttl=86400, suffix=".js").decode("utf-8", "replace")
    m = re.search(r"callback\((.*)\)\s*;?\s*$", body.strip(), re.S)
    info = [s for s in (json.loads(m.group(1)) if m else {}).get("stockInfo") or [] if s.get("code") == code]
    if not info:
        raise RuntimeError("披露易查不到代码 %s" % code)
    d0 = datetime.date.fromisoformat(today)
    since = d0 - datetime.timedelta(days=int(365.25 * max(years, 1.2)))
    items = H.search(http, int(info[0]["stockId"]), since.strftime("%Y%m%d"), (d0 + datetime.timedelta(days=1)).strftime("%Y%m%d"),
                     searchType="1", t1code="40000")
    out = {}
    for it in items:
        cat = (it.get("LONG_TEXT") or "").lower()
        title = re.sub(r"\s+", " ", it.get("TITLE") or "").strip()
        link = it.get("FILE_LINK") or ""
        if not link.lower().endswith(".pdf") or H.SKIP.search(title) or H.NOTICE.search(title):
            continue
        if "[annual report" not in cat and "[interim/half-year report" not in cat:
            continue
        try:
            day = datetime.datetime.strptime((it.get("DATE_TIME") or "")[:10], "%d/%m/%Y").date().isoformat()
        except ValueError:
            continue
        url = H.BASE + link
        out[day] = {"url": url, "date": day, "title": title, "format": "pdf", "kind": "report",
                    "fetch": (lambda u=url: http.get(u, ttl=None, suffix=".pdf"))}
    docs = sorted(out.values(), key=lambda d: d["date"])
    if not docs:
        raise RuntimeError("没有找到年报或中报")
    return docs if years else docs[-1:]


def to_text(doc, raw):
    f = doc["format"]
    return T.pdf_text(raw) if f == "pdf" else T.xlsx_text(raw) if f == "xlsx" else T.html_text(raw)


# ---------------------------------------------------------------- 原始记录
def obs_rows(items, mode):
    """GPT 整理出的行（已过原文核对）→ 原始记录的行：保留原文字段，只做确定性的清洗（脚注、混进药名的试验名、阶段写法）。"""
    out = []
    for it in items:
        raw_ph = it.get("phase", "")
        asset, mech = X.clean_asset(it.get("asset", ""), it.get("mechanism", ""))
        asset, trial = X.strip_trial(asset, it.get("trial", ""))
        r = {"asset": asset, "asset_raw": it.get("asset", ""), "indication": X.clean_indication(it.get("indication", "")),
             "phase": X.canon_phase(raw_ph) if raw_ph else "", "phase_raw": raw_ph, "region": it.get("region", ""), "trial": trial,
             "quote": it.get("quote", "")}
        if mode == "milestones":
            r.update(milestone=it.get("milestone", ""), when=it.get("when", ""))
        elif mode == "events":
            r.update(event=it.get("event", ""), note=it.get("note", ""))
        else:
            if not r["phase"]:
                continue
            r.update(code=it.get("code", ""), inn=it.get("inn", ""), brand=it.get("brand", ""), mechanism=mech, partner=it.get("partner", ""),
                     status="discontinued" if it.get("status") == "discontinued" else "")
        out.append({k: v for k, v in r.items() if v not in ("", None)})
    return out


def _seen_before(co, series, mode, st, sha):
    """这个系列以前整理过内容完全一样的一份（同样的规则版本、原始记录还在）。"""
    out = OUT_MS if mode == "milestones" else OUT
    for day, e in st.items():
        if (isinstance(e, dict) and e.get("sha") == sha and e.get("v") == X.RULES_VERSION
                and os.path.exists(os.path.join(out, co, "%s_%s.json" % (series.split(":", 1)[1], day)))):
            return True
    return False


def _drop_stale(gpt, co, slug, keep):
    """删掉这个系列（slug）排队的问题和答案里，编号不以 keep 开头的（keep 为 None 时全删）。只用于公司网站上的文件：一个系列只有一份。"""
    if not hasattr(gpt, "with_key"):
        return
    cid = gpt.cid if co is None else "pipelines/%s" % co
    d = os.path.join(gpt.state_root, cid, "llm")
    for p in glob.glob(os.path.join(d, glob.escape(slug + "_") + "*.json")):
        if keep is None or not os.path.basename(p).startswith(keep):
            os.remove(p)


def process_doc(co, src, doc, ctx, st):
    series = src["series"]
    mode = {"sec-events": "events", "sec-milestones": "milestones"}.get(src["type"], "rows")
    kind = mode if mode in ("events", "milestones") else ("snapshot" if src.get("snapshot", True) else "update")
    path = os.path.join(OUT_MS if mode == "milestones" else OUT, co, "%s_%s.json" % (series.split(":", 1)[1], doc["date"]))
    prev = st.get(doc["date"]) or {}
    raw = doc["fetch"]()
    text = to_text(doc, raw)
    sha = hashlib.sha1(text.encode("utf-8")).hexdigest()
    if prev.get("sha") == sha and prev.get("v") == X.RULES_VERSION and os.path.exists(path) and not ctx["force"]:
        return None
    gpt = ctx["gpt"]
    slug = re.sub(r"[^A-Za-z0-9_-]+", "-", series.split(":", 1)[-1])
    dated_today = doc["kind"] == "company"     # 公司网站上的文件没有发布日期，用抓取当天做日期
    if dated_today and not ctx["force"] and _seen_before(co, series, mode, st, sha):
        _drop_stale(gpt, co, slug, None)          # 内容和以前整理过的一份一样：不再整理，也不留排队的问题
        return None
    if doc["kind"] == "company":
        chunks = X.whole(text)              # 公司自己的管线文件通篇都是管线（图表式 PDF 里阶段只写在页眉），整份都读
    else:
        chunks = X.sections(text, hint=X.EVENT_HINT if mode == "events" else X.MS_HINT if mode == "milestones" else X.PIPE_HINT)
    log, waiting = [], []
    base = None
    if hasattr(gpt, "with_key"):          # 排队的回答者：问题放在 state/pipelines/<公司>/llm/
        gpt = llmq.Responder(gpt.state_root, "pipelines/%s" % co, gpt.today, gpt.gpt, gpt.use_gpt, gpt.queue, used=gpt.used)
        # 问题编号要跨天不变，答案才对得上：申报文件用发布日期；公司网站上的文件用内容指纹（抓取日期每天都变）
        base = "%s_%s-%s-" % (slug, ("h" + sha[:8]) if dated_today else doc["date"], mode)
        if dated_today:
            _drop_stale(gpt, None, slug, base)    # 以前按抓取日期编号、或内容已经变了的旧问题
    items, dropped = X.run_gpt(gpt, chunks, co, doc["title"], kind=mode, log=log, workers=ctx["workers"], key_base=base, pending=waiting)
    if waiting:                           # 还有段在排队：这次不写原始记录、不记“处理过”，答案齐了下次再整理
        ctx.setdefault("queued", []).append("%s@%s" % (series, doc["date"]))
        return "排队等 Claude 回答：%d 段里还有 %d 段" % (len(chunks), len(waiting))
    if base:
        gpt.clear(base)
    samples = log.pop() if log and isinstance(log[-1], list) else []
    rows = obs_rows(items, mode)
    save_json(path, {"v": 2, "series": series, "kind": kind, "source": {k: doc[k] for k in ("url", "title", "date", "kind", "format")},
                     "extract": {"rules": X.RULES_VERSION, "at": ctx["now"]},
                     "chars": len(text), "chunks": len(chunks), "dropped": dropped, "rows": rows, "dropped_samples": samples})
    st[doc["date"]] = {"sha": sha, "v": X.RULES_VERSION, "url": doc["url"], "rows": len(rows), "at": ctx["now"]}
    return "%s：%d 段，通过核对 %d 行%s" % (doc["title"], len(chunks), len(rows),
                                     ("，丢弃 " + "、".join("%s %d" % kv for kv in dropped.items())) if dropped else "")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--company", nargs="*", help="金字塔公司 id（默认全部）")
    ap.add_argument("--series", nargs="*", help="只跑这几个来源系列，如 lilly:10k az:6k")
    ap.add_argument("--years", type=float, default=0, help="回补过去几年的文件（默认 0：只看最新一份）")
    ap.add_argument("--force", action="store_true", help="内容没变也重新整理")
    ap.add_argument("--max-minutes", type=float, default=0, help="超过这么多分钟就不再开始新的文件（留时间提交）")
    ap.add_argument("--workers", type=int, default=6, help="同时向 GPT 发几段")
    ap.add_argument("--list", action="store_true", help="只列出公司 id（工作流分批用）")
    a = ap.parse_args(argv)
    sources = {k: v for k, v in load_json(os.path.join(os.path.dirname(__file__), "sources.json"), {}).items() if not k.startswith("_")}
    if a.list:
        print(json.dumps(sorted(sources)))
        return 0
    cfg = load_json(os.path.join(ROOT, "agent", "config.json"), {})
    now = datetime.datetime.utcnow().replace(microsecond=0).isoformat() + "Z"
    gpt = GPT(cfg)                       # GPT 关着（默认）或不能用时，每段排队给 Claude 会话回答（agent/core/llmq.py）
    ctx = {"sec": SEC(cache_dir=os.path.join(ROOT, "agent", ".cache", "pipelines")), "web": Web(),
           "gpt": llmq.Responder(os.path.join(ROOT, "state"), "pipelines", datetime.date.today(), gpt=gpt, use_gpt=gpt.available),
           "today": datetime.date.today().isoformat(), "now": now, "force": a.force, "workers": a.workers}
    print("GPT：%s" % gpt.status)
    t0, failed, done, stopped = time.time(), [], 0, False
    for co, srcs in sources.items():
        if a.company and co not in a.company:
            continue
        spath = os.path.join(STATE, "%s.json" % co)
        state = load_json(spath, {})
        for src in srcs:
            if a.series and src["series"] not in a.series:
                continue
            try:
                docs = discover(src, ctx, a.years)
            except Exception as e:  # noqa: BLE001 —— 一个来源失败不影响其他
                failed.append(src["series"])
                print("[%s] 找文件失败：%s: %s" % (src["series"], type(e).__name__, e), flush=True)
                continue
            st = state.setdefault(src["series"], {})
            for doc in docs:
                if a.max_minutes and time.time() - t0 > a.max_minutes * 60:
                    stopped = True
                    break
                if not ctx["gpt"].gpt_on and llmq.pending_in(os.path.join(ROOT, "state"), "pipelines/%s" % co) >= MAX_QUEUED:
                    print("[%s] 排队等 Claude 回答的段已有 %d 个以上，剩下的文件等回答后再整理" % (src["series"], MAX_QUEUED), flush=True)
                    break
                try:
                    msg = process_doc(co, src, doc, ctx, st)
                    if msg and not msg.startswith("排队"):
                        done += 1
                    print("[%s] %s %s" % (src["series"], doc["date"], msg or "没变"), flush=True)
                except Exception as e:  # noqa: BLE001 —— 一份文件失败不影响其他
                    failed.append("%s@%s" % (src["series"], doc["date"]))
                    print("[%s] %s 失败：%s: %s" % (src["series"], doc["date"], type(e).__name__, e), flush=True)
                save_json(spath, state)
            if stopped:
                break
        if stopped:
            print("到了 %s 分钟的上限，剩下的下次再跑" % a.max_minutes)
            break
    u = ctx["gpt"].usage
    print("新整理 %d 份文件；排队等 Claude 回答 %d 份；GPT %d 次调用，输入 %d、输出 %d tokens；失败：%s" % (
        done, len(ctx.get("queued", [])), u["calls"], u["input_tokens"], u["output_tokens"], "、".join(failed) or "无"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
