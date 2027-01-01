"""医药行业财务看板的多公司入口（GitHub Actions 每天运行 auto）。

  python -m agent.core.run auto       逐家公司：适配器更新 → 统一格式核对 → 写入；然后生成网站、写报告
  python -m agent.core.run backtest   逐家公司回测解析器（不改数据）
  python -m agent.core.run check      核对公司清单和每家公司的数据
  python -m agent.core.run site       只生成网站 _site/
  python -m agent.core.run selftest   检查 OpenAI、SEC、港交所、巨潮能否访问
可选：--company lly（只跑指定公司，可重复）  --today YYYY-MM-DD  --events（强制做一次事件检索）

退出码：0 成功（可能有提醒）；1 有必须人工处理的问题（报告写在 agent/output/report.md，工作流据此开 issue）。
某家公司出问题只影响它自己：它这次的数据不写入，其他公司照常更新。
"""
import argparse
import datetime as dt
import json
import os
import sys
import traceback
import urllib.request

from .. import adapters
from ..adapters.base import Context, Result
from ..pipeline import tasks as T
from ..pipeline.gpt import GPT
from ..pipeline.sec import SEC, SecError
from . import registry as RG
from .coverage import financial_gaps
from .report import RunReport
from .site import build as build_site, load_glossary
from .store import UnifiedStore, write_meta

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def load_cfg(root):
    with open(os.path.join(root, "agent", "config.json"), encoding="utf-8") as f:
        return json.load(f)


SHRINK_FILES = ("income", "balance", "cashflow")
KEY_COLS = {"income": ("fiscal_year", "fiscal_period"), "cashflow": ("fiscal_year", "fiscal_period"), "balance": ("period_end",)}
META_COLS = {"fiscal_year", "fiscal_period", "period_start", "period_end", "months", "currency", "unit", "basis", "source"}


CORE_COLS = {"revenue", "cost_of_sales", "gross_profit", "operating_income", "net_income", "net_income_parent",
             "pretax_income", "income_tax", "after_tax_items", "total_current_assets", "total_assets", "total_liabilities",
             "temporary_equity", "total_equity", "cash_and_sti", "cfo", "capex", "fcf"}


def shrinkage(before, after):
    """三张报表里：以前有的期间这次没有了，或以前有数的核心格子（营收、成本、利润、总资产、现金、经营现金流……）这次变空了。
    返回 (必须挡住的说明, 只提醒的说明)：其他格子变空只提醒，不挡新数据。"""
    out, soft = [], []
    for n in SHRINK_FILES:
        key = KEY_COLS[n]
        old = {tuple(str(r.get(k) or "") for k in key): r for r in before.get(n) or []}
        new = {tuple(str(r.get(k) or "") for k in key): r for r in after.get(n) or []}
        gone = sorted(k for k in old if k not in new)
        if gone:
            out.append("%s 少了 %d 期（%s）" % (n, len(gone), "、".join(" ".join(k) for k in gone[:4])))
        hard, light = [], []
        for k in old.keys() & new.keys():
            for c, v in old[k].items():
                if c in META_COLS or v in (None, ""):
                    continue
                if new[k].get(c) in (None, ""):
                    (hard if c in CORE_COLS else light).append("%s %s" % (" ".join(k), c))
        if hard:
            out.append("%s 有 %d 个核心格子由有数变空（%s）" % (n, len(hard), "、".join(sorted(hard)[:4])))
        if light:
            soft.append("%s 有 %d 个格子由有数变空（%s）" % (n, len(light), "、".join(sorted(light)[:4])))
    # 分部重命名或拆细时成员键可变，但同一期间的整个方向不能悄悄消失。
    def axes(tables):
        return {(str(r["fiscal_year"]), r["fiscal_period"], r["axis"]) for r in tables.get("segments", [])
                if r.get("value") not in ("", None)}

    missing = sorted(axes(before) - axes(after))
    if missing:
        out.append("收入拆分少了 %d 组（%s）" % (len(missing), "、".join(" ".join(k) for k in missing[:4])))
    return out, soft


def revenue_items(co, st, ctx, res):
    """收入构成每一项的类型和口径（agent/core/revenue_items.py）：先收已经答了的，再给没定的项排队，最后写 kind、scheme。"""
    from . import revenue_items as RI
    from .product_sources import merge_segments
    state_root = os.path.dirname(ctx.state_dir("_"))
    _, bad = RI.collect(co["id"], state_root)
    if bad:
        res.warnings.append("收入项分类的答案没通过核对：" + "；".join(bad[:3]))
    if getattr(ctx, "llm_queue", True):
        merged = merge_segments(ctx.data_dir(co["id"]), [dict(r) for r in st.rows["segments"]], annotate_rows=False)
        n = RI.ask(co, merged, st.rows["income"], state_root, today=ctx.today)
        if n:
            res.notes.append(("收入项待分类", ["%d 项排队等 Claude 回答，定下来之前不进「产品」板块、不当药" % n]))
    RI.annotate(co["id"], st.rows["segments"], state_root)


