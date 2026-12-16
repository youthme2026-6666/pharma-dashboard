"""One read-only product series for charts, downloads, search and company indexing.

Supplementary quarter tables can be narrower than company revenue. Keep them
out of the balanced statement store. Never stack two sources for a period.
"""
from functools import lru_cache
from pathlib import Path

from agent.supplement import brand_lines, products, workbooks


_SAME_AS_NATIVE = {'arwr': ('Product',)}


@lru_cache(None)
def supplement(cid):
    if cid in ('sny', 'nvo'):
        return workbooks.load(cid)
    if cid == 'gsk':
        from agent.supplement.gsk_data import load
        return load()
    return products.quarterly_products(cid), products.quarterly_totals(cid), products.quarterly_regions(cid)


def merge_segments(directory, native, annotate_rows=True):
    """统一格式的收入构成，加上公司的补充表（不进统一格式文件）。默认按 agent/core/revenue_items.py 重新写每行的
    kind、scheme：补充表的行也要有，而且口径要和原生行一起算。"""
    rows = _merge(directory, native)
    if annotate_rows:
        from agent.core.revenue_items import annotate
        annotate(Path(directory).name, rows, str(Path(directory).resolve().parent.parent / "state"), labels=True)
    return rows


def _merge(directory, native):
    cid = Path(directory).name
    return brand_lines.apply(cid, _with_supplement(cid, directory, native))


def _with_supplement(cid, directory, native):
    if cid in ('hengrui', 'unitedimaging'):
        from agent.supplement.half_year import cn_disclosures
        rows = list(native)
        return rows + cn_disclosures(directory, rows)
    if cid == 'hutchmed':
        from agent.supplement.half_year import hutchmed
        rows = list(native)
        return rows + hutchmed(directory, rows)
    extra, _, _ = supplement(cid)
    if not extra:
        return list(native)
    rows = list(native)  # public_en corrects reviewed labels while retaining the original filing member IDs.
    taken = {(r['fiscal_year'], r['fiscal_period']) for r in rows if r.get('axis') == 'product'}
    # Only supplement this issuer's actual reporting currency.
    if not any(r.get('currency') == extra[0]['currency'] for r in rows):
        return rows
    rows.extend(dict(r) for r in extra if (r['fiscal_year'], r['fiscal_period']) not in taken)
    # 补充表核对过的品牌名也用于同一成员的原生行（只限下面登记的成员，依据见各自补充表的 README）：
    # Arrowhead 10-K 的 “Product revenue, net” 就是补充表里的 REDEMPLO（公司唯一已批准产品），同一成员只留一个名字
    names = {r['member']: (r['name_en'], r.get('name_zh', '')) for r in extra if r['member'] in _SAME_AS_NATIVE.get(cid, ())}
    for r in rows:
        if r.get('axis') == 'product' and r.get('member') in names:
            r['name_en'], r['name_zh'] = names[r['member']]
    return rows


def attach_quarters(cid, segments, names, chart):
    extra, totals, regions = supplement(cid)
    if not extra:
        return {}
    source_keys = {(r['fiscal_year'] + r['fiscal_period'], r['member'], r['source']) for r in extra}
    lookup = {}
    sources = {}
    for r in segments:
        p, key = r['fiscal_year'] + r['fiscal_period'], r['member']
        if (p, key, r['source']) in source_keys:
            lookup[p, names[key]] = key
            sources.setdefault(p, r['source'])
    for row in chart:
        p = row['quarter']
        key = lookup.get((p, row['product']))
        if key:
            if p in totals:
                row['revenue'] = totals[p]
            if (p, key) in regions:
                row['us'], row['intl'] = regions[p, key]
    return sources
