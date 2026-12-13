"""重放 A 股、港股及 SEC 6-K 的存档报表，只补同一报告原行中缺失的数值。

python3 -m agent.adapters.cn_backfill --all
python3 -m agent.adapters.cn_backfill --company kelunbio --company nvo --apply

默认仅预览。无网络请求，不调用模型，不修改 state。收入构成另有来源，
尤其是外国发行人的 20-F 拆分，不能用 6-K 重放结果覆盖。
"""
import argparse
import os
import sys

from . import cn_pdf, cninfo, hkex, sec_release
from .base import Context, Result
from ..core import registry, run, schema
from ..core.store import UnifiedStore
from ..pipeline.datasets import fmt


def proposals(co, ctx, records):
    cid = co["id"]
    source = {"cninfo": cninfo, "hkex": hkex, "sec": sec_release}.get(co["source"])
    if not source or not any(r.get("status") == "ok" for r in records.values()):
        raise ValueError("没有适用的已核对报告")
    res = Result(cid)
    cn_pdf.recheck_records(co, ctx, records, res)
    cn_pdf.finish(co, ctx, records, res, [], source)
    if not res.ok:
        raise ValueError("报告复核失败，" + str(res.errors[:3]))
    store = UnifiedStore(ctx.data_dir(cid))
    errors = store.problems()
    if errors:
        raise ValueError("历史数据核对失败，" + "；".join(errors[:3]))
    changes, details = Result(cid), []
    for name in ("income", "balance", "cashflow"):
        rows = res.rows[name]
        keys = schema.KEYS[name]
        old = {tuple(r[k] for k in keys): r for r in store.rows[name]}
        if schema.problems(name, rows) or set(old) != {tuple(str(r[k]) for k in keys) for r in rows}:
            raise ValueError("%s 重放后核对失败或期间有变化" % name)
        for row in rows:
            key = tuple(str(row[k]) for k in keys)
            fields = []
            for f in schema.FILES[name]:
                a, b = old[key].get(f, ""), fmt(row.get(f))
                if a == b:
                    continue
                if a or f not in schema.NUMERIC or f == "months":
                    raise ValueError("%s %s %s 与历史记录不一致，拒绝补录" % (name, key, f))
                fields.append("%s=%s" % (f, b))
            if fields:
                changes.rows.setdefault(name, []).append(row)
                details.append("%s %s %s %s %s" % (cid, name, " ".join(key), " ".join(fields), row["source"]))
    for name, rows in changes.rows.items():
        store.upsert(name, rows)
    if store.problems() or cn_pdf.compare_rows(res.rows, store.rows):
        raise ValueError("补录后报表与存档不一致")
    # 统一流程保存时会序列化全部表，拒绝因列顺序或换行不同而意外重写其他表。
    for name in set(schema.FILES) - changes.rows.keys():
        with open(os.path.join(store.dir, name + ".csv"), encoding="utf-8", newline="") as f:
            if f.read() != store.dump(name):
                raise ValueError("%s 原文件格式与统一格式不同，拒绝重写" % name)
    return changes, details


def main(argv=None, root=None):
    ap = argparse.ArgumentParser(description="离线复核存档财报并补齐空白数字，默认仅预览")
    group = ap.add_mutually_exclusive_group(required=True)
    group.add_argument("--company", action="append", help="公司编号，可多次指定")
    group.add_argument("--all", action="store_true", help="有存档的全部公司")
    ap.add_argument("--apply", action="store_true", help="通过统一流程写回核对通过的公司")
    args = ap.parse_args(argv)
    root = root or run.ROOT
    ctx = Context(root, run.load_cfg(root), mode="backtest")
    reg = registry.load(root)
    companies = {c["id"]: c for c in reg["companies"]}
    if registry.problems(reg) or set(args.company or []) - companies.keys():
        ap.error("公司清单或编号有误")
    count = failed = changed = 0
    for cid in dict.fromkeys(args.company or companies):
        try:
            records = cn_pdf.load_records(ctx, cid)
            if not records and args.all:
                continue
            co = companies[cid]
            result, details = proposals(co, ctx, records)
            count += 1
            if details:
                if args.apply:
                    run.apply(co, result, ctx)
                    if not result.ok:
                        raise ValueError(str(result.errors))
                print("\n".join(details))
                changed += 1
        except (KeyError, ValueError, OSError, TypeError, IndexError) as e:
            failed += 1
            print("%s 未通过，%s" % (cid, e), file=sys.stderr)
    print("核对 %d 家，%s %d 家，失败 %d 家" % (count, "已补录" if args.apply else "可补录", changed, failed))
    return int(bool(failed))


if __name__ == "__main__":
    sys.exit(main())
