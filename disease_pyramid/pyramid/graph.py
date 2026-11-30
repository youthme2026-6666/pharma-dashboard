"""引用图：从数据字段推出“谁连着谁”，供检查、影响分析、删除与改名使用。"""
from collections import defaultdict
from .schema import KINDS, LINKS, ORDER
from .store import key_of


class Ref:
    __slots__ = ('link', 'src_kind', 'src_key', 'value', 'tgt_kind', 'container', 'slot', 'item')

    def __init__(self, link, src_kind, src_key, value, tgt_kind, container, slot, item):
        self.link, self.src_kind, self.src_key, self.value = link, src_kind, src_key, value
        self.tgt_kind, self.container, self.slot, self.item = tgt_kind, container, slot, item

    def where(self):
        return f"{self.src_kind}:{self.src_key} · {self.link['path']}"


def walk(rec, path):
    """按路径逐项取引用值，返回 (容器, 位置, 值, 所在列表项)。值为 None 的单值字段也会返回。"""
    segs = path.split('.')

    def go(obj, i, item):
        if not isinstance(obj, dict):
            return
        seg = segs[i]
        is_list = seg.endswith('[]')
        name = seg[:-2] if is_list else seg
        v = obj.get(name)
        last = i == len(segs) - 1
        if is_list:
            if not isinstance(v, list):
                return
            for j, el in enumerate(v):
                if last:
                    yield (v, j, el, item)
                else:
                    yield from go(el, i + 1, el if isinstance(el, dict) else item)
        else:
            if last:
                yield (obj, name, v, item)
            else:
                yield from go(v, i + 1, item)
    yield from go(rec, 0, rec)


def target_kinds(link, item):
    if link['id'] == 'L22':  # 路线步骤：k=g 是靶点，其余是节点
        return ['target'] if (item or {}).get('k') == 'g' else ['node']
    return link['to'].split('|')


class Graph:
    def __init__(self, db):
        self.db = db
        self.refs = []
        self.inbound = defaultdict(list)   # (kind, key) -> [Ref]
        self.outbound = defaultdict(list)  # (kind, key) -> [Ref]
        for link in LINKS:
            kind = link['kind']
            for rec in db.recs[kind]:
                sk = key_of(kind, rec)
                for container, slot, value, item in walk(rec, link['path']):
                    if value is None or value == '':
                        continue
                    tk = None
                    for cand in target_kinds(link, item):
                        if value in db.idx[cand]:
                            tk = cand
                            break
                    r = Ref(link, kind, sk, value, tk, container, slot, item)
                    self.refs.append(r)
                    self.outbound[(kind, sk)].append(r)
                    if tk:
                        self.inbound[(tk, value)].append(r)

    def dangling(self):
        return [r for r in self.refs if r.tgt_kind is None]

    def count(self, kind, key, link_id):
        return sum(1 for r in self.outbound[(kind, key)] if r.link['id'] == link_id and r.tgt_kind)

    def neighbors(self, kind, key):
        out = [(r.link, r.tgt_kind, r.value) for r in self.outbound[(kind, key)]]
        inn = [(r.link, r.src_kind, r.src_key) for r in self.inbound[(kind, key)]]
        return out, inn


# ------------------------------------------------------------------ 删除与改名
def delete_plan(db, g, kind, key):
    """删除前的计划：哪些引用会阻止删除，哪些会被自动移除，哪些记录会被连带删除。"""
    block, detach, cascade = [], [], []
    for r in g.inbound[(kind, key)]:
        rule = r.link['on_del']
        (block if rule == 'block' else cascade if rule == 'cascade' else detach).append(r)
    return block, detach, cascade


def apply_detach(refs):
    """从引用方移除这些引用（列表里删掉这一项；单值字段置为 None）。倒序处理同一列表，避免下标错位。"""
    lists = defaultdict(list)
    for r in refs:
        if isinstance(r.container, list):
            lists[id(r.container)].append(r)
        else:
            r.container[r.slot] = None
    for rs in lists.values():
        cont = rs[0].container
        for r in sorted(rs, key=lambda x: -x.slot):
            del cont[r.slot]


def rename_refs(g, kind, old, new):
    n = 0
    for r in g.inbound[(kind, old)]:
        r.container[r.slot] = new
        n += 1
    return n
