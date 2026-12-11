"""要模型判断的活：GPT 能用就问 GPT；GPT 不能用（没有 key、额度用完）时排队，由 Claude 会话（定期维护任务）回答。

不管谁回答，答案都只是“提议”，调用方照样做确定性核对（AGENTS.md 规则 5）；GPT 额度恢复后自动改回直接问 GPT。

文件（随 state/ 由工作流提交）：
    state/<公司>/llm/<key>.ask.json      {"key", "company", "task", "created", "instructions", "schema", "input"}
    state/<公司>/llm/<key>.answer.json   {"key", "answered_by", "at", "data"}

调用方：
    data = ask(ctx, cid, key, task, instructions, input_text, schema)   # 有答案用答案，否则问 GPT，否则排队抛 Pending
    clear(ctx, cid, prefix)                                           # 用完（通过或最终没通过）删掉问题和答案

回答（Claude 会话里）：
    python -m agent.core.llmq list                     # 排队中的问题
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
    """问题已排队，等 GPT 恢复或 Claude 会话回答。"""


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
    """有答案文件用答案；否则 GPT 能用就问 GPT；否则把问题写进排队文件、抛 Pending。
    ctx.llm_queue 为 False 时（回测）不排队，直接抛 Pending。GPT 调用出错（不是额度用完）照常抛出。"""
    d = _dir(_state_root(ctx), cid)
    ans = os.path.join(d, key + ".answer.json")
    if os.path.exists(ans):
        return _read(ans).get("data") or {}
    gpt = getattr(ctx, "gpt", None)
    if gpt is not None and gpt.available and ctx.gpt_ok("mapping"):
        try:
            return gpt.respond(instructions, input_text, schema=schema, max_tokens=max_tokens).get("data") or {}
        except Exception:  # noqa: BLE001 —— 只有额度用完才转去排队，其他错误交给调用方
            if gpt.available:
                raise
    if not getattr(ctx, "llm_queue", True):
        raise Pending("需要 GPT，但这里不排队")
    p = os.path.join(d, key + ".ask.json")
    if not os.path.exists(p):
        _write(p, {"key": key, "company": cid, "task": task, "created": ctx.today.isoformat(),
                   "instructions": instructions, "schema": schema, "input": input_text})
    raise Pending("已排队等 GPT 或 Claude 回答（%s）" % key)


def answered_by(ctx, cid, key):
    """这个问题是由谁回答的（排队答案里的 answered_by，后面加空格便于拼进说明）；GPT 直接回答的返回 None。"""
    p = os.path.join(_dir(_state_root(ctx), cid), key + ".answer.json")
    return (_read(p).get("answered_by") or "Claude") + " " if os.path.exists(p) else None


def clear(ctx, cid, prefix):
    """删掉以 prefix 开头的问题和答案（用完了）。"""
    for p in glob.glob(os.path.join(_dir(_state_root(ctx), cid), prefix + "*.json")):
        os.remove(p)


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
    for p in sorted(glob.glob(os.path.join(root, "state", "*", "llm", "*.ask.json"))):
        a = _read(p)
        answered = os.path.exists(p[:-9] + ".answer.json")
        out.append((a["company"], a["key"], a["task"], a.get("created"), answered, len(a.get("input") or "")))
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description="GPT 不可用时排队的问题：列出、查看、回答")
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
        return 0
    p = os.path.join(args.root, "state", args.company, "llm", args.key + ".ask.json")
    if not os.path.exists(p):
        print("没有这个问题：%s" % p, file=sys.stderr)
        return 1
    q = _read(p)
    if args.cmd == "show":
        print("## 要求\n" + q["instructions"] + "\n\n## 输出格式（JSON Schema）\n" + json.dumps(q["schema"], ensure_ascii=False)
              + "\n\n## 材料\n" + q["input"])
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
