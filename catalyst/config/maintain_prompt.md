# 催化剂 · 维护会话说明 m1

每次运行（建议每天一次，在 GitHub Actions 同步之后）只做下面几步，做完把页面重新发布。不推送通知。

1. 取最新：`git pull`（pharma-dashboard 仓库的 catalyst/）。登记号快照由 Actions 每天更新，build 会自动把“主要完成日 + 1~4 个月”变成没有公司指引的读出窗口（C 级，标“登记”）。资金层快照 `cat.py pull-funding ../agent/funding/out/funding.json`（Actions 每天也会拉）；build 提醒“资金层快照已经 N 天没更新”时先查 funding 工作流。
2. 过期待核：`python3 cat.py ls` 里窗口已过、还没结果的临床事件（页面上琥珀色“过期待核”）。逐个查公司公告 / 监管官网：
   - 有结果 → `cat.py happen <id> --date … --res pos|neg|mixed --text "<原文>" --src <链接>`
   - 推迟 → `cat.py set-window <id> --win … --by "<出处>" --src <链接>`
   - 查不到 → 不动，留着待核。
3. 时间变动：读 `dist/ctgov_changes.json`，完成日变了且公司没给时间的，`set-window` 写进预告史。
4. 读法：`cat.py digest-brief` → 按 `config/digest_prompt.md` 写 → `cat.py import-digest`。先例：`cat.py judge-brief` → `cat.py import-precedents`。
   结果页：每次挑 3–5 个还是“自动整理”的试验（`cat.py results-brief -n 5`，被待揭晓事件引用的排前面），联网读原文，按 `config/results_prompt.md` 写 → `cat.py import-results`。新揭晓的试验当天就写。数字只抄原文，校验不过就重写，不要绕过。
5. 会议日期：每月看一次 `data/calendar.json` 里未来 12 个月有没有缺的大会（ASCO / ESMO / WCLC / ADA / EASD / AACR / ASH / SABCS / ObesityWeek 等），主办方公布了就补上并附来源；只有第三方来源的标 `"grade": "C"`。
6. `cat.py build`、`python3 -m unittest`，全绿再发布：artifact `c755195f-440f-4449-b5c1-2f6837bf0b8f`，文件 index.html、catalysts.json（publish_files，先 list_files 拿 base_version）；发布前再跑 `python3 tests/walk_nav.py`。
7. 最后回复一行：新结果 N · 时间变动 N · 仍待核 N。没有变化就回复“无变化”，不发布。
