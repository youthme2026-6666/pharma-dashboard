# 压力测试：把未来的临床事件复制 N 倍（新药名、随机日期、随机公司 / 疾病），只用于本地看时间带能不能撑住，不发布
# 用法：在包根目录先 python3 cat.py build，再 python3 tests/stress_timeline.py 12，打开 dist/stress.html
import json, random, sys, copy, datetime as dt
N = int(sys.argv[1]) if len(sys.argv) > 1 else 12
random.seed(7)
D = json.load(open('dist/catalysts.json', encoding='utf-8'))
ev = D['events']; T0 = dt.date.fromisoformat(D['meta']['asof'])
base = [e for e in ev if not e.get('past') and e.get('from') != 'rule' and e['kind'] in ('readout', 'interim', 'decision', 'filing')]
dis = [k for k in D['dis']][:40]; lanes = [l['id'] for l in D['lanes']]; tks = [t['id'] for t in D['tickers']]
mechs = [m['id'] for m in D['mech']]
new = []
for i in range(N):
    for e in base:
        x = copy.deepcopy(e); x['id'] = e['id'] + '~s%d' % i
        dr = (e.get('drug') or e.get('dn') or 'x') + '_s%d' % i
        x['drug'] = dr; D['drugs'][dr] = {'n': ((D['drugs'].get(e.get('drug')) or {}).get('n') or e.get('dn') or 'X') + '-' + str(i + 1), 'ph': 'p3'}
        sh = random.randint(-20, 330)
        s = T0 + dt.timedelta(days=sh)
        if random.random() < .4:
            x['s'] = x['e'] = s.isoformat(); x['p'] = 'D'
        else:
            w = random.choice([30, 90, 180]); x['s'] = s.isoformat(); x['e'] = (s + dt.timedelta(days=w)).isoformat(); x['p'] = {30: 'M', 90: 'Q', 180: 'H'}[w]
        x['dis'] = random.choice(dis); x['lane'] = random.choice(lanes); x['mech'] = random.choice(mechs)
        x['ex'] = [{'t': random.choice(tks), 'k': 'own'}]; x['w'] = random.choice([1, 1, 2, 2, 3]); x.pop('ar', None); x.pop('trial', None); x.pop('rk', None)
        new.append(x)
D['events'] = ev + new
print('events', len(D['events']), 'added', len(new))
tpl = open('web/template.html', encoding='utf-8').read()
blob = json.dumps(D, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
three = open('web/vendor/three-min.js', encoding='utf-8').read().replace("</script", "<\\/script")
open('dist/stress.html', 'w', encoding='utf-8').write(tpl.replace("/*__CAT_DATA__*/null", blob).replace("<!--__THREE__-->", "<script>" + three + "</script>"))
