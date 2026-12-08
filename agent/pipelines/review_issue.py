"""管线核对清单 ⇄ GitHub issue：python -m agent.pipelines.review_issue [--dry-run]

1. 读“管线核对”issue 里仓库所有者的新回复，一行一条“编号 意见”：
   - 合并 / 是同一个 / 同一个 → same-asset 或 same-indication 裁定；
   - 不是 / 分开 / 保持 / 不同 → different-asset 或 different-indication 裁定；
   - 终止 → 记一条“已终止”的原始记录（来源是这条回复）。
   其他写法不自动处理，回复里会列出来，留给人看。
2. 有新裁定就重算（pyr.py pipeline-build），然后把 issue 正文换成最新的核对清单；
   有新出现的待确认项、或者应用了回复，就加一条评论（GitHub 会邮件通知仓库所有者）；每周一另发一条周报。
环境变量：GITHUB_TOKEN、GITHUB_REPOSITORY（GitHub Actions 自带）。
"""
import argparse
import datetime
import json
import os
import re
import subprocess
import sys
import tempfile
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
PYR = os.path.join(ROOT, "disease_pyramid")
REVIEW = os.path.join(PYR, "research", "pipeline", "_review.json")
REVIEW_MD = os.path.join(PYR, "research", "pipeline", "_review.md")
STATE = os.path.join(ROOT, "state", "pipelines", "_issue.json")
LABEL, TITLE = "管线核对", "管线核对清单"
YES = re.compile(r"合并|是同一个|同一个|一样|相同|same", re.I)
NO = re.compile(r"不是|分开|保持|不同|different", re.I)
STOP = re.compile(r"终止|停止|stopped|discontinued", re.I)
LINE = re.compile(r"\b([0-9a-f]{8})\b\s*[:：,，]?\s*(.+)")


def load(path, default):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


def save(path, obj):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=1)
        f.write("\n")


class GH:
    def __init__(self, token, repo, dry=False):
        self.token, self.repo, self.dry = token, repo, dry

    def call(self, method, path, body=None):
        if self.dry and method != "GET":
            print("（试运行）%s %s" % (method, path))
            return {}
        req = urllib.request.Request("https://api.github.com/repos/%s%s" % (self.repo, path), method=method,
                                     data=json.dumps(body).encode("utf-8") if body is not None else None,
                                     headers={"Authorization": "Bearer " + self.token, "Accept": "application/vnd.github+json",
                                              "X-GitHub-Api-Version": "2022-11-28", "User-Agent": "pharma-dashboard-bot"})
        with urllib.request.urlopen(req, timeout=60) as r:
            raw = r.read()
            return json.loads(raw) if raw else {}


def pyr(*args):
    p = subprocess.run([sys.executable, "pyr.py"] + list(args), cwd=PYR, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, universal_newlines=True)
    return p.returncode, p.stdout


def decide(item, text):
    """一条回复 → (动作, 参数) 或 (None, 原因)。"""
    t, pair = item["type"], item.get("pair") or {}
    if t in ("same-asset?", "alias-conflict") and pair.get("a") and pair.get("b"):
        if NO.search(text):
            return "ruling", {"type": "different-asset", "a": pair["a"], "b": pair["b"]}
        if YES.search(text):
            return ("ruling", {"type": "same-asset", "a": pair["a"], "b": pair["b"]}) if t == "same-asset?" else ("ack", "保持归在一起")
    if t == "dup-indication?" and pair.get("a") and pair.get("b"):
        if NO.search(text):
            return "ruling", {"type": "different-indication", "asset": pair["asset"], "a": pair["a"], "b": pair["b"]}
        if YES.search(text):
            return "ruling", {"type": "same-indication", "asset": pair["asset"], "a": pair["a"], "b": pair["b"]}
    if t == "unlisted" and STOP.search(text) and pair.get("asset"):
        return "stop", pair
    return None, "没有自动处理（%s：%s），留给人看" % (t, text[:40])


