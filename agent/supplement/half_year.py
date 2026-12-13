"""HUTCHMED disaggregated revenue, SEC 6-K note on revenues (US$ thousands)."""
import csv
from decimal import Decimal
from pathlib import Path


def hutchmed(directory, native):
    path = Path(directory) / 'income.csv'
    if not path.is_file():
        return []
    with path.open(encoding='utf8', newline='') as f:
        income = {(r['fiscal_year'], r['fiscal_period']): r for r in csv.DictReader(f)}
    annual = {(r['fiscal_year'], r['member']): r for r in native
              if r.get('axis') == 'product' and r.get('fiscal_period') == 'FY' and
              r.get('currency') == 'USD' and r.get('unit') == 'millions'}
    latest = {m: annual[y, m] for y, m in sorted(annual)}
    taken = {(r['fiscal_year'], r['fiscal_period']) for r in native if r.get('axis') == 'product'}
    with (Path(__file__).parent / 'hutchmed/reports.csv').open(encoding='utf8', newline='') as f:
        reports = list(csv.DictReader(f))
    rows = []
    for report in reports:
        year, url = report.pop('year'), report.pop('source')
        total = Decimal(report.pop('total')) / 1000
        first = {m: Decimal(n) / 1000 for m, n in report.items() if n}
        if sum(first.values()) != total:
            raise ValueError('和黄医药上半年原表合计不符 ' + year)
        if (year, 'H1') in taken or (year, 'H1') not in income:
            continue
        for fp in ('H1', 'H2'):
            stmt = income.get((year, fp))
            if not stmt or (year, fp) in taken or stmt['currency'] != 'USD' or stmt['unit'] != 'millions':
                continue
            if fp == 'H1':
                values = first
            else:
                fy = {m: Decimal(r['value']) for (y, m), r in annual.items() if y == year}
                if not fy or not first.keys() <= fy.keys():
                    continue
                values = {m: n - first.get(m, 0) for m, n in fy.items()}
            if sum(values.values()) != Decimal(stmt['revenue']):
                raise ValueError('和黄医药收入分类与主表不符 ' + year + fp)
            for m, value in values.items():
                template = annual.get((year, m), latest[m])
                rows.append(dict(template, fiscal_year=year, fiscal_period=fp, period_end=stmt['period_end'],
                                 months='6', basis='reported' if fp == 'H1' else 'derived', value=str(value),
                                 source=url if fp == 'H1' else template['source'] + ' − ' + url))
    return rows


_CN_LABELS = {
    'H1Antitumor': ('抗肿瘤', 'Antitumor products'),
    'H1Pain': ('镇痛麻醉', 'Analgesia and anesthesia products'),
    'H1Contrast': ('造影剂', 'Contrast media'),
    'H1Other': ('其他类别', 'Other product categories'),
    'SalesOfMedicalImagingDiagnosticAndRadiotherapyEquipment': ('影像诊断及放疗设备', 'Medical imaging and radiotherapy equipment'),
    'MaintenanceServices': ('维修服务', 'Maintenance services'),
    'Software': ('软件', 'Software'),
    'OtherNotItemized': ('其他业务', 'Other business'),
    'GoodsSales': ('销售商品', 'Sale of goods'),
    'License': ('许可收入', 'Licensing revenue'),
    'OtherServices': ('其他收入', 'Other income from contracts'),
    'Domestic': ('境内', 'Domestic'),
    'Overseas': ('境外', 'Overseas'),
    'InnovativeOncology': ('抗肿瘤创新药', 'Innovative oncology drugs'),
    'InnovativeNonOncology': ('非肿瘤创新药', 'Other innovative drugs'),
    'ExcludingInnovativeSales': ('营收减上述创新药销售（差额）', 'Revenue less reported innovative drug sales'),
}


def cn_disclosures(directory, native):
    """原表以元列示。联影的全年、半年都取同一合并附注，避免主营与全口径混用。"""
    root = Path(directory)
    folder = Path(__file__).parent / root.name
    if not (root / 'income.csv').exists():
        return []
    with (root / 'income.csv').open(encoding='utf8') as f:
        income = {r['fiscal_year'] + r['fiscal_period']: r for r in csv.DictReader(f)}
    taken = {(r['fiscal_year'] + r['fiscal_period'], r['axis']) for r in native}
    rows = []

    def add(period, axis, amounts, source, derived=False):
        statement = income.get(period)
        if (period, axis) in taken or not statement:
            return
        if (statement['currency'] != 'CNY' or statement['unit'] != 'millions' or
                abs(sum(amounts.values()) - Decimal(statement['revenue'])) > Decimal('0.000003')):
            raise ValueError(f'{root.name} {period} {axis} 与收入表不符')
        for key, value in amounts.items():
            zh, en = _CN_LABELS[key]
            rows.append(dict(fiscal_year=period[:4], fiscal_period=period[4:], period_end=statement['period_end'],
                             months=statement['months'], axis=axis, member=key, name_zh=zh, name_en=en,
                             group='', currency='CNY', unit='millions', value=format(round(value, 6), 'f'),
                             basis='derived' if derived or key=='ExcludingInnovativeSales' else 'reported', source=source))

    def read(name):
        with (folder / name).open(encoding='utf8') as f:
            return list(csv.DictReader(f))

    def unpack(record):
        url = record.pop('source') + '#page=' + record.pop('page')
        year, total = record.pop('year'), record.pop('total', None)
        geo = {k: Decimal(n) / 1000000 for k in ('Domestic','Overseas') if (n := record.pop(k))}
        values = {k: Decimal(v) / 1000000 for k, v in record.items() if v}
        if (geo and sum(values.values()) != sum(geo.values())) or (total and sum(values.values()) != Decimal(total) / 1000000):
            raise ValueError(f'{root.name} {year} 合并营业收入附注不平')
        return year, url, dict(product=values, **({'geography': geo} if geo else {}))

    annual = {}
    if (folder / 'annual.csv').exists():
        for year, url, amounts in map(unpack, read('annual.csv')):
            annual[year] = url, amounts
    for year, url, first in map(unpack, read('reports.csv')):
        for axis, amounts in first.items():
            add(year + 'H1', axis, amounts, url)
            if year in annual and (year + 'H1', axis) not in taken:
                fy_url, fy = annual[year]
                second = {k: n - amounts[k] for k, n in fy[axis].items()}
                add(year + 'H2', axis, second, fy_url + ' − ' + url, True)
    if root.name == 'hengrui':
        # 经营评述以亿元披露，输入文件为累计百万元，不能与半年报的商品销售重复相加。
        ytd = {r['period']: r for r in read('innovation.csv')}
        for period, data in ytd.items():
            if period not in income:
                continue
            prev = ytd[period[:5] + str(int(period[5])-1)] if period[5] != '1' else None
            pieces = {k: Decimal(data[k]) - (Decimal(prev[k]) if prev else 0)
                      for k in ('InnovativeOncology', 'InnovativeNonOncology')}
            pieces['ExcludingInnovativeSales'] = Decimal(income[period]['revenue']) - sum(pieces.values())
            if min(pieces.values()) < 0:
                raise ValueError('恒瑞创新药累计值和总营收不符 ' + period)
            src = data['source'] + (' − ' + prev['source'] if prev else '')
            add(period, 'product', pieces, src, bool(prev))
    return rows
