"""逐页检查：python3 -m master.page_audit _site [--previous 网址或文件] [--companies a,b] [--dump 目录] [--append-report 文件]

用无界面 Chrome 打开网站里每家上线公司的页面，取出看得见的文字，跑 checks.py 里的检查。
- 阻断的检查有一处不过，退出码为 1（工作流就不部署这次的网页）。
- 结果写进 <网站>/audit/summary.json（各项数目）和 audit/report.json（每处的公司和原文片段），随网页上线；
  给了 --previous（上次上线的 summary.json）时，打印每项这次和上次的数目，方便对比。
- 给了 --append-report（维护报告 agent/output/report.md）时，没通过就把阻断的项和原文片段补进报告，
  工作流开的 dashboard-bot issue 里就能看到。
"""
import argparse
import datetime as dt
import json
import sys
import time
import urllib.request
from pathlib import Path

from . import checks, render


def load_previous(where):
    """上次的 summary.json：网址或本地文件；取不到返回 None（第一次运行、网络不通时不对比）。"""
    if not where:
        return None
    try:
        if where.startswith(("http://", "https://")):
            req = urllib.request.Request(where, headers={"User-Agent": "pharma-dashboard-audit"})
            with urllib.request.urlopen(req, timeout=20) as r:
                return json.loads(r.read().decode("utf-8"))
        return json.loads(Path(where).read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001 —— 对比只是参考
        return None


def summarize(result, pages, previous=None):
    lines = ["逐页检查：%d 家公司" % len(pages), "", "| 检查 | 阻断上线 | 这次 | 上次 | 涉及公司 |", "|---|---|---|---|---|"]
    before = (previous or {}).get("counts", {})
    for name, r in result.items():
        cos = sorted({c for c, _ in r["hits"]})
        lines.append("| %s | %s | %d | %s | %s |" % (name, "是" if r["block"] else "否", len(r["hits"]),
                                                    before.get(name, "—") if previous else "—",
                                                    "、".join(cos[:8]) + ("等 %d 家" % len(cos) if len(cos) > 8 else "")))
    return "\n".join(lines)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("site")
    ap.add_argument("--companies", help="只查这些公司（逗号分隔）；默认查网站里全部上线公司")
    ap.add_argument("--previous", help="上次上线的 audit/summary.json（网址或文件），用来对比数目")
    ap.add_argument("--dump", help="把每页取出的内容存到这个目录（排查用）")
    ap.add_argument("--append-report", help="没通过时把阻断的项补进这个 Markdown 报告")
    ap.add_argument("--workers", type=int, default=4)
    args = ap.parse_args(argv)
    site = Path(args.site)
    ids = args.companies.split(",") if args.companies else \
        [c["id"] for c in json.loads((site / "master/companies.json").read_text(encoding="utf-8"))]
    t0 = time.time()
    pages = render.render(site, ids, workers=args.workers)
    if args.dump:
        Path(args.dump).mkdir(parents=True, exist_ok=True)
        for cid, d in pages.items():
            (Path(args.dump) / (cid + ".json")).write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
    result = checks.run(pages)
    previous = load_previous(args.previous)
    print(summarize(result, pages, previous))
    blocking = {n: r["hits"] for n, r in result.items() if r["block"] and r["hits"]}
    out = site / "audit"
    out.mkdir(exist_ok=True)
    summary = {"generated": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "companies": len(pages),
               "counts": {n: len(r["hits"]) for n, r in result.items()}, "blocking": sorted(blocking)}
    (out / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    (out / "report.json").write_text(json.dumps({n: {"block": r["block"], "hits": r["hits"]} for n, r in result.items()},
                                                ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print("\n用时 %.0f 秒" % (time.time() - t0))
    if blocking:
        print("\n逐页检查没有通过，这次不部署：")
        lines = ["- %s：%s" % (name, "；".join("%s %s" % (c, h) for c, h in hits[:10]) + ("；等 %d 处" % len(hits) if len(hits) > 10 else ""))
                 for name, hits in blocking.items()]
        print("\n".join(lines))
        if args.append_report:
            with open(args.append_report, "a", encoding="utf-8") as f:
                f.write("\n\n## 逐页检查没有通过（这次没有部署网页）\n\n" + "\n".join(lines) +
                        "\n\n本地复查：`python3 -m agent.core.run site && python3 -m master.page_audit _site --companies 公司代码`\n")
        return 1
    print("\n逐页检查通过")
    return 0


if __name__ == "__main__":
    sys.exit(main())
