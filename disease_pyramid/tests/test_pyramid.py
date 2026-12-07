"""维护工具的自测。运行：python3 -m unittest discover -s tests -v （在包根目录）

所有会改数据的测试都在临时副本上跑，不会动到 data/。
"""
import contextlib, io, json, os, shutil, sys, tempfile, unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import pyr  # noqa: E402
from pyramid.store import DB  # noqa: E402
from pyramid.schema import LINKS, ORDER, KINDS  # noqa: E402
from pyramid.graph import walk  # noqa: E402
from pyramid import checks as C, layout as LY, edges as ED, build as BD, docsgen  # noqa: E402


def run(root, *args):
    """跑一条 pyr.py 命令，返回 (退出码, 输出)。"""
    out = io.StringIO()
    code = 0
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
        try:
            code = pyr.main(['--root', root, *args])
        except SystemExit as e:
            code = e.code if isinstance(e.code, int) else 1
    return code, out.getvalue()


class Copy:
    def __enter__(self):
        self.tmp = tempfile.mkdtemp(prefix='pyr_')
        self.root = os.path.join(self.tmp, 'pkg')
        shutil.copytree(ROOT, self.root, ignore=shutil.ignore_patterns('dist', 'releases', '__pycache__', '*.zip', 'shots', 'baseline.json', 'reports'))
        return self.root

    def __exit__(self, *a):
        shutil.rmtree(self.tmp, ignore_errors=True)


def empty_pipeline(root):
    """管线导入的测试只关心导入逻辑：临时副本里先清空已有的管线数据（真实数据随时间会变）。"""
    for f in ('pipeline.json', 'pipechanges.json'):
        with open(os.path.join(root, 'data', f), 'w', encoding='utf-8') as fh:
            fh.write('[]\n')


