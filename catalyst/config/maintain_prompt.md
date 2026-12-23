# 催化剂 · 维护会话说明 m1

每次运行（建议每天一次，在 GitHub Actions 同步之后）只做下面几步，做完把页面重新发布。不推送通知。

1. 取最新：`git pull`（pharma-dashboard 仓库的 catalyst/）。登记号快照由 Actions 每天更新，build 会自动把“主要完成日 + 1~4 个月”变成没有公司指引的读出窗口（C 级，标“登记”）。资金层快照 `cat.py pull-funding ../agent/funding/out/funding.json`（Actions 每天也会拉）；build 提醒“资金层快照已经 N 天没更新”时先查 funding 工作流。
2. 过期待核：`python3 cat.py ls` 里窗口已过、还没结果的临床事件（页面上琥珀色“过期待核”）。逐个查公司公告 / 监管官网：
   - 有结果 → `cat.py happen <id> --date … --res pos|neg|mixed --text "<原文>" --src <链接>`
   - 推迟 → `cat.py set-window <id> --win … --by "<出处>" --src <链接>`
   - 查不到 → 不动，留着待核。
   - 先看 `dist/timing_todo.md`（时间线索每天自动生成）：
     “可能已有结果”逐条核对，有结果就 `happen`；“没登记的药”是公司写了目标日、库里却没有的，值得补进 `curated.json`；“要人看”“对不上”里原话清楚的用 `set-window` 写。
     “时间还太宽的”按重要程度每次查 5 条：先搜“公司名 + 最近一次业绩电话会实录”和“药名 + topline / data + 年份”，再看投资者日和 JPM 演示、会议摘要标题和日程、合作方的公告；
     入组完成日加随访期也能推。公司原话记 B 级、写哪天说的；第三方说法只能 C 级，写清是谁说的。
   - 不要只信“在审”：公司管线页常常没更新。标着在审、没有日期的，每两周搜一次“药名 + approved / 获批”。
3. 时间变动：读 `dist/ctgov_changes.json`，完成日变了且公司没给时间的，`set-window` 写进预告史。
4. 读法：`cat.py digest-brief` → 按 `config/digest_prompt.md` 写 → `cat.py import-digest`。先例：`cat.py judge-brief` → `cat.py import-precedents`。
   结果页：每次挑 3–5 个还是“自动整理”的试验（`cat.py results-brief -n 5`，被待揭晓事件引用的排前面），联网读原文，按 `config/results_prompt.md` 写 → `cat.py import-results`。新揭晓的试验当天就写。数字只抄原文，校验不过就重写，不要绕过。
5. 会议日期：每月看一次 `data/calendar.json` 里未来 12 个月有没有缺的大会（ASCO / ESMO / WCLC / ADA / EASD / AACR / ASH / SABCS / ObesityWeek 等），主办方公布了就补上并附来源；只有第三方来源的标 `"grade": "C"`。
6. `cat.py build`、`python3 -m unittest`，全绿再发布：artifact `c755195f-440f-4449-b5c1-2f6837bf0b8f`，文件 index.html、catalysts.json（publish_files，先 list_files 拿 base_version）；发布前再跑 `python3 tests/walk_nav.py`。
   线索台（一行一条管线，收藏和笔记存在它自己的数据库里）：`python3 -m agent.core.run site` 之后 `python3 catalyst/board.py --site _site --out <目录>`，
   把 `index.html`、`base.json` 发到 artifact `d97bc682-5f7a-4346-8193-c0fb7aa46802`（同一个地址，不改它的数据库）。board.py 打印“没归上类”的，先补 `config/board.json`；已有管线的适应症短名不要改（行编号会变，收藏会丢）。
7. 最后回复一行：新结果 N · 时间变动 N · 仍待核 N。没有变化就回复“无变化”，不发布。