def contract_gaps(co, before, after, ctx, data_dir, res):
    """入库前按出图规格核对，返回新弄出来的必填空格。规格文件不在（测试用的临时目录）时不核对；核对程序自己出错只提醒，不挡数据。"""
    from . import contract as CT
    path = os.path.join(ctx.root, "page", "contract.json")
    if not os.path.isfile(path):
        return []
    try:
        return CT.new_gaps(CT.load(path), co, before, after, load_glossary(ctx.root), data_dir)
    except Exception as e:  # noqa: BLE001
        res.warnings.append("出图规格核对没有完成（%s），这次没按它拦" % e)
        return []


def apply(co, res, ctx):
    """把适配器返回的统一格式行写入 data/<公司>/；统一格式核对不过就不写。"""
    if not res.ok or not res.rows:
        return
    from ..supplement.statements import complete
    try:
        complete(co, res.rows)
    except ValueError as exc:
        res.error("原始财报补充分项未通过核对，本次不写入", str(exc))
        return
    d = ctx.data_dir(co["id"])
    st = UnifiedStore(d)
    before = {n: [dict(r) for r in st.rows[n]] for n in SHRINK_FILES + ("segments",)}
    for name, rows in res.rows.items():
        (st.replace if res.replace else st.upsert)(name, rows)
    if "segments" in res.rows:
        revenue_items(co, st, ctx, res)
    probs = st.problems()
    if probs:
        res.error("统一格式核对没通过，本次不写入", "；".join(probs[:8]))
        return
    lost, soft = shrinkage(before, st.rows)
    if soft:
        res.warnings.append("和上次相比：" + "；".join(soft[:4]))
    if lost:
        # 以前有的期间没了、以前有数的格子变空：多半是这次取数出了问题（网络、提取规则改版），不是公司改了报表
        res.error("和上次相比少了数据，本次不写入（请检查取数）", "；".join(lost[:8]))
        return
    gaps = contract_gaps(co, before, st.rows, ctx, d, res)
    if gaps:
        # 出图规格（page/contract.json）里必须填满的格子，这次更新之后空了：这家公司留用上一版，别的公司照常
        res.error("按出图规格有该填没填的，本次不写入（补上数据；公司确实没披露的，在 page/contract.json 的 reasons 写原因和出处）", "；".join(gaps[:8]))
        return
    if "segments" in res.rows and os.path.isfile(os.path.join(ctx.root, "master/dist/sales.json")):
        from master.intake import Intake
        if not hasattr(ctx, "intake"):
            ctx.intake = Intake(os.path.join(ctx.root, "master/dist"))
        # 按网页和主数据看到的样子核对（加上补充表核对过的名字、按原文归到品牌的行；Arrowhead 的 Product 即 REDEMPLO），
        # 不按申报原名：主数据的历史归属就是从这个样子记下来的
        from .product_sources import merge_segments
        conflicts, pending = ctx.intake.check(co["id"], merge_segments(d, [dict(r) for r in st.rows["segments"]]))
        if conflicts:
            res.error("产品名称与历史归属冲突，本次不写入", "，".join(conflicts[:8]))
            return
        if pending:
            res.notes.append(("新披露项目待核", ["保留原名和金额，暂不归入品牌 " + "、".join(pending[:12])]))
    changed = st.save()
    latest = st.latest("income")
    meta = {"id": co["id"], "name_zh": co["name_zh"], "name_en": co["name_en"], "source": co["source"],
            "currency": (latest or {}).get("currency") or co.get("currency"),
            "latest_period": "%s %s" % (latest["fiscal_year"], latest["fiscal_period"]) if latest else None,
            "latest_period_end": (latest or {}).get("period_end"),
            "rows": {n: len(st.rows[n]) for n in st.rows}, "events": len(st.events)}
    if write_meta(d, meta):
        changed.append("meta")
    res.changed += ["统一格式 %s" % c for c in changed]
    # 解析器版本和已处理的申报清单要与真正写入的数据一致。核对、缺失拦截或写入失败时保留旧版本，下次重试。
    on_applied = getattr(res, "on_applied", None)
    if on_applied:
        on_applied()


