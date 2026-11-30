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
            code, out = run(root, 'merge', 'drug:aro_mapt', 'drug:a_arrowhead_aro_mapt', '--fill')
            self.assertEqual(code, 0, out)
            db = DB(root)
            self.assertIsNone(db.get('drug', 'aro_mapt'))
            keep = db.get('drug', 'a_arrowhead_aro_mapt')
            self.assertTrue(keep.get('research'))
            self.assertEqual(db.aliases['ids']['drug']['aro_mapt'], 'a_arrowhead_aro_mapt')

    def test_release_gates(self):
        with Copy() as root:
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
            db = DB(root)
            used = {x.get('dis') for r in db.recs['drug'] for x in r.get('inds') or []}
            cat = next(c['id'] for c in db.recs['catalog'] if c['id'] not in used)
            self.assertEqual(run(root, 'rm', 'catalog:' + cat)[0], 0)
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

    def test_clinical_page(self):
        """临床对比页：离线、在线两个版本都生成；页面之间互相链接；对照组文字能对上已有药物。"""
        with Copy() as root:
            out = os.path.join(root, 'dist')
            with contextlib.redirect_stdout(io.StringIO()):
                BD.build(DB(root), out_dir=out)
            off = open(os.path.join(out, 'clinical.html'), encoding='utf-8').read()
            art = open(os.path.join(out, 'clinical_artifact.html'), encoding='utf-8').read()
            self.assertTrue(off.startswith('<!doctype html>'))
            self.assertIn('<title>临床结果对比</title>', art)
            tag = '<script id="CLN" type="application/json">'
            data = json.loads(art[art.index(tag) + len(tag):art.index('</script>', art.index(tag))].replace('<\\/', '</'))
            self.assertEqual(data['pages'], {'pyramid': 'index.html', 'clinical': 'clinical.html', 'sandbox': True})
            self.assertTrue(art.startswith('<!doctype html>'))
            self.assertEqual(len(data['trials']), len(DB(root).recs['trial']))
            for t in data['trials']:
                self.assertTrue(set([t['drug']] + t['cq']) <= set(data['drugs']), t['id'])
            pyr = open(os.path.join(out, 'disease_pyramid.html'), encoding='utf-8').read()
            self.assertIn('"pages":{"pyramid":"disease_pyramid.html","clinical":"clinical.html"}', pyr)
            # 页面代码里不写具体内容（AGENTS.md 硬规则 4）
            js = open(os.path.join(ROOT, 'web', 'clinical', 'app.js'), encoding='utf-8').read()
            for r in DB(root).recs['drug'][:200]:
                if r.get('name') and len(r['name']) >= 3:
                    self.assertNotIn(r['name'], js)

    def test_comparator_matching(self):
        db = DB(ROOT)
        find = BD._comparator_drugs(db)
        some = next(r for r in db.recs['drug'] if r.get('name') and len(r['name']) >= 3 and r.get('en') and len(r['en']) >= 6 and '_' not in r['id'])
        self.assertEqual(find('安慰剂 + ' + some['name'] + '单药'), [some['id']])
        self.assertEqual(find(some['en'].upper()), [some['id']])
        self.assertEqual(find('安慰剂'), [])

    def test_docs_cover_all_rules(self):
        with Copy() as root:
            paths = docsgen.write_all(DB(root))
            txt = open(paths[0], encoding='utf-8').read()
            for L in LINKS:
                self.assertIn(L['id'], txt)


if __name__ == '__main__':
    unittest.main()
