"""要模型判断的活：排队由 Claude 会话（定期维护任务）回答；GPT 开着（agent/pipeline/gpt.py 的总开关）而且能用时才直接问 GPT。

2026-12 起 GPT 默认停用，所有模型的活都走这里排队。不管谁回答，答案都只是“提议”，调用方照样做确定性核对（AGENTS.md 规则 5）。

文件（随 state/ 由工作流提交）：
    state/<公司>/llm/<key>.ask.json      {"key", "company", "task", "created", "instructions", "schema", "input"[, "web_search", "allowed_domains"]}
    state/<公司>/llm/<key>.answer.json   {"key", "answered_by", "at", "data"}
    公司管线采集的问题在 state/pipelines/<金字塔公司>/llm/（“公司”写作 pipelines/<id>）。

调用方：
    data = ask(ctx, cid, key, task, instructions, input_text, schema)   # 有答案用答案，否则（GPT 开着时）问 GPT，否则排队抛 Pending
    r = Responder(state_root, cid, today, gpt).with_key(key, task)     # 和 GPT.respond 同样的调用方式，给原来直接调 GPT 的地方用
    clear(ctx, cid, prefix)                                           # 用完（通过或最终没通过）删掉问题和答案

联网的活（web_search）：排队时要求在答案里多填 sources（实际打开过的网址），调用方照样核对网址在 sources 里。
材料没变的问题不会重复写；材料变了、还没回答的问题会改写成新材料；supersede 前缀下的旧问题（材料已过时）会删掉。

回答（Claude 会话里）：
    python -m agent.core.llmq list                     # 排队中的问题（按种类统计）
    python -m agent.core.llmq show <公司> <key>          # 打印要求、输出格式和材料
    python -m agent.core.llmq answer <公司> <key> <文件> [--by 名字]   # 检查格式后存为答案
"""
import argparse
import datetime as dt
import glob
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


class Pending(RuntimeError):
    """问题已排队，等 Claude 会话回答（或 GPT 重新打开）。"""


WEB_NOTE = ("（排队回答：需要联网查的，用网络搜索或打开网页查，只用上面允许的网站；"
            "把你实际打开过的网页网址逐个填进 sources，调用方会核对答案里的网址在 sources 里。）")


def _dir(state_root, cid):
    return os.path.join(state_root, cid, "llm")


def _state_root(ctx):
    return os.path.dirname(ctx.state_dir("_"))


def _read(p):
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def _write(p, obj):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=1)
        f.write("\n")


def ask(ctx, cid, key, task, instructions, input_text, schema, max_tokens=6000):
    """有答案文件用答案；否则 GPT 开着且能用就问 GPT；否则把问题写进排队文件、抛 Pending。
    ctx.llm_queue 为 False 时（回测）不排队，直接抛 Pending。GPT 调用出错（不是额度用完）照常抛出。"""
    gpt = getattr(ctx, "gpt", None)
    use = gpt is not None and gpt.available and ctx.gpt_ok("mapping")
    r = Responder(_state_root(ctx), cid, ctx.today, gpt=gpt, use_gpt=use, queue=getattr(ctx, "llm_queue", True), key=key, task=task)
    return r.respond(instructions, input_text, schema=schema, max_tokens=max_tokens).get("data") or {}


def _web_schema(schema):
    """联网的活排队时：在输出格式里加上必填的 sources（实际打开过的网址）。"""
    if not isinstance(schema, dict) or schema.get("type") != "object":
        return schema
    s = json.loads(json.dumps(schema))
    s.setdefault("properties", {})["sources"] = {"type": "array", "items": {"type": "string"}}
    s["required"] = list(s.get("required") or []) + (["sources"] if "sources" not in (s.get("required") or []) else [])
    return s


def _supersede(d, prefix, key):
    """删掉 prefix 开头、但不是 key 的问题和答案（同一件事的旧材料，已经过时）。"""
    for p in glob.glob(os.path.join(d, glob.escape(prefix) + "*.json")):
        b = os.path.basename(p)
        k = b[:-9] if b.endswith(".ask.json") else b[:-12] if b.endswith(".answer.json") else None
        if k is not None and k != key:
            os.remove(p)


def _put_ask(p, rec):
    """写问题：材料没变就不动（不让工作流每天提交一样的文件）；变了就改写，保留最早的日期。"""
    if os.path.exists(p):
        old = _read(p)
        if all(old.get(k) == rec.get(k) for k in ("instructions", "schema", "input", "web_search", "allowed_domains")):
            return
        rec["created"] = old.get("created") or rec["created"]
    _write(p, rec)


