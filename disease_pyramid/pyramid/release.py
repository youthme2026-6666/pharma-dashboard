"""发布：门槛判断、版本快照、差异、下游契约、导出。"""
import json, os, glob, datetime, gzip
from collections import Counter
from .schema import ORDER, KINDS
from .store import key_of, read_json, write_json
from . import checks as C, layout as LY, edges as ED


def load_contracts(db, names=None):
    out = {}
    for p in sorted(glob.glob(os.path.join(db.cfg_dir, 'contracts', '*.json'))):
        c = read_json(p)
        if names is None or c['name'] in names:
            out[c['name']] = c
    return out


def snapshot(db):
    return {k: db.recs[k] for k in ORDER}


def releases_dir(db):
    return os.path.join(db.root, 'releases')


def read_snap(path):
    """快照存成 snapshot.json.gz（体积约 1/8）；也兼容未压缩的 snapshot.json。"""
    if path.endswith('.gz'):
        with gzip.open(path, 'rt', encoding='utf-8') as f:
            return json.load(f)
    return read_json(path)


def snap_path(rd):
    for n in ('snapshot.json.gz', 'snapshot.json'):
        p = os.path.join(rd, n)
        if os.path.exists(p):
            return p
    return None


def latest_release(db):
    vs = []
    for p in glob.glob(os.path.join(releases_dir(db), '*', 'snapshot.json*')):
        v = os.path.basename(os.path.dirname(p))
        try:
            vs.append((tuple(int(x) for x in v.split('.')), v, p))
        except ValueError:
            pass
    return max(vs)[1:] if vs else (None, None)


def diff(db, snap):
    """与快照比较：每类实体新增 / 删除 / 修改（列出改动的字段）。"""
    out = {}
    for k in ORDER:
        old = {key_of(k, r): r for r in snap.get(k, [])}
        new = db.idx[k]
        add = sorted(set(new) - set(old)); rem = sorted(set(old) - set(new))
        chg = []
        for key in sorted(set(new) & set(old)):
            a, b = old[key], new[key]
            if a != b:
                chg.append((key, sorted(f for f in set(a) | set(b) if a.get(f) != b.get(f))))
        if add or rem or chg:
            out[k] = dict(added=add, removed=rem, changed=chg)
    return out


def edge_diff(old_edges, new_edges):
    o = {tuple(e[:5]) for e in old_edges}; n = {tuple(e[:5]) for e in new_edges}
    return sorted(n - o), sorted(o - n)


def gate(db, target, ack_removals=False, reset_baseline=False):
    """返回 (是否通过, 报告文字列表, 问题列表, 布局结果, 差异)。"""
    G = read_json(os.path.join(db.cfg_dir, 'gates.json'))
    T = G['targets'][target]
    res = LY.compute(db)
    contracts = load_contracts(db, T.get('contracts') or [])
    issues, g = C.run(db, res, contracts)
    lines, ok = [], True
    by, lv = C.summarize(issues)
    lines.append(f'目标：{T["title"]}')
    lines.append(f'问题：error {lv.get("error", 0)} · warn {lv.get("warn", 0)} · info {lv.get("info", 0)}')
    blocking = [i for i in issues if i.level in T['block']]
    if blocking:
        ok = False
        lines.append(f'✗ 有 {len(blocking)} 个 {"/".join(T["block"])} 级问题（必须修）：')
        lines += ['   ' + str(i) for i in blocking[:40]]
    # 历史欠账不许变多
    if T.get('ratchet'):
        bp = os.path.join(db.cfg_dir, 'baseline.json')
        base = read_json(bp) if os.path.exists(bp) else None
        worse = [] if base is None else [(c, by.get(c, 0), base.get(c, 0)) for c in G['ratchetCodes'] if by.get(c, 0) > base.get(c, 0)]
        if reset_baseline:
            lines.append('· 欠账基线将按本次数量重置（--reset-baseline）')
        elif base is None:
            if latest_release(db)[0]:
                ok = False
                lines.append('✗ config/baseline.json 不见了。用 --reset-baseline "理由" 按当前数量重建')
            else:
                lines.append('· 第一次发布：按本次数量建立欠账基线')
        elif worse:
            ok = False
            lines.append('✗ 欠账变多了（与 config/baseline.json 比）：' + '；'.join(f'{c} {n}>{b}（{C.CODES[c][1]}）' for c, n, b in worse))
        else:
            lines.append('✓ 欠账没有变多')
    # 新增实体按新标准
    ver, snap_path = latest_release(db)
    d = {}
    if snap_path:
        snap = read_snap(snap_path)
        d = diff(db, snap)
        al = db.aliases.get('ids', {})
        renamed_to = {(k, al[k][key]) for k, v in d.items() for key in v['removed'] if key in al.get(k, {})}
        if T.get('newStrict'):
            NS = G['newStrict']
            # 改名得到的新 id 不算“新增”（内容是原来的），按欠账算
            added = {(k, key) for k, v in d.items() for key in v['added']} - renamed_to
            bad = [i for i in issues if (i.kind, i.key) in added and i.code in NS['forbid']]
            for k, key in added:
                if k == 'disease':
                    nchk = sum(C.disease_checks(db, g, db.get('disease', key)))
                    if nchk < NS['diseaseMinChecks']:
                        bad.append(C.Issue('C030', 'disease', key, f'新增深度疾病只有 {nchk}/6，至少 {NS["diseaseMinChecks"]}/6'))
            if bad:
                ok = False
                lines.append(f'✗ 本次新增的实体没达到新标准（相对 {ver}）：')
                lines += ['   ' + str(i) for i in bad[:40]]
            else:
                lines.append(f'✓ 新增实体达到新标准（相对 {ver}）')
        removed = [(k, key) for k, v in d.items() for key in v['removed']]
        promoted = [(k, key) for k, key in removed if k == 'catalog' and key in db.idx['disease']]
        redirected = [(k, key) for k, key in removed if key in al.get(k, {})]
        if promoted:
            lines.append('· 升级为深度疾病（不算删除）：' + '、'.join(x for _, x in promoted))
        if redirected:
            lines.append('· 改名或合并（留了别名，旧链接与下游仍可用）：' + '、'.join(f'{k}:{x}→{al[k][x]}' for k, x in redirected[:20]))
        removed = [x for x in removed if x not in promoted and x not in redirected]
        if removed and T.get('ackRemovals') and not ack_removals:
            ok = False
            lines.append(f'✗ 删除了 {len(removed)} 个实体，需要确认：加 --ack-removals 重新运行。' + '、'.join(f'{k}:{x}' for k, x in removed[:20]))
    else:
        lines.append('（还没有发布记录：这是第一次发布）')
    if T.get('requirePillar'):
        miss = [i for i in issues if i.code == 'C051']
        if miss:
            ok = False
            lines.append(f'✗ {len(miss)} 个节点缺 pillar，导出到统一空间时无处可放：' + '、'.join(i.key for i in miss[:20]))
    return ok, lines, issues, res, d