class Integrity(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.db = DB(ROOT)

    def test_no_errors(self):
        issues, _ = C.run(self.db, LY.compute(self.db))
        errs = [str(i) for i in issues if i.level == 'error']
        self.assertEqual(errs, [], '\n'.join(errs[:20]))

    def test_every_link_path_walks(self):
        for L in LINKS:
            for rec in self.db.recs[L['kind']]:
                list(walk(rec, L['path']))

    def test_schema_fields_known(self):
        for k in ORDER:
            self.assertIn('fields', KINDS[k])
            self.assertTrue(os.path.exists(os.path.join(ROOT, 'data', KINDS[k]['file'])))

    def test_layout_deterministic(self):
        a = LY.compute(self.db)['pos']
        b = LY.compute(DB(ROOT))['pos']
        self.assertEqual(a, b)

    def test_every_layer_entity_has_position(self):
        res = LY.compute(self.db)
        for k in ('disease', 'catalog', 'subtype', 'target', 'drug', 'node'):
            self.assertEqual(len(res['pos'][k]), len(self.db.recs[k]), k)

    def test_edges_reference_existing(self):
        for t, ak, a, bk, b, y in ED.derive(self.db):
            self.assertIsNotNone(self.db.get(ak, a), (t, ak, a))
            self.assertIsNotNone(self.db.get(bk, b), (t, bk, b))

    def test_data_is_formatted(self):
        """data/*.json 必须是 fmt 之后的标准格式，否则 diff 会充满噪音。"""
        with Copy() as root:
            def rd(f):
                with open(os.path.join(root, 'data', f), encoding='utf-8') as fh:
                    return fh.read()
            before = {f: rd(f) for f in os.listdir(os.path.join(root, 'data'))}
            code, out = run(root, 'fmt')
            changed = [f for f in before if rd(f) != before[f]]
            self.assertEqual(changed, [], '先运行 python3 pyr.py fmt')


class Locality(unittest.TestCase):
    """加一个点，只允许它附近的点移动。"""

    def test_add_node_moves_nothing_else(self):
        with Copy() as root:
            before = LY.compute(DB(root))['pos']
            code, out = run(root, 'add', 'node', '--json', json.dumps(dict(
                id='t_new_node', name='测试节点', stage='pre', mod='uni', kind='方法', year=2020, imp=3,
                desc='测试', dom='method', sub='mod', pillar='pre_model')))
            self.assertEqual(code, 0, out)
            after = LY.compute(DB(root))['pos']
            moved = [(k, key) for k in before for key, p in before[k].items()
                     if ((after[k][key][0] - p[0]) ** 2 + (after[k][key][2] - p[2]) ** 2) ** 0.5 > 3]
            self.assertLessEqual(len(moved), 3, moved)

    def test_add_catalog_moves_few(self):
        with Copy() as root:
            before = LY.compute(DB(root))['pos']
            code, out = run(root, 'add', 'catalog', '--json', '{"id":"t_cat","name":"测试病","area":"rare"}')
            self.assertEqual(code, 0, out)
            after = LY.compute(DB(root))['pos']
            moved = [key for k in before for key, p in before[k].items()
                     if ((after[k][key][0] - p[0]) ** 2 + (after[k][key][2] - p[2]) ** 2) ** 0.5 > 3]
            self.assertLessEqual(len(moved), 8, moved)


class Cli(unittest.TestCase):
    def test_add_invalid_is_refused(self):
        with Copy() as root:
            code, out = run(root, 'add', 'node', '--json', '{"id":"bad node","name":"x"}')
            self.assertNotEqual(code, 0)
            self.assertIsNone(DB(root).get('node', 'bad node'))

    def test_add_link_rename_rm(self):
        with Copy() as root:
            node = dict(id='t_org', name='类器官药敏', stage='pre', mod='uni', kind='方法', year=2019, imp=3,
                        desc='测试', dom='method', sub='mod', pillar='pre_model')
            self.assertEqual(run(root, 'add', 'node', '--json', json.dumps(node))[0], 0)
            code, out = run(root, 'link', 'node:t_org', 'pre', 'pcr')
            self.assertEqual(code, 0, out)
            self.assertIn('技术 → 技术', out)
            drug = DB(root).recs['drug'][0]['id']
            self.assertEqual(run(root, 'link', f'drug:{drug}', 'techs', 't_org')[0], 0)
            # 指向不存在的目标：拒绝
            self.assertNotEqual(run(root, 'link', f'drug:{drug}', 'techs', 'no_such_node')[0], 0)
            # 改名：引用跟着改，留别名
            code, out = run(root, 'rename', 'node:t_org', 't_org2')
            self.assertEqual(code, 0, out)
            db = DB(root)
            self.assertIn('t_org2', db.get('drug', drug)['techs'])
            self.assertEqual(db.aliases['ids']['node']['t_org'], 't_org2')
            # 删除：detach 规则自动断开
            code, out = run(root, 'rm', 'node:t_org2')
            self.assertEqual(code, 0, out)
            db = DB(root)
            self.assertNotIn('t_org2', db.get('drug', drug).get('techs') or [])
            issues, _ = C.run(db)
            self.assertEqual([i for i in issues if i.level == 'error'], [])

    def test_rm_blocked_by_journey(self):
        with Copy() as root:
            db = DB(root)
            j = db.recs['journey'][0]
            step = next(s['id'] for s in j['steps'] if s.get('k') == 't')
            code, out = run(root, 'rm', f'node:{step}', '--force')
            self.assertEqual(code, 1, out)
            self.assertIn('unlink journey:', out)
            self.assertIsNotNone(DB(root).get('node', step))

    def test_rm_contract_id_refused(self):
        with Copy() as root:
            code, out = run(root, 'rm', 'node:pcr')
            self.assertEqual(code, 1)
            self.assertIn('merge', out)

    def test_link_inds_sub_must_match(self):
        with Copy() as root:
            drug = 'a_bi_nintedanib'
            code, out = run(root, 'link', f'drug:{drug}', 'inds', 'nsclc', '--sub', 'sclc:dll3')
            self.assertNotEqual(code, 0)
            code, out = run(root, 'link', f'drug:{drug}', 'inds', 'nsclc', '--sub', 'nsclc:egfr')
            self.assertEqual(code, 0, out)

    def test_rename_disease_cascades_subtypes(self):
        with Copy() as root:
            code, out = run(root, 'rename', 'disease:sclc', 'sclc_x')
            self.assertEqual(code, 0, out)
            db = DB(root)
            self.assertFalse([s for s in db.recs['subtype'] if s['key'].startswith('sclc:')])
            self.assertTrue([s for s in db.recs['subtype'] if s['key'].startswith('sclc_x:')])
            issues, _ = C.run(db)
            self.assertEqual([str(i) for i in issues if i.level == 'error'], [])

    def test_move_subtype_needs_flag(self):
        with Copy() as root:
            code, out = run(root, 'rename', 'subtype:nsclc:egfr', 'sclc:egfr')
            self.assertEqual(code, 1, out)
            code, out = run(root, 'rename', 'subtype:nsclc:egfr', 'sclc:egfr', '--move-inds')
            self.assertEqual(code, 0, out)
            issues, _ = C.run(DB(root))
            self.assertEqual([str(i) for i in issues if i.level == 'error'], [])

    def test_promote_catalog(self):
        with Copy() as root:
            self.assertNotEqual(run(root, 'promote', 'catalog:ipf')[0], 0)
            code, out = run(root, 'promote', 'catalog:ipf', '--json',
                            '{"gap":"evidence","gapStage":"ec","status":"现状","gapText":"缺口"}')
            self.assertEqual(code, 0, out)
            db = DB(root)
            self.assertIsNotNone(db.get('disease', 'ipf'))
            self.assertIsNone(db.get('catalog', 'ipf'))

    def test_merge_duplicate(self):
        with Copy() as root:
            # 造一条“另一家公司追踪的同一资产”：同名、没有调研，并掉后引用改指保留方、留别名
            dup = dict(id='t_dup_mapt', name='ARO-MAPT', en='ARO-MAPT', mod='na', phase='p1',
                       inds=[{'dis': 'ad', 'sub': None, 'year': None, 'region': '', 'text': '阿尔茨海默病'}], targets=[], techs=['aso'], cos=[])
            code, out = run(root, 'add', 'drug', '--json', json.dumps(dup, ensure_ascii=False))
            self.assertEqual(code, 0, out)
            code, out = run(root, 'merge', 'drug:t_dup_mapt', 'drug:aro_mapt', '--fill')
            self.assertEqual(code, 0, out)
            db = DB(root)
            self.assertIsNone(db.get('drug', 't_dup_mapt'))
            keep = db.get('drug', 'aro_mapt')
            self.assertTrue(keep.get('research'))
            self.assertIn('aso', keep['techs'])
            self.assertEqual(db.aliases['ids']['drug']['t_dup_mapt'], 'aro_mapt')

    def test_release_gates(self):
        with Copy() as root:
            # 一个没有药物的疾病目录，发布后再删，用来测“删除要确认”
            run(root, 'add', 'catalog', '--json', json.dumps(dict(id='t_cat', name='测试目录', area='other'), ensure_ascii=False))
            code, out = run(root, 'release', '--target', 'local', '--note', 't')
            self.assertEqual(code, 0, out)
            self.assertTrue(os.path.exists(os.path.join(root, 'releases', '1.0.0', 'snapshot.json.gz')))
            # 新增一个孤立节点：本地可以，在线发布按新标准拦下
            node = dict(id='t_lonely', name='孤点', stage='pre', mod='uni', kind='方法', year=2019, imp=3,
                        desc='测试', dom='method', sub='mod', pillar='pre_model')
            run(root, 'add', 'node', '--json', json.dumps(node))
            code, out = run(root, 'check', '--target', 'artifact')
            self.assertEqual(code, 1, out)
            self.assertIn('t_lonely', out)
            run(root, 'link', 'node:t_lonely', 'pre', 'pcr')
            code, out = run(root, 'check', '--target', 'artifact')
            self.assertEqual(code, 0, out)
            # 删除实体要确认（挑一个没有药物指向的疾病目录）
            self.assertEqual(run(root, 'rm', 'catalog:t_cat')[0], 0)
            code, out = run(root, 'check', '--target', 'artifact')
            self.assertEqual(code, 1, out)
            code, out = run(root, 'check', '--target', 'artifact', '--ack-removals')
            self.assertEqual(code, 0, out)

    def test_first_release_builds_baseline(self):
        with Copy() as root:
            for f in ('config/baseline.json', 'CHANGELOG.md'):
                if os.path.exists(os.path.join(root, f)):
                    os.remove(os.path.join(root, f))
            code, out = run(root, 'release', '--target', 'artifact')
            self.assertEqual(code, 0, out)
            self.assertTrue(os.path.exists(os.path.join(root, 'config', 'baseline.json')))
            os.remove(os.path.join(root, 'config', 'baseline.json'))
            self.assertEqual(run(root, 'check', '--target', 'artifact')[0], 1)  # 有发布记录后基线不能凭空消失

    def test_v7_feed_requires_pillar(self):
        with Copy() as root:
            run(root, 'release', '--target', 'local')
            node = dict(id='t_np', name='无赛道', stage='pre', mod='uni', kind='方法', year=2019, imp=3,
                        desc='测试', dom='method', sub='mod', pre=['pcr'])
            run(root, 'add', 'node', '--json', json.dumps(node))
            self.assertEqual(run(root, 'check', '--target', 'v7-feed')[0], 1)
            run(root, 'set', 'node:t_np', 'pillar=pre_model')
            code, out = run(root, 'release', '--target', 'v7-feed')
            self.assertEqual(code, 0, out)
            feed = json.load(open(os.path.join(root, 'dist', 'pharma_feed.json'), encoding='utf-8'))
            self.assertIn('nodes', feed)
            self.assertEqual(feed['feedVersion'], '1.0.1')


class Indications(unittest.TestCase):
    def test_import_sync_and_conflict(self):
        with Copy() as root:
            csvp = os.path.join(root, 'research', 't.csv')
            with open(csvp, 'w', encoding='utf-8') as f:
                f.write('drug,disease,subtype,setting,us_status,us_date,sources\n'
                        'osimertinib,nsclc,nsclc:egfr,adjuvant,approved,2020-12-18,https://www.fda.gov/x\n'
                        'osimertinib,nsclc,nsclc:egfr,一线,FDA approved,2018-04,https://www.fda.gov/y\n'
                        'no_such_drug,nsclc,,l1,approved,2020,https://a.b\n'
                        'osimertinib,nsclc,sclc:dll3,l1,approved,2020,https://a.b\n')
            before = {x['id'] for x in DB(root).recs['indication']}
            code, out = run(root, 'import-ind', csvp, '--by', 'test')
            self.assertEqual(code, 0, out)
            self.assertIn('拒绝 2', out)
            db = DB(root)
            ix = [x for x in db.recs['indication'] if x['drug'] == 'osimertinib' and x.get('by') == 'test']
            self.assertTrue(ix, out)
            self.assertTrue({x['setting'] for x in ix} <= {'adj', 'l1'})
            self.assertEqual(issues_of(db, 'error'), [])
            # 已核对（A）的记录不会被不一致的新数据覆盖
            run(root, 'set', f'indication:{ix[0]["id"]}', 'conf=A')
            ix[0] = DB(root).get('indication', ix[0]['id'])
            with open(csvp, 'w', encoding='utf-8') as f:
                f.write('drug,disease,subtype,setting,us_status,us_date,sources\n'
                        f'osimertinib,nsclc,nsclc:egfr,{ix[0]["setting"]},approved,1999-01,https://x.y\n')
            code, out = run(root, 'import-ind', csvp)
            self.assertIn('冲突 1', out)

    def test_brief(self):
        with Copy() as root:
            code, out = run(root, 'brief', 'nsclc', '--focus', '测试重点')
            self.assertEqual(code, 0)
            self.assertIn('nsclc:egfr', out)
            self.assertIn('测试重点', out)


class DealsTrials(unittest.TestCase):
    def test_import_deals_validates(self):
        with Copy() as root:
            csvp = os.path.join(root, 'research', 'd.csv')
            with open(csvp, 'w', encoding='utf-8') as f:
                f.write('drug,licensor,licensee,type,territory,rights,date,upfront,milestones,currency,sources\n'
                        'osimertinib,az,innovent,授权,中国大陆,研发;商业化,2030-01-02,12.5,300,USD,https://example.com/a\n'
                        'osimertinib,az,az,license,global,comm,2030,,,,https://example.com/b\n'
                        'osimertinib,az,innovent,license,火星,comm,2030,,,,https://example.com/c\n'
                        'osimertinib,az,no_such_co,license,US,comm,2030,,,,https://example.com/d\n')
            code, out = run(root, 'import-deals', csvp, '--by', 'test')
            self.assertEqual(code, 0, out)
            self.assertIn('新增 1', out)
            self.assertIn('拒绝 3', out)
            d = [x for x in DB(root).recs['deal'] if x.get('by') == 'test']
            self.assertEqual(len(d), 1)
            self.assertEqual((d[0]['territory'], d[0]['rights'], d[0]['upfront'], d[0]['conf']), (['mainland'], ['comm', 'dev'], 12.5, 'B'))
            # 同一笔交易再导入一次：合并，不重复
            code, out = run(root, 'import-deals', csvp, '--by', 'test')
            self.assertIn('更新 1', out)
            self.assertEqual(len([x for x in DB(root).recs['deal'] if x.get('by') == 'test']), 1)
            self.assertEqual(issues_of(DB(root), 'error'), [])

    def test_import_pipeline_snapshots_and_changes(self):
        """一家公司每期的完整管线（--snapshot）：第一次导入不记“新进入”；第二期记下推进、新进入、移出；对话里的零星更新只改不删。"""
        with Copy() as root:
            empty_pipeline(root)
            q1 = os.path.join(root, 'research', 'p1.csv')
            with open(q1, 'w', encoding='utf-8') as f:
                f.write('company,asset,inn,code,indication,phase,mechanism,area,source\n'
                        'lilly,retatrutide (LY3437943),retatrutide,LY3437943,Obesity,Phase 3,GIP/GLP-1/glucagon receptor agonist,Cardiometabolic Health,https://example.com/q1\n'
                        'lilly,LY0000001,,LY0000001,Non-small cell lung cancer,Phase 1,KRAS inhibitor,Oncology,https://example.com/q1\n'
                        'lilly,tirzepatide,tirzepatide,,Heart failure with preserved ejection fraction,Phase 2/3,,Cardiometabolic Health,https://example.com/q1\n'
                        'lilly,LY0000002,,,Psoriasis,Phase 9,,Immunology,https://example.com/q1\n'
                        'no_such_co,X,,,Asthma,Phase 1,,,https://example.com/q1\n')
            code, out = run(root, 'import-pipeline', q1, '--by', 'test', '--as-of', '2026-Q2', '--snapshot')
            self.assertEqual(code, 0, out)
            self.assertIn('新增 3', out)
            self.assertIn('拒绝 2', out)
            self.assertIn('第一次导入', out)
            db = DB(root)
            P = {p['id']: p for p in db.recs['pipe'] if p['co'] == 'lilly'}
            reta = next(p for p in P.values() if p.get('inn') == 'retatrutide')
            self.assertEqual((reta['drug'], reta['dis'], reta['phase'], reta['areaId'], reta['conf']), ('a_lilly_ly3437943', 'obesity', 'p3', 'meta', 'A'))
            tirz = next(p for p in P.values() if p.get('inn') == 'tirzepatide')
            self.assertEqual((tirz['drug'], tirz['phase'], tirz['areaId']), ('tirzepatide', 'p2', 'cv'))      # 2/3 期取较低的，原文进 note
            self.assertIn('Phase 2/3', tirz['note'])
            self.assertEqual([c for c in db.recs['pipechange'] if c['co'] == 'lilly'], [])
            q2 = os.path.join(root, 'research', 'p2.csv')
            with open(q2, 'w', encoding='utf-8') as f:
                f.write('company,asset,inn,code,indication,phase,area,source\n'
                        'lilly,retatrutide (LY3437943),retatrutide,LY3437943,Obesity,Submitted,Cardiometabolic Health,https://example.com/q2\n'
                        'lilly,tirzepatide,tirzepatide,,Heart failure with preserved ejection fraction,Phase 2/3,Cardiometabolic Health,https://example.com/q2\n'
                        'lilly,LY0000003,,LY0000003,Alzheimer disease,Phase 1,Neuroscience,https://example.com/q2\n')
            code, out = run(root, 'import-pipeline', q2, '--by', 'test', '--as-of', '2026-Q3', '--snapshot')
            self.assertEqual(code, 0, out)
            db = DB(root)
            ch = {(c['kind'], c.get('asset')) for c in db.recs['pipechange'] if c['co'] == 'lilly' and c['as_of'] == '2026-Q3'}
            self.assertEqual(ch, {('up', 'retatrutide (LY3437943)'), ('new', 'LY0000003'), ('removed', 'LY0000001')})
            gone = next(p for p in db.recs['pipe'] if p.get('code') == 'LY0000001')
            self.assertEqual((gone['status'], gone['removed']), ('removed', '2026-Q3'))
            reta = next(p for p in db.recs['pipe'] if p.get('inn') == 'retatrutide')
            self.assertEqual((reta['phase'], reta['first'], reta['last']), ('filed', '2026-Q2', '2026-Q3'))
            # 对话里告知的零星更新：不加 --snapshot，只改不删；移出要明写 status=removed
            m = os.path.join(root, 'research', 'm.csv')
            with open(m, 'w', encoding='utf-8') as f:
                f.write('company,asset,indication,phase,status,source_kind,source\n'
                        'lilly,LY0000003,Alzheimer disease,Phase 2,,manual,https://example.com/news\n'
                        'lilly,tirzepatide,Heart failure with preserved ejection fraction,Phase 3,removed,manual,https://example.com/news\n'
                        'lilly,retatrutide (LY3437943),Obesity,Approved,,manual,\n')
            code, out = run(root, 'import-pipeline', m, '--by', 'user', '--as-of', '2026-11-20')
            self.assertIn('已有官方来源（A），这一行没有来源（C）', out)
            db = DB(root)
            self.assertEqual(sum(1 for p in db.recs['pipe'] if p['co'] == 'lilly' and p.get('status') != 'removed'), 2)
            self.assertIn('LY0000003', {c.get('asset') for c in db.recs['pipechange'] if c['as_of'] == '2026-11-20' and c['kind'] == 'up'})
            ly3 = next(p for p in db.recs['pipe'] if p.get('code') == 'LY0000003')
            self.assertEqual((ly3['phase'], ly3['conf'], ly3['src']['kind']), ('p2', 'B', 'manual'))     # 有来源的新消息可以更新
            reta = next(p for p in db.recs['pipe'] if p.get('inn') == 'retatrutide')
            self.assertEqual((reta['conf'], reta['phase']), ('A', 'filed'))                         # 没来源的不能覆盖官方条目
            self.assertEqual(issues_of(DB(root), 'error'), [])

    def test_import_pipeline_scopes_and_events(self):
        """两个来源系列（年报后期表、公司完整清单）各管各的移出；已获批的从表里消失不算移出；研发事件只记事不改条目。"""
        with Copy() as root:
            empty_pipeline(root)
            def write(name, text):
                path = os.path.join(root, 'research', name)
                with open(path, 'w', encoding='utf-8') as f:
                    f.write(text)
                return path
            head = 'company,asset,indication,phase,source\n'
            full = write('full.csv', head + 'lilly,LY0000001,Psoriasis,Phase 1,https://example.com/web\n'
                                            'lilly,orforglipron,Obesity,Phase 3,https://example.com/web\n')
            late = write('late.csv', head + 'lilly,orforglipron,Obesity,Submitted,https://example.com/10k\n'
                                            'lilly,tirzepatide,Heart failure with preserved ejection fraction,Approved,https://example.com/10k\n'
                                            'lilly,lepodisiran,Atherosclerotic cardiovascular disease,Phase 3,https://example.com/10k\n')
            run(root, 'import-pipeline', full, '--as-of', '2026-07-01', '--snapshot', '--scope', 'lilly:web')
            run(root, 'import-pipeline', late, '--as-of', '2026-08-01', '--snapshot', '--scope', 'lilly:10q')
            later = write('later.csv', head + 'lilly,orforglipron,Obesity,Submitted,https://example.com/10q\n')
            code, out = run(root, 'import-pipeline', later, '--as-of', '2026-11-01', '--snapshot', '--scope', 'lilly:10q')
            self.assertEqual(code, 0, out)
            db = DB(root)
            live = {p['asset']: p for p in db.recs['pipe'] if p['co'] == 'lilly' and p.get('status') != 'removed'}
            self.assertIn('LY0000001', live)                       # 另一个系列的条目不受影响
            self.assertIn('tirzepatide', live)                     # 已获批的从后期表消失：仍在，不记移出
            self.assertNotIn('lepodisiran', live)                  # 同一系列里消失的：移出
            self.assertEqual(live['orforglipron']['scope'], 'lilly:10q')
            kinds = {(c['kind'], c.get('asset')) for c in db.recs['pipechange'] if c['as_of'] == '2026-11-01'}
            self.assertEqual(kinds, {('removed', 'lepodisiran')})
            # 季报里换了写法的同一适应证（对到同一疾病）：更新原条目，不新增；同一份文件里重复出现取较高阶段，不算变化
            q = write('q.csv', head + 'lilly,orforglipron,肥胖症,Approved,https://example.com/10q\n'
                                     'lilly,LY0000009,Gout,Phase 1,https://example.com/10q\n'
                                     'lilly,LY0000009,Gout,Phase 2,https://example.com/10q\n')
            db0 = DB(root)
            orf = next(p for p in db0.recs['pipe'] if p['asset'] == 'orforglipron')
            if orf.get('dis'):
                code, out = run(root, 'import-pipeline', q, '--as-of', '2026-11-02')
                db = DB(root)
                orf2 = [p for p in db.recs['pipe'] if p['asset'] == 'orforglipron']
                self.assertEqual(len(orf2), 1)
                self.assertEqual((orf2[0]['phase'], orf2[0]['ind']), ('approved', 'Obesity'))
                kinds = sorted((c['kind'], c.get('asset'), c.get('to')) for c in db.recs['pipechange'] if c['as_of'] == '2026-11-02')
                self.assertEqual(kinds, [('new', 'LY0000009', 'p2'), ('up', 'orforglipron', 'approved')])
            ev = write('ev.csv', 'company,asset,indication,phase,region,event,note,source\n'
                                 'lilly,orforglipron,Obesity,Approved,US,approval,FDA approved,https://example.com/8k\n'
                                 'lilly,retatrutide,Knee osteoarthritis pain,Phase 3,,readout+,TRIUMPH-4 met primary endpoint,https://example.com/8k\n'
                                 'lilly,X,Y,,,launch,,https://example.com/8k\n')
            code, out = run(root, 'import-pipeline', ev, '--as-of', '2026-11-05')
            self.assertIn('研发事件 2', out)
            self.assertIn('拒绝 1', out)
            db = DB(root)
            evs = [c for c in db.recs['pipechange'] if c['kind'] == 'event']
            orf = next(c for c in evs if c['asset'] == 'orforglipron')
            self.assertEqual((orf['event'], orf['to'], orf['region']), ('approval', 'approved', 'US'))
            self.assertTrue(orf['pipe'].startswith('lilly.'))      # 对上了已有条目
            self.assertNotIn('pipe', next(c for c in evs if c['asset'] == 'retatrutide'))
            self.assertIn(next(p for p in db.recs['pipe'] if p['asset'] == 'orforglipron')['phase'], ('filed', 'approved'))   # 事件不改条目
            self.assertEqual(issues_of(DB(root), 'error'), [])

    def test_import_trials_merges_endpoints(self):
        with Copy() as root:
            csvp = os.path.join(root, 'research', 't.csv')
            with open(csvp, 'w', encoding='utf-8') as f:
                f.write('name,drug,comparator,disease,subtype,setting,phase,status,endpoint,primary,arm,control,unit,hr,ci_lo,ci_hi,sources\n'
                        'TEST-1,osimertinib,吉非替尼,nsclc,nsclc:egfr,一线,phase 3,positive,PFS,yes,20,10,mo,0.5,0.4,0.6,https://example.com/t\n'
                        'TEST-1,osimertinib,吉非替尼,nsclc,nsclc:egfr,一线,phase 3,positive,OS,no,40,35,mo,0.8,0.65,0.98,https://example.com/t\n'
                        'TEST-2,osimertinib,,nsclc,,一线,p3,positive,PFS,yes,,,,7.2,,,https://example.com/u\n'
                        'TEST-3,osimertinib,,nsclc,,一线,p3,positive,PFS,yes,,,,0.5,0.6,0.9,https://example.com/v\n')
            code, out = run(root, 'import-trials', csvp, '--by', 'test')
            self.assertEqual(code, 0, out)
            self.assertIn('新增 1', out)
            self.assertIn('拒绝 2', out)
            t = [x for x in DB(root).recs['trial'] if x.get('by') == 'test'][0]
            self.assertEqual([e['name'] for e in t['endpoints']], ['PFS', 'OS'])
            self.assertEqual((t['sub'], t['setting'], t['phase']), ('nsclc:egfr', 'l1', 'p3'))
            # 只公布中位数差值（diff）、后来才公布的终点日期（ep_date）；补日期的行不填 primary，不能把“主要终点”冲掉
            with open(csvp, 'w', encoding='utf-8') as f:
                f.write('name,drug,disease,setting,phase,status,endpoint,primary,arm,control,diff,unit,hr,ep_date,sources\n'
                        'TEST-1,osimertinib,nsclc,一线,p3,positive,PFS,,,,,,,2026-09,https://example.com/t\n'
                        'TEST-4,osimertinib,nsclc,一线,p3,positive,PFS,yes,,,4.0,mo,0.7,,https://example.com/w\n'
                        'TEST-5,osimertinib,nsclc,一线,p3,positive,PFS,yes,20,10,4.0,mo,0.7,,https://example.com/x\n')
            code, out = run(root, 'import-trials', csvp, '--by', 'test')
            self.assertIn('拒绝 1', out)                       # TEST-5：diff 与两组之差对不上
            recs = {x['name']: x for x in DB(root).recs['trial'] if x.get('by') == 'test'}
            pfs = recs['TEST-1']['endpoints'][0]
            self.assertTrue(pfs['primary']); self.assertEqual(pfs['date'], '2026-09'); self.assertEqual(pfs['arm'], 20)
            self.assertEqual(recs['TEST-4']['endpoints'][0]['diff'], 4.0)
            self.assertNotIn('TEST-5', recs)

    def test_parse_result_and_seed(self):
        from pyramid import deals_trials as DT
        ep = DT.parse_result('中位 PFS（主要终点）', '18.9 vs 10.2 mo；HR 0.46（95% CI 0.37–0.57）')
        self.assertEqual((ep['name'], ep['arm'], ep['control'], ep['unit'], ep['hr'], ep['ci_lo'], ep['ci_hi']), ('PFS', 18.9, 10.2, 'mo', 0.46, 0.37, 0.57))
        self.assertIsNone(DT.parse_result('安全性', '耐受性良好'))
        with Copy() as root:
            code, out = run(root, 'seed-trials', '--reset')
            self.assertEqual(code, 0, out)
            names = [t['name'] for t in DB(root).recs['trial']]
            self.assertFalse([n for n in names if ';' in n or '；' in n], '多个试验名没有拆开')

    def test_briefs(self):
        with Copy() as root:
            code, out = run(root, 'brief-deals', 'innovent')
            self.assertEqual(code, 0, out)
            self.assertIn('`innovent`', out)
            self.assertIn('territory', out)
            code, out = run(root, 'brief-trials', 'nsclc')
            self.assertEqual(code, 0, out)
            self.assertIn('endpoint', out)


def issues_of(db, level):
    return [str(i) for i in C.run(db)[0] if i.level == level]


class Build(unittest.TestCase):
    def test_build_pages(self):
        with Copy() as root:
            out = os.path.join(root, 'dist')
            with contextlib.redirect_stdout(io.StringIO()):
                BD.build(DB(root), out_dir=out)
            off = open(os.path.join(out, 'disease_pyramid.html'), encoding='utf-8').read()
            art = open(os.path.join(out, 'disease_pyramid_artifact.html'), encoding='utf-8').read()
            self.assertTrue(off.startswith('<!doctype html>'))
            self.assertFalse(art.lstrip().lower().startswith('<!doctype'))
            self.assertIn('<title>疾病金字塔</title>', art)
            s = art.index('<script id="PYR" type="application/json">') + len('<script id="PYR" type="application/json">')
            data = json.loads(art[s:art.index('</script>', s)].replace('<\\/', '</'))
            self.assertEqual(len(data['r']), len(DB(root).recs['drug']))
            self.assertEqual(sorted(os.listdir(out)), ['disease_pyramid.html', 'disease_pyramid_artifact.html'])   # 不再有 clinical*.html

    def test_site_variant_hub_links(self):
        """网站版：links 可以带全景页跳转表；金字塔页的实体面板据此显示“在整个项目里看”。"""
        with Copy() as root:
            out = os.path.join(root, 'site')
            hub = {'base': '../hub/', 'r': {'osimertinib': 'drug/osimertinib'}, 'c': {'az': 'co/az'}}
            with contextlib.redirect_stdout(io.StringIO()):
                BD.build(DB(root), out_dir=out, variant='site', home='../', links={'c': {'az': '../#co-azn'}, 'hub': hub})
            page = open(os.path.join(out, 'index.html'), encoding='utf-8').read()
            s = page.index('<script id="PYR" type="application/json">') + len('<script id="PYR" type="application/json">')
            data = json.loads(page[s:page.index('</script>', s)].replace('<\\/', '</'))
            self.assertEqual(data['links']['c'], {'az': '../#co-azn'})
            self.assertEqual(data['links']['hub']['r']['osimertinib'], 'drug/osimertinib')
            self.assertFalse(os.path.exists(os.path.join(out, 'clinical.html')))   # 临床竞争页 2026-12 起不再生成
            self.assertEqual(data['pages'], {'pyramid': 'index.html'})
            # 旧格式（只有公司）照常可用
            with contextlib.redirect_stdout(io.StringIO()):
                BD.build(DB(root), out_dir=out, variant='site', home='../', links={'az': '../#co-azn'})
            page = open(os.path.join(out, 'index.html'), encoding='utf-8').read()
            self.assertIn('"links":{"c":{"az":"../#co-azn"}}', page)

    def test_export_hub(self):
        """全景页导出：每个实体都在，试验按金字塔自己的规则归到战场，连线指向存在的实体。"""
        from pyramid import hubfeed
        db = DB(ROOT)
        f = hubfeed.export(db)
        self.assertEqual(len(f['drugs']), len(db.recs['drug']))
        self.assertEqual(len(f['nodes']), len(db.recs['node']))
        self.assertEqual(len(f['trials']), len(db.recs['trial']))
        self.assertEqual({d['id'] for d in f['diseases']}, {r['id'] for r in db.recs['disease']} | {r['id'] for r in db.recs['catalog']})
        arenas = {a['id'] for a in f['arenas']}
        self.assertTrue(any(t.get('arena') for t in f['trials']))
        self.assertTrue(all(t['arena'] in arenas for t in f['trials'] if t.get('arena')))
        cos = {c['id'] for c in f['companies']}
        dis = {d['id'] for d in f['diseases']}
        for d in f['drugs']:
            self.assertTrue(all(c in cos for c, _ in d.get('cos', [])), d['id'])
            self.assertTrue(all(x in dis for x in d.get('dis', [])), d['id'])
        code, out = run(ROOT, 'export-hub', '--out', os.path.join(tempfile.mkdtemp(), 'h.json'), '--quiet')
        self.assertEqual(code, 0, out)

    def test_docs_cover_all_rules(self):
        with Copy() as root:
            paths = docsgen.write_all(DB(root))
            txt = open(paths[0], encoding='utf-8').read()
            for L in LINKS:
                self.assertIn(L['id'], txt)


if __name__ == '__main__':
    unittest.main()


class Arenas(unittest.TestCase):
    """临床战场：切格子、试验标注、核对与页面数据。"""

    def test_covered_cells(self):
        from pyramid import arenas as AR
        a = {'id': 'x', 'axes': [{'id': 'p', 'name': 'P', 'values': [{'id': 'a', 'name': 'A'}, {'id': 'b', 'name': 'B'}, {'id': 'c', 'name': 'C'}]},
                                 {'id': 'h', 'name': 'H', 'values': [{'id': 'n', 'name': 'N'}, {'id': 's', 'name': 'S'}]}]}
        self.assertEqual(len(AR.covered(a, {})), 6)
        self.assertEqual(AR.covered(a, {'p': ['c', 'a'], 'h': ['s']}), [('a', 's'), ('c', 's')])
        self.assertEqual(AR.cells_problems(a, {'p': ['z']})[0][:4], 'p 的值')
        self.assertTrue(AR.cells_problems(a, {'q': ['a']}))
        self.assertEqual(AR.parse_cells('p=a,b; h=s'), ({'p': ['a', 'b'], 'h': ['s']}, None))
        self.assertEqual(AR.parse_cells('all'), ({}, None))
        for ok in ('2027-H1', '2026-Q4', '>2027', '2029-12', '2028'):
            self.assertEqual(AR.trial_problems({'expect': ok}), [], ok)
        for bad in ('2027H1', '2027-13', 'H1 2027', '2027-Q5'):
            self.assertTrue(AR.trial_problems({'expect': bad}), bad)
        self.assertTrue(AR.trial_problems({'region': 'mars'}))

    def test_bad_arena_and_cells_are_errors(self):
        with Copy() as root:
            bad = {'id': 'Bad-Id', 'name': 'x', 'dis': 'nsclc', 'setting': 'l1', 'axes': [{'id': 'p', 'name': 'P', 'values': [{'id': 'a', 'name': 'A'}]}]}
            code, out = run(root, 'add', 'arena', '--json', json.dumps(bad))
            self.assertNotEqual(code, 0)
            self.assertIn('C075', out)
            db = DB(root)
            t = next(x for x in db.recs['trial'] if x.get('cells') is not None)
            code, out = run(root, 'set', 'trial:' + t['id'], 'cells={"nope":["a"]}')
            self.assertNotEqual(code, 0)
            self.assertIn('C076', out)
            code, out = run(root, 'set', 'trial:' + t['id'], 'region=mars')
            self.assertNotEqual(code, 0)
            # 不在任何战场上的试验写 cells 也是 error
            u = next(x for x in db.recs['trial'] if x['dis'] != 'nsclc')
            code, out = run(root, 'set', 'trial:' + u['id'], 'cells={"p":["a"]}')
            self.assertNotEqual(code, 0)
            self.assertEqual(issues_of(DB(root), 'error'), [])

    def test_tag_trials(self):
        with Copy() as root:
            db = DB(root)
            a = next(x for x in db.recs['arena'] if len(x['axes']) == 2)
            from pyramid import arenas as AR
            aix = AR.index(db)
            t = next(x for x in db.recs['trial'] if AR.arena_of(db, x, aix) is a)
            ax0, v0 = a['axes'][0]['id'], a['axes'][0]['values'][0]['id']
            rx = db.recs['regimen'][0]['id']
            csvp = os.path.join(root, 'research', 'tag.csv')
            with open(csvp, 'w', encoding='utf-8') as f:
                f.write('trial,cells,arm_rx,ctrl_rx,region,expect,expect_note,sources\n'
                        f'{t["id"]},{ax0}={v0},{rx},{rx},cn,2031-H2,申办方指引,https://example.com/tag\n'
                        f'{t["id"]},{ax0}=nope,,,,,,\n'
                        'no_such_trial,all,,,,,,\n'
                        f'{t["id"]},,,no_such_rx,,,,\n'
                        f'{t["id"]},,,,,2031H2,,\n')
            code, out = run(root, 'tag-trials', csvp, '--by', 'test')
            self.assertEqual(code, 0, out)
            self.assertIn('更新 1', out)
            self.assertIn('拒绝 4', out)
            r = DB(root).idx['trial'][t['id']]
            self.assertEqual((r['cells'], r['arm_rx'], r['region'], r['expect']), ({ax0: [v0]}, rx, 'cn', '2031-H2'))
            self.assertIn('https://example.com/tag', [x['url'] for x in r['sources']])
            # 写 - 清空
            with open(csvp, 'w', encoding='utf-8') as f:
                f.write(f'trial,cells,expect\n{t["id"]},-,-\n')
            run(root, 'tag-trials', csvp)
            r = DB(root).idx['trial'][t['id']]
            self.assertNotIn('cells', r)
            self.assertNotIn('expect', r)