class Responder:
    """排队的“回答者”，调用方式和 GPT.respond 一样：有答案用答案；GPT 开着且能用（use_gpt）就问 GPT；否则排队、抛 Pending。
    with_key(key) 给每个问题一个固定的 key（同一件事每天的 key 要一样，答案才对得上）。"""

    def __init__(self, state_root, cid, today, gpt=None, use_gpt=True, queue=True, key=None, task="", supersede=None, used=None):
        self.state_root, self.cid, self.today, self.gpt = state_root, cid, today, gpt
        self.use_gpt, self.queue, self.key, self.task, self.supersede = use_gpt, queue, key, task, supersede
        self.used = used if used is not None else set()

    def with_key(self, key, task=None, supersede=None):
        return Responder(self.state_root, self.cid, self.today, self.gpt, self.use_gpt, self.queue, key,
                         task or self.task, supersede, self.used)

    @property
    def gpt_on(self):
        return self.gpt is not None and self.use_gpt and self.gpt.available

    @property
    def available(self):
        return bool(self.queue) or self.gpt_on

    @property
    def usage(self):
        return self.gpt.usage if self.gpt is not None else {"calls": 0, "input_tokens": 0, "output_tokens": 0, "web_searches": 0}

    @property
    def log(self):
        return self.gpt.log if self.gpt is not None else []

    @property
    def model(self):
        return getattr(self.gpt, "model", None) if self.gpt_on else "Claude"

    def who(self, default="Claude"):
        """这次用到的答案是谁给的（“GPT”“Claude”……），拼进说明。"""
        return "、".join(sorted(self.used)) or default

    def clear(self, prefix):
        for p in glob.glob(os.path.join(_dir(self.state_root, self.cid), glob.escape(prefix) + "*.json")):
            os.remove(p)

    def respond(self, instructions, user_input, web_search=False, schema=None, allowed_domains=None, max_tokens=None):
        if not self.key:
            raise ValueError("排队的问题需要 key（用 with_key）")
        d = _dir(self.state_root, self.cid)
        if self.supersede:
            _supersede(d, self.supersede, self.key)
        ans = os.path.join(d, self.key + ".answer.json")
        if os.path.exists(ans):
            rec = _read(ans)
            data = rec.get("data")
            sources = data.pop("sources", []) if web_search and isinstance(data, dict) else []
            by = rec.get("answered_by") or "Claude"
            self.used.add(by)
            return {"text": "", "data": data, "citations": [], "sources": [u for u in sources if isinstance(u, str)],
                    "model": by, "status": "completed", "queued": True}
        g = self.gpt
        if self.gpt_on:
            try:
                r = g.respond(instructions, user_input, web_search=web_search, schema=schema, allowed_domains=allowed_domains,
                              max_tokens=max_tokens)
                self.used.add("GPT")
                return r
            except Exception:  # noqa: BLE001 —— 只有额度用完才转去排队，其他错误交给调用方
                if g.available:
                    raise
        if not self.queue:
            raise Pending("需要模型回答，但这里不排队")
        rec = {"key": self.key, "company": self.cid, "task": self.task, "created": self.today.isoformat(),
               "instructions": instructions + (WEB_NOTE if web_search else ""),
               "schema": _web_schema(schema) if web_search else schema, "input": user_input}
        if web_search:
            rec.update(web_search=True, allowed_domains=list(allowed_domains or []))
        _put_ask(os.path.join(d, self.key + ".ask.json"), rec)
        raise Pending("已排队等 Claude 回答（%s %s）" % (self.cid, self.key))


def answered_by(ctx, cid, key):
    """这个问题是由谁回答的（排队答案里的 answered_by，后面加空格便于拼进说明）；GPT 直接回答的返回 None。"""
    p = os.path.join(_dir(_state_root(ctx), cid), key + ".answer.json")
    return (_read(p).get("answered_by") or "Claude") + " " if os.path.exists(p) else None


def clear(ctx, cid, prefix):
    """删掉以 prefix 开头的问题和答案（用完了）。"""
    for p in glob.glob(os.path.join(_dir(_state_root(ctx), cid), prefix + "*.json")):
        os.remove(p)


def has_answers(state_root, cid, prefixes=("",)):
    """这家公司有没有已经回答、还没用掉的问题（以这些前缀开头）：有的话适配器这次要重新跑一遍把答案用上。"""
    d = _dir(state_root, cid)
    return any(glob.glob(os.path.join(d, glob.escape(p) + "*.answer.json")) for p in prefixes)


def pending_in(state_root, cid, prefix=""):
    """这家（state_root 下 cid）还没回答的问题个数。"""
    d = _dir(state_root, cid)
    asks = {os.path.basename(p)[:-9] for p in glob.glob(os.path.join(d, glob.escape(prefix) + "*.ask.json"))}
    answered = {os.path.basename(p)[:-12] for p in glob.glob(os.path.join(d, glob.escape(prefix) + "*.answer.json"))}
    return len(asks - answered)