def write_release(db, version, target, lines, issues, res, d, note=''):
    rd = os.path.join(releases_dir(db), version)
    if snap_path(rd):
        raise SystemExit(f'版本 {version} 已存在；换一个版本号')
    os.makedirs(rd, exist_ok=True)
    with gzip.GzipFile(os.path.join(rd, 'snapshot.json.gz'), 'wb', mtime=0) as f:
        f.write(json.dumps(snapshot(db), ensure_ascii=False, separators=(',', ':')).encode('utf-8'))
    write_json(os.path.join(rd, 'edges.json'), ED.derive(db))
    by, lv = C.summarize(issues)
    now = datetime.date.today().isoformat()
    rep = [f'# 发布 {version}', '', f'- 日期：{now}', f'- 目标：{target}', f'- 说明：{note or "—"}', '', '## 门槛', ''] + [f'    {x}' for x in lines]
    rep += ['', '## 问题统计', ''] + [f'- {c} {C.CODES[c][1]}：{n}' for c, n in sorted(by.items())]
    rep += ['', '## 与上一版的差异', '']
    if not d:
        rep.append('（第一次发布或无变化）')
    for k, v in d.items():
        rep.append(f'- {KINDS[k]["label"]}：新增 {len(v["added"])} · 删除 {len(v["removed"])} · 修改 {len(v["changed"])}')
        for key in v['added'][:30]:
            rep.append(f'    + {key}')
        for key in v['removed'][:30]:
            rep.append(f'    − {key}')
        for key, fs in v['changed'][:30]:
            rep.append(f'    ~ {key}（{", ".join(fs)}）')
    with open(os.path.join(rd, 'report.md'), 'w', encoding='utf-8') as f:
        f.write('\n'.join(rep) + '\n')
    # CHANGELOG
    cl = os.path.join(db.root, 'CHANGELOG.md')
    head = f'## {version} · {now} · {target}\n\n{note or ""}\n\n' + '\n'.join(
        f'- {KINDS[k]["label"]}：+{len(v["added"])} −{len(v["removed"])} ~{len(v["changed"])}' for k, v in d.items()) + '\n\n'
    old = open(cl, encoding='utf-8').read() if os.path.exists(cl) else '# 更新记录\n\n'
    parts = old.split('\n', 2)
    with open(cl, 'w', encoding='utf-8') as f:
        f.write(parts[0] + '\n\n' + head + (parts[2] if len(parts) > 2 else ''))
    return rd


def update_baseline(db, issues):
    G = read_json(os.path.join(db.cfg_dir, 'gates.json'))
    by, _ = C.summarize(issues)
    write_json(os.path.join(db.cfg_dir, 'baseline.json'), {c: by.get(c, 0) for c in G['ratchetCodes']})


def export_feed(db, path):
    """导出成原 window.PHARMA 的形状，统一空间（v7 build_data.py 读 PHARMA.json）可以直接吃。"""
    t = db.taxonomy
    feed = {
        'stages': t['stages'], 'mods': t['mods'], 'domains': t['domains'], 'subs': t['subs'], 'areas': t['areas'],
        'gaps': t['gaps'], 'tclasses': t['tclasses'], 'regions': t['regions'], 'corpus': db.meta.get('corpus'),
        'diseases': db.recs['disease'], 'groups': db.recs['group'], 'catalog': db.recs['catalog'],
        'subtypes': db.recs['subtype'], 'targets': db.recs['target'], 'drugs': db.recs['drug'], 'companies': db.recs['company'],
        'indications': db.recs['indication'], 'settings': t['settings'], 'regstatus': t['regstatus'],
        'nodes': db.recs['node'], 'journeys': db.recs['journey'], 'studies': db.recs['study'],
        'techPillars': t.get('pillars', []), 'techSubdirs': t.get('subdirs', []), 'synergyLinks': db.recs['synergy'],
        'track': {'phases': t['phases'], 'verified': db.meta.get('trackVerified'), 'window': db.meta.get('trackWindow')},
        'aliases': db.aliases.get('ids', {}), 'feedVersion': db.meta.get('dataVersion'),
    }
    write_json(path, feed)
    return path
