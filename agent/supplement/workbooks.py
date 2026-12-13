"""Investor relations workbook extracts, from the three-month column only.

See reports.csv for the original workbook, SHA-256, sheet and sales totals.
row is 1-based. Amounts are in millions. Sanofi uses C (world) and G (US).
Novo uses D (world) and J/F/E (US in 2021–22/2023–24/2025). In 2026
use the reported IFRS reconciliation column C, never the adjusted US column.
"""
import csv
from pathlib import Path


def _read(cid, name):
    with (Path(__file__).parent / cid / (name + '.csv')).open(encoding='utf8', newline='') as f:
        return list(csv.DictReader(f))


def _unique(rows, key):
    out = {r[key]: r for r in rows}
    if len(out) != len(rows):
        raise ValueError("重复的季度或成员 " + key)
    return out


def load(cid):
    currency = {"sny": "EUR", "nvo": "DKK"}[cid]
    reports = _unique(_read(cid, 'reports'), 'period')
    members = _unique(_read(cid, 'members'), 'member')
    totals = {p: int(r['revenue']) for p, r in reports.items()}
    sums = {p: [0, 0] for p in reports}
    rows, regions, seen = [], {}, set()
    for r in _read(cid, 'sales'):
        p, key = r['period'], r['member']
        if (p, key) in seen or p[4:] not in ('Q1', 'Q2', 'Q3', 'Q4'):
            raise ValueError(f'{cid} {p} {key} 非唯一季度行')
        seen.add((p, key))
        report = reports[p]
        world = int(r['world'])
        sums[p][0] += world
        if r['us']:
            us = int(r['us'])
            regions[p, key] = (us, world - us)
            sums[p][1] += us
        rows.append(dict(fiscal_year=p[:4], fiscal_period=p[4:],
                         period_end=p[:4] + '-' + ('03-31', '06-30', '09-30', '12-31')[int(p[-1]) - 1],
                         months='3', axis='product', **members[key], name_zh='', value=str(world),
                         currency=currency, unit='millions', basis=r['basis'], source=report['source']))
    for p, report in reports.items():
        # Individually rounded Sanofi items differ by at most €2m from published totals.
        for value, col in zip(sums[p], ('sales', 'us')):
            if abs(value - int(report[col] or 0)) > (2 if cid == 'sny' else 0):
                raise ValueError(f'{cid} {p} {col} 销售额与季度原表不符')
    return rows, totals, regions