def apply_replies(gh, issue, state, review):
    by_id = {i["id"]: i for i in review}
    done, applied, skipped = set(state.get("done", [])), [], []
    comments = gh.call("GET", "/issues/%d/comments?per_page=100" % issue["number"]) or []
    rulings = load(os.path.join(PYR, "data", "rulings.json"), [])
    n = len(rulings)
    for c in comments:
        if c["id"] in done or c.get("author_association") not in ("OWNER", "MEMBER", "COLLABORATOR") or (c.get("user") or {}).get("type") == "Bot":
            continue
        done.add(c["id"])
        for line in (c.get("body") or "").splitlines():
            m = LINE.search(line)
            if not m:
                continue
            item = by_id.get(m.group(1))
            if not item:
                skipped.append("%s：编号不在当前清单里" % m.group(1))
                continue
            act, arg = decide(item, m.group(2))
            who = (c.get("user") or {}).get("login", "")
            if act == "ruling":
                n += 1
                rec = dict(arg, id="%s.r%d" % (item["co"], n), co=item["co"], by=who, date=c["created_at"][:10], note="issue 回复 %s" % c["html_url"])
                code, out = pyr("add", "ruling", "--json", json.dumps(rec, ensure_ascii=False))
                (applied if code == 0 else skipped).append("%s → %s%s" % (m.group(1), arg["type"], "" if code == 0 else "（失败：%s）" % out.strip()[-200:]))
            elif act == "stop":
                with tempfile.NamedTemporaryFile("w", suffix=".csv", delete=False, encoding="utf-8") as f:
                    f.write("asset,indication,status,quote\n\"%s\",\"%s\",discontinued,\"%s\"\n" % (arg["asset"], arg["a"], "issue 回复：" + m.group(2)[:80]))
                code, out = pyr("pipeline-record", f.name, "--co", item["co"], "--date", c["created_at"][:10], "--series", "%s:review" % item["co"],
                                "--source", c["html_url"], "--title", "核对清单回复", "--by", who, "--replace")
                os.unlink(f.name)
                (applied if code == 0 else skipped).append("%s → 记为已终止%s" % (m.group(1), "" if code == 0 else "（失败）"))
            elif act == "ack":
                applied.append("%s → %s" % (m.group(1), arg))
            else:
                skipped.append("%s：%s" % (m.group(1), arg))
    state["done"] = sorted(done)
    return applied, skipped


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--weekly", action="store_true", help="不管星期几都发周报")
    a = ap.parse_args(argv)
    token, repo = os.environ.get("GITHUB_TOKEN", ""), os.environ.get("GITHUB_REPOSITORY", "")
    if not token or not repo:
        print("没有 GITHUB_TOKEN / GITHUB_REPOSITORY：只重算，不同步 issue")
        code, out = pyr("pipeline-build")
        print(out.strip()[-1500:])
        return code
    gh, state = GH(token, repo, a.dry_run), load(STATE, {})
    issues = gh.call("GET", "/issues?state=open&labels=%s&per_page=5" % urllib.request.quote(LABEL)) or []
    issue = issues[0] if issues else None
    applied, skipped = [], []
    if issue:
        applied, skipped = apply_replies(gh, issue, state, load(REVIEW, []))
    code, out = pyr("pipeline-build")
    print(out.strip()[-1500:])
    if code:
        print("重算失败，不更新 issue")
        return 1
    review = load(REVIEW, [])
    body = open(REVIEW_MD, encoding="utf-8").read() if os.path.exists(REVIEW_MD) else "（还没有核对清单）"
    if len(body) > 60000:
        body = body[:60000] + "\n\n……（太长，完整清单见 disease_pyramid/research/pipeline/_review.md）\n"
    if not issue:
        issue = gh.call("POST", "/issues", {"title": TITLE, "body": body, "labels": [LABEL]}) or {"number": 0}
    else:
        gh.call("PATCH", "/issues/%d" % issue["number"], {"body": body})
    ids = {i["id"] for i in review}
    new = [i for i in review if i["id"] not in set(state.get("ids", []))]
    today = datetime.date.today()
    weekly = a.weekly or (today.weekday() == 0 and state.get("weekly") != today.isoformat())
    lines = []
    if applied or skipped:
        lines += ["**已处理你的回复**"] + ["- " + x for x in applied] + (["", "**没有自动处理**"] + ["- " + x for x in skipped] if skipped else [])
    if new and state.get("ids") is not None:
        lines += ["", "**新出现的待确认项（%d）**" % len(new)] + ["- `%s` %s" % (i["id"], i["title"]) for i in new[:30]]
        if len(new) > 30:
            lines.append("- ……还有 %d 条，见正文" % (len(new) - 30))
    if weekly:
        lines += ["", "**本周汇总**：待确认 %d 条（%s）。" % (len(review), "；".join("%s %d" % (t, sum(1 for i in review if i["type"] == t))
                                                                    for t in sorted({i["type"] for i in review})) or "无")]
        state["weekly"] = today.isoformat()
    if lines and issue.get("number"):
        gh.call("POST", "/issues/%d/comments" % issue["number"], {"body": "\n".join(lines).strip()})
    state["ids"] = sorted(ids)
    state["issue"] = issue.get("number")
    if not a.dry_run:
        save(STATE, state)
    print("issue #%s：待确认 %d，新出现 %d，应用回复 %d，未处理 %d" % (issue.get("number"), len(review), len(new), len(applied), len(skipped)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
