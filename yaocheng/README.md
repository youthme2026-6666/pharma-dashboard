# 药城：统一空间（v7）与空间盒子和技术树（v6）

两个三维页面，随财务看板网站一起生成：

| 网址 | 源 | 内容 |
|---|---|---|
| `/space/` | `v7/` | **统一空间**：技术（197 项）、关键物料（48 类）、公司（296 家）三层同一空间。角度 = 8 条技术方向，半径 = 研发链条位置（发现 → 临床前 → 临床 → 生产 → 交付）。八种读法：总览、技术、物料监控、产品管线、资金、人才、政策、映射。设计说明见 `v7/DESIGN.md` |
| `/box/` | `v6/` | **空间盒子**：22 家重点公司各是一个盒子，六个面是财务、市场、管线、组织、交易、政策；**技术树**：技术的来龙去脉、药物站在哪些技术上、每家公司的技术路径 |

数据截至 2026-10-16（公司、政策、人才），技术与药物来自疾病金字塔数据包。

## 目录

| 路径 | 内容 |
|---|---|
| `v7/src/`、`v6/src/` | 页面源码：`body.html`、`style.css`、若干 `.js`（按 `site.py` 里的顺序拼接） |
| `v7/data.json`、`v6/data.json` | 页面数据，由各自的 `build_data.py` 生成，不要手改 |
| `v7/build_data.py`、`v7/cur/` | 统一空间的数据生成：读 `data/`、`v6/data.json`、`geo/geo.json`、`yjs_articles.json`；`cur/` 是人工整理的物料（`materials.py`）、供应商（`suppliers.py`）、研究僧随笔的拆解框架与公开映射（`archive.py`）、技术深度档案（`dossiers.py`） |
| `v6/build_data.py` | 空间盒子与技术树的数据生成：读 `data/` |
| `data/` | 空间盒子 v5 数据包抽出的四份 JSON：`PHARMA`（技术、药物，来自疾病金字塔）、`SPACE`、`CITY`、`V5`（公司、财务快照、事件、交易、人才、政策） |
| `geo/geo.json` | 政策读法用的地图（由 `build_geo.js` 从 Natural Earth 的 world-atlas 生成，需要 Node 和 `topojson-client`、`world-atlas`；一般不用重跑） |
| `yjs_articles.json` | 研究僧随笔目录（标题、日期、链接），统一空间“映射”读法用 |
| `config/dashboard_links.json` | 只在药城里的公司 → 财务看板公司 id（金字塔里已有的公司在 `disease_pyramid/config/dashboard_links.json`） |
| `site.py` | 把源码和数据拼成页面 |

## 常用

```bash
python3 yaocheng/site.py --out /tmp/yc                       # 网站版（完整 HTML，三维库走 CDN）→ /tmp/yc/space/、/tmp/yc/box/
python3 yaocheng/site.py --out /tmp/yc --variant artifact    # claude.ai artifact 版（只有页面主体）→ space.html、box.html
python3 -I yaocheng/v6/build_data.py && python3 -I yaocheng/v7/build_data.py   # 改了 data/ 或 cur/ 之后重新生成 data.json（先 v6，v7 读它）
```

`python -m agent.core.run site` 会自动生成两个页面，并写入跳转表：页面顶部有“← 财务看板”“全景”，公司、药物、技术、物料的详情里有“在整个项目里看”。测试 `agent/tests/test_hub.py` 会检查两份 `data.json` 和源一致。

## 网址直达

- 统一空间：`#co.<公司>`、`#drug.<药物>`、`#tech.<技术>`、`#mat.<物料>`，或 `#<读法>.<id>`（例如 `#policy`、`#map.frame.mrna6`）。
- 空间盒子：`#box.<公司>`（打开公司盒子）、`#tree.<技术>`、`#tree.co.<公司>`（公司的技术路径）。

## 规则

- 只用 Python 标准库，兼容 3.9；页面只依赖 CDN 上的 three.js r128，没有 WebGL 时右侧二维页面照常可用。
- 数据只改源（`data/`、`cur/`），再运行 `build_data.py`；不要手改 `data.json`。
- 来自研究僧随笔的内容（物料状态、供应关系、公开映射、拆解框架）是作者公开文章的归纳，页面上标“据研究僧（未外核）”，并链接原文；仓库里不收录原文。
- 公司 id 和疾病金字塔共用；对照到财务看板只登记确认是同一家公司的。
- 页面里不写死跳转地址：网站版的跳转由 `site.py --xlinks` 写入（`agent/core/hub.py` 生成），artifact 版没有跳转按钮。