def pending_count(ctx, cid, prefix=""):
    d = _dir(_state_root(ctx), cid)
    asks = {os.path.basename(p)[:-9] for p in glob.glob(os.path.join(d, prefix + "*.ask.json"))}
    answered = {os.path.basename(p)[:-12] for p in glob.glob(os.path.join(d, prefix + "*.answer.json"))}
    return len(asks - answered)


# ---------------------------------------------------------------- 格式检查（JSON Schema 里用到的那一小部分）
def check_schema(data, schema, path="$"):
    """返回不符合的地方（列表）。支持 type（object / array / string / integer / number / boolean）、enum、required、
    properties、additionalProperties=False、items。"""
    errs = []
    t = schema.get("type")
    ok = {"object": isinstance(data, dict), "array": isinstance(data, list), "string": isinstance(data, str),
          "integer": isinstance(data, int) and not isinstance(data, bool),
          "number": isinstance(data, (int, float)) and not isinstance(data, bool), "boolean": isinstance(data, bool),
          None: True}.get(t, True)
    if not ok:
        return ["%s 应为 %s" % (path, t)]
    if "enum" in schema and data not in schema["enum"]:
        errs.append("%s 应为 %s 之一" % (path, "、".join(map(str, schema["enum"]))))
    if t == "object":
        props = schema.get("properties") or {}
        for k in schema.get("required") or []:
            if k not in data:
                errs.append("%s 缺少 %s" % (path, k))
        for k, v in data.items():
            if k in props:
                errs += check_schema(v, props[k], "%s.%s" % (path, k))
            elif schema.get("additionalProperties") is False:
                errs.append("%s 多了 %s" % (path, k))
    if t == "array" and "items" in schema:
        for i, v in enumerate(data):
            errs += check_schema(v, schema["items"], "%s[%d]" % (path, i))
    return errs


def list_asks(root):
    out = []
    for p in sorted(glob.glob(os.path.join(root, "state", "*", "llm", "*.ask.json"))
                    + glob.glob(os.path.join(root, "state", "*", "*", "llm", "*.ask.json"))):
        a = _read(p)
        answered = os.path.exists(p[:-9] + ".answer.json")
        out.append((a["company"], a["key"], a["task"], a.get("created"), answered, len(a.get("input") or "")))
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description="排队给 Claude 回答的模型问题：列出、查看、回答")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("list")
    s = sub.add_parser("show")
    s.add_argument("company")
    s.add_argument("key")
    a = sub.add_parser("answer")
    a.add_argument("company")
    a.add_argument("key")
    a.add_argument("file", help="答案 JSON 文件（符合问题里的 schema）")
    a.add_argument("--by", default="claude")
    ap.add_argument("--root", default=ROOT)
    args = ap.parse_args(argv)
    if args.cmd == "list":
        rows = list_asks(args.root)
        for co, key, task, created, answered, n in rows:
            print("%-14s %-40s %-10s %s %s（材料 %d 字）" % (co, key, task, created, "已回答" if answered else "待回答", n))
        print("共 %d 个，待回答 %d 个" % (len(rows), sum(1 for r in rows if not r[4])))
        kinds = {}
        for r in rows:
            if not r[4]:
                kinds[r[2]] = kinds.get(r[2], 0) + 1
        if kinds:
            print("待回答按种类：" + "、".join("%s %d" % kv for kv in sorted(kinds.items())))
        return 0
    p = os.path.join(args.root, "state", args.company, "llm", args.key + ".ask.json")
    if not os.path.exists(p):
        print("没有这个问题：%s" % p, file=sys.stderr)
        return 1
    q = _read(p)
    if args.cmd == "show":
        web = ("\n\n## 联网\n需要联网查，只用这些网站：%s；答案里 sources 填实际打开过的网址" % "、".join(q.get("allowed_domains") or ["（不限）"])
               if q.get("web_search") else "")
        print("## 种类\n" + (q.get("task") or "") + "\n\n## 要求\n" + q["instructions"] + "\n\n## 输出格式（JSON Schema）\n"
              + json.dumps(q["schema"], ensure_ascii=False) + web + "\n\n## 材料\n" + q["input"])
        return 0
    with open(args.file, encoding="utf-8") as f:
        data = json.load(f)
    errs = check_schema(data, q["schema"])
    if errs:
        print("格式不对，没有保存：\n- " + "\n- ".join(errs[:20]), file=sys.stderr)
        return 1
    _write(p[:-9] + ".answer.json", {"key": args.key, "answered_by": args.by, "at": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                                     "data": data})
    print("已保存答案；下次自动更新时由适配器核对后写入")
    return 0


if __name__ == "__main__":
    sys.exit(main())
