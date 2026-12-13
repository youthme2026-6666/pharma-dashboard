"""离线复核 SEC 所得税缺口、产品名称及取整的现金合计。默认只预览，明确传入 --apply 才由统一流程写回。

python3 -m agent.adapters.sec_backfill --company jnj --facts agent/tests/fixtures/sec/jnj_companyfacts.json

所得税补录只接受已核实 CIK 的 10-K 发行人。仅补申报、期间及原有数值均完全一致的利润表行，
不改其他列或报表，不更新在线流程的状态。科目不全的裁剪样本不能用来整份替换历史。
"""
import argparse
import json

from . import sec, sec_facts
from .base import Context, Result
from ..core import registry, run, schema, segment_names
from ..core.store import UnifiedStore
from ..pipeline.datasets import fmt


def proposals(company, ctx, companyfacts):
    cid = company["id"]
    reader = sec.Run(company, ctx, None, Result(cid))
    if (company["source"] != "sec" or reader.state.get("form_type") != "10-K"
            or not reader.state.get("cik") or sec._cik10(companyfacts["cik"]) != sec._cik10(reader.state["cik"])):
        raise ValueError("需要与公司身份匹配的 SEC 10-K/10-Q companyfacts")
    store = UnifiedStore(ctx.data_dir(cid))
    built = reader.statements(reader.with_instances(companyfacts))
    rows, _ = sec_facts.split_tol(built.rows)
    errors = (store.problems() + sec.check(company, ctx) + built.errors
              + schema.problems("income", rows["income"]))
    if errors:
        raise ValueError("核对失败：" + "；".join(errors[:5]))
    current = {(r["fiscal_year"], r["fiscal_period"]): r for r in store.rows["income"]}
    changes = []
    for r in rows["income"]:
        if r.get("after_tax_items") is None or r.get("income_tax") is None:
            continue
        key = r["fiscal_year"], r["fiscal_period"]
        old = current.get(key)
        if not old or old.get("income_tax") or old.get("after_tax_items"):
            continue
        source = r["source"].split("；税后单列项目：")[0]
        # 要求原行已有税前利润和净利润，且所有其余列逐项匹配，包括来源编号和重述口径。
        ignore = {"source", "income_tax", "after_tax_items"}
        if (not old.get("pretax_income") or not old.get("net_income") or old["source"] != source
                or any(old.get(k, "") != fmt(r.get(k)) for k in schema.FILES["income"] if k not in ignore)):
            raise ValueError("%s %s 的申报或历史数字与样本不一致，拒绝补录" % key)
        changes.append(r)
    store.upsert("income", changes)
    errors = store.problems()
    if errors:
        raise ValueError("补录后核对失败：" + "；".join(errors[:5]))
    return changes


def product_names(company, ctx):
    """定向复核历史错误译名。只改明确列入复核的品牌，数字、原文、期间、报告出处全部保持原样。"""
    if company["source"] != "sec":
        raise ValueError("仅复核 SEC 产品")
    store = UnifiedStore(ctx.data_dir(company["id"]))
    errors = store.problems() + sec.check(company, ctx)
    if errors:
        raise ValueError("核对失败：" + "；".join(errors[:5]))
    # 对无权威中文出处的明确冲突，保留原名；其他历史原表暂不批量重写。
    rejected = {"Levemir": "来得时", "Kymriah": "可瑞达"}
    changes = []
    for row in store.rows["segments"]:
        if row["axis"] != "product" or not row["source"].startswith("SEC "):
            continue
        member = row["member"]
        if row["name_en"].casefold() != member.casefold():
            continue
        if member not in segment_names.CN_BRANDS and rejected.get(member) != row["name_zh"]:
            continue
        zh = segment_names.public_zh(row)
        if zh != row["name_zh"]:
            changes.append(dict(row, name_zh=zh))
    return changes


def main(argv=None):
    parser = argparse.ArgumentParser(description="复核 SEC 所得税、已发现问题的产品译名或流动资产")
    parser.add_argument("--company", required=True)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--facts", help="SEC companyfacts 文件，复核所得税")
    mode.add_argument("--product-names", action="store_true", help="只复核 SEC 产品译名")
    mode.add_argument("--current-assets", action="store_true", help="复核原表有价证券与正文取整的合计")
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args(argv)
    ctx = Context(run.ROOT, run.load_cfg(run.ROOT), mode="check")
    companies = {c["id"]: c for c in registry.load(ctx.root)["companies"]}
    try:
        co = companies[args.company]
        if args.product_names:
            changes = product_names(co, ctx)
        elif args.current_assets:
            if co["source"] != "sec" or ctx.load_state(co["id"]).get("form_type") != "10-K":
                raise ValueError("需要 SEC 10-K/10-Q 发行人")
            store = UnifiedStore(ctx.data_dir(co["id"]))
            if store.problems() or sec.check_segments(store.rows["segments"], store.rows["income"]):
                raise ValueError("原始数据未通过检查")
            changes = sec.current_asset_changes(store.rows["balance"], ctx.load_state(co["id"])["cik"],
                                                ctx.load_state(co["id"], "sec_current_assets.json"))
        else:
            with open(args.facts, encoding="utf-8") as f:
                changes = proposals(co, ctx, json.load(f))
    except (KeyError, ValueError, OSError) as e:
        parser.error(str(e))
    for r in changes:
        if args.current_assets:
            print("%s 短期投资 %s，现金及短期投资 %s，%s" % (
                r["period_end"], r["short_term_investments"], r["cash_and_sti"], r["source"]))
            continue
        if args.product_names:
            print("%s%s %s → %s" % (r["fiscal_year"], r["fiscal_period"], r["name_en"], r["name_zh"] or "保留原文"))
            continue
        print("%s%s 所得税 %s，税后单列项目 %s，%s" % (
            r["fiscal_year"], r["fiscal_period"], r["income_tax"], r["after_tax_items"], r["source"]))
    if changes and args.apply:
        result = Result(co["id"])
        result.rows["segments" if args.product_names else "balance" if args.current_assets else "income"] = changes
        run.apply(co, result, ctx)
        if not result.ok:
            parser.error(str(result.errors))
    print("%s %d 行" % ("已更新" if args.apply else "可更新", len(changes)))


if __name__ == "__main__":
    main()
