"""CLI for building, reviewing and checking the shared entity registry (no network)."""
import argparse
import json
import sys
from collections import defaultdict
from pathlib import Path
from tempfile import NamedTemporaryFile

ROOT = Path(__file__).resolve().parents[1]
if __package__ in (None, ""):
    sys.path.insert(0, str(ROOT))

from master.catalog import Catalog, evidence_rows, read
from agent.search.names import key


def line(o):
    return json.dumps(o, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def write(path, text):
    path.parent.mkdir(exist_ok=True, parents=True)
    with NamedTemporaryFile(mode="w", encoding="utf8", dir=path.parent, delete=False) as f:
        f.write(text)
    Path(f.name).replace(path)


def put(path, data):
    write(path, json.dumps(data, ensure_ascii=False, sort_keys=True, indent=1) + "\n")


def export(c, out):
    put(out / "coverage.json", c.coverage())
    put(out / "crosswalk.json", c.maps)
    put(out / "sales.json", {k: dict(v, member=c.history[k]) for k, v in c.sales.items()})
    keys = {}
    for k in sorted(c.matcher.index):
        match = c.matcher.index[k]
        if "sub" not in match:
            continue
        # Reusable reverse map for independent subprojects. Never break a tie with a guess.
        mids = sorted(match["sub"])
        keys[k] = {"ids": mids, "scopes": {mid: sorted(c.matcher.scope[k, mid]) for mid in mids if c.matcher.scope.get((k, mid))}}
    put(out / "products.json", {k: sorted(items["prd"]) for k, items in c.matcher.index.items() if items.get("prd")})
    put(out / "drugs.json", dict(keys=keys, aliases={i: [a["text"] for a in c.names_for(i)] for i in c.aliases},
                                 redirects=c.redirects))
    put(out / "unmatched.json", {m: [i for i, mid in rows.items() if not mid] for m, rows in c.maps.items()})


def sync(c, folder):
    # An earlier published ID must not disappear when an input is no longer present.
    path = folder / "data"
    # A changed identity for an existing key needs a reviewed migration, never a last-write-wins update.
    for module in ("dashboard", "assets", "sales", "pyramid_drugs", "catalyst_drugs"):
        prior = read(path / "crosswalk" / (module + ".json"), {})
        changes = [(k, old, c.maps[module][k]) for k, old in prior.items()
                   if old and k in c.maps[module] and old != c.maps[module][k]]
        if changes:
            raise ValueError("已发布编号发生变化，请复核 %s %s" % (module, changes[:5]))
    objects = dict(c.objects)
    for f in sorted(path.glob("*.jsonl")):
        if f.name == "redirects.jsonl":
            continue
        for row in f.read_text(encoding="utf8").splitlines():
            obj = json.loads(row)
            if obj["id"] not in objects:
                objects[obj["id"]] = dict(obj, status="deprecated")
    groups = defaultdict(list)
    for mid, obj in sorted(objects.items()):
        groups[obj["type"]].append(line(obj))
    for kind, rows in groups.items():
        write(path / (kind + ".jsonl"), "\n".join(rows) + "\n")
    write(path / "redirects.jsonl", "".join(line(dict(old=k, to=v, source="disease_pyramid/data/aliases.json")) + "\n"
                                             for k, v in sorted(c.redirects.items())))
    for module, rows in c.maps.items():
        put(path / "crosswalk" / (module + ".json"), rows)
    put(folder / "queue/issues.json", sorted(c.issues, key=line))
    export(c, folder / "dist")


def review(folder, args):
    path = folder / "queue/proposals.json"
    rows = read(path, [])
    if args.command == "propose":
        r = read(Path(args.file))
        if not r.get("sub") or not r.get("quote") or not r.get("url"):
            raise ValueError("提议需要成分、出处和摘句")
        rows.append(dict(record=r, status="pending"))
        put(path, rows)
    elif args.command == "apply":
        if not args.reviewer or args.index < 0:
            raise ValueError("需要复核人和有效序号")
        row = rows[args.index]
        if row["status"] != "pending":
            raise ValueError("该提议已处理")
        approved = folder / "evidence/reviewed.json"
        existing = read(approved, [])
        new = dict(row["record"], reviewer=args.reviewer)
        if not any(key(new["sub"]) == key(r["sub"]) for r in read(folder / "evidence/drugs.json")):
            raise ValueError("只可补充已有成分，新身份需另行审查")
        if new not in existing:
            existing.append(new)
        list(evidence_rows(read(folder / "evidence/drugs.json") + existing))
        put(approved, existing)
        row.update(status="approved", reviewer=args.reviewer)
        put(path, rows)
    for i, r in enumerate(rows):
        if r["status"] == "pending":
            print(i, line(r))


def main():
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="command", required=True)
    for cmd in ("check", "coverage", "sync", "review", "eval"):
        sub.add_parser(cmd)
    s = sub.add_parser("resolve")
    s.add_argument("name")
    s.add_argument("--kind", default="sub")
    s.add_argument("--company")
    sub.add_parser("propose").add_argument("file")
    a = sub.add_parser("apply")
    a.add_argument("index", type=int)
    a.add_argument("--reviewer", required=True)
    sub.add_parser("export").add_argument("--out", type=Path, default=ROOT / "master/dist")
    args = parser.parse_args()
    folder = ROOT / "master"
    if args.command in ("propose", "review", "apply"):
        return review(folder, args)
    c = Catalog(ROOT).add_sales(ROOT / "data")
    problems = c.check()
    if problems:
        sys.exit("主数据校验失败 %d 项 %s" % (len(problems), problems[:10]))
    if args.command == "sync":
        sync(c, folder)
    elif args.command == "export":
        export(c, args.out)
    elif args.command == "resolve":
        print(line(c.matcher.resolve(args.name, args.kind, args.company)))
        return
    elif args.command == "eval":
        from agent.search import build, names
        lex = names.build(ROOT, build.PENDING)
        build.attach_master(lex, c, {"merges": []})
        ix = names.Index(lex)
        cases = read(ROOT / "agent/search/cases.json")["resolve"]
        failures = [q for q, expected in cases if lex.get(expected)["eid"] not in
                    [lex.get(h["eid"])["eid"] for h in ix.search(q, 5)[:3]]]
        print("检索评测 %d/%d" % (len(cases)-len(failures), len(cases)))
        if failures:
            sys.exit(str(failures))
    print("主数据 0 错误", line(c.coverage()))


if __name__ == "__main__":
    main()