def _usage_delta(gpt, before):
    return {k: gpt.usage[k] - before.get(k, 0) for k in gpt.usage} if gpt else {}


def run_company(co, mode, ctx):
    ad = adapters.get(co["source"])
    res = Result(co["id"])
    if ad is None:
        if co["status"] == "active":
            res.error("数据来源 %s 的适配器还不存在，但公司已标为上线" % co["source"])
        else:
            res.skipped = "适配器未完成，跳过"
        return res
    before = dict(ctx.gpt.usage) if ctx.gpt else {}
    try:
        if mode == "auto":
            res = ad.update(co, ctx)
            apply(co, res, ctx)
            if hasattr(ad, "announcements"):               # 中国公司的公告 → 关键事件（agent/core/cn_announcements.py）
                from . import cn_announcements
                cn_announcements.update(co, ctx, res, ad)
        elif mode == "backtest":
            res = ad.backtest(co, ctx) if hasattr(ad, "backtest") else res
            if not hasattr(ad, "backtest"):
                res.skipped = "没有回测"
        elif mode == "check":
            probs = (ad.check(co, ctx) if hasattr(ad, "check") else []) + UnifiedStore(ctx.data_dir(co["id"])).problems()
            res.check("数据核对", not probs, "；".join(probs[:10]))
            if not probs:
                res.notes.append(("数据核对", ["全部通过"]))
    except Exception as e:  # 一家公司的程序异常不影响其他公司
        res = Result(co["id"])
        res.error("程序异常：%s" % e, "```\n%s\n```" % traceback.format_exc()[-2500:])
    used = _usage_delta(ctx.gpt, before)
    if used.get("calls"):
        cost = ctx.budget.add(used)
        res.notes.append(("GPT 用量", ["调用 %d 次，输入 %d tokens，输出 %d tokens，联网搜索 %d 次，约 %.2f 美元" % (
            used["calls"], used["input_tokens"], used["output_tokens"], used["web_searches"], cost)]))
    return res


def _get(url, ua, timeout=20):
    req = urllib.request.Request(url, headers={"User-Agent": ua})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.status, r.read()


def selftest(cfg, gpt):
    """检查四个外部来源：OpenAI、SEC、港交所披露易、巨潮资讯。"""
    out = {"openai": T.selftest(gpt) if gpt.available else gpt.status}
    ua = os.environ.get("SEC_USER_AGENT", "")
    try:
        subs = SEC(cache_dir=os.path.join(ROOT, "agent", ".cache", "sec")).submissions(cfg["company"]["cik"])
        out["sec"] = {"filings": len(subs), "latest": subs[0]["filing_date"] if subs else None}
    except SecError as e:
        out["sec"] = str(e)
    try:
        st, body = _get("https://www1.hkexnews.hk/search/prefix.do?&callback=callback&lang=EN&type=A&name=01801&market=SEHK", ua or "PharmaDashboard")
        out["hkex"] = {"status": st, "innovent_found": b'"code":"01801"' in body}
    except Exception as e:  # noqa: BLE001 只报告
        out["hkex"] = str(e)
    try:
        st, body = _get("http://www.cninfo.com.cn/new/data/szse_stock.json", ua or "PharmaDashboard")
        out["cninfo"] = {"status": st, "stocks": len(json.loads(body.decode("utf-8")).get("stockList", []))}
    except Exception as e:  # noqa: BLE001
        out["cninfo"] = str(e)
    return out


