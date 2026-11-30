"""读写 data/。所有写入都经过这里，保证格式稳定（字段顺序、缩进、换行），diff 只显示真实改动。"""
import json, os, re
from .schema import KINDS, ORDER, TAX_KEY

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, 'data')
CONFIG = os.path.join(ROOT, 'config')


def read_json(path):
    with open(path, encoding='utf-8') as f:
        return json.load(f)


def write_json(path, obj):
    tmp = path + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(obj, f, ensure_ascii=False, indent=1)
        f.write('\n')
    os.replace(tmp, path)


def key_of(kind, rec):
    k = KINDS[kind]['key']
    if isinstance(k, tuple):
        return '|'.join(str(rec.get(x)) for x in k)
    return rec.get(k)


def ordered(kind, rec):
    """字段按 schema 顺序排，schema 之外的字段保持原顺序放在后面。"""
    spec = KINDS[kind]['fields']
    out = {k: rec[k] for k in spec if k in rec}
    for k, v in rec.items():
        if k not in out:
            out[k] = v
    return out


class DB:
    def __init__(self, root=None):
        self.root = root or ROOT
        self.data_dir = os.path.join(self.root, 'data')
        self.cfg_dir = os.path.join(self.root, 'config')
        self.recs = {}
        for kind in ORDER:
            path = os.path.join(self.data_dir, KINDS[kind]['file'])
            # 新加的实体类型第一次用时还没有文件：当作空列表，第一次写入时生成
            self.recs[kind] = read_json(path) if os.path.exists(path) else []
        self.taxonomy = read_json(os.path.join(self.data_dir, 'taxonomy.json'))
        self.meta = read_json(os.path.join(self.data_dir, 'meta.json'))
        self.aliases = read_json(os.path.join(self.data_dir, 'aliases.json'))
        self.layout_cfg = read_json(os.path.join(self.cfg_dir, 'layout.json'))
        self.reindex()

    # ---------- indexes
    def reindex(self):
        self.idx = {k: {key_of(k, r): r for r in self.recs[k]} for k in ORDER}

    def get(self, kind, key):
        return self.idx[kind].get(key)

    def find(self, key, kinds=None):
        """按 id 找实体；kinds 不给时在所有实体里找。返回 [(kind, rec)]。"""
        out = []
        for k in (kinds or ORDER):
            r = self.idx[k].get(key)
            if r is not None:
                out.append((k, r))
        return out

    def enum(self, name):
        coll, field = TAX_KEY[name]
        v = self.taxonomy[coll]
        return set(v.keys()) if field is None else {x[field] for x in v}

    def stage_index(self):
        return {s['id']: i for i, s in enumerate(self.taxonomy['stages'])}

    # ---------- writes
    def save(self, kinds=None):
        for kind in (kinds or ORDER):
            write_json(os.path.join(self.data_dir, KINDS[kind]['file']), [ordered(kind, r) for r in self.recs[kind]])
        write_json(os.path.join(self.data_dir, 'aliases.json'), self.aliases)
        self.reindex()

    def add(self, kind, rec):
        key = key_of(kind, rec)
        if key in self.idx[kind]:
            raise ValueError(f'{kind}:{key} 已存在')
        self.recs[kind].append(rec)
        self.idx[kind][key] = rec

    def remove(self, kind, key):
        rec = self.idx[kind].pop(key)
        self.recs[kind].remove(rec)
        return rec


def parse_ref(s):
    """'drug:osimertinib' -> ('drug', 'osimertinib')；'subtype:nsclc:egfr' 的 key 含冒号，只切第一个。"""
    if ':' not in s:
        raise ValueError(f'请写成 <类型>:<id>，例如 drug:osimertinib（类型：{", ".join(ORDER)}）')
    kind, key = s.split(':', 1)
    if kind not in KINDS:
        raise ValueError(f'未知类型 {kind}；可选：{", ".join(ORDER)}')
    return kind, key


def valid_id(s):
    from .schema import ID_RE
    return bool(re.match(ID_RE, str(s or '')))