def main(argv=None, root=None):
    root = root or ROOT
    ap = argparse.ArgumentParser(description="医药行业财务看板 · 多公司维护")
    ap.add_argument("mode", nargs="?", default="auto", choices=["auto", "backtest", "check", "site", "selftest"])
    ap.add_argument("--company", action="append", default=[], help="只处理这些公司（公司清单里的 id），可重复")
    ap.add_argument("--today", help="假定今天的日期（测试用），YYYY-MM-DD")
    ap.add_argument("--events", action="store_true", help="强制做一次重大事件检索")
    args = ap.parse_args(argv)
    cfg = load_cfg(root)
    today = dt.date.fromisoformat(args.today) if args.today else dt.date.today()
    report = RunReport(args.mode)
    gpt = GPT(cfg)
    if args.mode == "selftest":
        print(json.dumps(selftest(cfg, gpt), ensure_ascii=False, indent=2))
        return 0
    reg = RG.load(root)
    probs = RG.problems(reg)
    if probs:
        report.error("公司清单格式有问题：" + "；".join(probs[:10]))
    ctx = Context(root, cfg, today=today, gpt=gpt, force_events=args.events, mode=args.mode)
    if args.mode != "site" and not probs:
        targets = RG.companies(reg, status=("active", "onboarding"))
        if args.company:
            unknown = set(args.company) - {c["id"] for c in reg["companies"]}
            if unknown:
                report.error("公司清单里没有：%s" % "、".join(sorted(unknown)))
            targets = [c for c in reg["companies"] if c["id"] in args.company]
        promoted = []
        for co in targets:
            res = run_company(co, args.mode, ctx)
            report.add(co, res)
            # 接入中的公司：这次更新全部核对通过、已经有统一格式数据，就改为已上线（同一次运行里生成它的页面）
            if args.mode == "auto" and co.get("status") == "onboarding" and res.ok and not res.skipped \
                    and os.path.exists(os.path.join(ctx.data_dir(co["id"]), "income.csv")):
                co["status"] = "active"
                promoted.append(co)
        if promoted:
            RG.set_status(root, {c["id"]: "active" for c in promoted})
            report.section("接入完成", ["%s（%s）核对通过，状态改为已上线" % (c["name_zh"], c["id"]) for c in promoted])
        planned = RG.companies(reg, status="planned")
        if planned and args.mode == "auto" and not args.company:
            report.section("待接入", ["%d 家公司在清单里等待接入（适配器完成后自动开始）" % len(planned)])
        if args.mode == "auto":
            ctx.budget.save()
            from . import llmq
            asks = llmq.list_asks(root)
            waiting = [a for a in asks if not a[4]]
            kinds = {}
            for a in waiting:
                kinds[a[2]] = kinds.get(a[2], 0) + 1
            report.section("模型的活", [
                "GPT：%s；这次调用 GPT %d 次" % (gpt.status, gpt.usage["calls"]),
                "排队等 Claude 回答 %d 个%s，已回答待用 %d 个" % (len(waiting), "（%s）" % "、".join("%s %d" % kv for kv in sorted(kinds.items())) if kinds else "",
                                                     len(asks) - len(waiting))])
            report.section("GPT 预算", ["本月已用约 %.2f 美元，上限 %.0f 美元" % (ctx.budget.spent(), ctx.budget.limit)])
    if args.mode in ("auto", "check") and not args.company and not probs:
        try:
            gaps = financial_gaps(root)
            p1 = sum(g["priority"] == "P1" for g in gaps)
            report.section("财报字段待核", [
                "表内有核对线索 %d 格，上年同期有值、本期为空 %d 格。仅供复查，不自动填值。" % (p1, len(gaps) - p1),
                "逐项出处可用 `python -m agent.core.coverage --gaps-csv gaps.csv` 导出。" if gaps else "",
            ])
        except (ValueError, KeyError, TypeError, OSError) as exc:
            report.warning("财报空值巡检未完成，需复核输入文件（%s）" % exc)
    if args.mode in ("auto", "site") and not probs:
        if os.environ.get("REFRESH_ASSET_DETAIL") == "1":
            from pathlib import Path
            from .asset_detail import refresh
            try:
                refresh(Path(root))
            except SecError as exc:
                report.warning("本次未刷新 SEC 资产和负债明细（%s）" % exc)
        info = build_site(root, os.path.join(root, "_site"), reg, today.isoformat())
        registry_report = os.path.join(root, "_site/master/coverage.json")
        if os.path.isfile(registry_report):
            with open(registry_report, encoding="utf8") as source:
                cov = json.load(source)
            sales = cov["modules"]["sales"]
            report.section("跨模块名称核对", [
                "已核验看板公司 %d 家，已核验成分 %d 个，产品 %d 个" %
                (cov["dashboard_verified"], cov["objects"]["sub"]["verified"], cov["objects"]["prd"]["verified"]),
                "已明确品牌 %d / %d 个收入拆分项目。未归并项含业务线、汇总、复方和待核名称。详见 master/dist/sales.json。" %
                (sales["mapped"], sales["total"])])
        if info.get("contract"):
            from . import contract as CT
            checked = {c: k.findings for c, k in info["contract"].items()}
            lines, _ = CT.summary_lines(CT.load(), checked, CT.load_debts(), CT.card_names(), {c: k.co["name_zh"] for c, k in info["contract"].items()})
            report.section("出图核对", lines)
        report.section("网页", ["已生成 %d 个页面（共 %.0f KB）" % (len(info["pages"]), info["bytes"] / 1024)] + ["提醒：" + p for p in info.get("problems", [])])
    report.write(os.path.join(root, "agent", "output"))
    return 1 if report.failed else 0


if __name__ == "__main__":
    sys.exit(main())
